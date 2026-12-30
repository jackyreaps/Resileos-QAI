const encoder = new TextEncoder();

export function hex(bytes: ArrayBuffer | Uint8Array): string {
  const view = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  return [...view].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export async function hmacHex(secret: string, message: string): Promise<string> {
  const key = await crypto.subtle.importKey(
    "raw",
    encoder.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const sig = await crypto.subtle.sign("HMAC", key, encoder.encode(message));
  return hex(sig);
}

export async function sha256Bytes(text: string): Promise<Uint8Array> {
  const digest = await crypto.subtle.digest("SHA-256", encoder.encode(text));
  return new Uint8Array(digest);
}

export function timingSafeEqual(a: string, b: string): boolean {
  const left = String(a || "");
  const right = String(b || "");
  const len = Math.max(left.length, right.length);
  let out = left.length === right.length ? 0 : 1;
  for (let i = 0; i < len; i += 1) out |= (left.charCodeAt(i) || 0) ^ (right.charCodeAt(i) || 0);
  return out === 0;
}

export function clientIp(request: Request): string {
  return (
    request.headers.get("cf-connecting-ip") ||
    (request.headers.get("x-forwarded-for") || "").split(",")[0].trim() ||
    "unknown"
  );
}

export async function trialHeaders(secret: string, ip: string, ts: number): Promise<Record<string, string>> {
  const proof = await hmacHex(secret, `${ip}\n${ts}`);
  return {
    "X-Resileos-Trial": "1",
    "X-Resileos-Client-Ip": ip,
    "X-Resileos-Trial-Ts": String(ts),
    "X-Resileos-Trial-Proof": proof,
  };
}

export function pythonApiOrigin(env: Record<string, string | undefined> = process.env): string {
  return pythonApiBase(env).replace(/\/api\/v1$/i, "");
}

export function pythonApiBase(env: Record<string, string | undefined> = process.env): string {
  const raw = String(env.PYTHON_API_URL || env.RESILEOS_API_BASE_URL || "https://resileosai.fun").replace(/\/$/, "");
  if (/\/api\/v1$/i.test(raw)) return raw;
  try {
    const url = new URL(raw.includes("://") ? raw : `https://${raw}`);
    if (url.hostname === "resileosai.fun" || url.hostname === "www.resileosai.fun") {
      return "https://api.resileosai.fun/api/v1";
    }
    return `${url.origin}/api/v1`;
  } catch {
    return "https://api.resileosai.fun/api/v1";
  }
}
