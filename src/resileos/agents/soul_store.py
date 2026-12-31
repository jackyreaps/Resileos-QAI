"""In-memory Soul registry. Vault ciphertexts stay off portable manifests."""
from __future__ import annotations

import copy
import hashlib
import os
import time
import uuid
from typing import Any

from resileos.agents.commitment import CommitmentState, check_gate
from resileos.agents.rslz_exporter import export_soul_manifest
from resileos.agents.schemas import (
    BLUEPRINTS,
    AgentSoulManifest,
    HadesSkillSequence,
    SoulCharter,
    research_fact_audit_blueprint,
)
from resileos.storage.rslz_store import default_store
from resileos.agents.styx_ferry import StyxFerryBoundary
from resileos.security.rslz_snapshot import genesis_checkpoint_hash

_DEV_SIGNING = hashlib.sha3_256(b"resileos-dev-soul-charter-v1").digest()
_DEV_MASTER = hashlib.sha3_256(b"resileos-dev-styx-master-v1").digest()


def signing_key() -> bytes:
    raw = str(os.environ.get("RESILEOS_SOUL_SIGNING_KEY") or "").strip()
    if raw:
        if len(raw) == 64 and all(c in "0123456789abcdefABCDEF" for c in raw):
            return bytes.fromhex(raw)
        return hashlib.sha3_256(raw.encode("utf-8")).digest()
    return _DEV_SIGNING


def master_key() -> bytes:
    raw = str(os.environ.get("RESILEOS_STYX_MASTER_KEY") or "").strip()
    if raw:
        if len(raw) == 64 and all(c in "0123456789abcdefABCDEF" for c in raw):
            return bytes.fromhex(raw)
        return hashlib.sha3_256(raw.encode("utf-8")).digest()
    return _DEV_MASTER


def _new_soul_id(prefix: str = "soul") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


