// Workspace allowlist: signed-out visitors can load starter templates.
import assert from "node:assert/strict";
import { test } from "node:test";

import { publicApiAllowed } from "./_admin.js";
import { handleProxy, memoryKv } from "./_auth.js";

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

function request(path, { method = "GET", body } = {}) {
  const headers = { origin: "https://resileosai.fun" };
  const init = { method, headers };
  if (body !== undefined) {
    headers["content-type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  return new Request("https://resileosai.fun" + path, init);
}

test("demo template routes are public read-only UI paths", () => {
  assert.equal(publicApiAllowed("GET", ["demo", "templates"]), true);
  assert.equal(publicApiAllowed("GET", ["demo", "templates", "codebase-auditor"]), true);
  assert.equal(publicApiAllowed("GET", ["demo", "templates", "codebase-auditor", "export"]), true);
  assert.equal(publicApiAllowed("GET", ["demo", "templates", "world-bible", "consolidation"]), true);
  assert.equal(publicApiAllowed("POST", ["demo", "templates", "research-citation", "ask"]), true);
  assert.equal(publicApiAllowed("POST", ["demo", "templates", "contract-timeline", "fork"]), true);
  assert.equal(publicApiAllowed("POST", ["demo", "learn"]), false);
  assert.equal(publicApiAllowed("GET", ["demo", "templates", "../tools"]), false);
});

test("signed-out visitors can list starter templates through the session proxy", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  let seen = null;
  const res = await handleProxy({
    request: request("/api/session/v1/demo/templates"),
    env,
    params: { path: ["demo", "templates"] },
    fetchImpl: async (url, init) => {
      const headers = new Headers(init.headers);
      seen = {
        url,
        trial: headers.get("x-resileos-trial"),
        key: headers.get("x-api-key"),
      };
      return new Response(JSON.stringify({ count: 4, read_only: true, templates: [] }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    },
    now: () => NOW,
  });
  assert.equal(res.status, 200);
  assert.equal(seen.trial, "1");
  assert.equal(seen.key, null);
  assert.match(String(seen.url), /\/api\/v1\/demo\/templates$/);
});
