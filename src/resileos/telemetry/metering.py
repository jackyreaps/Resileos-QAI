"""Meter ``state_steps`` and ``hdrift_escalations`` against tier quotas.

When included quota is exhausted, active Pay-As-You-Go credit-pack
balances are consumed first. PRO_API can then record metered overage
when overage billing is enabled; otherwise the meter returns HTTP 429.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Mapping

from resileos.config.tiers import (
    load_credit_pack,
    normalize_tier,
    overage_billing_enabled,
    tier_config,
)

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
    credits: Mapping[str, int] | None = None,
    overage: Mapping[str, int] | None = None,
    hosted_session: bool | None = None,
) -> dict[str, Any]:
    """Structured usage receipt returned with metered state operations."""
    credit_view = {
        "state_steps": int((credits or {}).get("state_steps") or 0),
        "hdrift_escalations": int((credits or {}).get("hdrift_escalations") or 0),
    }
    overage_view = {
        "state_steps": int((overage or {}).get("state_steps") or 0),
        "hdrift_escalations": int((overage or {}).get("hdrift_escalations") or 0),
    }
    hosted = hosted_session
    if hosted is None:
        hosted = normalize_tier(tier) != "FREE" or credit_view["state_steps"] > 0 or credit_view["hdrift_escalations"] > 0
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
        "credits": credit_view,
        "overage": overage_view,
        "hosted_session": bool(hosted),
    }


class QuotaMeter:
    """In-memory counters keyed by account, meter, and quota period."""

    def __init__(self, *, clock=None) -> None:
        self._clock = clock or time.time
        self._lock = threading.Lock()
        self._counts: dict[tuple[str, str, str], int] = {}
        self._credits: dict[str, dict[str, int]] = {}
        self._overage: dict[tuple[str, str, str], int] = {}
        self._granted_events: set[str] = set()

    def reset(self) -> None:
        with self._lock:
            self._counts.clear()
            self._credits.clear()
            self._overage.clear()
            self._granted_events.clear()

    def _now(self) -> float:
        return float(self._clock())

    def _used_locked(self, account_hash: str, meter: str, period_key: str) -> int:
        return int(self._counts.get((account_hash, meter, period_key), 0))

    def _credits_locked(self, account_hash: str) -> dict[str, int]:
        current = self._credits.get(account_hash) or {}
        return {
            "state_steps": int(current.get("state_steps") or 0),
            "hdrift_escalations": int(current.get("hdrift_escalations") or 0),
        }

    def _overage_locked(self, account_hash: str, meter: str, period_key: str) -> int:
        return int(self._overage.get((account_hash, meter, period_key), 0))

    def credits(self, account_hash: str) -> dict[str, int]:
        with self._lock:
            return self._credits_locked(account_hash)

    def set_credits(
        self,
        account_hash: str,
        *,
        state_steps: int = 0,
        hdrift_escalations: int = 0,
    ) -> dict[str, int]:
        with self._lock:
            self._credits[account_hash] = {
                "state_steps": max(int(state_steps or 0), 0),
                "hdrift_escalations": max(int(hdrift_escalations or 0), 0),
            }
            return self._credits_locked(account_hash)

    def grant_credit_pack(
        self,
        account_hash: str,
        *,
        event_id: str | None = None,
        session_id: str | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """Credit one top-up pack. Duplicate event or session IDs are ignored."""
        pack = load_credit_pack(environ)
        keys = [str(item).strip() for item in (event_id, session_id) if str(item or "").strip()]
        with self._lock:
            if keys and any(key in self._granted_events for key in keys):
                current = self._credits_locked(account_hash)
                return {"granted": False, "duplicate": True, "credits": current}
            current = self._credits_locked(account_hash)
            current["state_steps"] += int(pack["state_steps"])
            current["hdrift_escalations"] += int(pack["hdrift_escalations"])
            self._credits[account_hash] = current
            for key in keys:
                self._granted_events.add(key)
            return {"granted": True, "duplicate": False, "credits": dict(current)}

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
        overage: dict[str, int] = {}
        with self._lock:
            credits = self._credits_locked(account_hash)
            for meter in METERS:
                period = str(cfg.get(f"{meter}_period") or "month")
                key = _period_key(period, now)
                count = self._used_locked(account_hash, meter, key)
                limit = _limit_for(cfg, meter)
                used[meter] = count
                limits[meter] = limit
                periods[meter] = period
                remaining[meter] = None if limit is None else max(limit - count, 0)
                overage[meter] = self._overage_locked(account_hash, meter, key)
        return telemetry_receipt(
            tier=canonical,
            account_hash=account_hash,
            state_steps=used["state_steps"],
            hdrift_escalations=used["hdrift_escalations"],
            remaining_quota=remaining,
            limits=limits,
            periods=periods,
            credits=credits,
            overage=overage,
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
        overage_enabled: bool | None = None,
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
        allow_overage = (
            bool(cfg.get("metered_overage"))
            and canonical == "PRO_API"
            and meter == "state_steps"
            and (overage_billing_enabled(environ) if overage_enabled is None else bool(overage_enabled))
        )
        accepted = False
        with self._lock:
            used = self._used_locked(account_hash, meter, period_key)
            credits = self._credits_locked(account_hash)
            if limit is None or used + n <= limit:
                self._counts[(account_hash, meter, period_key)] = used + n
                accepted = True
            else:
                included_left = 0 if limit is None else max(limit - used, 0)
                overflow = n - included_left
                credit_left = int(credits.get(meter) or 0)
                if overflow <= credit_left:
                    if included_left:
                        self._counts[(account_hash, meter, period_key)] = used + included_left
                    credits[meter] = credit_left - overflow
                    self._credits[account_hash] = credits
                    accepted = True
                elif allow_overage:
                    if included_left:
                        self._counts[(account_hash, meter, period_key)] = limit
                    if credit_left:
                        overflow -= credit_left
                        credits[meter] = 0
                        self._credits[account_hash] = credits
                    self._overage[(account_hash, meter, period_key)] = (
                        self._overage_locked(account_hash, meter, period_key) + overflow
                    )
                    accepted = True
        snapshot = self.snapshot(
            account_hash, tier=canonical, plan=plan, environ=environ
        )
        if not accepted:
            remaining = snapshot["remaining_quota"].get(meter)
            period_label = period if period else "period"
            limit_text = "unlimited" if limit is None else str(limit)
            credit_left = snapshot["credits"].get(meter) or 0
            message = (
                f"{meter.replace('_', '-')} quota exhausted for the {canonical} tier "
                f"({limit_text} per {period_label}). Remaining: {remaining}. "
                f"Credit pack balance: {credit_left}. "
                "Wait until the quota period resets, buy a top-up pack, or upgrade the account tier."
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
