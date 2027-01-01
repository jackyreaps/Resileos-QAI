import { clientIp, pythonApiOrigin, trialHeaders } from "./hmac";
import type { ProxyEnv } from "./proxy";

function detail(message: string, status: number) {
  return new Response(JSON.stringify({ detail: message }), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

export async function proxyHubApi({
  request,
  path,
  env = process.env,
  fetchImpl = fetch,
  now = () => Date.now(),
}: {
  request: Request;
  path: string;
  env?: ProxyEnv;
  fetchImpl?: typeof fetch;
  now?: () => number;
}): Promise<Response> {
  const origin = pythonApiOrigin(env).replace(/\/$/, "");
  const url = new URL(request.url);
  const target = `${origin}${path}${url.search}`;
  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  headers.set("accept", request.headers.get("accept") || "application/json");
  const apiKey = request.headers.get("x-api-key");
  if (apiKey) headers.set("x-api-key", apiKey);
  const secret = String(env.RESILEOS_PROXY_SECRET || "").trim();
  if (secret.length >= 16) {
    const stamped = await trialHeaders(secret, clientIp(request), Math.floor(now() / 1000));
    for (const [name, value] of Object.entries(stamped)) headers.set(name, value);
  }
  const init: RequestInit = { method: request.method, headers };
  if (request.method !== "GET" && request.method !== "HEAD") {
    init.body = await request.arrayBuffer();
  }
  let upstream: Response;
  try {
    upstream = await fetchImpl(target, init);
  } catch {
    void fetchImpl(`${origin}/api/telemetry/error`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        kind: "failed_api",
        name: "ProxyError",
        message: "Hub proxy failed",
        path,
        status: 503,
      }),
    }).catch(() => undefined);
    return detail("The backend is temporarily unavailable. Try again in a moment.", 503);
  }
  const body = await upstream.arrayBuffer();
  return new Response(body, {
    status: upstream.status,
    headers: {
      "content-type": upstream.headers.get("content-type") || "application/json; charset=utf-8",
      "cache-control": "no-store",
    },
  });
}
