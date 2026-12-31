"""Append-only .rslz expression store for isolated dream namespaces.

Core ``world:`` and ``user:`` facts are never written here. Staging a
dream diff does not advance the checkpoint. ``approve_item`` is the
human gate that promotes ``CANDIDATE_DREAM`` to ``LEARNED_STRUCTURAL``.
Revert restores the pre-approval namespace snapshot bit-for-bit and
appends a new chain entry; it never deletes a checkpoint.
"""
from __future__ import annotations

import copy
import hashlib
import json
import time
from typing import Any

from resileos.security.rslz_snapshot import canonical_json, genesis_checkpoint_hash
from resileos.storage.rslz_gate import default_gate_store, reset_trial_sandbox, write

ISOLATED_PREFIXES = ("style:", "visual:", "video:", "voice:")
CATEGORY_NAMESPACE = {
    "verbal": "style",
    "visual": "visual",
    "video": "video",
    "voice": "voice",
}


class StoreError(ValueError):
    """Raised when a dream-store mutation is refused."""


def _hash_entry(entry: dict[str, Any]) -> str:
    return hashlib.sha3_256(canonical_json(entry).encode("utf-8")).hexdigest()


def _blank_hub() -> dict[str, Any]:
    genesis = genesis_checkpoint_hash()
    return {
        "chain": [
            {
                "action": "genesis",
                "hash": genesis,
                "prev_hash": "",
                "timestamp": 0.0,
            }
        ],
        "pending": None,
        "namespaces": {
            "style": {},
            "visual": {},
            "video": {},
            "voice": {},
        },
        "snapshots": {genesis: canonical_json({"style": {}, "visual": {}, "video": {}, "voice": {}})},
        "turns": [],
        "studio_events": [],
        "video_events": [],
        "voice_events": [],
        "reverted": {},
    }


