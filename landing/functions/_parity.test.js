// PR A: .rslz proxy pass-through, free-key removal, and session-only UI identity.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { createSession, handleLogout, handleMe, handleProxy, memoryKv } from "./_auth.js";
import { publicApiAllowed } from "./_admin.js";

const NOW = 1_700_000_000_000;
const PUBLIC = new URL("../public/", import.meta.url);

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

function request(path, { method = "GET", body, raw, contentType, cookie = "", csrf = "" } = {}) {
  const headers = { origin: "https://resileosai.fun" };
  if (cookie) headers.cookie = cookie;
  if (csrf) headers["x-csrf-token"] = csrf;
  const init = { method, headers };
  if (body !== undefined) {
    headers["content-type"] = "application/json";
    init.body = JSON.stringify(body);
  } else if (raw !== undefined) {
    headers["content-type"] = contentType || "application/json";
    init.body = raw;
  }
  return new Request("https://resileosai.fun" + path, init);
}

async function setup() {
  const kv = memoryKv();
  const env = baseEnv(kv);
  const session = await createSession({ kv, env, email: "ada@example.com", now: NOW });
  return { kv, env, session };
}

test("state export/import/telemetry are public UI routes", () => {
  assert.equal(publicApiAllowed("GET", ["state", "export"]), true);
  assert.equal(publicApiAllowed("POST", ["state", "import"]), true);
  assert.equal(publicApiAllowed("GET", ["state", "telemetry"]), true);
  assert.equal(publicApiAllowed("POST", ["state", "seed"]), false);
});

test("signed-in FREE session proxies .rslz export without an API key", async () => {
  const { env, session } = await setup();
  let seen = null;
  const snapshot = JSON.stringify({ format: "rslz", payload: { steps: 1 } });
  const res = await handleProxy({
    request: request("/api/session/v1/state/export", {
      cookie: `resileos_session=${session.id}`,
    }),
    env,
    params: { path: ["state", "export"] },
    fetchImpl: async (url, init) => {
      const headers = new Headers(init.headers);
      seen = {
        url,
        key: headers.get("x-api-key"),
        account: headers.get("x-resileos-account"),
        trial: headers.get("x-resileos-trial"),
      };
      return new Response(snapshot, {
        status: 200,
        headers: {
          "content-type": "application/json",
          "content-disposition": 'attachment; filename="state.rslz"',
          "x-resileos-snapshot-format": "rslz",
        },
      });
    },
    now: () => NOW,
  });
  assert.equal(res.status, 200, await res.clone().text());
  assert.equal(seen.url, "https://api.resileosai.fun/api/v1/state/export");
  assert.equal(seen.key, null);
  assert.equal(seen.trial, null);
  assert.match(seen.account, /^[0-9a-f]{64}$/);
  assert.equal(res.headers.get("content-disposition"), 'attachment; filename="state.rslz"');
  assert.equal(res.headers.get("x-resileos-snapshot-format"), "rslz");
  assert.equal(await res.text(), snapshot);
});

