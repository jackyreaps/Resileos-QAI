// PR B: demo hub proxy, Export Demo .rslz, and public memory routes.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { createSession, handleProxy, memoryKv } from "./_auth.js";
import { publicApiAllowed } from "./_admin.js";

const NOW = 1_700_000_000_000;
const PUBLIC = new URL("../public/", import.meta.url);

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

function request(path, { method = "GET", body, cookie = "", csrf = "" } = {}) {
  const headers = { origin: "https://resileosai.fun" };
  if (cookie) headers.cookie = cookie;
  if (csrf) headers["x-csrf-token"] = csrf;
  const init = { method, headers };
  if (body !== undefined) {
    headers["content-type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  return new Request("https://resileosai.fun" + path, init);
}

test("demo and memory routes are public UI paths", () => {
  assert.equal(publicApiAllowed("GET", ["demo"]), true);
  assert.equal(publicApiAllowed("POST", ["demo", "ask"]), true);
  assert.equal(publicApiAllowed("GET", ["demo", "export"]), true);
  assert.equal(publicApiAllowed("GET", ["demo", "crawl"]), true);
  assert.equal(publicApiAllowed("POST", ["demo", "crawl"]), true);
  assert.equal(publicApiAllowed("GET", ["demo", "world-status"]), true);
  assert.equal(publicApiAllowed("POST", ["demo", "learn"]), false);
  assert.equal(publicApiAllowed("GET", ["memory"]), true);
  assert.equal(publicApiAllowed("POST", ["memory", "confirm"]), true);
  assert.equal(publicApiAllowed("PUT", ["memory"]), true);
  assert.equal(publicApiAllowed("DELETE", ["memory"]), true);
});

test("signed-out visitors can export the demo .rslz snapshot", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  let seen = null;
  const snapshot = JSON.stringify({ format: "rslz", portable_public: true });
  const res = await handleProxy({
    request: request("/api/session/v1/demo/export"),
    env,
    params: { path: ["demo", "export"] },
    fetchImpl: async (url, init) => {
      const headers = new Headers(init.headers);
      seen = {
        url,
        trial: headers.get("x-resileos-trial"),
        key: headers.get("x-api-key"),
      };
      return new Response(snapshot, {
        status: 200,
        headers: {
          "content-type": "application/json",
          "content-disposition": 'attachment; filename="demo.rslz"',
          "x-resileos-snapshot-format": "rslz",
        },
      });
    },
    now: () => NOW,
  });
  assert.equal(res.status, 200);
  assert.equal(seen.trial, "1");
  assert.equal(seen.key, null);
  assert.match(String(seen.url), /\/api\/v1\/demo\/export$/);
  assert.equal(res.headers.get("x-resileos-snapshot-format"), "rslz");
  const body = await res.json();
  assert.equal(body.portable_public, true);
});

test("signed-out demo ask uses trial headers and never a programmatic key", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  let seen = null;
  const res = await handleProxy({
    request: request("/api/session/v1/demo/ask", {
      method: "POST",
      body: { message: "Where is the company Alice works at located?" },
    }),
    env,
    params: { path: ["demo", "ask"] },
    fetchImpl: async (url, init) => {
      const headers = new Headers(init.headers);
      seen = { url, trial: headers.get("x-resileos-trial"), key: headers.get("x-api-key") };
      return new Response(JSON.stringify({ status: "ACCEPTED", read_only: true }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    },
    now: () => NOW,
  });
  assert.equal(res.status, 200);
  assert.equal(seen.trial, "1");
  assert.equal(seen.key, null);
});

test("chat page wires starter chips, demo export, and command palette", () => {
  const html = readFileSync(new URL("chat.html", PUBLIC), "utf8");
  const js = readFileSync(new URL("assets/chat-demo.js", PUBLIC), "utf8");
  assert.match(html, /starter-chip/);
  assert.match(html, /Export Demo \.rslz/);
  assert.match(html, /Export Memory \(\.rslz\)/);
  assert.match(html, /Load Memory/);
  assert.match(html, /id="cmdk"/);
  assert.match(js, /\/demo\/export/);
  assert.match(js, /metaKey \|\| event\.ctrlKey/);
  assert.match(js, /\+ Learned \(Verified\)/);
});

test("chat drop reads text and PDF locally and asks signed-out visitors to sign in for .rslz", () => {
  const html = readFileSync(new URL("chat.html", PUBLIC), "utf8");
  const media = readFileSync(new URL("assets/media.js", PUBLIC), "utf8");
  assert.match(html, /chat-column/);
  assert.match(html, /addFiles\(e\.dataTransfer\.files\)/);
  assert.match(html, /Sign in to load a \.rslz memory file/);
  assert.match(html, /if \(!sessionState\.signed_in\)/);
  assert.match(media, /extractPdfText/);
  assert.match(media, /\.pdf/);
  assert.match(media, /larger than 10 MB/);
  assert.doesNotMatch(html, /learn\(/);
});

test("signed-in memory confirm stays on the session proxy", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  const session = await createSession({ kv, env, email: "ada@example.com", now: NOW });
  let seen = null;
  const res = await handleProxy({
    request: request("/api/session/v1/memory/confirm", {
      method: "POST",
      cookie: `resileos_session=${session.id}`,
      csrf: session.csrf,
      body: { hub_id: "anon", relation: "note", obj: "tea" },
    }),
    env,
    params: { path: ["memory", "confirm"] },
    fetchImpl: async (url, init) => {
      seen = { url, account: new Headers(init.headers).get("x-resileos-account") };
      return new Response(JSON.stringify({ wrote: true }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    },
    now: () => NOW,
  });
  assert.equal(res.status, 200, await res.clone().text());
  assert.ok(seen.account);
  assert.match(String(seen.url), /\/api\/v1\/memory\/confirm$/);
});
