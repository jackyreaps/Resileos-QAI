import assert from "node:assert/strict";
import { test } from "node:test";

import { handleAdminPage, isAdminEmail, publicApiAllowed } from "./_admin.js";
import { createSession, handleMe, handleProxy, memoryKv } from "./_auth.js";

const NOW = 1_700_000_000_000;
const ADMIN = "james@resileosai.fun";

function baseEnv(kv, extra = {}) {
  return {
    KEYS: kv,
    RESILEOS_SITE_URL: "https://resileosai.fun",
    RESILEOS_API_BASE_URL: "https://api.resileosai.fun/api/v1",
    SESSION_SECRET: "session-secret-value",
    KEY_SEAL_SECRET: "seal-secret-value-ok",
    RESILEOS_PROXY_SECRET: "proxy-secret-value",
    ADMIN_EMAILS: ADMIN,
    ...extra,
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

function upstreamSpy() {
  const calls = [];
  const fetchImpl = async (url) => {
    calls.push(url);
    return new Response("{}", { status: 200, headers: { "content-type": "application/json" } });
  };
  return { calls, fetchImpl };
}

async function proxy(env, method, path, { session, body, fetchImpl } = {}) {
  const parts = path.split("?")[0].split("/").filter(Boolean);
  return handleProxy({
    request: request("/api/session/v1/" + path, {
      method,
      body,
      cookie: session ? `resileos_session=${session.id}` : "",
      csrf: session ? session.csrf : "",
    }),
    env,
    params: { path: parts },
    fetchImpl,
    now: () => NOW,
  });
}

test("publicApiAllowed lets through only what chat and Studio use", () => {
  const allowed = [
    ["GET", "ready"], ["GET", "usage"], ["POST", "chat"], ["POST", "assist"], ["POST", "verify/lean"],
    ["GET", "files"], ["POST", "files"], ["GET", "files/0123456789abcdef0123456789abcdef"], ["DELETE", "files/0123456789abcdef0123456789abcdef"],
    ["GET", "conversations"], ["POST", "conversations"], ["GET", "conversations/abc123"], ["PUT", "conversations/abc123"],
    ["POST", "studio/forge/video"], ["POST", "studio/video"], ["POST", "generate/video"],
    ["GET", "studio/cinema"], ["POST", "studio/cinema"], ["GET", "studio/cinema/queue"],
    ["POST", "studio/variations"], ["POST", "studio/clip-from-picture"],
    ["GET", "aphrodite/anon/state"], ["HEAD", "ready"],
    ["GET", "state/export"], ["POST", "state/import"], ["GET", "state/telemetry"], ["POST", "state/logout"],
  ];
  for (const [method, path] of allowed) {
    assert.equal(publicApiAllowed(method, path.split("/")), true, `${method} ${path} should be public`);
  }
  const denied = [
    ["POST", "studio/graphify"], ["POST", "kin/cycle"], ["POST", "kin/separated_cycle"], ["GET", "kin/hades/list"],
    ["POST", "kin/hades/restore"], ["POST", "eat/preview"], ["POST", "council/query"], ["GET", "tools"],
    ["POST", "tools/residual_consistency"], ["GET", "hub/anon/ledger"], ["PUT", "hub/anon/ledger"], ["DELETE", "hub/anon/ledger"],
    ["POST", "perceive/language"], ["POST", "studio/stop"], ["POST", "studio/plan-test-debug"], ["GET", "studio/codecs"],
    ["POST", "aphrodite/anon/preference"], ["POST", "aphrodite/anon/reset"], ["DELETE", "conversations/abc123"],
    ["POST", "ready"], ["GET", "conversations/../tools"], ["POST", "studio/video/restore"],
    ["POST", "upload"], ["PUT", "files/abc"], ["GET", "factors/hub"], ["POST", "verify_manifold"], ["POST", "learn"], ["POST", "persona/promote"],
  ];
  for (const [method, path] of denied) {
    assert.equal(publicApiAllowed(method, path.split("/")), false, `${method} ${path} should be admin-only`);
  }
});

test("admin endpoints: 401 signed out, 403 for regular accounts, allowed for admins", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  const user = await createSession({ kv, env, email: "ada@example.com", now: NOW });
  const admin = await createSession({ kv, env, email: ADMIN, now: NOW });
  const paths = [
    ["POST", "studio/graphify", { source: "Alice works at Acme.", commit: true }],
    ["POST", "kin/cycle", { apply_policy: true, user_id: "anon" }],
    ["POST", "eat/preview", { claim: { subject: "a", relation: "b", obj: "c" } }],
    ["DELETE", "hub/anon/ledger?relation=prefers&obj=tea", undefined],
    ["GET", "tools", undefined],
  ];
  for (const [method, path, body] of paths) {
    const spy = upstreamSpy();
    const anon = await proxy(env, method, path, { body, fetchImpl: spy.fetchImpl });
    assert.equal(anon.status, 401, `${path} signed out`);
    const regular = await proxy(env, method, path, { session: user, body, fetchImpl: spy.fetchImpl });
    assert.equal(regular.status, 403, `${path} regular user`);
    assert.match((await regular.json()).detail, /admins/);
    assert.equal(spy.calls.length, 0, `${path} must not reach the API for non-admins`);
    const ok = await proxy(env, method, path, { session: admin, body, fetchImpl: spy.fetchImpl });
    assert.notEqual(ok.status, 401, `${path} admin`);
    assert.notEqual(ok.status, 403, `${path} admin`);
    assert.equal(spy.calls.length, 1, `${path} admin reaches the API`);
  }
});

test("public chat and Studio calls still work signed out and for regular accounts", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  const user = await createSession({ kv, env, email: "ada@example.com", now: NOW });
  for (const [method, path, body] of [
    ["POST", "chat", { message: "hi" }],
    ["POST", "studio/forge/video", { prompt: "a fox", stage: "draft" }],
    ["POST", "studio/video", { prompt: "waves", stage: "draft" }],
    ["GET", "ready", undefined],
  ]) {
    const spy = upstreamSpy();
    const anon = await proxy(env, method, path, { body, fetchImpl: spy.fetchImpl });
    assert.equal(anon.status, 200, `${path} signed out`);
    const signed = await proxy(env, method, path, { session: user, body, fetchImpl: spy.fetchImpl });
    assert.equal(signed.status, 200, `${path} regular user`);
    assert.equal(spy.calls.length, 2);
  }
});

