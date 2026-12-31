"""River Styx boundary: vault isolation, approval tokens, secret zeroing.

ChaCha20-Poly1305 keys are derived with blake2b from the user master key
and scoped strictly to ``(user_master_key, soul_id, slot_id)``. A cloned
Soul receives a fresh ``soul_id`` and unbound obols, so it cannot decrypt
or inherit the parent vault.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import time
from typing import Any, Mapping

from resileos.security.secure_packet import aead_open, aead_seal

APPROVAL_TTL_SECONDS = 300
_NONCE_SIZE = 12
FORBIDDEN_EXPORT_KEYS = (
    r"token",
    r"api[_-]?key",
    r"secret",
    r"password",
    r"cookie",
    r"authorization",
    r"ciphertext",
    r"private[_-]?key",
)


class StyxError(PermissionError):
    """Raised when a Styx boundary check fails closed."""


def _as_master_key(user_master_key: bytes | str) -> bytes:
    if isinstance(user_master_key, bytes):
        raw = user_master_key
    else:
        raw = str(user_master_key).encode("utf-8")
    if len(raw) == 32:
        return raw
    return hashlib.sha3_256(raw).digest()


def derive_slot_key(user_master_key: bytes | str, soul_id: str, slot_id: str) -> bytes:
    """Derive a 32-byte AEAD key scoped to (user_master_key, soul_id, slot_id)."""
    master = _as_master_key(user_master_key)
    person = hashlib.blake2b(f"{soul_id}\0{slot_id}".encode("utf-8"), digest_size=16).digest()
    return hashlib.blake2b(master, digest_size=32, key=master, person=person).digest()


def _canonical(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def zero_secret_dict(secret_ctx: dict[str, Any] | None) -> None:
    """Overwrite hydrated secrets in place, then drop every key."""
    if not isinstance(secret_ctx, dict):
        return
    for key in list(secret_ctx.keys()):
        value = secret_ctx.get(key)
        if isinstance(value, bytearray):
            for index in range(len(value)):
                value[index] = 0
        elif isinstance(value, memoryview):
            try:
                value[:] = b"\x00" * len(value)
            except (TypeError, ValueError):
                pass
        secret_ctx[key] = bytearray()
    secret_ctx.clear()


class StyxFerryBoundary:
    """Encrypt, hydrate, and approve Soul actions without leaking vault secrets."""

    def __init__(self, user_master_key: bytes | str):
        self._master = _as_master_key(user_master_key)
        self._approval_key = hashlib.blake2b(
            self._master,
            digest_size=32,
            key=self._master,
            person=b"styx-approval-v1",
        ).digest()
        self._nonces: dict[str, dict[str, Any]] = {}

    def bind_secret(self, soul_id: str, slot_id: str, secret: bytes | str) -> bytes:
        plaintext = secret.encode("utf-8") if isinstance(secret, str) else bytes(secret)
        key = derive_slot_key(self._master, soul_id, slot_id)
        nonce = os.urandom(_NONCE_SIZE)
        aad = f"{soul_id}:{slot_id}".encode("utf-8")
        sealed = aead_seal(key, nonce, plaintext, aad)
        return nonce + sealed

    def decrypt_secret(self, soul_id: str, slot_id: str, blob: bytes) -> bytes:
        if not blob or len(blob) <= _NONCE_SIZE:
            raise StyxError("vault ciphertext is missing or truncated")
        nonce, sealed = blob[:_NONCE_SIZE], blob[_NONCE_SIZE:]
        key = derive_slot_key(self._master, soul_id, slot_id)
        aad = f"{soul_id}:{slot_id}".encode("utf-8")
        try:
            return aead_open(key, nonce, sealed, aad)
        except Exception as exc:
            raise StyxError("clone or foreign soul cannot decrypt parent vault secrets") from exc

    def hydrate_for_execution(
        self,
        soul_id: str,
        bound_slots: Mapping[str, bytes] | None,
    ) -> dict[str, bytearray]:
        """Decrypt bound slots into a mutable secret context.

        On any failure the partial context is zeroed before the error
        propagates. Callers must still wrap the step in ``try/finally``
        and call ``zero_secret_dict``.
        """
        secret_ctx: dict[str, bytearray] = {}
        try:
            for slot_id, blob in dict(bound_slots or {}).items():
                plaintext = self.decrypt_secret(soul_id, str(slot_id), bytes(blob))
                secret_ctx[str(slot_id)] = bytearray(plaintext)
            return secret_ctx
        except Exception:
            zero_secret_dict(secret_ctx)
            raise

    def mint_approval_token(
        self,
        soul_id: str,
        action: str,
        *,
        now: float | None = None,
        ttl_seconds: int = APPROVAL_TTL_SECONDS,
    ) -> dict[str, Any]:
        issued = float(time.time() if now is None else now)
        ttl = int(ttl_seconds)
        if ttl <= 0 or ttl > APPROVAL_TTL_SECONDS:
            ttl = APPROVAL_TTL_SECONDS
        nonce = secrets.token_hex(16)
        payload = {
            "action": str(action),
            "expires_at": issued + ttl,
            "issued_at": issued,
            "nonce": nonce,
            "soul_id": str(soul_id),
            "ttl_seconds": ttl,
        }
        signature = hmac.new(self._approval_key, _canonical(payload), hashlib.sha3_256).hexdigest()
        self._nonces[nonce] = {
            "used": False,
            "expires_at": payload["expires_at"],
            "soul_id": str(soul_id),
            "action": str(action),
        }
        token = dict(payload)
        token["signature"] = signature
        return token

    def verify_and_consume_approval_token(
        self,
        token: Mapping[str, Any] | None,
        *,
        soul_id: str,
        action: str,
        now: float | None = None,
    ) -> bool:
        if not isinstance(token, Mapping):
            return False
        current = float(time.time() if now is None else now)
        nonce = str(token.get("nonce") or "")
        signature = str(token.get("signature") or "")
        payload = {
            "action": str(token.get("action") or ""),
            "expires_at": float(token.get("expires_at") or 0.0),
            "issued_at": float(token.get("issued_at") or 0.0),
            "nonce": nonce,
            "soul_id": str(token.get("soul_id") or ""),
            "ttl_seconds": int(token.get("ttl_seconds") or APPROVAL_TTL_SECONDS),
        }
        expected = hmac.new(self._approval_key, _canonical(payload), hashlib.sha3_256).hexdigest()
        if not signature or not hmac.compare_digest(expected, signature):
            return False
        if payload["soul_id"] != str(soul_id) or payload["action"] != str(action):
            return False
        if payload["ttl_seconds"] > APPROVAL_TTL_SECONDS:
            return False
        if current > payload["expires_at"]:
            return False
        if current + 1 < payload["issued_at"]:
            return False
        if payload["expires_at"] - payload["issued_at"] > APPROVAL_TTL_SECONDS + 1e-6:
            return False
        record = self._nonces.get(nonce)
        if record is None or record.get("used"):
            return False
        if current > float(record.get("expires_at") or 0.0):
            return False
        record["used"] = True
        return True

    def scrub_export(self, payload: Any) -> Any:
        """Recursively drop forbidden keys, then regex-scan the serialized bytes."""
        cleaned = _recursive_scrub(payload)
        blob = json.dumps(cleaned, default=str).encode("utf-8")
        if _byte_scan_secrets(blob):
            raise StyxError("export payload failed the Styx secret byte-scan")
        return cleaned

    def strip_for_rslz_export(self, payload: Any) -> Any:
        """Scrub secrets, credentials, and Titanos internals before a portable export."""
        from resileos.agents.rslz_exporter import strip_for_rslz_export as strip_payload

        cleaned = self.scrub_export(payload)
        stripped = strip_payload(cleaned)
        return _drop_titanos_internals(stripped)


_FORBIDDEN_KEY_RES = tuple(re.compile(pattern, re.IGNORECASE) for pattern in FORBIDDEN_EXPORT_KEYS)
_SECRET_VALUE_RE = re.compile(
    rb"(sk-[A-Za-z0-9]{8,}|Bearer\s+[A-Za-z0-9._\-]+|api[_-]?key\s*[:=]\s*\S+)",
    re.IGNORECASE,
)


def _key_forbidden(name: str) -> bool:
    return any(pattern.search(str(name)) for pattern in _FORBIDDEN_KEY_RES)


def _recursive_scrub(value: Any) -> Any:
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if _key_forbidden(str(key)):
                continue
            out[str(key)] = _recursive_scrub(item)
        return out
    if isinstance(value, (list, tuple)):
        return [_recursive_scrub(item) for item in value]
    if isinstance(value, (bytes, bytearray, memoryview)):
        return None
    return value


def _byte_scan_secrets(blob: bytes) -> bool:
    if _SECRET_VALUE_RE.search(blob):
        return True
    lowered = blob.lower()
    markers = (b"\"ciphertext\"", b"\"api_key\"", b"\"private_key\"", b"\"password\"")
    return any(marker in lowered for marker in markers)


_TITANOS_INTERNAL_KEY_RE = re.compile(
    r"(titanos|scar[_-]?matrix|residual|hdrift|internal[_-]?dispatch|native[_-]?media)",
    re.IGNORECASE,
)


def _drop_titanos_internals(value: Any) -> Any:
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if _TITANOS_INTERNAL_KEY_RE.search(str(key)):
                continue
            out[str(key)] = _drop_titanos_internals(item)
        return out
    if isinstance(value, (list, tuple)):
        return [_drop_titanos_internals(item) for item in value]
    return value
