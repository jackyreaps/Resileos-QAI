/** HMAC-SHA256 proof receipts. Verify locally; never look up private hubs by hash. */

const FORMAT = "resileos.proof.v1";

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

function hex(bytes) {
  return [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function sha256Bytes(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return new Uint8Array(digest);
}

async function proofKey(env) {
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

function canon(value) {
  if (Array.isArray(value)) return value.map(canon);
  if (value && typeof value === "object") {
    const out = {};
    Object.keys(value).sort().forEach((key) => {
      out[key] = canon(value[key]);
    });
    return out;
  }
  return value;
}

function canonicalBody(receipt) {
  const hops = Array.isArray(receipt && receipt.hops) ? receipt.hops.map(canon) : [];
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

async function hmacHex(secretBytes, message) {
  const key = await crypto.subtle.importKey("raw", secretBytes, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(message));
  return hex(new Uint8Array(sig));
}

function timingSafeEqual(a, b) {
  const left = String(a || "");
  const right = String(b || "");
  const len = Math.max(left.length, right.length);
  let out = left.length === right.length ? 0 : 1;
  for (let i = 0; i < len; i += 1) out |= (left.charCodeAt(i) || 0) ^ (right.charCodeAt(i) || 0);
  return out === 0;
}

export async function verifyProofReceipt(receipt, env) {
  if (!receipt || typeof receipt !== "object") {
    return { ok: false, valid: false, reason: "tampered", detail: "This proof receipt is incomplete or was changed." };
  }
  const signature = String(receipt.signature || "").trim().toLowerCase();
  if (signature.length !== 64) {
    return { ok: false, valid: false, reason: "tampered", detail: "This proof receipt is incomplete or was changed." };
  }
  const expected = await hmacHex(await proofKey(env), canonicalBody(receipt));
  if (!timingSafeEqual(signature, expected)) {
    return { ok: false, valid: false, reason: "tampered", detail: "This proof receipt is incomplete or was changed." };
  }
  return {
    ok: true,
    valid: true,
    reason: "verified",
    receipt: {
      format: receipt.format || FORMAT,
      query: receipt.query,
      hops: receipt.hops || [],
      checkpoint_hash: receipt.checkpoint_hash,
      timestamp: receipt.timestamp,
      hub_scope: receipt.hub_scope,
      status: receipt.status,
      signature,
      fork_rslz: true,
    },
  };
}

export async function handleProofRequest({ request, env }) {
  const url = new URL(request.url);
  if (request.method === "GET") {
    if (url.searchParams.get("hash") || url.searchParams.get("lookup") || /\/proof\/[0-9a-f]{16,}/i.test(url.pathname)) {
      return json({ detail: "Raw hash lookup is not allowed.", error: "hash_lookup_forbidden" }, 400);
    }
    return json({ detail: "POST a signed receipt to verify it.", error: "receipt_required" }, 400);
  }
  if (request.method !== "POST") return json({ detail: "Method not allowed." }, 405);
  let body = {};
  try {
    body = await request.json();
  } catch {
    body = {};
  }
  if ((body.hash || body.lookup) && !body.receipt) {
    return json({ detail: "Raw hash lookup is not allowed.", error: "hash_lookup_forbidden" }, 400);
  }
  const receipt = body.receipt || body;
  return json(await verifyProofReceipt(receipt, env));
}
