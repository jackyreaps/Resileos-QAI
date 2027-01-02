/** Proxy the Next.js app-layer routes (/api/souls, /api/chiron, …) to the
 * Docker-hosted FastAPI origin. These paths sit beside /api/v1, so they
 * cannot go through the session v1 catch-all.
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

const HUB_PREFIXES = new Set(["souls", "chiron", "guilds", "agents", "sectors", "hub", "worlds", "social", "improve", "telemetry"]);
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

export function apiOrigin(env) {
  return apiBase(env).replace(/\/$/, "").replace(/\/api\/v1$/i, "");
}

export function hubPath(prefix, parts) {
  const head = String(prefix || "");
  if (!HUB_PREFIXES.has(head)) return null;
  const rest = Array.isArray(parts) ? parts.map(String) : [];
  if (rest.some((part) => !part || part === "." || part === ".." || part.includes("\\") || part.includes(":") || !SEGMENT.test(part))) {
    return null;
  }
  return `/${["api", head, ...rest].join("/")}`;
}

function momentOf(now) {
  return typeof now === "function" ? now() : Date.now();
}

export async function handleHubProxy({ request, env, prefix, parts, fetchImpl, now }) {
  const method = request.method.toUpperCase();
  if (method === "OPTIONS") return new Response(null, { status: 204 });
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && !originAllowed(request, env)) {
    return detail("Cross-site request blocked.", 403);
  }
  const path = hubPath(prefix, parts);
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
    const skipCsrf = prefix === "telemetry";
    if (!skipCsrf && ["POST", "PUT", "PATCH", "DELETE"].includes(method) && !csrfOk(request, session.record)) {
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
  const target = `${apiOrigin(env)}${path}${url.search}`;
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
