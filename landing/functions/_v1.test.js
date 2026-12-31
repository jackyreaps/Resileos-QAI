import assert from "node:assert/strict";
import { test } from "node:test";

import { memoryKv } from "./_auth.js";
import { handleV1Proxy, v1Path } from "./_v1.js";

const NOW = 1_700_000_000_000;

function env() {
  return {
    KEYS: memoryKv(),
    RESILEOS_API_BASE_URL: "https://api.resileosai.fun/api/v1",
    RESILEOS_PROXY_SECRET: "proxy-secret-value",
    RESILEOS_SITE_URL: "https://resileosai.fun",
  };
}

test("v1Path accepts spectral and reliability prefixes", () => {
  assert.equal(v1Path("spectral", ["status"]), "/api/v1/spectral/status");
  assert.equal(v1Path("spectral", ["crawl", "step"]), "/api/v1/spectral/crawl/step");
  assert.equal(v1Path("compute", ["status"]), "/api/v1/compute/status");
  assert.equal(v1Path("guard", ["report"]), "/api/v1/guard/report");
  assert.equal(v1Path("tuner", ["status"]), "/api/v1/tuner/status");
  assert.equal(v1Path("session", ["v1"]), null);
  assert.equal(v1Path("spectral", ["../admin"]), null);
});

test("anonymous spectral GET stamps trial headers and forwards to the API origin", async () => {
  const calls = [];
  const request = new Request("https://resileosai.fun/api/v1/spectral/status", { method: "GET" });
  const response = await handleV1Proxy({
    request,
    env: env(),
    prefix: "spectral",
    parts: ["status"],
    now: () => NOW,
    fetchImpl: async (url, init) => {
      calls.push({ url: String(url), headers: init.headers });
      return new Response(JSON.stringify({ ok: true, service: "spectral" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    },
  });
  assert.equal(response.status, 200);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "https://api.resileosai.fun/api/v1/spectral/status");
  assert.equal(calls[0].headers.get("X-Resileos-Trial"), "1");
  assert.deepEqual(await response.json(), { ok: true, service: "spectral" });
});
