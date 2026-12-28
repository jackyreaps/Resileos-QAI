"""Ephemeral in-memory session state for portable snapshots.

FREE-tier buffers are evicted on logout and when the session TTL
expires. Paid tiers keep the buffer until logout or process restart.
"""
from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from copy import deepcopy
from typing import Any, Mapping

from resileos.config.tiers import hosted_session_unlocked, normalize_tier
from resileos.security.golden_rotation import prev_checkpoint_hash as hash_checkpoint
from resileos.security.rslz_snapshot import (
    canonical_bytes,
    default_payload,
    genesis_checkpoint_hash,
    validate_payload,
)

DEFAULT_FREE_TTL_S = 3600

# Optional listeners fire after a FREE-tier TTL eviction or logout so
# floating-consensus branch refs can drop without touching shared truths.
_SESSION_EVICTION_LISTENERS: list[Callable[[str], None]] = []


def register_session_eviction_listener(listener: Callable[[str], None]) -> None:
    """Register a callback invoked with each evicted ``account_hash``."""
    if listener not in _SESSION_EVICTION_LISTENERS:
        _SESSION_EVICTION_LISTENERS.append(listener)


def _notify_session_evicted(keys: list[str]) -> None:
    for key in keys:
        for listener in list(_SESSION_EVICTION_LISTENERS):
            listener(key)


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
        if hosted_session_unlocked(
            record.get("tier"),
            record.get("plan"),
            credit_state_steps=int(record.get("credit_state_steps") or 0),
            credit_hdrift=int(record.get("credit_hdrift") or 0),
        ):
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
            gone = self._evict_expired_locked(self._now())
        _notify_session_evicted(gone)
        return gone

    def _fresh_record(
        self,
        account_hash: str,
        tier: str,
        plan: str,
        now: float,
        *,
        credit_state_steps: int = 0,
        credit_hdrift: int = 0,
    ) -> dict[str, Any]:
        payload = default_payload()
        genesis = genesis_checkpoint_hash()
        checkpoint = hash_checkpoint(canonical_bytes(dict(payload)))
        return {
            "account_hash": account_hash,
            "tier": normalize_tier(tier, plan),
            "plan": plan,
            "payload": payload,
            "prev_checkpoint_hash": genesis,
            "checkpoint_hash": checkpoint,
            "checkpoint_log": [
                {
                    "state_step": 0,
                    "checkpoint_hash": checkpoint,
                    "prev_checkpoint_hash": genesis,
                    "summary": "genesis",
                    "payload": deepcopy(payload),
                }
            ],
            "last_seen": now,
            "created_at": now,
            "credit_state_steps": int(credit_state_steps or 0),
            "credit_hdrift": int(credit_hdrift or 0),
        }

    def get(
        self,
        account_hash: str,
        *,
        tier: str = "FREE",
        plan: str = "free",
        touch: bool = True,
        credit_state_steps: int = 0,
        credit_hdrift: int = 0,
    ) -> dict[str, Any]:
        now = self._now()
        with self._lock:
            gone = self._evict_expired_locked(now)
            record = self._buffers.get(account_hash)
            if record is None:
                record = self._fresh_record(
                    account_hash,
                    tier,
                    plan,
                    now,
                    credit_state_steps=credit_state_steps,
                    credit_hdrift=credit_hdrift,
                )
                self._buffers[account_hash] = record
            elif touch:
                record["last_seen"] = now
                record["tier"] = normalize_tier(tier, plan)
                record["plan"] = plan
                record["credit_state_steps"] = int(credit_state_steps or 0)
                record["credit_hdrift"] = int(credit_hdrift or 0)
            snapshot = deepcopy(record)
        _notify_session_evicted(gone)
        return snapshot

    def put_payload(
        self,
        account_hash: str,
        payload: Mapping[str, Any],
        *,
        tier: str = "FREE",
        plan: str = "free",
        checkpoint_hash: str | None = None,
        credit_state_steps: int = 0,
        credit_hdrift: int = 0,
    ) -> dict[str, Any]:
        clean = validate_payload(payload)
        now = self._now()
        with self._lock:
            gone = self._evict_expired_locked(now)
            record = self._buffers.get(account_hash) or self._fresh_record(
                account_hash,
                tier,
                plan,
                now,
                credit_state_steps=credit_state_steps,
                credit_hdrift=credit_hdrift,
            )
            previous = record.get("payload") or default_payload()
            record["payload"] = clean
            previous_hash = (
                str(checkpoint_hash)
                if checkpoint_hash
                else hash_checkpoint(canonical_bytes(dict(previous)))
            )
            record["prev_checkpoint_hash"] = previous_hash
            tip = hash_checkpoint(canonical_bytes(dict(clean)))
            record["checkpoint_hash"] = tip
            log = list(record.get("checkpoint_log") or [])
            step = int((clean or {}).get("steps") or len(log))
            log.append(
                {
                    "state_step": step,
                    "checkpoint_hash": tip,
                    "prev_checkpoint_hash": previous_hash,
                    "summary": str((clean or {}).get("checkpoint") or f"step-{step}"),
                    "payload": deepcopy(clean),
                }
            )
            record["checkpoint_log"] = log
            record["tier"] = normalize_tier(tier, plan)
            record["plan"] = plan
            record["credit_state_steps"] = int(credit_state_steps or 0)
            record["credit_hdrift"] = int(credit_hdrift or 0)
            record["last_seen"] = now
            self._buffers[account_hash] = record
            snapshot = deepcopy(record)
        _notify_session_evicted(gone)
        return snapshot

    def logout(self, account_hash: str, *, tier: str = "FREE", plan: str = "free") -> bool:
        """Evict the FREE-tier buffer. Paid tiers drop the ephemeral copy too."""
        canonical = normalize_tier(tier, plan)
        with self._lock:
            record = self._buffers.get(account_hash)
            if record is None:
                return False
            if canonical == "FREE" or normalize_tier(record.get("tier"), record.get("plan")) == "FREE":
                self._buffers.pop(account_hash, None)
            else:
                self._buffers.pop(account_hash, None)
        _notify_session_evicted([account_hash])
        return True

    def contains(self, account_hash: str) -> bool:
        with self._lock:
            gone = self._evict_expired_locked(self._now())
            present = account_hash in self._buffers
        _notify_session_evicted(gone)
        return present

    def timeline(self, account_hash: str) -> list[dict[str, Any]]:
        record = self.peek(account_hash)
        if record is None:
            record = self.get(account_hash, touch=False)
        out = []
        for row in list(record.get("checkpoint_log") or []):
            out.append(
                {
                    "state_step": int(row.get("state_step") or 0),
                    "checkpoint_hash": str(row.get("checkpoint_hash") or ""),
                    "prev_checkpoint_hash": str(row.get("prev_checkpoint_hash") or ""),
                    "summary": str(row.get("summary") or ""),
                }
            )
        return out

    def payload_at(self, account_hash: str, checkpoint_hash: str) -> dict[str, Any] | None:
        record = self.peek(account_hash)
        if record is None:
            record = self.get(account_hash, touch=False)
        want = str(checkpoint_hash or "").strip().lower()
        for row in list(record.get("checkpoint_log") or []):
            if str(row.get("checkpoint_hash") or "").lower() == want:
                return deepcopy(row.get("payload") or {})
        return None

    def peek(self, account_hash: str) -> dict[str, Any] | None:
        with self._lock:
            gone = self._evict_expired_locked(self._now())
            record = self._buffers.get(account_hash)
            snapshot = None if record is None else deepcopy(record)
        _notify_session_evicted(gone)
        return snapshot


_STORE = EphemeralStateStore()


def default_store() -> EphemeralStateStore:
    return _STORE


__all__ = [
    "DEFAULT_FREE_TTL_S",
    "EphemeralStateStore",
    "default_store",
    "free_ttl_seconds",
    "register_session_eviction_listener",
]
