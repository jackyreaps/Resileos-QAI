"""Multi-user hub session: N Souls, one SceneGraph, guild state, hub chain."""
from __future__ import annotations

import copy
import hashlib
import threading
import time
from typing import Any

from resileos.agents.contracts import TIER_LIMITS
from resileos.security.rslz_snapshot import canonical_json, genesis_checkpoint_hash
from resileos.world.scene_graph import SceneGraph


def _normalize_tier(tier: str | None) -> str:
    value = str(tier or "VISITOR").strip().upper()
    return value if value in TIER_LIMITS else "VISITOR"


def _hash_entry(entry: dict[str, Any]) -> str:
    return hashlib.sha3_256(canonical_json(entry).encode("utf-8")).hexdigest()


class HubSession:
    """Capacity-gated hub wrapping concurrent Souls and shared world state."""

    def __init__(
        self,
        hub_id: str,
        tier: str = "VISITOR",
        scene: SceneGraph | None = None,
        soul_chains: dict[str, list[dict[str, Any]]] | None = None,
    ) -> None:
        self.hub_id = str(hub_id or "").strip() or "anon"
        self.tier = _normalize_tier(tier)
        self.max_souls = int(TIER_LIMITS[self.tier]["max_souls"])
        self.scene = scene if scene is not None else SceneGraph(world_id=self.hub_id)
        self.guild: dict[str, Any] = {}
        self._souls: dict[str, dict[str, Any]] = {}
        self._soul_chains = soul_chains if soul_chains is not None else {}
        self._lock = threading.RLock()
        genesis = genesis_checkpoint_hash()
        self._hub_chain: list[dict[str, Any]] = [
            {
                "action": "genesis",
                "hash": genesis,
                "prev_hash": "",
                "timestamp": 0.0,
                "scope": "hub",
            }
        ]

    @property
    def souls(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(self._souls))

    def occupancy(self) -> int:
        with self._lock:
            return len(self._souls)

    def enter(self, soul_id: str) -> bool:
        ident = str(soul_id or "").strip()
        if not ident:
            return False
        with self._lock:
            if ident in self._souls:
                return True
            if len(self._souls) >= self.max_souls:
                return False
            self._souls[ident] = {"soul_id": ident, "entered_at": time.time()}
            self._append_hub_checkpoint({"action": "enter", "soul_id": ident})
            return True

    def leave(self, soul_id: str) -> bool:
        ident = str(soul_id or "").strip()
        with self._lock:
            if ident not in self._souls:
                return False
            self._souls.pop(ident, None)
            self._append_hub_checkpoint({"action": "leave", "soul_id": ident})
            return True

    def update_guild(self, key: str, value: Any) -> None:
        with self._lock:
            self.guild[str(key)] = copy.deepcopy(value)
            self._append_hub_checkpoint({"action": "guild", "key": str(key)})

    def update_soul(self, soul_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        ident = str(soul_id or "").strip()
        with self._lock:
            if ident not in self._souls:
                raise KeyError(ident)
            current = dict(self._souls[ident])
            current.update(copy.deepcopy(patch))
            self._souls[ident] = current
            self._append_hub_checkpoint({"action": "soul_update", "soul_id": ident})
            return copy.deepcopy(current)

    def hub_chain(self) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._hub_chain)

    def hub_checkpoint_hash(self) -> str:
        with self._lock:
            return str(self._hub_chain[-1]["hash"])

    def soul_chain(self, soul_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._soul_chains.get(str(soul_id)) or [])

    def _append_hub_checkpoint(self, entry: dict[str, Any]) -> str:
        payload = dict(entry)
        payload["scope"] = "hub"
        payload["hub_id"] = self.hub_id
        payload["prev_hash"] = str(self._hub_chain[-1]["hash"])
        payload["timestamp"] = time.time()
        payload["hash"] = _hash_entry({k: v for k, v in payload.items() if k != "hash"})
        self._hub_chain.append(payload)
        return str(payload["hash"])
