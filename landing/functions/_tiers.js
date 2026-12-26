// Central tier entitlements mirrored from src/resileos/config/tiers.py.
// Placeholder prices and quotas for development; env vars override them.

export const CANONICAL_TIERS = ["FREE", "PLUS", "PRO_API", "ENTERPRISE"];
export const API_ENABLED_TIERS = new Set(["PRO_API", "ENTERPRISE"]);

export const UPGRADE_PAYLOAD = {
  error: "api_access_requires_pro_tier",
  required_tier: "PRO_API",
  ui_session_allowed: true,
};

export const LEGACY_TIER_MAP = {
  free: "FREE",
  plus: "PLUS",
  pro: "PRO_API",
  pro_api: "PRO_API",
  builder: "PRO_API",
  founding_builder: "PRO_API",
  team: "PRO_API",
  enterprise: "ENTERPRISE",
  org: "ENTERPRISE",
};

const PLAN_REQUEST_QUOTA = {
  free: 5000,
  plus: 15000,
  builder: 100000,
  founding_builder: 100000,
  team: 500000,
  pro: 100000,
  pro_api: 100000,
  org: 0,
  enterprise: 0,
};

export const DEFAULT_TIERS = {
  FREE: {
    tier: "FREE",
    access_mode: "UI_ONLY",
    price_usd: 0,
    price_period: "month",
    metered_overage: false,
    state_steps: 500,
    state_steps_period: "day",
    hdrift_escalations: 15,
    hdrift_escalations_period: "day",
    request_quota: 5000,
  },
  PLUS: {
    tier: "PLUS",
    access_mode: "UI_ONLY",
    price_usd: 20,
    price_period: "month",
    metered_overage: false,
    state_steps: 15000,
    state_steps_period: "month",
    hdrift_escalations: 500,
    hdrift_escalations_period: "month",
    request_quota: 15000,
  },
  PRO_API: {
    tier: "PRO_API",
    access_mode: "API_ENABLED",
    price_usd: 79,
    price_period: "month",
    metered_overage: true,
    state_steps: 100000,
    state_steps_period: "month",
    hdrift_escalations: 2500,
    hdrift_escalations_period: "month",
    request_quota: 100000,
  },
  ENTERPRISE: {
    tier: "ENTERPRISE",
    access_mode: "API_ENABLED",
    price_usd: null,
    price_period: "custom",
    metered_overage: false,
    state_steps: null,
    state_steps_period: "reserved",
    hdrift_escalations: null,
    hdrift_escalations_period: "sla",
    request_quota: 0,
  },
};

const ENV_FIELDS = [
  ["PRICE_USD", "price_usd", "float"],
  ["STATE_STEPS", "state_steps", "optional_int"],
  ["STATE_STEPS_PERIOD", "state_steps_period", "str"],
  ["HDRIFT_ESCALATIONS", "hdrift_escalations", "optional_int"],
  ["HDRIFT_ESCALATIONS_PERIOD", "hdrift_escalations_period", "str"],
  ["REQUEST_QUOTA", "request_quota", "optional_int"],
  ["ACCESS_MODE", "access_mode", "str"],
];

export function envName(tier, field) {
  return `RESILEOS_TIER_${tier}_${field}`;
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function parseFloatField(raw) {
  const n = Number(raw);
  return Number.isFinite(n) ? n : null;
}

function parseOptionalInt(raw) {
  const text = String(raw).trim();
  if (!text || ["none", "null", "unlimited", "reserved"].includes(text.toLowerCase())) return { ok: true, value: null };
  const n = Number(text);
  if (!Number.isFinite(n)) return { ok: false, value: null };
  return { ok: true, value: Math.trunc(n) };
}

export function normalizeTier(value, plan) {
  for (const candidate of [value, plan]) {
    if (candidate == null) continue;
    const raw = String(candidate).trim();
    if (!raw) continue;
    const upper = raw.toUpperCase().replace(/-/g, "_");
    if (CANONICAL_TIERS.includes(upper)) return upper;
    const mapped = LEGACY_TIER_MAP[raw.toLowerCase()];
    if (mapped) return mapped;
  }
  return "FREE";
}

export function apiAccessAllowed(tier, plan) {
  return API_ENABLED_TIERS.has(normalizeTier(tier, plan));
}

export function loadTiers(env = {}) {
  const out = {};
  for (const name of CANONICAL_TIERS) {
    const record = clone(DEFAULT_TIERS[name]);
    for (const [envField, key, kind] of ENV_FIELDS) {
      const raw = env ? env[envName(name, envField)] : undefined;
      if (raw == null || raw === "") continue;
      if (kind === "float") {
        const parsed = parseFloatField(raw);
        if (parsed != null) record[key] = parsed;
      } else if (kind === "optional_int") {
        const parsed = parseOptionalInt(raw);
        if (parsed.ok) record[key] = parsed.value;
      } else if (kind === "str") {
        const text = String(raw).trim();
        if (text) record[key] = text;
      }
    }
    out[name] = record;
  }
  return out;
}

export function tierConfig(tier, plan, env = {}) {
  return loadTiers(env)[normalizeTier(tier, plan)];
}

export function planQuota(plan, env = {}) {
  const label = String(plan || "free").trim() || "free";
  const canonical = normalizeTier(label);
  const loaded = loadTiers(env)[canonical];
  const override = env ? env[envName(canonical, "REQUEST_QUOTA")] : undefined;
  let quota;
  if (override != null && override !== "") {
    const parsed = parseOptionalInt(override);
    quota = parsed.ok ? (parsed.value == null ? 0 : parsed.value) : loaded.request_quota;
  } else if (Object.hasOwn(PLAN_REQUEST_QUOTA, label.toLowerCase())) {
    quota = PLAN_REQUEST_QUOTA[label.toLowerCase()];
  } else {
    quota = loaded.request_quota;
  }
  return { tier: canonical, quota: quota == null ? 0 : quota, plan: label.toLowerCase() };
}

export function upgradeResponse() {
  return new Response(JSON.stringify(UPGRADE_PAYLOAD), {
    status: 403,
    headers: { "content-type": "application/json; charset=utf-8" },
  });
}

export function accountApiAllowed(account) {
  if (!account) return false;
  return apiAccessAllowed(account.tier, account.plan);
}
