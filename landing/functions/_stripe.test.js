import assert from "node:assert/strict";
import { createHmac } from "node:crypto";
import { test } from "node:test";

import { createSession, handleFreeKey, memoryKv } from "./_auth.js";
import { onRequestPost as checkoutPost } from "./api/create-checkout-session.js";
import { onRequestGet as configGet } from "./api/config.js";
import { onRequestPost as webhookPost } from "./api/stripe/webhook.js";
import { CREDIT_PACK, apiAccessAllowed, checkoutPlan } from "./_tiers.js";
import { applyCheckoutEntitlement, verifyStripeSignature } from "./_stripe.js";

const NOW = 1_700_000_000_000;

function request(path, { method = "POST", body, headers = {} } = {}) {
  const init = { method, headers: { origin: "https://resileosai.fun", ...headers } };
  if (body !== undefined) {
    init.headers["content-type"] = "application/json";
    init.body = typeof body === "string" ? body : JSON.stringify(body);
  }
  return new Request("https://resileosai.fun" + path, init);
}

test("checkout preview fallback does not 500 when Stripe env is unset", async () => {
  const missingSecret = await checkoutPost({
    request: request("/api/create-checkout-session", { body: { plan: "plus" } }),
    env: {},
  });
  assert.equal(missingSecret.status, 503);
  const secretBody = await missingSecret.json();
  assert.match(String(secretBody.detail), /preview/i);

  const missingPrice = await checkoutPost({
    request: request("/api/create-checkout-session", { body: { plan: "topup_5" } }),
    env: { STRIPE_SECRET_KEY: "sk_test_preview" },
  });
  assert.equal(missingPrice.status, 503);
  const priceBody = await missingPrice.json();
  assert.match(String(priceBody.detail), /STRIPE_PRICE_TOPUP_5/);
});

test("config reports checkout disabled in preview", async () => {
  const res = await configGet({ env: {} });
  assert.equal(res.status, 200);
  const body = await res.json();
  assert.equal(body.checkout_enabled, false);
  assert.equal(body.plans.plus.checkout, false);
  assert.equal(body.plans.pro_api.price_display, "$79/mo");
  assert.equal(body.plans.topup_5.state_steps, 10000);
  assert.equal(body.plans.topup_5.hdrift_escalations, 250);
  assert.equal(body.plans.topup_5.price_display, "$5 one-time");
  assert.equal(body.plans.topup_5.price_env, "STRIPE_PRICE_TOPUP_5");
});

test("webhook credits a top-up once and leaves FREE API access closed", async () => {
  const kv = memoryKv();
  const env = {
    KEYS: kv,
    STRIPE_WEBHOOK_SECRET: "whsec_test",
    SESSION_SECRET: "session-secret-value",
    KEY_SEAL_SECRET: "seal-secret-value-ok",
  };
  const payload = JSON.stringify({
    id: "evt_1",
    type: "checkout.session.completed",
    data: {
      object: {
        id: "cs_test_abc",
        customer: "cus_1",
        customer_email: "free@example.com",
        metadata: { plan: "topup_5", account_email: "free@example.com" },
      },
    },
  });
  const ts = Math.floor(Date.now() / 1000);
  const sig = createHmac("sha256", "whsec_test").update(`${ts}.${payload}`).digest("hex");
  assert.equal(await verifyStripeSignature(payload, `t=${ts},v1=${sig}`, "whsec_test"), true);

  const first = await webhookPost({
    request: request("/api/stripe/webhook", {
      body: payload,
      headers: { "stripe-signature": `t=${ts},v1=${sig}`, "content-type": "application/json" },
    }),
    env,
  });
  assert.equal(first.status, 200, await first.clone().text());
  const second = await webhookPost({
    request: request("/api/stripe/webhook", {
      body: payload,
      headers: { "stripe-signature": `t=${ts},v1=${sig}`, "content-type": "application/json" },
    }),
    env,
  });
  assert.equal(second.status, 200);
  const account = JSON.parse(await kv.get("account:free@example.com"));
  assert.equal(account.tier, "FREE");
  assert.equal(account.credits.state_steps, CREDIT_PACK.state_steps);
  assert.equal(account.credits.hdrift_escalations, CREDIT_PACK.hdrift_escalations);
  assert.equal(apiAccessAllowed(account.tier, account.plan), false);

  const session = await createSession({ kv, env, email: "free@example.com", now: NOW });
  const denied = await handleFreeKey({
    request: request("/api/session/free-key", {
      headers: {
        cookie: `resileos_session=${session.id}`,
        "x-csrf-token": session.csrf,
      },
    }),
    env,
    now: () => NOW,
  });
  assert.equal(denied.status, 403);
});

test("legacy topup_10 checkout metadata still credits the $5 pack", async () => {
  assert.equal(checkoutPlan("topup_10"), "topup_5");
  const kv = memoryKv();
  const applied = await applyCheckoutEntitlement({
    kv,
    email: "legacy@example.com",
    plan: "topup_10",
    eventId: "evt_legacy",
    sessionId: "cs_test_legacy",
    customerId: "cus_legacy",
    now: NOW,
  });
  assert.equal(applied.account.tier, "FREE");
  assert.equal(applied.account.credits.state_steps, 10000);
  assert.equal(applied.account.credits.hdrift_escalations, 250);
  assert.equal(apiAccessAllowed(applied.account.tier, applied.account.plan), false);
});

test("PLUS checkout entitlement stays UI_ONLY", async () => {
  const kv = memoryKv();
  const applied = await applyCheckoutEntitlement({
    kv,
    email: "plus@example.com",
    plan: "plus",
    eventId: "evt_plus",
    sessionId: "cs_test_plus",
    customerId: "cus_plus",
    now: NOW,
  });
  assert.equal(applied.account.tier, "PLUS");
  assert.equal(apiAccessAllowed(applied.account.tier, applied.account.plan), false);
});

test("PRO_API checkout unlocks API key generation", async () => {
  const kv = memoryKv();
  const applied = await applyCheckoutEntitlement({
    kv,
    email: "pro@example.com",
    plan: "pro_api",
    eventId: "evt_pro",
    sessionId: "cs_test_pro",
    customerId: "cus_pro",
    now: NOW,
  });
  assert.equal(applied.account.tier, "PRO_API");
  assert.equal(apiAccessAllowed(applied.account.tier, applied.account.plan), true);
});