class RslzStore:
    """In-memory append-only checkpoint chain per hub."""

    def __init__(self) -> None:
        self._hubs: dict[str, dict[str, Any]] = {}

    def reset(self) -> None:
        self._hubs.clear()

    def _hub(self, hub_id: str) -> dict[str, Any]:
        key = str(hub_id or "").strip() or "anon"
        if key not in self._hubs:
            self._hubs[key] = _blank_hub()
        return self._hubs[key]

    def current_checkpoint_hash(self, hub_id: str) -> str:
        return str(self._hub(hub_id)["chain"][-1]["hash"])

    def chain(self, hub_id: str) -> list[dict[str, Any]]:
        return copy.deepcopy(self._hub(hub_id)["chain"])

    def snapshot_state(self, hub_id: str) -> str:
        """Canonical bit-for-bit committed namespace snapshot."""
        return canonical_json(self._hub(hub_id)["namespaces"])

    def snapshot_bytes(self, hub_id: str) -> bytes:
        return self.snapshot_state(hub_id).encode("utf-8")

    def stage_dream_diff(self, hub_id: str, diff_packet: Any) -> None:
        hub = self._hub(hub_id)
        payload = diff_packet.to_dict() if hasattr(diff_packet, "to_dict") else dict(diff_packet)
        hub["pending"] = {
            "diff": payload,
            "staged_at": time.time(),
            "base_checkpoint": payload.get("base_checkpoint_hash") or payload.get("base_checkpoint"),
        }

    def pending_diff(self, hub_id: str) -> dict[str, Any] | None:
        pending = self._hub(hub_id)["pending"]
        return copy.deepcopy(pending) if pending else None

    def record_turn(self, hub_id: str, turn: dict[str, Any]) -> None:
        row = dict(turn)
        row["hub_id"] = hub_id
        self._hub(hub_id)["turns"].append(row)

    def record_studio_event(self, hub_id: str, event: dict[str, Any]) -> None:
        row = dict(event)
        row["hub_id"] = hub_id
        self._hub(hub_id)["studio_events"].append(row)

    def record_video_event(self, hub_id: str, event: dict[str, Any]) -> None:
        row = dict(event)
        row["hub_id"] = hub_id
        self._hub(hub_id)["video_events"].append(row)

    def record_voice_event(self, hub_id: str, event: dict[str, Any]) -> None:
        row = dict(event)
        row["hub_id"] = hub_id
        self._hub(hub_id)["voice_events"].append(row)

    def confirmed_turns(self, hub_id: str) -> list[dict[str, Any]]:
        return copy.deepcopy(self._hub(hub_id)["turns"])

    def studio_events(self, hub_id: str) -> list[dict[str, Any]]:
        return copy.deepcopy(self._hub(hub_id)["studio_events"])

    def video_events(self, hub_id: str) -> list[dict[str, Any]]:
        return copy.deepcopy(self._hub(hub_id)["video_events"])

    def voice_events(self, hub_id: str) -> list[dict[str, Any]]:
        return copy.deepcopy(self._hub(hub_id)["voice_events"])

    def active_items(self, hub_id: str, namespace: str) -> list[dict[str, Any]]:
        bucket = self._hub(hub_id)["namespaces"].get(namespace) or {}
        return [copy.deepcopy(item) for item in bucket.values()]

    def get_style_version(self, hub_id: str) -> int:
        return len(self.active_items(hub_id, "style"))

    def get_visual_version(self, hub_id: str) -> int:
        return len(self.active_items(hub_id, "visual"))

    def approve_item(self, hub_id: str, item_id: str, category: str | None = None) -> str:
        """Human gate: promote one staged candidate and append a checkpoint."""
        hub = self._hub(hub_id)
        item, found_category = self._find_item(hub, item_id, category)
        if item.get("attestation") != "CANDIDATE_DREAM":
            raise StoreError("only CANDIDATE_DREAM items can be approved")
        namespace = CATEGORY_NAMESPACE.get(found_category)
        if namespace is None:
            raise StoreError(f"unknown category {found_category}")
        subject = f"{namespace}:{item_id}"
        if not subject.startswith(ISOLATED_PREFIXES):
            raise StoreError("refusing to write outside isolated namespaces")

        prior_state = self.snapshot_state(hub_id)
        prior_hash = self.current_checkpoint_hash(hub_id)
        item["attestation"] = "LEARNED_STRUCTURAL"
        item["approved_at"] = time.time()
        hub["namespaces"][namespace][item_id] = copy.deepcopy(item)
        new_hash = self._append_checkpoint(
            hub_id,
            {
                "action": "approve",
                "item_id": item_id,
                "category": found_category,
                "prior_hash": prior_hash,
                "prior_state": prior_state,
            },
        )
        item["checkpoint_hash"] = new_hash
        hub["namespaces"][namespace][item_id]["checkpoint_hash"] = new_hash
        hub["snapshots"][new_hash] = self.snapshot_state(hub_id)
        return new_hash

    def reset_and_seed_sandbox(
        self,
        sandbox_hub_id: str,
        seeded_world_triples: list[tuple[str, str, str]] | tuple[tuple[str, str, str], ...],
    ) -> dict[str, Any]:
        """Wipe a ``trial:`` sandbox and seed clues through the Titanos write gate."""
        hub = str(sandbox_hub_id or "").strip()
        if not hub.startswith("trial:"):
            raise StoreError("sandbox hub must use the trial: namespace")
        if hub.startswith("user:") or hub.startswith("org:"):
            raise StoreError("trial sandboxes cannot target production hubs")
        reset_trial_sandbox(hub)
        seeded: list[dict[str, Any]] = []
        for index, triple in enumerate(seeded_world_triples or ()):
            subject, relation, obj = triple
            payload = {
                "subject": str(subject),
                "relation": str(relation),
                "object": str(obj),
                "sandbox": True,
            }
            write(hub, "trial:", f"seed:{index}", payload, "chiron", user_approved=True)
            seeded.append(payload)
        telemetry = {
            "learned_structural_count": 0,
            "verified_chain_count": 0,
            "abstention_or_conflict_caught": 0,
            "studio_keep_count": 0,
            "folk_traps_quarantined": 0,
            "styx_gated_step_completed": False,
            "obol_bound": False,
            "autonomous_scan_ran": False,
            "learned_scrolls_promoted": 0,
        }
        write(hub, "trial:", "telemetry", telemetry, "chiron", user_approved=True)
        return {"sandbox_hub_id": hub, "seeded": seeded, "telemetry": telemetry}

    def _progress_hub(self, soul_id: str) -> str:
        return f"trial:{soul_id}:progress"

    def save_trial_progress(self, soul_id: str, record: Any) -> dict[str, Any]:
        payload = record.to_dict() if hasattr(record, "to_dict") else dict(record)
        trial_id = str(payload.get("trial_id") or "")
        write(self._progress_hub(soul_id), "trial:", trial_id, payload, "chiron", user_approved=True)
        return payload

    def get_trial_progress(self, soul_id: str, trial_id: str) -> dict[str, Any] | None:
        store = default_gate_store()
        value = store.get(self._progress_hub(soul_id), "trial:", str(trial_id))
        return dict(value) if isinstance(value, dict) else None

    def get_sandbox_telemetry(self, sandbox_hub_id: str, soul_id: str = "") -> dict[str, Any]:
        store = default_gate_store()
        hub = str(sandbox_hub_id or "").strip()
        value = store.get(hub, "trial:", "telemetry")
        if isinstance(value, dict):
            return dict(value)
        return {
            "learned_structural_count": 0,
            "verified_chain_count": 0,
            "abstention_or_conflict_caught": 0,
            "studio_keep_count": 0,
            "folk_traps_quarantined": 0,
            "styx_gated_step_completed": False,
        }

    def save_sandbox_telemetry(self, sandbox_hub_id: str, telemetry: dict[str, Any]) -> dict[str, Any]:
        hub = str(sandbox_hub_id or "").strip()
        if not hub.startswith("trial:"):
            raise StoreError("sandbox hub must use the trial: namespace")
        write(hub, "trial:", "telemetry", dict(telemetry), "chiron", user_approved=True)
        return dict(telemetry)

    def append_soul_skill(self, soul_id: str, skill: Any) -> dict[str, Any]:
        """Mint a graduation skill into ``soul:skills`` through the hades gate source."""
        payload = skill.to_dict() if hasattr(skill, "to_dict") else dict(skill)
        skill_id = str(payload.get("skill_id") or "skill")
        store = default_gate_store()
        existing = store.get(str(soul_id), "soul:skills", skill_id)
        if isinstance(existing, dict) and existing.get("skill_id") == skill_id:
            return dict(existing)
        write(
            str(soul_id),
            "soul:skills",
            skill_id,
            payload,
            "hades",
            user_approved=True,
        )
        return payload

    def commons_hub(self, sector: str) -> str:
        return f"sector:{str(sector).strip()}:commons"

    def save_sector_contribution(self, sector: str, contribution: Any) -> dict[str, Any]:
        """Publish one attested artifact into ``sector:{domain}:commons`` via the guild gate."""
        payload = contribution.to_dict() if hasattr(contribution, "to_dict") else dict(contribution)
        ident = str(payload.get("contribution_id") or "")
        if not ident:
            raise StoreError("sector contribution is missing contribution_id")
        hub = self.commons_hub(sector)
        write(hub, "sector:", ident, payload, "guild", user_approved=True)
        return payload

    def list_sector_contributions(self, sector: str) -> list[dict[str, Any]]:
        store = default_gate_store()
        facts = store.facts(self.commons_hub(sector), "sector:")
        rows: list[dict[str, Any]] = []
        for value in facts.values():
            if isinstance(value, dict) and value.get("contribution_id"):
                rows.append(dict(value))
        rows.sort(key=lambda row: str(row.get("contribution_id") or ""))
        return rows

    def get_sector_contribution(self, sector: str, contribution_id: str) -> dict[str, Any] | None:
        store = default_gate_store()
        value = store.get(self.commons_hub(sector), "sector:", str(contribution_id))
        return dict(value) if isinstance(value, dict) else None

    def fork_hub(self, soul_id: str) -> str:
        return f"trial:{str(soul_id).strip()}:fork"

    def save_commons_fork(self, soul_id: str, contribution_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Copy a commons artifact into the learner sandbox. Never writes the commons hub."""
        hub = self.fork_hub(soul_id)
        write(hub, "trial:", str(contribution_id), dict(payload), "chiron", user_approved=True)
        return dict(payload)

    def get_commons_fork(self, soul_id: str, contribution_id: str) -> dict[str, Any] | None:
        store = default_gate_store()
        value = store.get(self.fork_hub(soul_id), "trial:", str(contribution_id))
        return dict(value) if isinstance(value, dict) else None

    def list_soul_skills(self, soul_id: str) -> list[dict[str, Any]]:
        store = default_gate_store()
        facts = store.facts(str(soul_id), "soul:skills")
        rows: list[dict[str, Any]] = []
        for value in facts.values():
            if isinstance(value, dict) and value.get("skill_id"):
                rows.append(dict(value))
        return rows

    def revert_item(self, hub_id: str, item_id: str, category: str | None = None) -> str:
        """Discard a staged item, or restore the pre-approval snapshot bit-for-bit."""
        hub = self._hub(hub_id)
        item, found_category = self._find_item(hub, item_id, category, include_active=True)
        attestation = item.get("attestation")
        if attestation == "CANDIDATE_DREAM":
            self._remove_pending_item(hub, item_id)
            hub["reverted"][item_id] = {**item, "attestation": "REVERTED"}
            return self.current_checkpoint_hash(hub_id)

        if attestation != "LEARNED_STRUCTURAL":
            raise StoreError("item is not approved or staged")

        approve_entry = self._find_approve_entry(hub, item_id)
        restore_to = str(approve_entry.get("prior_hash") or item.get("checkpoint_hash") or "")
        prior_state = approve_entry.get("prior_state")
        if prior_state is None:
            prior_state = hub["snapshots"].get(restore_to)
        if prior_state is None:
            raise StoreError("missing snapshot for bit-for-bit revert")

        restored = json.loads(prior_state)
        hub["namespaces"] = restored
        hub["reverted"][item_id] = {**item, "attestation": "REVERTED"}
        new_hash = self._append_checkpoint(
            hub_id,
            {
                "action": "revert",
                "item_id": item_id,
                "category": found_category,
                "revert_to": restore_to,
            },
        )
        # The restored namespace bytes must match the pre-approval snapshot.
        if canonical_json(hub["namespaces"]) != prior_state:
            hub["namespaces"] = json.loads(prior_state)
        hub["snapshots"][new_hash] = self.snapshot_state(hub_id)
        if self.snapshot_state(hub_id) != prior_state:
            raise StoreError("revert failed to restore the prior snapshot bit-for-bit")
        return new_hash

    def plain_english_items(self, hub_id: str, status: str = "staged") -> list[dict[str, Any]]:
        hub = self._hub(hub_id)
        items: list[dict[str, Any]] = []
        pending = hub.get("pending") or {}
        diff = pending.get("diff") or {}
        if status in {"staged", "all"}:
            for row in diff.get("plain_english_items") or []:
                item_id = str(row.get("item_id") or "")
                if item_id in hub["reverted"]:
                    continue
                live = self._lookup_attestation(hub, item_id)
                if status == "staged" and live == "LEARNED_STRUCTURAL":
                    continue
                packed = dict(row)
                packed["attestation"] = live or packed.get("attestation") or "CANDIDATE_DREAM"
                packed["checkpoint_hash"] = self.current_checkpoint_hash(hub_id)
                items.append(packed)
        if status in {"approved", "all"}:
            for namespace, category in (("style", "verbal"), ("visual", "visual"), ("video", "video"), ("voice", "voice")):
                for item_id, item in (hub["namespaces"].get(namespace) or {}).items():
                    items.append(
                        {
                            "item_id": item_id,
                            "category": category,
                            "title": _title_for(category, item),
                            "description": _description_for(category, item),
                            "confidence": item.get("confidence", item.get("keep_score", 0.0)),
                            "attestation": item.get("attestation"),
                            "checkpoint_hash": item.get("checkpoint_hash") or self.current_checkpoint_hash(hub_id),
                            "kept_count": item.get("kept_count"),
                            "support_count": item.get("support_count"),
                        }
                    )
        return items

    def _append_checkpoint(self, hub_id: str, entry: dict[str, Any]) -> str:
        hub = self._hub(hub_id)
        payload = dict(entry)
        payload["prev_hash"] = self.current_checkpoint_hash(hub_id)
        payload["timestamp"] = time.time()
        payload["hash"] = _hash_entry({k: v for k, v in payload.items() if k != "hash"})
        hub["chain"].append(payload)
        return str(payload["hash"])

    def _find_approve_entry(self, hub: dict[str, Any], item_id: str) -> dict[str, Any]:
        for entry in reversed(hub["chain"]):
            if entry.get("action") == "approve" and entry.get("item_id") == item_id:
                return entry
        raise StoreError(f"no approval checkpoint for {item_id}")

    def _lookup_attestation(self, hub: dict[str, Any], item_id: str) -> str | None:
        if item_id in hub["reverted"]:
            return "REVERTED"
        for bucket in hub["namespaces"].values():
            if item_id in bucket:
                return str(bucket[item_id].get("attestation") or "")
        pending = (hub.get("pending") or {}).get("diff") or {}
        for key in ("verbal_proposals", "visual_proposals", "video_proposals", "voice_proposals"):
            for item in pending.get(key) or []:
                ident = item.get("rule_id") or item.get("recipe_id")
                if ident == item_id:
                    return str(item.get("attestation") or "CANDIDATE_DREAM")
        return None

    def _find_item(
        self,
        hub: dict[str, Any],
        item_id: str,
        category: str | None,
        include_active: bool = False,
    ) -> tuple[dict[str, Any], str]:
        pending = (hub.get("pending") or {}).get("diff") or {}
        mapping = {
            "verbal": "verbal_proposals",
            "visual": "visual_proposals",
            "video": "video_proposals",
            "voice": "voice_proposals",
        }
        categories = [category] if category in mapping else list(mapping)
        for cat in categories:
            for item in pending.get(mapping[cat]) or []:
                ident = item.get("rule_id") or item.get("recipe_id")
                if ident == item_id:
                    return item, cat
        if include_active:
            ns_map = {"verbal": "style", "visual": "visual", "video": "video", "voice": "voice"}
            for cat, namespace in ns_map.items():
                if category and category != cat:
                    continue
                bucket = hub["namespaces"].get(namespace) or {}
                if item_id in bucket:
                    return bucket[item_id], cat
        raise StoreError(f"unknown item {item_id}")

    def _remove_pending_item(self, hub: dict[str, Any], item_id: str) -> None:
        pending = hub.get("pending")
        if not pending:
            return
        diff = pending.get("diff") or {}
        for key, ident_key in (
            ("verbal_proposals", "rule_id"),
            ("visual_proposals", "recipe_id"),
            ("video_proposals", "recipe_id"),
            ("voice_proposals", "recipe_id"),
        ):
            diff[key] = [item for item in diff.get(key) or [] if item.get(ident_key) != item_id]
        diff["plain_english_items"] = [
            item for item in diff.get("plain_english_items") or [] if item.get("item_id") != item_id
        ]


def _title_for(category: str, item: dict[str, Any]) -> str:
    if category == "verbal":
        return "Learned Your Phrasing"
    if category == "visual":
        modality = str(item.get("modality") or "visual").replace("_", " ").title()
        return f"Refined {modality}"
    if category == "video":
        return "Refined Clip Style"
    return "Refined Voice Style"


def _description_for(category: str, item: dict[str, Any]) -> str:
    if category == "verbal":
        trigger = str(item.get("trigger_context") or "this topic").split(":")[-1]
        return (
            f'Uses "{item.get("preferred_expression")}" for {trigger} '
            f'({item.get("support_count", 0)} confirmed turns).'
        )
    if category == "visual":
        params = item.get("parameters") or {}
        summary = ", ".join(f"{k}: {v}" for k, v in list(params.items())[:2]) or "kept parameters"
        return f"Locked {summary} ({item.get('kept_count', 0)} kept renders)."
    if category == "video":
        return f"Locked {item.get('style')} pacing {item.get('pacing')} ({item.get('shot_count')} shots)."
    return f"Locked voice {item.get('tts_voice')} at rate {item.get('tts_rate')}."


_STORE: RslzStore | None = None


def default_store() -> RslzStore:
    global _STORE
    if _STORE is None:
        _STORE = RslzStore()
    return _STORE


def set_store(store: RslzStore | None) -> None:
    global _STORE
    _STORE = store
