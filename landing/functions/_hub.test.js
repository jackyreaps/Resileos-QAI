import assert from "node:assert/strict";
import { test } from "node:test";

import { memoryKv } from "./_auth.js";
import { apiOrigin, handleHubProxy, hubPath } from "./_hub.js";

const NOW = 1_700_000_000_000;

function env() {
  return {
    KEYS: memoryKv(),
    RESILEOS_API_BASE_URL: "https://api.resileosai.fun/api/v1",
    RESILEOS_PROXY_SECRET: "proxy-secret-value",
    RESILEOS_SITE_URL: "https://resileosai.fun",
  };
}

test("hubPath accepts the app-layer prefixes and rejects traversal", () => {
  assert.equal(hubPath("souls", []), "/api/souls");
  assert.equal(hubPath("chiron", ["forge"]), "/api/chiron/forge");
  assert.equal(hubPath("hub", ["updates"]), "/api/hub/updates");
  assert.equal(hubPath("social", ["moniker"]), "/api/social/moniker");
  assert.equal(hubPath("worlds", ["directory"]), "/api/worlds/directory");
  assert.equal(hubPath("worlds", ["abcd1234", "fork"]), "/api/worlds/abcd1234/fork");
  assert.equal(hubPath("improve", ["queue"]), "/api/improve/queue");
  assert.equal(hubPath("telemetry", ["error"]), "/api/telemetry/error");
  assert.equal(hubPath("social", ["feed"]), "/api/social/feed");
  assert.equal(hubPath("social", ["consensus", "0170639e3010ea9b"]), "/api/social/consensus/0170639e3010ea9b");
  assert.equal(hubPath("social", ["hub", "residual"]), "/api/social/hub/residual");
  assert.equal(hubPath("session", ["v1"]), null);
  assert.equal(hubPath("souls", ["../admin"]), null);
  assert.equal(hubPath("social", ["../admin"]), null);
});

test("apiOrigin strips the /api/v1 suffix", () => {
  assert.equal(apiOrigin({ RESILEOS_API_BASE_URL: "https://api.resileosai.fun/api/v1" }), "https://api.resileosai.fun");
});

test("anonymous hub GET stamps trial headers and forwards to the API origin", async () => {
  const calls = [];
  const request = new Request("https://resileosai.fun/api/souls", { method: "GET" });
  const response = await handleHubProxy({
    request,
    env: env(),
    prefix: "souls",
    parts: [],
    now: () => NOW,
    fetchImpl: async (url, init) => {
      calls.push({ url: String(url), headers: init.headers });
      return new Response(JSON.stringify({ souls: [] }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    },
  });
  assert.equal(response.status, 200);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "https://api.resileosai.fun/api/souls");
  assert.equal(calls[0].headers.get("X-Resileos-Trial"), "1");
  assert.deepEqual(await response.json(), { souls: [] });
});

test("anonymous social GET stamps trial headers and forwards Commons routes", async () => {
  const calls = [];
  const request = new Request("https://resileosai.fun/api/social/feed?hub_id=studio", { method: "GET" });
  const response = await handleHubProxy({
    request,
    env: env(),
    prefix: "social",
    parts: ["feed"],
    now: () => NOW,
    fetchImpl: async (url, init) => {
      calls.push({ url: String(url), headers: init.headers });
      return new Response(JSON.stringify({ hub_id: "studio", posts: [] }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    },
  });
  assert.equal(response.status, 200);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "https://api.resileosai.fun/api/social/feed?hub_id=studio");
  assert.equal(calls[0].headers.get("X-Resileos-Trial"), "1");
  assert.deepEqual(await response.json(), { hub_id: "studio", posts: [] });
});
