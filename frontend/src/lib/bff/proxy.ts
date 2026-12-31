import { publicApiAllowed } from "./allowlist";
import { clientIp, pythonApiBase, trialHeaders } from "./hmac";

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
  "x-stream-id",
  "x-accel-buffering",
  "x-resileos-snapshot-format",
];

function detail(message: string, status: number) {
  return new Response(JSON.stringify({ detail: message }), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

export type ProxyEnv = Record<string, string | undefined>;

export async function handleSessionProxy({
  request,
  parts,
  env = process.env,
  fetchImpl = fetch,
  now = () => Date.now(),
}: {
  request: Request;
  parts: string[];
  env?: ProxyEnv;
  fetchImpl?: typeof fetch;
  now?: () => number;
}): Promise<Response> {
  const method = request.method.toUpperCase();
  if (!parts.length) return detail("Unknown API path.", 404);
  if (method !== "OPTIONS" && !publicApiAllowed(method, parts)) {
    return detail("This tool is for site admins. Sign in with an admin account.", 401);
  }
  if (parts[0] === "state") {
    const cookie = request.headers.get("cookie") || "";
    if (!/(?:^|;\s*)resileos_session=/.test(cookie)) {
      return detail("Sign in to save or restore your memory.", 401);
    }
  }

  const secret = String(env.RESILEOS_PROXY_SECRET || "").trim();
  if (secret.length < 16) return detail("Sign in to continue.", 401);

  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  headers.set("accept", request.headers.get("accept") || "application/json");
  const lastEvent = request.headers.get("last-event-id");
  if (lastEvent && /^\d{1,9}$/.test(lastEvent)) headers.set("last-event-id", lastEvent);

  const stamped = await trialHeaders(secret, clientIp(request), Math.floor(now() / 1000));
  for (const [name, value] of Object.entries(stamped)) headers.set(name, value);

  const url = new URL(request.url);
  const target = `${pythonApiBase(env).replace(/\/$/, "")}/${parts.map((part) => encodeURIComponent(part)).join("/")}${url.search}`;
  const init: RequestInit = { method, headers };
  if (method !== "GET" && method !== "HEAD") {
    init.body = await request.arrayBuffer();
  }

  let upstream: Response;
  try {
    upstream = await fetchImpl(target, init);
  } catch {
    void fetchImpl(new URL("/api/telemetry/error", request.url), {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        kind: "failed_api",
        name: "ProxyError",
        message: "Backend proxy failed",
        path: `/${parts.join("/")}`,
        status: 503,
      }),
    }).catch(() => undefined);
    return detail("The backend is temporarily unavailable. Try again in a moment.", 503);
  }

  const out = new Headers();
  for (const name of PASS_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) out.set(name, value);
  }
  if ((upstream.headers.get("content-type") || "").includes("text/event-stream")) {
    out.set("content-type", "text/event-stream");
    out.set("cache-control", "no-store");
    out.set("x-accel-buffering", "no");
  }
  return new Response(upstream.body, { status: upstream.status, headers: out });
}
