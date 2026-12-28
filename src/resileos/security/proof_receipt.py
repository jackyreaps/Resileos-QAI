"""Self-contained HMAC-SHA256 proof receipts.

Receipts are created only on an explicit share action. Verification checks
the signature over the receipt body. There is no raw-hash lookup of private
``user:`` triples.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from typing import Any, Mapping

FORMAT = "resileos.proof.v1"
_DEV_FALLBACK = hashlib.sha256(b"resileos-dev-proof-receipt-v1").digest()
_PRODUCTION_MARKERS = frozenset({"prod", "production"})


class ProofError(ValueError):
    def __init__(self, message: str, *, status: int = 400, code: str = "proof_rejected"):
        super().__init__(message)
        self.status = int(status)
        self.code = str(code)


def _env_map(environ: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if environ is None else environ


def _is_production(environ: Mapping[str, str] | None = None) -> bool:
    env = _env_map(environ)
    for name in ("RESILEOS_ENV", "ENV", "APP_ENV"):
        marker = str(env.get(name, "")).strip().lower()
        if marker in _PRODUCTION_MARKERS:
            return True
    flag = str(env.get("RESILEOS_PRODUCTION", "")).strip().lower()
    return flag in {"1", "true", "yes", "on"}


def proof_secret(environ: Mapping[str, str] | None = None) -> bytes:
    env = _env_map(environ)
    raw = str(env.get("RESILEOS_PROXY_SECRET") or env.get("RESILEOS_SNAPSHOT_SIGNING_SECRET") or "").strip()
    if raw:
        if len(raw) == 64 and all(c in "0123456789abcdefABCDEF" for c in raw):
            return bytes.fromhex(raw)
        return hashlib.sha256(raw.encode("utf-8")).digest()
    if _is_production(env):
        raise ProofError("RESILEOS_PROXY_SECRET is required to sign proof receipts", status=503, code="missing_secret")
    return _DEV_FALLBACK


def _canon(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _canon(value[key]) for key in sorted(value, key=lambda item: str(item))}
    if isinstance(value, list):
        return [_canon(item) for item in value]
    return value


def canonical_body(receipt: Mapping[str, Any]) -> str:
    hops = []
    for hop in list(receipt.get("hops") or []):
        if isinstance(hop, Mapping):
            hops.append(_canon(hop))
        else:
            hops.append(hop)
    body = {
        "format": str(receipt.get("format") or FORMAT),
        "query": str(receipt.get("query") or ""),
        "hops": hops,
        "checkpoint_hash": str(receipt.get("checkpoint_hash") or "").lower(),
        "timestamp": int(receipt.get("timestamp") or 0),
        "hub_scope": str(receipt.get("hub_scope") or ""),
        "status": str(receipt.get("status") or ""),
    }
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sign_body(body: str, *, environ: Mapping[str, str] | None = None) -> str:
    return hmac.new(proof_secret(environ), body.encode("utf-8"), hashlib.sha256).hexdigest()


def _public_hops(hops: list[Any]) -> list[dict[str, Any]]:
    out = []
    for index, hop in enumerate(hops or []):
        if not isinstance(hop, Mapping):
            continue
        subject = str(hop.get("subject") or hop.get("s") or "")
        obj = str(hop.get("obj") or hop.get("o") or hop.get("value") or "")
        # Private hub subjects stay scoped; the receipt never becomes a
        # lookup key for other triples.
        if subject.startswith("user:"):
            subject = "user:hub"
        out.append(
            {
                "hop": int(hop.get("hop") or index + 1),
                "subject": subject,
                "relation": str(hop.get("relation") or hop.get("r") or ""),
                "obj": obj,
                "status": str(hop.get("status") or hop.get("hop_status") or ""),
                "provenance": str(hop.get("provenance") or ""),
                "source": str(hop.get("source") or ""),
            }
        )
    return out


def build_receipt(
    *,
    query: str,
    hops: list[Any],
    checkpoint_hash: str,
    status: str = "",
    hub_scope: str = "world:demo",
    timestamp: int | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    digest = str(checkpoint_hash or "").strip().lower()
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        digest = hashlib.sha256(digest.encode("utf-8") or b"genesis").hexdigest()
    receipt = {
        "format": FORMAT,
        "query": str(query or "").strip(),
        "hops": _public_hops(list(hops or [])),
        "checkpoint_hash": digest,
        "timestamp": int(time.time()) if timestamp is None else int(timestamp),
        "hub_scope": "user:hub" if str(hub_scope).startswith("user:") else str(hub_scope or "world:demo"),
        "status": str(status or ""),
        "fork_rslz": True,
    }
    if not receipt["query"]:
        raise ProofError("A query is required to share a proof.", status=400, code="missing_query")
    receipt["signature"] = sign_body(canonical_body(receipt), environ=environ)
    return receipt


def verify_receipt(receipt: Mapping[str, Any] | None, *, environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    if not isinstance(receipt, Mapping):
        raise ProofError("Receipt is missing.", status=400, code="missing_receipt")
    if str(receipt.get("lookup") or receipt.get("hash") or "") and not receipt.get("signature"):
        raise ProofError("Raw hash lookup is not allowed.", status=400, code="hash_lookup_forbidden")
    signature = str(receipt.get("signature") or "").strip().lower()
    if len(signature) != 64:
        return {"ok": False, "valid": False, "reason": "tampered", "detail": "This proof receipt is incomplete or was changed."}
    expected = sign_body(canonical_body(receipt), environ=environ)
    if not hmac.compare_digest(signature, expected):
        return {"ok": False, "valid": False, "reason": "tampered", "detail": "This proof receipt is incomplete or was changed."}
    return {
        "ok": True,
        "valid": True,
        "reason": "verified",
        "receipt": {
            "format": receipt.get("format") or FORMAT,
            "query": receipt.get("query"),
            "hops": receipt.get("hops") or [],
            "checkpoint_hash": receipt.get("checkpoint_hash"),
            "timestamp": receipt.get("timestamp"),
            "hub_scope": receipt.get("hub_scope"),
            "status": receipt.get("status"),
            "signature": signature,
            "fork_rslz": True,
        },
    }


def hops_from_reply(reply: Mapping[str, Any]) -> list[dict[str, Any]]:
    hops: list[dict[str, Any]] = []
    path = list(reply.get("path") or reply.get("evidence") or [])
    audit = reply.get("audit") if isinstance(reply.get("audit"), Mapping) else {}
    if path:
        for index, row in enumerate(path):
            if isinstance(row, (list, tuple)) and len(row) >= 3:
                hops.append(
                    {
                        "hop": index + 1,
                        "subject": row[0],
                        "relation": row[1],
                        "obj": row[2],
                        "status": reply.get("status"),
                        "provenance": (audit or {}).get("provenance") or "",
                    }
                )
            elif isinstance(row, Mapping):
                hops.append(dict(row))
    claims = list(reply.get("claims") or [])
    if claims:
        for index, claim in enumerate(claims):
            hops.append(
                {
                    "hop": index + 1,
                    "subject": claim.get("subject"),
                    "relation": claim.get("relation"),
                    "obj": claim.get("obj"),
                    "status": "CONFLICT",
                    "provenance": claim.get("provenance") or "",
                    "source": claim.get("source") or "",
                }
            )
    if not hops:
        hops.append(
            {
                "hop": 1,
                "subject": reply.get("subject") or "",
                "relation": (reply.get("action_taken") or {}).get("relation") or "",
                "obj": (reply.get("rows") or [reply.get("value")])[0] if reply.get("rows") or reply.get("value") else "",
                "status": reply.get("status") or "",
                "provenance": (audit or {}).get("provenance") or "",
            }
        )
    return hops
