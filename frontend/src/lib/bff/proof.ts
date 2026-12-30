/** HMAC-SHA256 proof receipts. Verify locally; never look up private hubs by hash. */

import { hex, sha256Bytes, timingSafeEqual } from "./hmac";

const FORMAT = "resileos.proof.v1";

function json(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

async function proofKey(env: Record<string, string | undefined>): Promise<Uint8Array> {
  const raw = String((env && (env.RESILEOS_PROXY_SECRET || env.RESILEOS_SNAPSHOT_SIGNING_SECRET)) || "").trim();
  if (raw) {
    if (/^[0-9a-fA-F]{64}$/.test(raw)) {
      const out = new Uint8Array(32);
      for (let i = 0; i < 32; i += 1) out[i] = parseInt(raw.slice(i * 2, i * 2 + 2), 16);
      return out;
    }
    return sha256Bytes(raw);
  }
  return sha256Bytes("resileos-dev-proof-receipt-v1");
}

function canon(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(canon);
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    Object.keys(value as Record<string, unknown>)
      .sort()
      .forEach((key) => {
        out[key] = canon((value as Record<string, unknown>)[key]);
      });
    return out;
  }
  return value;
}

function canonicalBody(receipt: Record<string, unknown>): string {
  const hops = Array.isArray(receipt.hops) ? receipt.hops.map(canon) : [];
  const body = {
    checkpoint_hash: String((receipt && receipt.checkpoint_hash) || "").toLowerCase(),
    format: String((receipt && receipt.format) || FORMAT),
    hops,
    hub_scope: String((receipt && receipt.hub_scope) || ""),
    query: String((receipt && receipt.query) || ""),
    status: String((receipt && receipt.status) || ""),
    timestamp: Number((receipt && receipt.timestamp) || 0),
  };
  return JSON.stringify(body);
}

async function hmacWithKey(secretBytes: Uint8Array, message: string): Promise<string> {
  const keyBytes = new Uint8Array(secretBytes);
  const key = await crypto.subtle.importKey("raw", keyBytes, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(message));
  return hex(sig);
}

export async function verifyProofReceipt(
  receipt: unknown,
  env: Record<string, string | undefined>,
): Promise<Record<string, unknown>> {
  if (!receipt || typeof receipt !== "object") {
    return { ok: false, valid: false, reason: "tampered", detail: "This proof receipt is incomplete or was changed." };
  }
  const row = receipt as Record<string, unknown>;
  const signature = String(row.signature || "")
    .trim()
    .toLowerCase();
  if (signature.length !== 64) {
    return { ok: false, valid: false, reason: "tampered", detail: "This proof receipt is incomplete or was changed." };
  }
  const expected = await hmacWithKey(await proofKey(env), canonicalBody(row));
  if (!timingSafeEqual(signature, expected)) {
    return { ok: false, valid: false, reason: "tampered", detail: "This proof receipt is incomplete or was changed." };
  }
  return {
    ok: true,
    valid: true,
    reason: "verified",
    receipt: {
      format: row.format || FORMAT,
      query: row.query,
      hops: row.hops || [],
      checkpoint_hash: row.checkpoint_hash,
      timestamp: row.timestamp,
      hub_scope: row.hub_scope,
      status: row.status,
      signature,
      fork_rslz: true,
    },
  };
}

export async function handleProofRequest({
  request,
  env,
}: {
  request: Request;
  env: Record<string, string | undefined>;
}): Promise<Response> {
  const url = new URL(request.url);
  if (request.method === "GET") {
    if (url.searchParams.get("hash") || url.searchParams.get("lookup") || /\/proof\/[0-9a-f]{16,}/i.test(url.pathname)) {
      return json({ detail: "Raw hash lookup is not allowed.", error: "hash_lookup_forbidden" }, 400);
    }
    return json({ detail: "POST a signed receipt to verify it.", error: "receipt_required" }, 400);
  }
  if (request.method !== "POST") return json({ detail: "Method not allowed." }, 405);
  let body: Record<string, unknown> = {};
  try {
    body = (await request.json()) as Record<string, unknown>;
  } catch {
    body = {};
  }
  if ((body.hash || body.lookup) && !body.receipt) {
    return json({ detail: "Raw hash lookup is not allowed.", error: "hash_lookup_forbidden" }, 400);
  }
  const receipt = (body.receipt || body) as Record<string, unknown>;
  return json(await verifyProofReceipt(receipt, env));
}

export async function signProofReceipt(
  receipt: Record<string, unknown>,
  env: Record<string, string | undefined>,
): Promise<string> {
  return hmacWithKey(await proofKey(env), canonicalBody(receipt));
}