test("no admin list means nobody is an admin", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv, { ADMIN_EMAILS: "" });
  assert.equal(isAdminEmail(ADMIN, env), false);
  const session = await createSession({ kv, env, email: ADMIN, now: NOW });
  const res = await proxy(env, "POST", "kin/cycle", { session, body: {}, fetchImpl: upstreamSpy().fetchImpl });
  assert.equal(res.status, 403);
});

test("/me says whether the account is an admin", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  const fetchImpl = async () => new Response("{}", { status: 200 });
  for (const [email, expected] of [[ADMIN, true], ["ada@example.com", false]]) {
    const session = await createSession({ kv, env, email, now: NOW });
    const res = await handleMe({ request: request("/api/session/me", { cookie: `resileos_session=${session.id}` }), env, now: () => NOW, fetchImpl });
    const body = await res.json();
    assert.equal(body.signed_in, true);
    assert.equal(body.admin, expected, email);
  }
  const anon = await handleMe({ request: request("/api/session/me"), env, now: () => NOW, fetchImpl });
  const body = await anon.json();
  assert.equal(body.signed_in, false);
  assert.notEqual(body.admin, true);
});

test("/admin pages: sign-in redirect, 403 for regular accounts, served to admins", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  const next = async () => new Response("<h1>admin</h1>", { status: 200, headers: { "content-type": "text/html" } });
  const anon = await handleAdminPage({ request: request("/admin/knowledge"), env, next, now: () => NOW });
  assert.equal(anon.status, 302);
  assert.equal(anon.headers.get("location"), "/login?next=%2Fadmin%2Fknowledge");
  const user = await createSession({ kv, env, email: "ada@example.com", now: NOW });
  const regular = await handleAdminPage({ request: request("/admin/knowledge", { cookie: `resileos_session=${user.id}` }), env, next, now: () => NOW });
  assert.equal(regular.status, 403);
  assert.match(await regular.text(), /Admins only/);
  const admin = await createSession({ kv, env, email: ADMIN, now: NOW });
  const ok = await handleAdminPage({ request: request("/admin/knowledge", { cookie: `resileos_session=${admin.id}` }), env, next, now: () => NOW });
  assert.equal(ok.status, 200);
  assert.equal(ok.headers.get("cache-control"), "no-store");
  assert.match(await ok.text(), /admin/);
});

test("proxy signs account and admin assertions the API checks (fixed vectors match Python)", async () => {
  const { accountHeaders, accountId } = await import("./_auth.js");
  assert.equal(await accountId("Ada@Example.com"), "16f55e06a07f262d5b737d3381588c82563d6cb0d600e2567b84d343646d5511");
  const plain = await accountHeaders("proxy-secret-value", {
    email: "ada@example.com", digests: ["a".repeat(64), "not-a-digest"], admin: false, method: "POST", path: "/kin/cycle", ts: 1700000000,
  });
  assert.equal(plain["X-Resileos-Account-Legacy"], "a".repeat(64));
  assert.equal(plain["X-Resileos-Account-Proof"], "0678addbfd80d9c157b3471189a7072a69567797e5256cb5397f2c2e3bf06672");
  assert.equal(plain["X-Resileos-Admin"], undefined);
  const admin = await accountHeaders("proxy-secret-value", {
    email: "ada@example.com", digests: [], admin: true, method: "post", path: "/kin/cycle", ts: 1700000000,
  });
  assert.equal(admin["X-Resileos-Admin-Proof"], "cecdab765758b67d05cb3e7263fbab0d09f93d8a9ff4461bdb123a5e2dc8af54");
});

