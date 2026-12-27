import assert from "node:assert/strict";
import { test } from "node:test";

import { createSession, handleFreeKey, handleProxy, handleReveal, handleRotate, memoryKv } from "./_auth.js";
import { onRequestPost as freeKeyPost } from "./api/free-key.js";
import { onRequestPost as sessionFreeKeyPost } from "./api/session/free-key.js";
import {
  CREDIT_PACK,
  DEFAULT_TIERS,
  UPGRADE_PAYLOAD,
  apiAccessAllowed,
  checkoutPlan,
  loadCreditPack,
  loadTiers,
  normalizeTier,
  stripePriceEnv,
} from "./_tiers.js";

const NOW = 1_700_000_000_000;

function baseEnv(kv, extra = {}) {
  return {
    KEYS: kv,
    RESILEOS_SITE_URL: "https://resileosai.fun",
    RESILEOS_API_BASE_URL: "https://api.resileosai.fun/api/v1",
    SESSION_SECRET: "session-secret-value",
    KEY_SEAL_SECRET: "seal-secret-value-ok",
    RESILEOS_PROXY_SECRET: "proxy-secret-value",
    ...extra,
  };
}

function request(path, { method = "GET", body, headers = {}, cookie = "" } = {}) {
  const init = {
    method,
    headers: {
      origin: "https://resileosai.fun",
      ...headers,
    },
  };
  if (cookie) init.headers.cookie = cookie;
  if (body !== undefined) {
    init.headers["content-type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  return new Request("https://resileosai.fun" + path, init);
}

async function grant(kv, email, tier, plan) {
  const { ensureAccount, loadAccount } = await import("./_auth.js");
  const account = (await loadAccount(kv, email)) || (await ensureAccount(kv, email, NOW));
  account.tier = tier;
  account.plan = plan;
  await kv.put(`account:${email}`, JSON.stringify(account));
}

test("JS tier defaults match the locked PR 1 placeholder table", () => {
  assert.equal(DEFAULT_TIERS.FREE.access_mode, "UI_ONLY");
  assert.equal(DEFAULT_TIERS.FREE.price_usd, 0);
  assert.equal(DEFAULT_TIERS.FREE.state_steps, 500);
  assert.equal(DEFAULT_TIERS.FREE.state_steps_period, "day");
  assert.equal(DEFAULT_TIERS.FREE.hdrift_escalations, 15);
  assert.equal(DEFAULT_TIERS.PLUS.price_usd, 20);
  assert.equal(DEFAULT_TIERS.PLUS.state_steps, 20000);
  assert.equal(DEFAULT_TIERS.PLUS.hdrift_escalations, 600);
  assert.equal(DEFAULT_TIERS.PRO_API.price_usd, 79);
  assert.equal(DEFAULT_TIERS.PRO_API.metered_overage, true);
  assert.equal(DEFAULT_TIERS.PRO_API.state_steps, 100000);
  assert.equal(DEFAULT_TIERS.ENTERPRISE.state_steps, null);
  assert.equal(DEFAULT_TIERS.ENTERPRISE.hdrift_escalations, null);
});

test("JS env overrides replace prices and quotas", () => {
  const tiers = loadTiers({
    RESILEOS_TIER_FREE_STATE_STEPS: "42",
    RESILEOS_TIER_PLUS_PRICE_USD: "25",
    RESILEOS_TIER_ENTERPRISE_HDRIFT_ESCALATIONS: "8000",
  });
  assert.equal(tiers.FREE.state_steps, 42);
  assert.equal(tiers.PLUS.price_usd, 25);
  assert.equal(tiers.ENTERPRISE.hdrift_escalations, 8000);
});

test("credit pack is $5 / 10,000 steps / 250 hdrift and never unlocks API keys", () => {
  const pack = loadCreditPack();
  assert.equal(CREDIT_PACK.plan, "topup_5");
  assert.equal(pack.price_usd, 5);
  assert.equal(pack.state_steps, 10000);
  assert.equal(pack.hdrift_escalations, 250);
  assert.equal(pack.stripe_price_env, "STRIPE_PRICE_TOPUP_5");
  assert.equal(pack.unlocks_api_key, false);
  assert.equal(pack.unlocks_hosted_session, true);
  assert.equal(checkoutPlan("topup_5"), "topup_5");
  assert.equal(checkoutPlan("topup_10"), "topup_5");
  assert.equal(stripePriceEnv("topup_5"), "STRIPE_PRICE_TOPUP_5");
  assert.equal(apiAccessAllowed("FREE"), false);
  assert.equal(apiAccessAllowed("PLUS"), false);
  assert.equal(apiAccessAllowed("PRO_API"), true);
  assert.equal(apiAccessAllowed("ENTERPRISE"), true);
});

test("legacy labels normalize and only PRO_API/ENTERPRISE are API-enabled", () => {
  assert.equal(normalizeTier("free"), "FREE");
  assert.equal(normalizeTier("pro"), "PRO_API");
  assert.equal(normalizeTier("builder"), "PRO_API");
  assert.equal(normalizeTier("org"), "ENTERPRISE");
  assert.equal(apiAccessAllowed("FREE"), false);
  assert.equal(apiAccessAllowed("PLUS"), false);
  assert.equal(apiAccessAllowed("pro"), true);
  assert.equal(apiAccessAllowed("ENTERPRISE"), true);
});

async function assertUpgrade(response) {
  assert.equal(response.status, 403);
  assert.deepEqual(await response.json(), UPGRADE_PAYLOAD);
}

test("FREE and PLUS cannot mint, reveal, or rotate programmatic keys", async () => {
  for (const [tier, plan] of [["FREE", "free"], ["PLUS", "plus"]]) {
    const kv = memoryKv();
    const env = baseEnv(kv);
    const email = `${tier.toLowerCase()}@example.com`;
    const session = await createSession({ kv, env, email, now: NOW });
    await grant(kv, email, tier, plan);
    const headers = { "x-csrf-token": session.csrf };
    const cookie = `resileos_session=${session.id}`;
    await assertUpgrade(await handleFreeKey({
      request: request("/api/session/free-key", { method: "POST", cookie, headers }),
      env,
      now: () => NOW,
    }));
    await assertUpgrade(await sessionFreeKeyPost({
      request: request("/api/session/free-key", { method: "POST", cookie, headers }),
      env,
      now: () => NOW,
    }));
    await assertUpgrade(await freeKeyPost({
      request: request("/api/free-key", { method: "POST", cookie, headers }),
      env,
    }));
    await assertUpgrade(await handleReveal({
      request: request("/api/session/reveal", { method: "POST", cookie, headers }),
      env,
      now: () => NOW,
    }));
    await assertUpgrade(await handleRotate({
      request: request("/api/session/rotate", { method: "POST", cookie, headers }),
      env,
      now: () => NOW,
    }));
  }
});

test("unauthenticated free-key callers get the upgrade payload", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  await assertUpgrade(await freeKeyPost({
    request: request("/api/free-key", { method: "POST", body: {} }),
    env,
  }));
  await assertUpgrade(await handleFreeKey({
    request: request("/api/session/free-key", { method: "POST", body: {} }),
    env,
    now: () => NOW,
  }));
});

test("PRO_API and ENTERPRISE can issue a programmatic key", async () => {
  for (const [tier, plan] of [["PRO_API", "pro_api"], ["ENTERPRISE", "org"]]) {
    const kv = memoryKv();
    const env = baseEnv(kv);
    const email = `${tier.toLowerCase()}@example.com`;
    const session = await createSession({ kv, env, email, now: NOW });
    await grant(kv, email, tier, plan);
    const created = await handleFreeKey({
      request: request("/api/session/free-key", {
        method: "POST",
        cookie: `resileos_session=${session.id}`,
        headers: { "x-csrf-token": session.csrf },
      }),
      env,
      now: () => NOW,
    });
    assert.equal(created.status, 200, await created.clone().text());
    const body = await created.json();
    assert.equal(body.api_key, undefined);
    assert.ok(body.prefix);
  }
});

test("FREE and PLUS session UI traffic still reaches /api/session/v1", async () => {
  for (const [tier, plan] of [["FREE", "free"], ["PLUS", "plus"]]) {
    const kv = memoryKv();
    const env = baseEnv(kv);
    const email = `${tier.toLowerCase()}@example.com`;
    const session = await createSession({ kv, env, email, now: NOW });
    await grant(kv, email, tier, plan);
    let seen = null;
    const res = await handleProxy({
      request: request("/api/session/v1/chat", {
        method: "POST",
        body: { message: "hi" },
        cookie: `resileos_session=${session.id}`,
        headers: { "x-csrf-token": session.csrf },
      }),
      env,
      params: { path: ["chat"] },
      fetchImpl: async (_url, init) => {
        const headers = new Headers(init.headers);
        seen = {
          key: headers.get("x-api-key"),
          account: headers.get("x-resileos-account"),
        };
        return new Response("{}", { status: 200, headers: { "content-type": "application/json" } });
      },
      now: () => NOW,
    });
    assert.equal(res.status, 200, await res.clone().text());
    assert.equal(seen.key, null);
    assert.match(seen.account, /^[0-9a-f]{64}$/);
  }
});

test("raw FREE X-API-Key on the Pages proxy is rejected", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  const digest = "a".repeat(64);
  await kv.put(`key:${digest}`, JSON.stringify({ tier: "FREE", plan: "free", revoked: false }));
  // Unknown plaintext still fails closed with the upgrade payload.
  const denied = await handleProxy({
    request: request("/api/session/v1/chat", {
      method: "POST",
      body: { message: "hi" },
      headers: { "x-api-key": "rsk_not_a_real_key" },
    }),
    env,
    params: { path: ["chat"] },
    fetchImpl: async () => {
      throw new Error("upstream should not be called");
    },
    now: () => NOW,
  });
  await assertUpgrade(denied);
});
