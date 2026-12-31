"""Batched merit settlement for verified compute shards.

A settlement batch is 50 verified shards. Creator dedup counts each
owner once. Idle or unsettled merit decays 10% per cycle. Writes go
through ``rslz_gate.write``. This module never calls ``learn``.
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from resileos.agents.contracts import LOCKED_INVARIANTS, RELIABILITY_PARAMS, emit_merit_candidate
from resileos.agents.schemas import CANDIDATE_DREAM
from resileos.storage.rslz_gate import write

SETTLEMENT_HUB = "compute:settlement"
SETTLEMENT_NS = "compute:"
SETTLEMENT_SOURCE = "merit_settlement"


def _canonical(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def creator_dedup(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the first contribution from each creator. Locked invariant."""
    if not LOCKED_INVARIANTS["creator_dedup"]:
        raise RuntimeError("creator dedup invariant is locked on")
    seen: set[str] = set()
    kept: list[dict[str, Any]] = []
    for row in rows:
        creator = str(row.get("creator_id") or row.get("owner") or "").strip()
        if not creator or creator in seen:
            continue
        seen.add(creator)
        kept.append(row)
    return kept


def decay_merit(amount: float, *, cycles: int = 1) -> float:
    ratio = float(RELIABILITY_PARAMS["merit_decay_ratio"])
    value = float(amount)
    for _ in range(max(0, int(cycles))):
        value *= 1.0 - ratio
    return value


class MeritSettlement:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._pending: list[dict[str, Any]] = []
        self._settled: list[dict[str, Any]] = []
        self._balances: dict[str, float] = {}
        self._last_touch: dict[str, float] = {}

    def enqueue(self, shard: dict[str, Any]) -> dict[str, Any]:
        row = dict(shard)
        row.setdefault("queued_at", time.time())
        self._pending.append(row)
        return {"queued": len(self._pending), "batch_size": int(RELIABILITY_PARAMS["settlement_batch_size"])}

    def pending_count(self) -> int:
        return len(self._pending)

    def settle_ready(self, *, force: bool = False) -> dict[str, Any] | None:
        batch_size = int(RELIABILITY_PARAMS["settlement_batch_size"])
        if not force and len(self._pending) < batch_size:
            return None
        take = self._pending[:batch_size] if not force else list(self._pending)
        if not take:
            return None
        self._pending = self._pending[len(take) :]
        unique = creator_dedup(take)
        awards: list[dict[str, Any]] = []
        for row in unique:
            creator = str(row.get("creator_id") or row.get("owner") or "").strip()
            score = float(row.get("score") or 1.0)
            self._balances[creator] = float(self._balances.get(creator, 0.0)) + score
            self._last_touch[creator] = time.time()
            digest = hashlib.sha256(_canonical(row).encode("utf-8")).hexdigest()
            candidate = emit_merit_candidate(
                artifact_ref=str(row.get("shard_id") or digest[:16]),
                artifact_hash=digest,
                attestation=CANDIDATE_DREAM,
                beneficiary_moniker=creator,
                score=int(score),
                log_ref="compute:shard",
            )
            write(
                SETTLEMENT_HUB,
                SETTLEMENT_NS,
                f"award:{digest[:16]}",
                {"candidate": candidate, "creator_id": creator, "score": score},
                SETTLEMENT_SOURCE,
            )
            awards.append({"creator_id": creator, "score": score, "candidate": candidate})
        receipt = {
            "batch_size": len(take),
            "unique_creators": len(unique),
            "dropped_duplicates": len(take) - len(unique),
            "awards": awards,
            "settled_at": time.time(),
        }
        write(
            SETTLEMENT_HUB,
            SETTLEMENT_NS,
            f"batch:{int(receipt['settled_at'])}:{len(self._settled)}",
            receipt,
            SETTLEMENT_SOURCE,
        )
        self._settled.append(receipt)
        return receipt

    def apply_decay(self, *, now: float | None = None, idle_seconds: float = 86400.0) -> dict[str, float]:
        stamp = float(time.time() if now is None else now)
        changed: dict[str, float] = {}
        for creator, amount in list(self._balances.items()):
            last = float(self._last_touch.get(creator, stamp))
            if stamp - last < idle_seconds:
                continue
            decayed = decay_merit(amount, cycles=1)
            self._balances[creator] = decayed
            changed[creator] = decayed
            write(
                SETTLEMENT_HUB,
                SETTLEMENT_NS,
                f"decay:{creator}",
                {"creator_id": creator, "before": amount, "after": decayed, "ratio": RELIABILITY_PARAMS["merit_decay_ratio"]},
                SETTLEMENT_SOURCE,
            )
        return changed

    def snapshot(self) -> dict[str, Any]:
        return {
            "pending": len(self._pending),
            "batch_size": int(RELIABILITY_PARAMS["settlement_batch_size"]),
            "settled_batches": len(self._settled),
            "balances": dict(self._balances),
            "decay_ratio": float(RELIABILITY_PARAMS["merit_decay_ratio"]),
            "last_batch": self._settled[-1] if self._settled else None,
        }


_SETTLEMENT: MeritSettlement | None = None


def default_settlement() -> MeritSettlement:
    global _SETTLEMENT
    if _SETTLEMENT is None:
        _SETTLEMENT = MeritSettlement()
    return _SETTLEMENT


def set_settlement(settlement: MeritSettlement | None) -> None:
    global _SETTLEMENT
    _SETTLEMENT = settlement
