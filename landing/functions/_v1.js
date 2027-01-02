/** Proxy selected Docker-hosted /api/v1 routes that the Next.js static
 * export cannot serve. Session /api/session/v1 stays the chat allowlist.
 * This door exists so /api/v1/spectral/* (and the reliability surfaces)
 * stop 404ing on the live Pages site.
 */
import { apiBase, clientIp, detail } from "./_lib.js";
import {
  csrfOk,
  openSeal,
  originAllowed,
  readSession,
  trialHeaders,
  accountHeaders,
} from "./_auth.js";
import { isAdminEmail } from "./_admin.js";
import { accountApiAllowed } from "./_tiers.js";

const V1_PREFIXES = new Set(["spectral", "compute", "guard", "tuner"]);
const SEGMENT = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/;
const PASS_HEADERS = [
  "content-type",
  "content-disposition",
  "cache-control",
  "x-content-type-options",
  "x-usage-count",
  "x-usage-quota",
  "x-ratelimit-remaining",
  "x-trial-remaining",
  "retry-after",
];

export function v1Path(prefix, parts) {
  const head = String(prefix || "");
  if (!V1_PREFIXES.has(head)) return null;
  const rest = Array.isArray(parts) ? parts.map(String) : [];
  if (rest.some((part) => !part || part === "." || part === ".." || part.includes("\\") || part.includes(":") || !SEGMENT.test(part))) {
    return null;
  }
  return `/${["api", "v1", head, ...rest].join("/")}`;
}

function momentOf(now) {
  return typeof now === "function" ? now() : Date.now();
}

export async function handleV1Proxy({ request, env, prefix, parts, fetchImpl, now }) {
  const method = request.method.toUpperCase();
  if (method === "OPTIONS") return new Response(null, { status: 204 });
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && !originAllowed(request, env)) {
    return detail("Cross-site request blocked.", 403);
  }
  const path = v1Path(prefix, parts);
  if (!path) return detail("Unknown API path.", 404);

  const kv = env && env.KEYS;
  const clock = momentOf(now);
  const session = kv ? await readSession({ kv, env, request, now: clock }) : null;
  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  headers.set("accept", request.headers.get("accept") || "application/json");

  const secret = String((env && env.RESILEOS_PROXY_SECRET) || "").trim();
  if (session) {
    if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && !csrfOk(request, session.record)) {
      return detail("This page is out of date. Refresh it and try again.", 403);
    }
    const sendProgrammaticKey = Boolean(session.account.key_digest) && accountApiAllowed(session.account);
    if (sendProgrammaticKey) {
      try {
        headers.set("X-API-Key", await openSeal(await kv.get(`seal:${session.account.key_digest}`), env.KEY_SEAL_SECRET));
      } catch {
        return detail("Key is unavailable.", 503);
      }
    } else if (secret.length < 16) {
      return detail("Sign in to continue.", 401);
    }
    if (secret.length >= 16) {
      const stamped = await accountHeaders(secret, {
        email: session.email,
        digests: [session.account.key_digest, ...(session.account.past_digests || [])].filter(Boolean),
        admin: isAdminEmail(session.email, env),
        method,
        path,
        ts: Math.floor(clock / 1000),
        account: session.account,
        env,
      });
      for (const [name, value] of Object.entries(stamped)) headers.set(name, value);
    }
  } else {
    if (secret.length < 16) return detail("Sign in to continue.", 401);
    const stamped = await trialHeaders(secret, clientIp(request), Math.floor(clock / 1000));
    for (const [name, value] of Object.entries(stamped)) headers.set(name, value);
  }

  const url = new URL(request.url);
  const origin = apiBase(env).replace(/\/$/, "").replace(/\/api\/v1$/i, "");
  const target = `${origin}${path}${url.search}`;
  const fetchFn = fetchImpl || fetch;
  const init = { method, headers };
  if (method !== "GET" && method !== "HEAD") init.body = request.body;
  let upstream;
  try {
    upstream = await fetchFn(target, init);
  } catch {
    return detail("The backend is temporarily unavailable. Try again in a moment.", 503);
  }
  const out = new Headers();
  for (const name of PASS_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) out.set(name, value);
  }
  return new Response(upstream.body, { status: upstream.status, headers: out });
}
