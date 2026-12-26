"""Meter ``state_steps`` and ``hdrift_escalations`` against tier quotas."""
from __future__ import annotations

import threading
import time
from typing import Any, Mapping

from resileos.config.tiers import normalize_tier, tier_config

METERS = ("state_steps", "hdrift_escalations")


class QuotaExceeded(Exception):
    """Raised when a metered quota is exhausted."""

    def __init__(self, message: str, *, receipt: dict[str, Any], meter: str):
        super().__init__(message)
        self.receipt = dict(receipt)
        self.meter = str(meter)
        self.status = 429


def _period_key(period: str, now: float) -> str:
    label = str(period or "month").strip().lower()
    stamp = time.gmtime(now)
    if label == "day":
        return time.strftime("%Y-%m-%d", stamp)
    if label in {"reserved", "sla", "custom"}:
        return "reserved"
    return time.strftime("%Y-%m", stamp)


def _limit_for(cfg: Mapping[str, Any], meter: str) -> int | None:
    value = cfg.get(meter)
    if value is None:
        return None
    return int(value)


def telemetry_receipt(
    *,
    tier: str,
    account_hash: str,
    state_steps: int,
    hdrift_escalations: int,
    remaining_quota: Mapping[str, int | None],
    limits: Mapping[str, int | None] | None = None,
    periods: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Structured usage receipt returned with metered state operations."""
    return {
        "tier": normalize_tier(tier),
        "account_hash": str(account_hash),
        "state_steps": int(state_steps),
        "hdrift_escalations": int(hdrift_escalations),
        "remaining_quota": {
            "state_steps": remaining_quota.get("state_steps"),
            "hdrift_escalations": remaining_quota.get("hdrift_escalations"),
        },
        "limits": dict(limits or {}),
        "periods": dict(periods or {}),
    }


class QuotaMeter:
    """In-memory counters keyed by account, meter, and quota period."""

    def __init__(self, *, clock=None) -> None:
        self._clock = clock or time.time
        self._lock = threading.Lock()
        self._counts: dict[tuple[str, str, str], int] = {}

    def reset(self) -> None:
        with self._lock:
            self._counts.clear()

    def _now(self) -> float:
        return float(self._clock())

    def _used_locked(self, account_hash: str, meter: str, period_key: str) -> int:
        return int(self._counts.get((account_hash, meter, period_key), 0))

    def snapshot(
        self,
        account_hash: str,
        *,
        tier: str,
        plan: str | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        canonical = normalize_tier(tier, plan)
        cfg = tier_config(canonical, plan, environ)
        now = self._now()
        used: dict[str, int] = {}
        remaining: dict[str, int | None] = {}
        limits: dict[str, int | None] = {}
        periods: dict[str, str] = {}
        with self._lock:
            for meter in METERS:
                period = str(cfg.get(f"{meter}_period") or "month")
                key = _period_key(period, now)
                count = self._used_locked(account_hash, meter, key)
                limit = _limit_for(cfg, meter)
                used[meter] = count
                limits[meter] = limit
                periods[meter] = period
                remaining[meter] = None if limit is None else max(limit - count, 0)
        return telemetry_receipt(
            tier=canonical,
            account_hash=account_hash,
            state_steps=used["state_steps"],
            hdrift_escalations=used["hdrift_escalations"],
            remaining_quota=remaining,
            limits=limits,
            periods=periods,
        )

    def consume(
        self,
        account_hash: str,
        meter: str,
        amount: int = 1,
        *,
        tier: str,
        plan: str | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        if meter not in METERS:
            raise ValueError(f"unknown meter {meter}")
        n = int(amount)
        if n <= 0:
            raise ValueError("amount must be > 0")
        canonical = normalize_tier(tier, plan)
        cfg = tier_config(canonical, plan, environ)
        period = str(cfg.get(f"{meter}_period") or "month")
        now = self._now()
        period_key = _period_key(period, now)
        limit = _limit_for(cfg, meter)
        with self._lock:
            used = self._used_locked(account_hash, meter, period_key)
            if limit is not None and used + n > limit:
                receipt = None
            else:
                self._counts[(account_hash, meter, period_key)] = used + n
                receipt = True
        snapshot = self.snapshot(
            account_hash, tier=canonical, plan=plan, environ=environ
        )
        if receipt is None:
            remaining = snapshot["remaining_quota"].get(meter)
            period_label = period if period else "period"
            limit_text = "unlimited" if limit is None else str(limit)
            message = (
                f"{meter.replace('_', '-')} quota exhausted for the {canonical} tier "
                f"({limit_text} per {period_label}). Remaining: {remaining}. "
                "Wait until the quota period resets, or upgrade the account tier."
            )
            raise QuotaExceeded(message, receipt=snapshot, meter=meter)
        return snapshot


_METER = QuotaMeter()


def default_meter() -> QuotaMeter:
    return _METER


__all__ = [
    "METERS",
    "QuotaExceeded",
    "QuotaMeter",
    "default_meter",
    "telemetry_receipt",
]
