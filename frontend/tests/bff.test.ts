import assert from "node:assert/strict";
import { createHmac, createHash } from "node:crypto";
import { test } from "node:test";

import { publicApiAllowed } from "../src/lib/bff/allowlist";
import { hmacHex, pythonApiBase, pythonApiOrigin, trialHeaders } from "../src/lib/bff/hmac";
import { proxyHubApi } from "../src/lib/bff/hub";
import { handleProofRequest, signProofReceipt, verifyProofReceipt } from "../src/lib/bff/proof";
import { handleSessionProxy } from "../src/lib/bff/proxy";

const SECRET = "proxy-secret-value";
const NOW = 1_700_000_000_000;

function canon(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(canon);
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    Object.keys(value as Record<string, unknown>)
      .sort()
      .forEach((key) => {
        out[key] = canon((value as Record<string, unknown>)[key]);
      });
    return out;
  }
  return value;
}

function signReceipt(receipt: Record<string, unknown>, secret: string) {
  const body = JSON.stringify({
    checkpoint_hash: String(receipt.checkpoint_hash || "").toLowerCase(),
    format: receipt.format || "resileos.proof.v1",
    hops: ((receipt.hops as unknown[]) || []).map(canon),
    hub_scope: receipt.hub_scope || "",
    query: receipt.query || "",
    status: receipt.status || "",
    timestamp: Number(receipt.timestamp || 0),
  });
  const key = createHash("sha256").update(secret).digest();
  return createHmac("sha256", key).update(body).digest("hex");
}

test("public allowlist matches landing chat and demo routes", () => {
  assert.equal(publicApiAllowed("GET", ["demo", "world-status"]), true);
  assert.equal(publicApiAllowed("GET", ["demo", "templates"]), true);
  assert.equal(publicApiAllowed("POST", ["chat", "stream"]), true);
  assert.equal(publicApiAllowed("POST", ["memory", "resolve"]), true);
  assert.equal(publicApiAllowed("POST", ["proof", "share"]), true);
  assert.equal(publicApiAllowed("GET", ["hub", "anon", "ledger"]), false);
  assert.equal(publicApiAllowed("POST", ["kin", "cycle"]), false);
  assert.equal(publicApiAllowed("POST", ["learn"]), false);
});

test("trial HMAC headers bind client IP and timestamp", async () => {
  const headers = await trialHeaders(SECRET, "203.0.113.9", 1700000000);
  assert.equal(headers["X-Resileos-Trial"], "1");
  assert.equal(headers["X-Resileos-Client-Ip"], "203.0.113.9");
  assert.equal(headers["X-Resileos-Trial-Ts"], "1700000000");
  const expected = await hmacHex(SECRET, "203.0.113.9\n1700000000");
  assert.equal(headers["X-Resileos-Trial-Proof"], expected);
});

test("session proxy stamps trial headers and streams SSE", async () => {
  const seen: { url: string; trial: string | null; proof: string | null; ip: string | null }[] = [];
  const res = await handleSessionProxy({
    request: new Request("https://preview.example/api/session/v1/chat/stream", {
      method: "POST",
      headers: {
        "content-type": "application/json",
        "cf-connecting-ip": "198.51.100.20",
        accept: "text/event-stream",
      },
      body: JSON.stringify({ message: "hello" }),
    }),
    parts: ["chat", "stream"],
    env: { RESILEOS_PROXY_SECRET: SECRET, PYTHON_API_URL: "http://127.0.0.1:8000" },
    now: () => NOW,
    fetchImpl: async (url, init) => {
      const headers = new Headers(init?.headers);
      assert.ok(init?.body);
      seen.push({
        url: String(url),
        trial: headers.get("x-resileos-trial"),
        proof: headers.get("x-resileos-trial-proof"),
        ip: headers.get("x-resileos-client-ip"),
      });
      return new Response("event: done\ndata: {}\n\n", {
        status: 200,
        headers: { "content-type": "text/event-stream" },
      });
    },
  });
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("content-type"), "text/event-stream");
  assert.equal(seen.length, 1);
  assert.equal(seen[0].trial, "1");
  assert.equal(seen[0].ip, "198.51.100.20");
  assert.match(String(seen[0].url), /\/api\/v1\/chat\/stream$/);
  const expected = await hmacHex(SECRET, `198.51.100.20\n${Math.floor(NOW / 1000)}`);
  assert.equal(seen[0].proof, expected);
});

