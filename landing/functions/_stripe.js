// Stripe checkout, webhook signature checks, and idempotent entitlements.
import { ensureAccount, loadAccount, normalizeEmail, saveAccount } from "./_auth.js";
import { json, detail } from "./_lib.js";
import { planQuota } from "./_tiers.js";
import {
  CREDIT_PACK,
  apiAccessAllowed,
  checkoutPlan,
  loadCreditPack,
  normalizeTier,
  stripePriceEnv,
} from "./_tiers.js";

const CHECKOUT_MODES = {
  plus: "subscription",
  pro_api: "subscription",
  topup_10: "payment",
  builder: "subscription",
  founding_builder: "subscription",
  team: "subscription",
};

export function checkoutMode(plan) {
  const mapped = checkoutPlan(plan);
  return mapped ? CHECKOUT_MODES[mapped] : null;
}

export function checkoutUnavailable(env, plan) {
  const mapped = checkoutPlan(plan);
  if (!mapped) return "plan must be plus, pro_api, or topup_10";
  if (!env || !env.STRIPE_SECRET_KEY) {
    return "Stripe is not configured in this preview. Set STRIPE_SECRET_KEY to enable checkout.";
  }
  const priceKey = stripePriceEnv(mapped);
  if (!priceKey || !String(env[priceKey] || "").trim()) {
    return `Checkout is not configured in this preview. Missing ${priceKey}.`;
  }
  return null;
}

function timingSafeEqualHex(a, b) {
  const left = String(a || "");
  const right = String(b || "");
  if (left.length !== right.length) return false;
  let diff = 0;
  for (let i = 0; i < left.length; i += 1) diff |= left.charCodeAt(i) ^ right.charCodeAt(i);
  return diff === 0;
}

async function hmacHex(secret, message) {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const sig = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(message));
  return [...new Uint8Array(sig)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export async function verifyStripeSignature(payload, header, secret, now = Date.now()) {
  const raw = String(header || "");
  const secretText = String(secret || "").trim();
  if (!raw || !secretText) return false;
  const parts = Object.fromEntries(
    raw.split(",").map((piece) => {
      const [k, ...rest] = piece.split("=");
      return [String(k || "").trim(), rest.join("=").trim()];
    })
  );
  const timestamp = parts.t;
  const expected = parts.v1;
  if (!timestamp || !expected) return false;
  const age = Math.abs(now / 1000 - Number(timestamp));
  if (!Number.isFinite(age) || age > 300) return false;
  const digest = await hmacHex(secretText, `${timestamp}.${payload}`);
  return timingSafeEqualHex(digest, expected);
}

function creditsOf(account) {
  const credits = (account && account.credits) || {};
  return {
    state_steps: Math.max(Number(credits.state_steps || 0), 0),
    hdrift_escalations: Math.max(Number(credits.hdrift_escalations || 0), 0),
  };
}

export async function applyCheckoutEntitlement({ kv, email, plan, eventId, sessionId, customerId, now }) {
  const mapped = checkoutPlan(plan) || "plus";
  const accountEmail = normalizeEmail(email);
  if (!accountEmail) return { ok: false, status: 400, detail: "Checkout email is missing." };
  const seenKeys = [eventId, sessionId].filter(Boolean).map((value) => `stripe-seen:${value}`);
  for (const key of seenKeys) {
    if (await kv.get(key)) {
      const account = (await loadAccount(kv, accountEmail)) || (await ensureAccount(kv, accountEmail, now));
      return { ok: true, duplicate: true, account, plan: mapped };
    }
  }
  const account = await ensureAccount(kv, accountEmail, now);
  if (mapped === "topup_10") {
    const pack = loadCreditPack();
    const credits = creditsOf(account);
    credits.state_steps += pack.state_steps;
    credits.hdrift_escalations += pack.hdrift_escalations;
    account.credits = credits;
    account.hosted_session = true;
  } else if (mapped === "plus") {
    account.plan = "plus";
    account.tier = "PLUS";
    account.quota = planQuota("plus").quota;
  } else {
    account.plan = mapped === "pro_api" || mapped === "builder" || mapped === "founding_builder" || mapped === "team" ? (mapped === "pro_api" ? "pro_api" : mapped) : "pro_api";
    if (mapped === "pro_api") account.plan = "pro_api";
    account.tier = normalizeTier(account.plan);
    account.quota = planQuota(account.plan).quota;
  }
  if (customerId) account.stripe_customer_id = customerId;
  account.api_access = apiAccessAllowed(account.tier, account.plan);
  await saveAccount(kv, account);
  for (const key of seenKeys) {
    await kv.put(key, JSON.stringify({ email: accountEmail, plan: mapped, at: now }));
  }
  if (customerId) await kv.put(`stripe-customer:${customerId}`, accountEmail);
  return { ok: true, duplicate: false, account, plan: mapped };
}

export async function applySubscriptionChange({ kv, customerId, priceId, env, deleted, now }) {
  if (!customerId) return { ok: true, skipped: true };
  const email = normalizeEmail(await kv.get(`stripe-customer:${customerId}`));
  if (!email) return { ok: true, skipped: true };
  const account = (await loadAccount(kv, email)) || (await ensureAccount(kv, email, now));
  if (deleted) {
    account.plan = "free";
    account.tier = "FREE";
    account.quota = planQuota("free").quota;
  } else if (priceId && env) {
    if (priceId === env.STRIPE_PRICE_PLUS) {
      account.plan = "plus";
      account.tier = "PLUS";
      account.quota = planQuota("plus").quota;
    } else if (priceId === env.STRIPE_PRICE_PRO_API) {
      account.plan = "pro_api";
      account.tier = "PRO_API";
      account.quota = planQuota("pro_api").quota;
    }
  }
  account.api_access = apiAccessAllowed(account.tier, account.plan);
  await saveAccount(kv, account);
  return { ok: true, account };
}

export function publicCheckoutConfig(env = {}) {
  const secret = Boolean(env.STRIPE_SECRET_KEY);
  const priceReady = (plan) => secret && Boolean(String(env[stripePriceEnv(plan)] || "").trim());
  return {
    checkout_enabled: secret,
    plans: {
      free: { price_display: "$0", access_mode: "UI_ONLY", quota_state_steps: 500, quota_period: "day" },
      plus: {
        price_display: "$20/mo",
        access_mode: "UI_ONLY",
        checkout: priceReady("plus"),
        price_env: "STRIPE_PRICE_PLUS",
      },
      pro_api: {
        price_display: "$79/mo",
        access_mode: "API_ENABLED",
        checkout: priceReady("pro_api"),
        price_env: "STRIPE_PRICE_PRO_API",
        overage: "$5 per +50,000 state_steps",
        overage_price_configured: Boolean(String(env.STRIPE_PRICE_PRO_OVERAGE || "").trim()),
      },
      topup_10: {
        price_display: "$10 one-time",
        checkout: priceReady("topup_10"),
        price_env: "STRIPE_PRICE_TOPUP_10",
        state_steps: CREDIT_PACK.state_steps,
        hdrift_escalations: CREDIT_PACK.hdrift_escalations,
      },
      enterprise: { price_display: "Custom", access_mode: "API_ENABLED" },
    },
  };
}

export { json, detail };
