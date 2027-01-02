"""Gate-backed catalog for public worlds, drafts, sessions, and telemetry.

Every durable write goes through ``rslz_gate.write``. Session hubs refuse
``user:`` memory and vault hydration.
"""
from __future__ import annotations

import copy
import threading
from typing import Any

from resileos.agents.styx_ferry import StyxError
from resileos.storage.rslz_gate import default_gate_store, write

PUBLIC_HUB = "world:public"
SOURCE = "world_forge"


class IsolationError(PermissionError):
    """Raised when a hosted world tries to read private player state."""


def user_hub(owner_id: str) -> str:
    return f"world:user:{str(owner_id or 'anon').strip() or 'anon'}"


def session_hub(session_id: str) -> str:
    return f"world:session:{str(session_id).strip()}"


def scene_hub(world_id: str) -> str:
    return f"world:scene:{str(world_id).strip()}"


def telemetry_hub(target_id: str) -> str:
    return f"world:telemetry:{str(target_id).strip()}"


class WorldCatalog:
    """Public worlds, owner drafts, sandboxed sessions, and append-only telemetry."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._nonce = 0
        self._private_user_memory: dict[str, dict[str, Any]] = {}
        self._vault_bound: dict[str, set[str]] = {}

    def reset(self) -> None:
        with self._lock:
            self._nonce = 0
            self._private_user_memory.clear()
            self._vault_bound.clear()

    def next_nonce(self) -> int:
        with self._lock:
            self._nonce += 1
            nonce = self._nonce
        write(PUBLIC_HUB, "world:", f"nonce:{nonce}", {"n": nonce}, SOURCE, user_approved=True)
        return nonce

    def _put(self, hub_id: str, key: str, value: Any) -> dict[str, Any]:
        return write(hub_id, "world:", str(key), copy.deepcopy(value), SOURCE, user_approved=True)

    def _get(self, hub_id: str, key: str) -> Any:
        return default_gate_store().get(hub_id, "world:", str(key))

    def save_public_world(self, world_id: str, bundle: dict[str, Any]) -> dict[str, Any]:
        self._put(PUBLIC_HUB, f"game:{world_id}", bundle)
        return bundle

    def get_public_world(self, world_id: str) -> dict[str, Any] | None:
        value = self._get(PUBLIC_HUB, f"game:{world_id}")
        return copy.deepcopy(value) if isinstance(value, dict) else None

    def list_public_worlds(self) -> list[dict[str, Any]]:
        facts = default_gate_store().facts(PUBLIC_HUB, "world:")
        rows = []
        for value in facts.values():
            if isinstance(value, dict) and str(value.get("namespace") or "").startswith("world:game:"):
                rows.append(copy.deepcopy(value))
        rows.sort(key=lambda row: str((row.get("manifest") or {}).get("world_id") or ""))
        return rows

    def save_user_world(self, owner_id: str, world_id: str, bundle: dict[str, Any]) -> dict[str, Any]:
        self._put(user_hub(owner_id), f"game:{world_id}", bundle)
        return bundle

    def get_user_world(self, owner_id: str, world_id: str) -> dict[str, Any] | None:
        value = self._get(user_hub(owner_id), f"game:{world_id}")
        return copy.deepcopy(value) if isinstance(value, dict) else None

    def list_user_worlds(self, owner_id: str) -> list[dict[str, Any]]:
        facts = default_gate_store().facts(user_hub(owner_id), "world:")
        rows = []
        for value in facts.values():
            if isinstance(value, dict) and str(value.get("namespace") or "").startswith("world:game:"):
                rows.append(copy.deepcopy(value))
        return rows

    def save_draft(self, owner_id: str, draft_id: str, revision: int, payload: dict[str, Any]) -> dict[str, Any]:
        row = dict(payload)
        row["draft_id"] = draft_id
        row["revision"] = int(revision)
        self._put(user_hub(owner_id), f"draft:{draft_id}:r{int(revision)}", row)
        return row

    def latest_draft(self, owner_id: str, draft_id: str) -> dict[str, Any] | None:
        facts = default_gate_store().facts(user_hub(owner_id), "world:")
        latest = None
        best = -1
        prefix = f"draft:{draft_id}:r"
        for key, value in facts.items():
            ident = str(key).split(":")[-1] if "draft:" not in str(key) else str(key)
            text = str(key)
            if prefix not in text and not str(ident).startswith(prefix):
                # facts() may prefix namespace
                if f"draft:{draft_id}:r" not in text:
                    continue
            if isinstance(value, dict) and int(value.get("revision") or 0) >= best:
                best = int(value.get("revision") or 0)
                latest = copy.deepcopy(value)
        return latest

    def record_fork_event(self, *, source_world_id: str, forked_world_id: str) -> None:
        key = f"fork:{forked_world_id}"
        self._put(
            telemetry_hub(source_world_id),
            key,
            {
                "kind": "fork",
                "source_world_id": source_world_id,
                "forked_world_id": forked_world_id,
            },
        )

    def mount_world_session(
        self,
        *,
        session_id: str,
        world_id: str,
        soul_id: str,
        player_id: str,
        isolate_private_user_hub: bool = True,
        block_vault_hydration: bool = True,
    ) -> dict[str, Any]:
        meta = {
            "session_id": session_id,
            "world_id": world_id,
            "soul_id": soul_id,
            "player_id": player_id,
            "isolate_private_user_hub": bool(isolate_private_user_hub),
            "block_vault_hydration": bool(block_vault_hydration),
            "isolation_mode": "STYX_SANDBOXED_WORLD",
            "proven": [],
            "visited": [],
        }
        self._put(session_hub(session_id), "meta", meta)
        return meta

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        value = self._get(session_hub(session_id), "meta")
        return copy.deepcopy(value) if isinstance(value, dict) else None

    def save_session(self, session_id: str, meta: dict[str, Any], revision: int) -> dict[str, Any]:
        self._put(session_hub(session_id), f"meta:r{int(revision)}", meta)
        # Keep a readable latest pointer under a unique revision key; readers scan.
        return meta

    def save_scene(self, world_id: str, scene: dict[str, Any], revision: int) -> dict[str, Any]:
        payload = copy.deepcopy(scene)
        payload["revision"] = int(revision)
        self._put(scene_hub(world_id), f"scene:r{int(revision)}", payload)
        return payload

    def latest_scene(self, world_id: str) -> dict[str, Any] | None:
        facts = default_gate_store().facts(scene_hub(world_id), "world:")
        latest = None
        best = -1
        for key, value in facts.items():
            if not isinstance(value, dict) or "nodes" not in value:
                continue
            text = str(key)
            rev = int(value.get("revision") or 0)
            if "scene:r" in text:
                try:
                    rev = int(text.rsplit("scene:r", 1)[-1])
                except ValueError:
                    rev = int(value.get("revision") or 0)
            if rev >= best:
                best = rev
                latest = copy.deepcopy(value)
        return latest

    def latest_session(self, session_id: str) -> dict[str, Any] | None:
        facts = default_gate_store().facts(session_hub(session_id), "world:")
        latest = None
        best = -1
        base = self.get_session(session_id)
        if isinstance(base, dict):
            latest = base
            best = 0
        for key, value in facts.items():
            if not isinstance(value, dict):
                continue
            text = str(key)
            if "meta:r" not in text and not text.endswith("meta"):
                continue
            rev = int(value.get("revision") or 0)
            if "meta:r" in text:
                try:
                    rev = int(text.rsplit("meta:r", 1)[-1])
                except ValueError:
                    rev = int(value.get("revision") or 0)
            if rev >= best:
                best = rev
                latest = copy.deepcopy(value)
        return latest

    def get_session_proven_chains(self, session_id: str) -> list[str]:
        meta = self.latest_session(session_id) or {}
        return [str(item) for item in (meta.get("proven") or [])]

    def current_checkpoint_hash(self, soul_id: str) -> str:
        return str(default_gate_store().current_checkpoint_hash(str(soul_id)))

    def append_soul_skill(self, soul_id: str, skill: Any) -> dict[str, Any]:
        from resileos.storage.rslz_store import default_store

        return default_store().append_soul_skill(soul_id, skill)

    def record_verified_world_clear(
        self,
        *,
        world_id: str,
        soul_id: str,
        trigger_id: str,
        checkpoint_hash: str,
    ) -> None:
        key = f"clear:{soul_id}:{trigger_id}:{checkpoint_hash[:16]}"
        self._put(
            telemetry_hub(world_id),
            key,
            {
                "kind": "clear",
                "world_id": world_id,
                "soul_id": soul_id,
                "trigger_id": trigger_id,
                "checkpoint_hash": checkpoint_hash,
            },
        )

    def record_chain_step(
        self,
        *,
        world_id: str,
        soul_id: str,
        session_id: str,
        conclusion: str,
        attestation: str,
        checkpoint_hash: str,
    ) -> None:
        key = f"step:{session_id}:{conclusion}:{checkpoint_hash[:12]}"
        self._put(
            telemetry_hub(world_id),
            key,
            {
                "kind": "chain_step",
                "world_id": world_id,
                "soul_id": soul_id,
                "session_id": session_id,
                "conclusion": conclusion,
                "attestation": attestation,
                "checkpoint_hash": checkpoint_hash,
            },
        )

    def get_verifiable_telemetry(self, target_id: str, target_type: str) -> dict[str, Any]:
        facts = default_gate_store().facts(telemetry_hub(target_id), "world:")
        clears: set[str] = set()
        visitors: set[str] = set()
        forks: set[str] = set()
        learned = 0
        dead = 0
        for value in facts.values():
            if not isinstance(value, dict):
                continue
            kind = str(value.get("kind") or "")
            if kind == "clear" and value.get("checkpoint_hash"):
                clears.add(f"{value.get('soul_id')}:{value.get('trigger_id')}:{value.get('checkpoint_hash')}")
            elif kind == "fork":
                forks.add(str(value.get("forked_world_id") or ""))
            elif kind == "chain_step":
                visitors.add(str(value.get("soul_id") or ""))
                tag = str(value.get("attestation") or "")
                if tag == "LEARNED_STRUCTURAL":
                    learned += 1
                elif tag in {"CONFLICT", "ABSTAINED", "ABSTAIN"}:
                    dead += 1
        visitors.discard("")
        forks.discard("")
        return {
            "target_id": target_id,
            "target_type": target_type,
            "verified_quest_clears": len(clears),
            "active_visiting_souls": len(visitors),
            "fork_remix_count": len(forks),
            "learned_structural_steps": learned,
            "conflict_or_abstain_deadends": dead,
        }

    def remember_private_memory(self, player_id: str, payload: dict[str, Any]) -> None:
        """Test helper: seed a private user hub that sessions must not read."""
        self._private_user_memory[str(player_id)] = copy.deepcopy(payload)

    def bind_vault_slot(self, player_id: str, slot_id: str) -> None:
        self._vault_bound.setdefault(str(player_id), set()).add(str(slot_id))

    def read_private_user_hub(self, session_id: str, player_id: str) -> dict[str, Any]:
        meta = self.latest_session(session_id) or {}
        if meta.get("isolate_private_user_hub", True):
            raise IsolationError("hosted worlds cannot read private user: memory")
        return copy.deepcopy(self._private_user_memory.get(str(player_id)) or {})

    def hydrate_player_vault(self, session_id: str, player_id: str) -> dict[str, Any]:
        meta = self.latest_session(session_id) or {}
        if meta.get("block_vault_hydration", True):
            raise StyxError("hosted worlds cannot hydrate player Obol secrets")
        return {"player_id": player_id, "slots": sorted(self._vault_bound.get(str(player_id)) or [])}


_CATALOG: WorldCatalog | None = None


def default_world_catalog() -> WorldCatalog:
    global _CATALOG
    if _CATALOG is None:
        _CATALOG = WorldCatalog()
    return _CATALOG


def set_world_catalog(catalog: WorldCatalog | None) -> None:
    global _CATALOG
    _CATALOG = catalog