test("session proxy rejects admin-only paths for signed-out callers", async () => {
  const res = await handleSessionProxy({
    request: new Request("https://preview.example/api/session/v1/kin/cycle", { method: "POST" }),
    parts: ["kin", "cycle"],
    env: { RESILEOS_PROXY_SECRET: SECRET, PYTHON_API_URL: "http://127.0.0.1:8000" },
    fetchImpl: async () => {
      throw new Error("must not reach upstream");
    },
  });
  assert.equal(res.status, 401);
});

test("proof verify accepts a signed receipt and rejects tampering", async () => {
  const env = { RESILEOS_PROXY_SECRET: SECRET };
  const receipt: Record<string, unknown> = {
    format: "resileos.proof.v1",
    query: "What is the capital of France?",
    hops: [{ hop: 1, subject: "world:france", relation: "capital", obj: "world:paris", status: "CONFLICT" }],
    checkpoint_hash: "a".repeat(64),
    timestamp: 1700000000,
    hub_scope: "world:demo",
    status: "CONFLICT",
  };
  receipt.signature = signReceipt(receipt, SECRET);
  const ok = await verifyProofReceipt(receipt, env);
  assert.equal(ok.valid, true);

  const tampered = { ...receipt, query: "changed" };
  const bad = await verifyProofReceipt(tampered, env);
  assert.equal(bad.valid, false);
  assert.equal(bad.reason, "tampered");

  const localSig = await signProofReceipt(receipt, env);
  assert.equal(localSig, receipt.signature);
});

test("proof page rejects raw hash lookup", async () => {
  const env = { RESILEOS_PROXY_SECRET: SECRET };
  const hashed = await handleProofRequest({
    request: new Request("https://preview.example/api/proof?hash=" + "a".repeat(64)),
    env,
  });
  assert.equal(hashed.status, 400);
  const body = (await hashed.json()) as { error: string };
  assert.equal(body.error, "hash_lookup_forbidden");

  const posted = await handleProofRequest({
    request: new Request("https://preview.example/api/proof", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ hash: "a".repeat(64) }),
    }),
    env,
  });
  assert.equal(posted.status, 400);
});

test("python API base maps the public site to the FastAPI host", () => {
  assert.equal(pythonApiBase({ PYTHON_API_URL: "https://resileosai.fun" }), "https://api.resileosai.fun/api/v1");
  assert.equal(pythonApiBase({ PYTHON_API_URL: "http://127.0.0.1:8000" }), "http://127.0.0.1:8000/api/v1");
  assert.equal(pythonApiOrigin({ PYTHON_API_URL: "http://127.0.0.1:8000" }), "http://127.0.0.1:8000");
});

test("hub updates BFF forwards the backend payload without inventing counts", async () => {
  const res = await proxyHubApi({
    request: new Request("https://preview.example/api/hub/updates?hub_id=anon"),
    path: "/api/hub/updates",
    env: { PYTHON_API_URL: "http://127.0.0.1:8000" },
    fetchImpl: async (url) => {
      assert.equal(String(url), "http://127.0.0.1:8000/api/hub/updates?hub_id=anon");
      return new Response(JSON.stringify({ kept_renders: 4, consolidations: [{ template_id: "world-bible", triple_count: 3, derived_count: 1 }] }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    },
  });
  assert.equal(res.status, 200);
  const body = (await res.json()) as { kept_renders: number; consolidations: Array<{ triple_count: number }> };
  assert.equal(body.kept_renders, 4);
  assert.equal(body.consolidations[0].triple_count, 3);
});