class SoulStore:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.souls: dict[str, AgentSoulManifest] = {}
        self.vault: dict[str, dict[str, bytes]] = {}
        self.bound: dict[str, set[str]] = {}
        self.pending: dict[str, dict[str, Any]] = {}
        self.chains: dict[str, list[dict[str, Any]]] = {}
        self.commitment = CommitmentState(tier="SPECIALIST")
        self.ferry = StyxFerryBoundary(master_key())
        self.signing_key = signing_key()
        self.dream_cycles = 0
        self.last_sync_cycle = 0

    def _sign(self, manifest: AgentSoulManifest) -> AgentSoulManifest:
        charter = manifest.charter
        if charter.soul_id != manifest.soul_id:
            charter = SoulCharter(
                soul_id=manifest.soul_id,
                allowed_domains=charter.allowed_domains,
                autonomous_actions=charter.autonomous_actions,
                gated_actions=charter.gated_actions,
                max_steps_per_run=charter.max_steps_per_run,
            )
        signed = charter.sign(self.signing_key)
        genesis = manifest.checkpoint_hash or genesis_checkpoint_hash()
        updated = AgentSoulManifest.from_dict({**manifest.to_dict(), "charter": signed.to_dict(), "checkpoint_hash": genesis})
        return updated

    def _ensure_chain(self, soul_id: str) -> None:
        if soul_id not in self.chains:
            genesis = genesis_checkpoint_hash()
            self.chains[soul_id] = [
                {"action": "genesis", "hash": genesis, "prev_hash": "", "timestamp": 0.0}
            ]

    def list_souls(self) -> list[dict[str, Any]]:
        return [self.public_view(soul_id) for soul_id in sorted(self.souls)]

    def public_view(self, soul_id: str) -> dict[str, Any]:
        manifest = self.souls[soul_id]
        bound = sorted(self.bound.get(soul_id) or [])
        payload = manifest.to_dict()
        payload["bound_obols"] = bound
        payload["unbound_obols"] = [
            obol.slot_id for obol in manifest.required_obols if obol.slot_id not in bound
        ]
        payload["checkpoint_hash"] = self.current_checkpoint(soul_id)
        return payload

    def current_checkpoint(self, soul_id: str) -> str:
        self._ensure_chain(soul_id)
        return str(self.chains[soul_id][-1]["hash"])

    def create_from_blueprint(self, blueprint_id: str, *, name: str | None = None) -> AgentSoulManifest:
        factory = BLUEPRINTS.get(blueprint_id)
        if factory is None:
            raise KeyError(f"unknown blueprint {blueprint_id}")
        if not check_gate(self.commitment, "create_soul"):
            raise PermissionError("commitment gate refused create_soul")
        soul_id = _new_soul_id(blueprint_id.replace("3d_", "studio_"))
        manifest = factory(soul_id=soul_id)
        if name:
            data = manifest.to_dict()
            data["name"] = name
            manifest = AgentSoulManifest.from_dict(data)
        signed = self._sign(manifest)
        self.souls[soul_id] = signed
        self.vault[soul_id] = {}
        self.bound[soul_id] = set()
        self._ensure_chain(soul_id)
        self.commitment.souls = len(self.souls)
        return signed

    def get(self, soul_id: str) -> AgentSoulManifest:
        if soul_id not in self.souls:
            raise KeyError(soul_id)
        return self.souls[soul_id]

    def update(self, soul_id: str, patch: dict[str, Any]) -> AgentSoulManifest:
        current = self.get(soul_id).to_dict()
        for key in ("name", "role_title", "default_tier", "voice_anchor", "voice_rate", "voice_register", "equipped_costume"):
            if key in patch:
                current[key] = patch[key]
        if "character_anchor" in patch and patch["character_anchor"] != current["character_anchor"]:
            raise PermissionError("character_anchor is immutable")
        updated = self._sign(AgentSoulManifest.from_dict(current))
        self.souls[soul_id] = updated
        return updated

    def delete(self, soul_id: str) -> None:
        self.get(soul_id)
        self.souls.pop(soul_id, None)
        self.vault.pop(soul_id, None)
        self.bound.pop(soul_id, None)
        self.chains.pop(soul_id, None)
        self.commitment.souls = len(self.souls)

    def clone(self, soul_id: str) -> AgentSoulManifest:
        parent = self.get(soul_id)
        if not check_gate(self.commitment, "create_soul"):
            raise PermissionError("commitment gate refused clone")
        new_id = _new_soul_id("clone")
        data = parent.to_dict()
        data["soul_id"] = new_id
        data["parent_soul_id"] = parent.soul_id
        data["checkpoint_hash"] = genesis_checkpoint_hash()
        data["equipped_costume"] = None
        charter = dict(data["charter"])
        charter["soul_id"] = new_id
        charter["charter_signature"] = ""
        data["charter"] = charter
        cloned = self._sign(AgentSoulManifest.from_dict(data))
        self.souls[new_id] = cloned
        self.vault[new_id] = {}
        self.bound[new_id] = set()
        self._ensure_chain(new_id)
        self.commitment.souls = len(self.souls)
        return cloned

    def bind_obol(self, soul_id: str, slot_id: str, secret: str) -> dict[str, Any]:
        manifest = self.get(soul_id)
        slots = {obol.slot_id for obol in manifest.required_obols}
        if slot_id not in slots:
            raise KeyError(slot_id)
        if not check_gate(self.commitment, "bind_obol"):
            raise PermissionError("commitment gate refused bind_obol")
        blob = self.ferry.bind_secret(soul_id, slot_id, secret)
        self.vault.setdefault(soul_id, {})[slot_id] = blob
        self.bound.setdefault(soul_id, set()).add(slot_id)
        return {"soul_id": soul_id, "slot_id": slot_id, "bound": True}

    def revoke_obol(self, soul_id: str, slot_id: str) -> dict[str, Any]:
        self.get(soul_id)
        self.vault.get(soul_id, {}).pop(slot_id, None)
        self.bound.get(soul_id, set()).discard(slot_id)
        return {"soul_id": soul_id, "slot_id": slot_id, "bound": False}

    def ciphertext(self, soul_id: str, slot_id: str) -> bytes | None:
        return (self.vault.get(soul_id) or {}).get(slot_id)

    def append_checkpoint(self, soul_id: str, entry: dict[str, Any]) -> str:
        self._ensure_chain(soul_id)
        payload = dict(entry)
        payload["prev_hash"] = self.current_checkpoint(soul_id)
        payload["timestamp"] = time.time()
        body = {k: v for k, v in payload.items() if k != "hash"}
        payload["hash"] = hashlib.sha3_256(
            __import__("json").dumps(body, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
        ).hexdigest()
        self.chains[soul_id].append(payload)
        manifest = self.souls.get(soul_id)
        if manifest is not None:
            data = manifest.to_dict()
            data["checkpoint_hash"] = payload["hash"]
            self.souls[soul_id] = AgentSoulManifest.from_dict(data)
        return str(payload["hash"])

    def append_soul_skill(self, soul_id: str, skill: HadesSkillSequence | dict[str, Any]) -> AgentSoulManifest:
        """Promote a verified skill onto the Soul after the hades gate write."""
        manifest = self.get(soul_id)
        incoming = skill if isinstance(skill, HadesSkillSequence) else HadesSkillSequence.from_dict(skill)
        default_store().append_soul_skill(soul_id, incoming)
        kept = [item for item in manifest.skills if item.skill_id != incoming.skill_id]
        kept.append(incoming)
        data = manifest.to_dict()
        data["skills"] = [item.to_dict() for item in kept]
        updated = self._sign(AgentSoulManifest.from_dict(data))
        self.souls[soul_id] = updated
        return updated

    def export_rslz(self, soul_id: str) -> dict[str, Any]:
        manifest = self.get(soul_id)
        extra = {
            "checkpoint_hash": self.current_checkpoint(soul_id),
            "chain": copy.deepcopy(self.chains.get(soul_id) or []),
        }
        return export_soul_manifest(manifest, extra=extra)

    def seed_defaults(self) -> None:
        if self.souls:
            return
        self.commitment = CommitmentState(tier="SPECIALIST")
        self.create_from_blueprint("research_fact_audit")
        self.create_from_blueprint("3d_studio_director")


_STORE: SoulStore | None = None


def default_soul_store() -> SoulStore:
    global _STORE
    if _STORE is None:
        _STORE = SoulStore()
        _STORE.seed_defaults()
    return _STORE


def set_soul_store(store: SoulStore | None) -> None:
    global _STORE
    _STORE = store


def ensure_research_blueprint() -> AgentSoulManifest:
    return research_fact_audit_blueprint()