test("signed-in session proxies .rslz import JSON and telemetry", async () => {
  const { env, session } = await setup();
  const calls = [];
  const fetchImpl = async (url, init) => {
    calls.push({ url, method: init.method, key: new Headers(init.headers).get("x-api-key"), body: init.body ? await new Response(init.body).text() : "" });
    return new Response(JSON.stringify({ status: "imported", format: "rslz", remaining_quota: { state_steps: 499 } }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  };
  const imported = await handleProxy({
    request: request("/api/session/v1/state/import", {
      method: "POST",
      raw: '{"format":"rslz"}',
      cookie: `resileos_session=${session.id}`,
      csrf: session.csrf,
    }),
    env,
    params: { path: ["state", "import"] },
    fetchImpl,
    now: () => NOW,
  });
  assert.equal(imported.status, 200, await imported.clone().text());
  assert.equal(calls[0].url, "https://api.resileosai.fun/api/v1/state/import");
  assert.equal(calls[0].key, null);
  assert.equal(calls[0].body, '{"format":"rslz"}');

  const telemetry = await handleProxy({
    request: request("/api/session/v1/state/telemetry", {
      cookie: `resileos_session=${session.id}`,
    }),
    env,
    params: { path: ["state", "telemetry"] },
    fetchImpl,
    now: () => NOW,
  });
  assert.equal(telemetry.status, 200);
  assert.equal((await telemetry.json()).remaining_quota.state_steps, 499);
});

test("signed-out .rslz export asks the visitor to sign in", async () => {
  const { env } = await setup();
  const res = await handleProxy({
    request: request("/api/session/v1/state/export"),
    env,
    params: { path: ["state", "export"] },
    fetchImpl: async () => {
      throw new Error("upstream should not be called");
    },
    now: () => NOW,
  });
  assert.equal(res.status, 401);
  assert.match((await res.json()).detail, /Sign in to save or restore your memory/);
});

test("proxy turns a backend outage into a human-readable 503", async () => {
  const { env, session } = await setup();
  const res = await handleProxy({
    request: request("/api/session/v1/assist", {
      method: "POST",
      body: { message: "hi" },
      cookie: `resileos_session=${session.id}`,
      csrf: session.csrf,
    }),
    env,
    params: { path: ["assist"] },
    fetchImpl: async () => {
      throw new Error("connect failed");
    },
    now: () => NOW,
  });
  assert.equal(res.status, 503);
  assert.equal((await res.json()).detail, "The backend is temporarily unavailable. Try again in a moment.");
});

test("FREE account page and chat never mint or send a free X-API-Key", async () => {
  const chat = readFileSync(new URL("chat.html", PUBLIC), "utf8");
  const account = readFileSync(new URL("account.html", PUBLIC), "utf8");
  assert.equal(chat.includes("X-API-Key"), false);
  assert.equal(account.includes("Create free key"), false);
  assert.equal(account.includes("/api/free-key"), false);
  const { env, session } = await setup();
  const me = await handleMe({
    request: request("/api/session/me", { cookie: `resileos_session=${session.id}` }),
    env,
    now: () => NOW,
    fetchImpl: async (_url, init) => {
      const headers = new Headers(init.headers);
      assert.equal(headers.get("x-api-key"), null);
      assert.match(headers.get("x-resileos-account"), /^[0-9a-f]{64}$/);
      return new Response(JSON.stringify({ count: 2, quota: 5000, tier: "FREE" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    },
  });
  const body = await me.json();
  assert.equal(body.api_access, false);
  assert.equal(body.count, 2);
});

test("logout asks the API to evict FREE session state", async () => {
  const { env, session } = await setup();
  const calls = [];
  const res = await handleLogout({
    request: request("/api/session/logout", {
      method: "POST",
      cookie: `resileos_session=${session.id}`,
      csrf: session.csrf,
    }),
    env,
    now: () => NOW,
    fetchImpl: async (url, init) => {
      calls.push({ url, method: init.method, account: new Headers(init.headers).get("x-resileos-account") });
      return new Response(JSON.stringify({ status: "logged_out", evicted: true }), { status: 200 });
    },
  });
  assert.equal(res.status, 200);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "https://api.resileosai.fun/api/v1/state/logout");
  assert.equal(calls[0].method, "POST");
  assert.match(calls[0].account, /^[0-9a-f]{64}$/);
});

test("chat UI names trial, quota, auth, and backend failures", () => {
  const html = readFileSync(new URL("chat.html", PUBLIC), "utf8");
  for (const needle of [
    "Daily trial limit reached. Sign in to continue, or sign in to save your .rslz memory.",
    "This period's memory-step budget is used up.",
    "This period's extra reasoning budget is used up.",
    "Sign in required.",
    "The backend is temporarily unavailable. Try again in a moment.",
    "/state/export",
    "/state/import",
  ]) {
    assert.equal(html.includes(needle), true, needle);
  }
});
