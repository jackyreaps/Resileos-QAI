"""Central tier entitlements for Resileos-QAI.

Canonical tiers are FREE, PLUS, PRO_API, and ENTERPRISE. Prices and
state-step / HDRIFT quotas are placeholder defaults for development and
unit tests. Environment variables override every numeric field. Lock the
hardware cost floor in PR 4 before treating these numbers as list prices.

Legacy account labels (``free``, ``pro``, ``builder``, ``enterprise``, …)
normalize onto the canonical names so existing key records keep working.
"""
from __future__ import annotations

import os
from copy import deepcopy
from typing import Any, Mapping

CANONICAL_TIERS = ("FREE", "PLUS", "PRO_API", "ENTERPRISE")
API_ENABLED_TIERS = frozenset({"PRO_API", "ENTERPRISE"})
UI_ONLY_TIERS = frozenset({"FREE", "PLUS"})

UPGRADE_PAYLOAD = {
    "error": "api_access_requires_pro_tier",
    "required_tier": "PRO_API",
    "ui_session_allowed": True,
}

# Legacy billing plans and key-record labels → canonical tier.
LEGACY_TIER_MAP = {
    "free": "FREE",
    "plus": "PLUS",
    "pro": "PRO_API",
    "pro_api": "PRO_API",
    "builder": "PRO_API",
    "founding_builder": "PRO_API",
    "team": "PRO_API",
    "enterprise": "ENTERPRISE",
    "org": "ENTERPRISE",
}

# Monthly request quotas already enforced by the API-key directory.
# Distinct from state_steps / hdrift_escalations, which PR 3 will meter.
_PLAN_REQUEST_QUOTA = {
    "free": 5000,
    "plus": 15000,
    "builder": 100000,
    "founding_builder": 100000,
    "team": 500000,
    "pro": 100000,
    "pro_api": 100000,
    "org": 0,
    "enterprise": 0,
}

_DEFAULTS: dict[str, dict[str, Any]] = {
    "FREE": {
        "tier": "FREE",
        "access_mode": "UI_ONLY",
        "price_usd": 0.0,
        "price_period": "month",
        "metered_overage": False,
        "state_steps": 500,
        "state_steps_period": "day",
        "hdrift_escalations": 15,
        "hdrift_escalations_period": "day",
        "request_quota": 5000,
    },
    "PLUS": {
        "tier": "PLUS",
        "access_mode": "UI_ONLY",
        "price_usd": 20.0,
        "price_period": "month",
        "metered_overage": False,
        "state_steps": 15000,
        "state_steps_period": "month",
        "hdrift_escalations": 500,
        "hdrift_escalations_period": "month",
        "request_quota": 15000,
    },
    "PRO_API": {
        "tier": "PRO_API",
        "access_mode": "API_ENABLED",
        "price_usd": 79.0,
        "price_period": "month",
        "metered_overage": True,
        "state_steps": 100000,
        "state_steps_period": "month",
        "hdrift_escalations": 2500,
        "hdrift_escalations_period": "month",
        "request_quota": 100000,
    },
    "ENTERPRISE": {
        "tier": "ENTERPRISE",
        "access_mode": "API_ENABLED",
        "price_usd": None,
        "price_period": "custom",
        "metered_overage": False,
        "state_steps": None,
        "state_steps_period": "reserved",
        "hdrift_escalations": None,
        "hdrift_escalations_period": "sla",
        "request_quota": 0,
    },
}

_ENV_FIELDS = (
    ("PRICE_USD", "price_usd", "float"),
    ("STATE_STEPS", "state_steps", "optional_int"),
    ("STATE_STEPS_PERIOD", "state_steps_period", "str"),
    ("HDRIFT_ESCALATIONS", "hdrift_escalations", "optional_int"),
    ("HDRIFT_ESCALATIONS_PERIOD", "hdrift_escalations_period", "str"),
    ("REQUEST_QUOTA", "request_quota", "optional_int"),
    ("ACCESS_MODE", "access_mode", "str"),
)


def _env_map(environ: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if environ is None else environ


def _parse_float(raw: str) -> float | None:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _parse_optional_int(raw: str) -> int | None | object:
    text = str(raw).strip()
    if text == "" or text.lower() in {"none", "null", "unlimited", "reserved"}:
        return None
    try:
        return int(text)
    except (TypeError, ValueError):
        return _SENTINEL


_SENTINEL = object()


def env_name(tier: str, field: str) -> str:
    return f"RESILEOS_TIER_{tier}_{field}"


def normalize_tier(value: str | None, plan: str | None = None) -> str:
    """Return a canonical tier name. Unknown labels fall back to FREE."""
    for candidate in (value, plan):
        if candidate is None:
            continue
        raw = str(candidate).strip()
        if not raw:
            continue
        upper = raw.upper().replace("-", "_")
        if upper in CANONICAL_TIERS:
            return upper
        mapped = LEGACY_TIER_MAP.get(raw.lower())
        if mapped:
            return mapped
    return "FREE"


def api_access_allowed(tier: str | None, plan: str | None = None) -> bool:
    return normalize_tier(tier, plan) in API_ENABLED_TIERS


def is_unlimited_tier(tier: str | None, plan: str | None = None) -> bool:
    return normalize_tier(tier, plan) == "ENTERPRISE"


def load_tiers(environ: Mapping[str, str] | None = None) -> dict[str, dict[str, Any]]:
    """Return canonical tier records with environment overrides applied."""
    env = _env_map(environ)
    out: dict[str, dict[str, Any]] = {}
    for name, defaults in _DEFAULTS.items():
        record = deepcopy(defaults)
        for env_field, key, kind in _ENV_FIELDS:
            raw = env.get(env_name(name, env_field))
            if raw is None:
                continue
            if kind == "float":
                parsed = _parse_float(str(raw).strip())
                if parsed is not None:
                    record[key] = parsed
            elif kind == "optional_int":
                parsed = _parse_optional_int(str(raw))
                if parsed is not _SENTINEL:
                    record[key] = parsed
            elif kind == "str":
                text = str(raw).strip()
                if text:
                    record[key] = text
        out[name] = record
    return out


def tier_config(
    tier: str | None,
    plan: str | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    canonical = normalize_tier(tier, plan)
    return load_tiers(environ)[canonical]


def plan_request_quota(plan: str | None, environ: Mapping[str, str] | None = None) -> tuple[str, int]:
    """Map a billing plan onto (canonical tier, monthly request quota)."""
    label = str(plan or "free").strip() or "free"
    canonical = normalize_tier(label)
    env = _env_map(environ)
    override = env.get(env_name(canonical, "REQUEST_QUOTA"))
    if override is not None:
        parsed = _parse_optional_int(str(override))
        if parsed is not _SENTINEL:
            quota = 0 if parsed is None else int(parsed)
            return canonical, quota
    if label.lower() in _PLAN_REQUEST_QUOTA:
        return canonical, _PLAN_REQUEST_QUOTA[label.lower()]
    quota = load_tiers(environ)[canonical]["request_quota"]
    return canonical, 0 if quota is None else int(quota)


def default_snapshot() -> dict[str, dict[str, Any]]:
    """Placeholder defaults with no environment overrides. Used for JS parity."""
    return deepcopy(_DEFAULTS)
