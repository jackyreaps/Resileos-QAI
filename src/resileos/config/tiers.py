"""Central tier entitlements for Resileos-QAI.

Canonical tiers are FREE, PLUS, PRO_API, and ENTERPRISE. A separate
one-time Pay-As-You-Go credit pack is not a fifth tier: it adds a
non-expiring credit balance and never unlocks X-API-Key access.

Environment variables override every numeric field.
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

# Checkout plan labels accepted by Stripe routes.
CHECKOUT_PLANS = {
    "plus": "PLUS",
    "pro_api": "PRO_API",
    "topup_5": "TOPUP_5",
    "topup_10": "TOPUP_5",
    "builder": "PRO_API",
    "founding_builder": "PRO_API",
    "team": "PRO_API",
}

STRIPE_PRICE_ENV = {
    "plus": "STRIPE_PRICE_PLUS",
    "pro_api": "STRIPE_PRICE_PRO_API",
    "topup_5": "STRIPE_PRICE_TOPUP_5",
    "pro_overage": "STRIPE_PRICE_PRO_OVERAGE",
    "builder": "STRIPE_PRICE_BUILDER",
    "founding_builder": "STRIPE_PRICE_FOUNDING_BUILDER",
    "team": "STRIPE_PRICE_TEAM",
}

# Monthly request quotas already enforced by the API-key directory.
# Distinct from state_steps / hdrift_escalations, which metering tracks.
_PLAN_REQUEST_QUOTA = {
    "free": 5000,
    "plus": 20000,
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
        "memory_model": "ephemeral_session_rslz",
    },
    "PLUS": {
        "tier": "PLUS",
        "access_mode": "UI_ONLY",
        "price_usd": 20.0,
        "price_period": "month",
        "metered_overage": False,
        "state_steps": 20000,
        "state_steps_period": "month",
        "hdrift_escalations": 600,
        "hdrift_escalations_period": "month",
        "request_quota": 20000,
        "memory_model": "hosted_multi_hub_rslz",
    },
    "PRO_API": {
        "tier": "PRO_API",
        "access_mode": "API_ENABLED",
        "price_usd": 79.0,
        "price_period": "month",
        "metered_overage": True,
        "overage_usd": 5.0,
        "overage_state_steps": 50000,
        "state_steps": 100000,
        "state_steps_period": "month",
        "hdrift_escalations": 2500,
        "hdrift_escalations_period": "month",
        "request_quota": 100000,
        "memory_model": "server_persistent_rslz_api",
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
        "memory_model": "isolated_vault_zero_port",
    },
}

CREDIT_PACK: dict[str, Any] = {
    "id": "TOPUP_5",
    "plan": "topup_5",
    "price_usd": 5.0,
    "price_period": "one_time",
    "state_steps": 10000,
    "hdrift_escalations": 250,
    "expires": False,
    "unlocks_hosted_session": True,
    "unlocks_api_key": False,
    "stripe_price_env": "STRIPE_PRICE_TOPUP_5",
}

_ENV_FIELDS = (
    ("PRICE_USD", "price_usd", "float"),
    ("STATE_STEPS", "state_steps", "optional_int"),
    ("STATE_STEPS_PERIOD", "state_steps_period", "str"),
    ("HDRIFT_ESCALATIONS", "hdrift_escalations", "optional_int"),
    ("HDRIFT_ESCALATIONS_PERIOD", "hdrift_escalations_period", "str"),
    ("REQUEST_QUOTA", "request_quota", "optional_int"),
    ("ACCESS_MODE", "access_mode", "str"),
    ("OVERAGE_USD", "overage_usd", "float"),
    ("OVERAGE_STATE_STEPS", "overage_state_steps", "optional_int"),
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


def hosted_session_unlocked(
    tier: str | None,
    plan: str | None = None,
    *,
    credit_state_steps: int = 0,
    credit_hdrift: int = 0,
) -> bool:
    """Paid tiers and an active credit-pack balance keep hosted session state."""
    canonical = normalize_tier(tier, plan)
    if canonical != "FREE":
        return True
    return int(credit_state_steps or 0) > 0 or int(credit_hdrift or 0) > 0


def overage_billing_enabled(environ: Mapping[str, str] | None = None) -> bool:
    env = _env_map(environ)
    if str(env.get("RESILEOS_PRO_OVERAGE_ENABLED", "")).strip().lower() in {"1", "true", "yes", "on"}:
        return True
    return bool(str(env.get("STRIPE_PRICE_PRO_OVERAGE", "")).strip())


def checkout_plan(value: str | None) -> str | None:
    raw = str(value or "").strip().lower().replace("-", "_")
    if raw == "topup_10":
        raw = "topup_5"
    if raw in CHECKOUT_PLANS:
        return raw
    return None


def stripe_price_env(plan: str | None) -> str | None:
    mapped = checkout_plan(plan)
    if mapped is None:
        return None
    return STRIPE_PRICE_ENV.get(mapped)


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


def load_credit_pack(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    env = _env_map(environ)
    pack = deepcopy(CREDIT_PACK)
    price = env.get("RESILEOS_CREDIT_PACK_PRICE_USD")
    steps = env.get("RESILEOS_CREDIT_PACK_STATE_STEPS")
    hdrift = env.get("RESILEOS_CREDIT_PACK_HDRIFT_ESCALATIONS")
    if price is not None:
        parsed = _parse_float(str(price).strip())
        if parsed is not None:
            pack["price_usd"] = parsed
    if steps is not None:
        parsed = _parse_optional_int(str(steps))
        if parsed is not _SENTINEL and parsed is not None:
            pack["state_steps"] = int(parsed)
    if hdrift is not None:
        parsed = _parse_optional_int(str(hdrift))
        if parsed is not _SENTINEL and parsed is not None:
            pack["hdrift_escalations"] = int(parsed)
    return pack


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


def credit_pack_snapshot() -> dict[str, Any]:
    return deepcopy(CREDIT_PACK)
