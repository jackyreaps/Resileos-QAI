"""Ephemeral in-memory session state for portable snapshots.

FREE-tier buffers are evicted on logout and when the session TTL
expires. Paid tiers keep the buffer until logout or process restart.
"""
from __future__ import annotations

import os
import threading
import time
from copy import deepcopy
from typing import Any, Mapping

from resileos.config.tiers import normalize_tier
from resileos.security.golden_rotation import prev_checkpoint_hash as hash_checkpoint
from resileos.security.rslz_snapshot import (
    canonical_bytes,
    default_payload,
    genesis_checkpoint_hash,
    validate_payload,
)

DEFAULT_FREE_TTL_S = 3600


def free_ttl_seconds(environ: Mapping[str, str] | None = None) -> int:
    env = os.environ if environ is None else environ
    raw = str(env.get("RESILEOS_FREE_STATE_TTL_S", "")).strip()
    if not raw:
        return DEFAULT_FREE_TTL_S
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_FREE_TTL_S
    return value if value > 0 else DEFAULT_FREE_TTL_S


class EphemeralStateStore:
    """Process-local buffers keyed by ``account_hash``."""

    def __init__(self, *, clock=None) -> None:
        self._clock = clock or time.time
        self._lock = threading.Lock()
        self._buffers: dict[str, dict[str, Any]] = {}

    def reset(self) -> None:
        with self._lock:
            self._buffers.clear()

    def _now(self) -> float:
        return float(self._clock())

    def _expired_locked(self, record: Mapping[str, Any], now: float) -> bool:
        if normalize_tier(record.get("tier"), record.get("plan")) != "FREE":
            return False
        ttl = free_ttl_seconds()
        last = float(record.get("last_seen") or 0.0)
        return (now - last) > ttl

    def _evict_expired_locked(self, now: float) -> list[str]:
        gone = [
            key
            for key, record in self._buffers.items()
            if self._expired_locked(record, now)
        ]
        for key in gone:
            self._buffers.pop(key, None)
        return gone

    def evict_expired(self) -> list[str]:
        with self._lock:
            return self._evict_expired_locked(self._now())

    def _fresh_record(self, account_hash: str, tier: str, plan: str, now: float) -> dict[str, Any]:
        payload = default_payload()
        return {
            "account_hash": account_hash,
            "tier": normalize_tier(tier, plan),
            "plan": plan,
            "payload": payload,
            "prev_checkpoint_hash": genesis_checkpoint_hash(),
            "last_seen": now,
            "created_at": now,
        }

    def get(
        self,
        account_hash: str,
        *,
        tier: str = "FREE",
        plan: str = "free",
        touch: bool = True,
    ) -> dict[str, Any]:
        now = self._now()
        with self._lock:
            self._evict_expired_locked(now)
            record = self._buffers.get(account_hash)
            if record is None:
                record = self._fresh_record(account_hash, tier, plan, now)
                self._buffers[account_hash] = record
            elif touch:
                record["last_seen"] = now
                record["tier"] = normalize_tier(tier, plan)
                record["plan"] = plan
            return deepcopy(record)

    def put_payload(
        self,
        account_hash: str,
        payload: Mapping[str, Any],
        *,
        tier: str = "FREE",
        plan: str = "free",
        checkpoint_hash: str | None = None,
    ) -> dict[str, Any]:
        clean = validate_payload(payload)
        now = self._now()
        with self._lock:
            self._evict_expired_locked(now)
            record = self._buffers.get(account_hash) or self._fresh_record(
                account_hash, tier, plan, now
            )
            previous = record.get("payload") or default_payload()
            record["payload"] = clean
            record["prev_checkpoint_hash"] = (
                str(checkpoint_hash)
                if checkpoint_hash
                else hash_checkpoint(canonical_bytes(dict(previous)))
            )
            record["tier"] = normalize_tier(tier, plan)
            record["plan"] = plan
            record["last_seen"] = now
            self._buffers[account_hash] = record
            return deepcopy(record)

    def logout(self, account_hash: str, *, tier: str = "FREE", plan: str = "free") -> bool:
        """Evict the FREE-tier buffer. Paid tiers drop the ephemeral copy too."""
        canonical = normalize_tier(tier, plan)
        with self._lock:
            record = self._buffers.get(account_hash)
            if record is None:
                return False
            if canonical == "FREE" or normalize_tier(record.get("tier"), record.get("plan")) == "FREE":
                self._buffers.pop(account_hash, None)
                return True
            self._buffers.pop(account_hash, None)
            return True

    def contains(self, account_hash: str) -> bool:
        with self._lock:
            self._evict_expired_locked(self._now())
            return account_hash in self._buffers

    def peek(self, account_hash: str) -> dict[str, Any] | None:
        with self._lock:
            self._evict_expired_locked(self._now())
            record = self._buffers.get(account_hash)
            return None if record is None else deepcopy(record)


_STORE = EphemeralStateStore()


def default_store() -> EphemeralStateStore:
    return _STORE


__all__ = [
    "DEFAULT_FREE_TTL_S",
    "EphemeralStateStore",
    "default_store",
    "free_ttl_seconds",
]