test("the proxy forwards an admin assertion only for admins, and an account id for everyone signed in", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  const seen = [];
  const fetchImpl = async (url, init) => { seen.push(new Headers(init.headers)); return new Response("{}", { status: 200 }); };
  const user = await createSession({ kv, env, email: "ada@example.com", now: NOW });
  const admin = await createSession({ kv, env, email: ADMIN, now: NOW });
  await proxy(env, "POST", "chat", { session: user, body: { message: "hi" }, fetchImpl });
  await proxy(env, "POST", "kin/cycle", { session: admin, body: {}, fetchImpl });
  await proxy(env, "POST", "chat", { body: { message: "hi" }, fetchImpl });
  assert.match(seen[0].get("x-resileos-account"), /^[a-f0-9]{64}$/);
  assert.equal(seen[0].get("x-resileos-admin"), null);
  assert.match(seen[1].get("x-resileos-admin-proof"), /^[a-f0-9]{64}$/);
  assert.equal(seen[2].get("x-resileos-account"), null, "signed-out visitors carry no account");
});

test("rotating a key remembers the old digest so the API can move old records", async () => {
  const { createFreeKey, ensureAccount, rotateKey, loadAccount } = await import("./_auth.js");
  const kv = memoryKv();
  const env = baseEnv(kv);
  const account = await ensureAccount(kv, "ada@example.com", NOW);
  account.tier = "PRO_API";
  account.plan = "pro_api";
  await kv.put("account:ada@example.com", JSON.stringify(account));
  const minted = await createFreeKey({ kv, env, email: "ada@example.com", now: NOW });
  assert.equal(minted.ok, true);
  const user = await createSession({ kv, env, email: "ada@example.com", now: NOW });
  await proxy(env, "POST", "chat", { session: user, body: { message: "hi" }, fetchImpl: async () => new Response("{}") });
  const before = await loadAccount(kv, "ada@example.com");
  assert.ok(before.key_digest);
  const rotated = await rotateKey({ kv, env, email: "ada@example.com", now: NOW });
  assert.equal(rotated.ok, true);
  const after = await loadAccount(kv, "ada@example.com");
  assert.deepEqual(after.past_digests, [before.key_digest]);
});

test("chat stream passes through the proxy as a live stream, with resume and cancel", async () => {
  const kv = memoryKv();
  const env = baseEnv(kv);
  const session = await createSession({ kv, env, email: "ada@example.com", now: NOW });
  for (const [m, p] of [["POST", "chat/stream"], ["GET", "chat/stream/abc123"], ["POST", "chat/stream/abc123/cancel"]]) {
    assert.equal(publicApiAllowed(m, p.split("/")), true, p);
  }
  const seen = [];
  const enc = new TextEncoder();
  const fetchImpl = async (url, init) => {
    seen.push({ url, lastEvent: init.headers.get("last-event-id"), accept: init.headers.get("accept") });
    let sent = 0;
    const body = new ReadableStream({
      pull(controller) {
        sent += 1;
        if (sent === 1) controller.enqueue(enc.encode('id: 1\nevent: start\ndata: {"v":1,"type":"start","seq":1}\n\n'));
        else if (sent === 2) controller.enqueue(enc.encode('id: 2\nevent: done\ndata: {"v":1,"type":"done","seq":2}\n\n'));
        else controller.close();
      },
    });
    return new Response(body, { status: 200, headers: { "content-type": "text/event-stream", "x-stream-id": "abc123", "cache-control": "no-cache" } });
  };
  const res = await proxy(env, "POST", "chat/stream", { session, body: { message: "hi" }, fetchImpl });
  assert.equal(res.headers.get("content-type"), "text/event-stream");
  assert.equal(res.headers.get("x-stream-id"), "abc123");
  const reader = res.body.getReader();
  const first = new TextDecoder().decode((await reader.read()).value);
  assert.match(first, /"type":"start"/);  // the first part arrives before the stream ends
  const rest = new TextDecoder().decode((await reader.read()).value);
  assert.match(rest, /"type":"done"/);
  const resumeReq = new Request("https://resileosai.fun/api/session/v1/chat/stream/abc123?after=1", {
    headers: { origin: "https://resileosai.fun", cookie: `resileos_session=${session.id}`, "last-event-id": "1" },
  });
  await handleProxy({ request: resumeReq, env, params: { path: ["chat", "stream", "abc123"] }, fetchImpl, now: () => NOW });
  assert.equal(seen[1].lastEvent, "1");
  assert.match(seen[1].url, /\/chat\/stream\/abc123\?after=1$/);
  const bad = new Request("https://resileosai.fun/api/session/v1/chat/stream/abc123", {
    headers: { origin: "https://resileosai.fun", cookie: `resileos_session=${session.id}`, "last-event-id": "1; drop" },
  });
  await handleProxy({ request: bad, env, params: { path: ["chat", "stream", "abc123"] }, fetchImpl, now: () => NOW });
  assert.equal(seen[2].lastEvent, null);
  const cancel = await proxy(env, "POST", "chat/stream/abc123/cancel", { session, body: {}, fetchImpl: upstreamSpy().fetchImpl });
  assert.equal(cancel.status, 200);
});
