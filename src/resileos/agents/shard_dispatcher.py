"""Deterministic compute-shard dispatcher.

Shards are assigned only to nodes the load shedder still allows.
Verification recomputes a SHA-256 of the canonical input and output, so
the same shard always yields the same verdict. Verified shards enter
50-wide merit settlement. Writes go through ``rslz_gate.write``.
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Callable

from resileos.agents.load_shedder import LoadShedder, default_load_shedder
from resileos.agents.merit_settlement import MeritSettlement, default_settlement
from resileos.storage.rslz_gate import write

DISPATCH_HUB = "compute:dispatch"
DISPATCH_NS = "compute:"
DISPATCH_SOURCE = "shard_dispatcher"

WorkerFn = Callable[[dict[str, Any]], dict[str, Any]]


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def shard_digest(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def verify_shard(shard: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    """Deterministic verification. Same inputs always produce the same verdict."""
    expected_input = str(shard.get("input_hash") or shard_digest(shard.get("input")))
    actual_input = shard_digest(shard.get("input"))
    output = result.get("output")
    expected_output = str(result.get("output_hash") or "")
    actual_output = shard_digest(output)
    reasons: list[str] = []
    if expected_input != actual_input:
        reasons.append("input_hash_mismatch")
    if expected_output and expected_output != actual_output:
        reasons.append("output_hash_mismatch")
    if result.get("node_id") and shard.get("node_id") and result.get("node_id") != shard.get("node_id"):
        reasons.append("node_mismatch")
    if output is None:
        reasons.append("missing_output")
    verdict = {
        "ok": not reasons,
        "reasons": reasons,
        "input_hash": actual_input,
        "output_hash": actual_output,
        "shard_id": str(shard.get("shard_id") or ""),
        "node_id": str(shard.get("node_id") or result.get("node_id") or ""),
    }
    verdict["verdict_hash"] = shard_digest(verdict)
    return verdict


def default_worker(shard: dict[str, Any]) -> dict[str, Any]:
    payload = shard.get("input")
    output = {"echo": payload, "digest": shard_digest(payload)}
    return {
        "output": output,
        "output_hash": shard_digest(output),
        "node_id": shard.get("node_id"),
    }


class ShardDispatcher:
    def __init__(
        self,
        *,
        shedder: LoadShedder | None = None,
        settlement: MeritSettlement | None = None,
        worker: WorkerFn | None = None,
    ) -> None:
        self.shedder = shedder or default_load_shedder()
        self.settlement = settlement or default_settlement()
        self.worker = worker or default_worker
        self.reset()

    def reset(self) -> None:
        self._nodes: dict[str, dict[str, Any]] = {}
        self._inflight: dict[str, dict[str, Any]] = {}
        self._history: list[dict[str, Any]] = []
        self._invalid: dict[str, list[bool]] = {}

    def register_node(self, node_id: str, *, capacity: int = 8) -> dict[str, Any]:
        ident = str(node_id or "").strip()
        if not ident:
            raise ValueError("node_id is required")
        self._nodes[ident] = {"node_id": ident, "capacity": int(capacity), "registered_at": time.time()}
        self._invalid.setdefault(ident, [])
        write(
            DISPATCH_HUB,
            DISPATCH_NS,
            f"node:{ident}",
            self._nodes[ident],
            DISPATCH_SOURCE,
        )
        return dict(self._nodes[ident])

    def _pick_node(self) -> str | None:
        for ident in sorted(self._nodes):
            if self.shedder.new_dispatch_allowed(ident):
                inflight = sum(1 for row in self._inflight.values() if row.get("node_id") == ident)
                if inflight < int(self._nodes[ident]["capacity"]):
                    return ident
        return None

    def dispatch(self, shard: dict[str, Any]) -> dict[str, Any]:
        shard_id = str(shard.get("shard_id") or "").strip() or f"{shard_digest(shard.get('input'))[:12]}-{int(time.time() * 1000)}"
        node_id = str(shard.get("node_id") or "") or self._pick_node()
        if not node_id:
            return {
                "status": "paused",
                "reason": "no node accepts new dispatch",
                "shedder": self.shedder.state(),
                "shard_id": shard_id,
            }
        if not self.shedder.new_dispatch_allowed(node_id):
            return {
                "status": "paused",
                "reason": f"dispatch to {node_id} is paused",
                "node_id": node_id,
                "shard_id": shard_id,
                "in_flight_continues": True,
            }
        assigned = dict(shard)
        assigned["shard_id"] = shard_id
        assigned["node_id"] = node_id
        assigned["input_hash"] = str(shard.get("input_hash") or shard_digest(shard.get("input")))
        assigned["dispatched_at"] = time.time()
        self._inflight[shard_id] = assigned
        write(DISPATCH_HUB, DISPATCH_NS, f"shard:{shard_id}", assigned, DISPATCH_SOURCE)
        return {"status": "dispatched", "shard": assigned}

    def complete(self, shard_id: str, result: dict[str, Any] | None = None) -> dict[str, Any]:
        assigned = self._inflight.get(str(shard_id))
        if assigned is None:
            raise KeyError(f"unknown shard {shard_id}")
        outcome = result if result is not None else self.worker(assigned)
        verdict = verify_shard(assigned, outcome)
        node_id = str(assigned["node_id"])
        self._invalid.setdefault(node_id, []).append(not verdict["ok"])
        window = self._invalid[node_id][-50:]
        self._invalid[node_id] = window
        invalid_ratio = (sum(1 for flag in window if flag) / len(window)) if window else 0.0
        shed = self.shedder.observe_node(node_id, invalid_ratio)
        record = {
            "shard_id": shard_id,
            "node_id": node_id,
            "verdict": verdict,
            "invalid_ratio": invalid_ratio,
            "shedder": shed,
            "completed_at": time.time(),
        }
        write(DISPATCH_HUB, DISPATCH_NS, f"result:{shard_id}", record, DISPATCH_SOURCE)
        self._history.append(record)
        del self._inflight[shard_id]
        settlement = None
        if verdict["ok"]:
            self.settlement.enqueue(
                {
                    "shard_id": shard_id,
                    "creator_id": str(assigned.get("creator_id") or node_id),
                    "score": float(assigned.get("score") or 1.0),
                    "output_hash": verdict["output_hash"],
                }
            )
            settlement = self.settlement.settle_ready()
        record["settlement"] = settlement
        return record

    def resume(self, *, human: bool, node_id: str | None = None, quorum: bool = False) -> dict[str, Any]:
        return self.shedder.resume(human=human, node_id=node_id, quorum=quorum)

    def status(self) -> dict[str, Any]:
        return {
            "nodes": [dict(row) for row in self._nodes.values()],
            "inflight": len(self._inflight),
            "completed": len(self._history),
            "shedder": self.shedder.state(),
            "settlement": self.settlement.snapshot(),
            "recent": list(self._history[-12:]),
        }


_DISPATCHER: ShardDispatcher | None = None


def default_dispatcher() -> ShardDispatcher:
    global _DISPATCHER
    if _DISPATCHER is None:
        _DISPATCHER = ShardDispatcher()
    return _DISPATCHER


def set_dispatcher(dispatcher: ShardDispatcher | None) -> None:
    global _DISPATCHER
    _DISPATCHER = dispatcher
