import assert from "node:assert/strict";
import { test } from "node:test";

import { publicApiAllowed } from "./_admin.js";
import { handleProxy, memoryKv } from "./_auth.js";
import { handleProofRequest, verifyProofReceipt } from "./_proof.js";
import { createHmac, createHash } from "node:crypto";

const NOW = 1_700_000_000_000;

function baseEnv(kv) {
  return {
    KEYS: kv,
    RESILEOS_SITE_URL: "https://resileosai.fun",
    RESILEOS_API_BASE_URL: "https://api.resileosai.fun/api/v1",
    SESSION_SECRET: "session-secret-value",
    KEY_SEAL_SECRET: "seal-secret-value-ok",
    RESILEOS_PROXY_SECRET: "proxy-secret-value",
  };
}

function canon(value) {
  if (Array.isArray(value)) return value.map(canon);
  if (value && typeof value === "object") {
    const out = {};
    Object.keys(value).sort().forEach((key) => {
      out[key] = canon(value[key]);
    });
    return out;
  }
  return value;
}

function signReceipt(receipt, secret) {
  const body = JSON.stringify({
    checkpoint_hash: String(receipt.checkpoint_hash || "").toLowerCase(),
    format: receipt.format || "resileos.proof.v1",
    hops: (receipt.hops || []).map(canon),
    hub_scope: receipt.hub_scope || "",
    query: receipt.query || "",
    status: receipt.status || "",
    timestamp: Number(receipt.timestamp || 0),
  });
  const key = createHash("sha256").update(secret).digest();
  return createHmac("sha256", key).update(body).digest("hex");
}

test("frontier proof and conflict routes are public UI paths", () => {
  assert.equal(publicApiAllowed("POST", ["memory", "resolve"]), true);
  assert.equal(publicApiAllowed("GET", ["demo", "timeline"]), true);
  assert.equal(publicApiAllowed("GET", ["demo", "prefix"]), true);
  assert.equal(publicApiAllowed("GET", ["state", "timeline"]), true);
  assert.equal(publicApiAllowed("POST", ["state", "fork"]), true);
  assert.equal(publicApiAllowed("POST", ["proof", "share"]), true);
  assert.equal(publicApiAllowed("POST", ["proof", "verify"]), true);
  assert.equal(publicApiAllowed("GET", ["proof", "verify"]), false);
  assert.equal(publicApiAllowed("GET", ["hub", "anon", "ledger"]), false);
});

test("proof verify accepts a signed receipt and rejects tampering", async () => {
  const env = baseEnv(memoryKv());
  const receipt = {
    format: "resileos.proof.v1",
    query: "What is the capital of France?",
    hops: [{ hop: 1, subject: "world:france", relation: "capital", obj: "world:paris", status: "CONFLICT", provenance: "LEARNED_STRUCTURAL", source: "world:demo" }],
    checkpoint_hash: "a".repeat(64),
    timestamp: 1700000000,
    hub_scope: "world:demo",
    status: "CONFLICT",
  };
  receipt.signature = signReceipt(receipt, env.RESILEOS_PROXY_SECRET);
  const ok = await verifyProofReceipt(receipt, env);
  assert.equal(ok.valid, true);

  const tampered = { ...receipt, query: "changed" };
  const bad = await verifyProofReceipt(tampered, env);
  assert.equal(bad.valid, false);
  assert.equal(bad.reason, "tampered");
});

test("proof page rejects raw hash lookup", async () => {
  const env = baseEnv(memoryKv());
  const hashed = await handleProofRequest({
    request: new Request("https://resileosai.fun/api/proof?hash=" + "a".repeat(64)),
    env,
  });
  assert.equal(hashed.status, 400);
  const body = await hashed.json();
  assert.equal(body.error, "hash_lookup_forbidden");

  const posted = await handleProofRequest({
    request: new Request("https://resileosai.fun/api/proof", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ hash: "a".repeat(64) }),
    }),
    env,
  });
  assert.equal(posted.status, 400);
});

test("signed-out conflict resolve and proof share stay on the session proxy", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  let seen = null;
  const res = await handleProxy({
    request: new Request("https://resileosai.fun/api/session/v1/proof/share", {
      method: "POST",
      headers: { origin: "https://resileosai.fun", "content-type": "application/json" },
      body: JSON.stringify({ share: true, query: "What is the capital of France?" }),
    }),
    env,
    params: { path: ["proof", "share"] },
    fetchImpl: async (url, init) => {
      seen = { url, trial: new Headers(init.headers).get("x-resileos-trial") };
      return new Response(JSON.stringify({ ok: true, receipt: { signature: "ab" } }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    },
    now: () => NOW,
  });
  assert.equal(res.status, 200);
  assert.equal(seen.trial, "1");
  assert.match(String(seen.url), /\/api\/v1\/proof\/share$/);
});
