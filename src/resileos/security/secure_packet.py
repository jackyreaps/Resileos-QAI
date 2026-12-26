"""128-byte fixed-header packet envelope with ChaCha20-Poly1305 AEAD.

This module is named ``secure_packet`` so it cannot collide with the
control-packet schema in ``resileos.packet``. Seal/open use the
``cryptography`` ChaCha20-Poly1305 implementation when that package is
importable; otherwise a stdlib RFC 8439 implementation is used. SVM
commitments are HMAC-SHA3-256 under ``HARDCODED_SVM_KEY_ROOT``.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import struct
import time
from dataclasses import dataclass

BytesLike = bytes | bytearray | memoryview

HEADER_SIZE = 128
MAGIC = b"RSL1"
VERSION = 1
NONCE_SIZE = 12
TAG_SIZE = 16
KEY_SIZE = 32
SVM_COMMITMENT_SIZE = 32
PACKET_CONTENT_TYPES = frozenset(
    {
        "application/octet-stream",
        "application/x-resileos-packet",
        "application/vnd.resileos.packet",
    }
)
PACKET_PATHS = frozenset({"/api/v1/packet"})

# magic, ver, flags, reserved, seq, ts, nonce, key_id, account, checkpoint,
# payload_len, svm_commitment, reserved2
_HEADER_STRUCT = struct.Struct(">4sBBHQQ12s16s16s16sI32s8s")
assert _HEADER_STRUCT.size == HEADER_SIZE

_DEV_SVM_FALLBACK = hashlib.sha3_256(b"resileos-dev-svm-root-v1").digest()
_PRODUCTION_MARKERS = frozenset({"prod", "production"})

try:
    from cryptography.hazmat.primitives.ciphers.aead import (
        ChaCha20Poly1305 as _CryptoChaCha,
    )
except Exception:  # pragma: no cover - optional acceleration
    _CryptoChaCha = None


class PacketError(ValueError):
    """Raised when a packet cannot be parsed, sealed, or opened."""


class SvmKeyError(RuntimeError):
    """Raised when the SVM root is missing in production."""


def _as_bytes(value: BytesLike) -> bytes:
    return bytes(value)


def _is_production(environ: dict[str, str] | None = None) -> bool:
    env = os.environ if environ is None else environ
    for name in ("RESILEOS_ENV", "ENV", "APP_ENV"):
        marker = str(env.get(name, "")).strip().lower()
        if marker in _PRODUCTION_MARKERS:
            return True
    flag = str(env.get("RESILEOS_PRODUCTION", "")).strip().lower()
    return flag in {"1", "true", "yes", "on"}


def _decode_root(raw: str) -> bytes:
    text = raw.strip()
    if len(text) == 64 and all(c in "0123456789abcdefABCDEF" for c in text):
        return bytes.fromhex(text)
    return hashlib.sha3_256(text.encode("utf-8")).digest()


def svm_key_root(environ: dict[str, str] | None = None) -> bytes:
    """Return the 32-byte SVM root.

    ``HARDCODED_SVM_KEY_ROOT`` wins when set. A deterministic development
    fallback is used only outside production. Production fails closed.
    """
    env = os.environ if environ is None else environ
    raw = str(env.get("HARDCODED_SVM_KEY_ROOT", "")).strip()
    if raw:
        return _decode_root(raw)
    if _is_production(env):
        raise SvmKeyError("HARDCODED_SVM_KEY_ROOT is required in production")
    return _DEV_SVM_FALLBACK


def _clip16(hex_or_bytes: str | bytes) -> bytes:
    if isinstance(hex_or_bytes, bytes):
        raw = hex_or_bytes
    else:
        text = str(hex_or_bytes or "")
        try:
            raw = bytes.fromhex(text) if text and all(
                c in "0123456789abcdefABCDEF" for c in text
            ) and len(text) % 2 == 0 else text.encode("utf-8")
        except ValueError:
            raw = text.encode("utf-8")
    if len(raw) >= 16:
        return raw[:16]
    return raw.ljust(16, b"\x00")


@dataclass(frozen=True)
class FixedHeader128:
    """Fixed 128-byte packet header."""

    magic: bytes = MAGIC
    version: int = VERSION
    flags: int = 0
    reserved: int = 0
    sequence: int = 0
    timestamp_ms: int = 0
    nonce: bytes = b"\x00" * NONCE_SIZE
    key_id: bytes = b"\x00" * 16
    account_hash: bytes = b"\x00" * 16
    prev_checkpoint_hash: bytes = b"\x00" * 16
    payload_len: int = 0
    svm_commitment: bytes = b"\x00" * SVM_COMMITMENT_SIZE
    reserved2: bytes = b"\x00" * 8

    def pack(self) -> bytes:
        nonce = _as_bytes(self.nonce)
        if len(nonce) != NONCE_SIZE:
            raise PacketError("nonce must be 12 bytes")
        commitment = _as_bytes(self.svm_commitment)
        if len(commitment) != SVM_COMMITMENT_SIZE:
            raise PacketError("svm_commitment must be 32 bytes")
        reserved2 = _as_bytes(self.reserved2)
        if len(reserved2) != 8:
            raise PacketError("reserved2 must be 8 bytes")
        blob = _HEADER_STRUCT.pack(
            _as_bytes(self.magic)[:4].ljust(4, b"\x00"),
            int(self.version) & 0xFF,
            int(self.flags) & 0xFF,
            int(self.reserved) & 0xFFFF,
            int(self.sequence) & 0xFFFFFFFFFFFFFFFF,
            int(self.timestamp_ms) & 0xFFFFFFFFFFFFFFFF,
            nonce,
            _clip16(self.key_id),
            _clip16(self.account_hash),
            _clip16(self.prev_checkpoint_hash),
            int(self.payload_len) & 0xFFFFFFFF,
            commitment,
            reserved2,
        )
        if len(blob) != HEADER_SIZE:
            raise PacketError("packed header is not 128 bytes")
        return blob

    def with_commitment(self, commitment: bytes) -> FixedHeader128:
        return FixedHeader128(
            magic=self.magic,
            version=self.version,
            flags=self.flags,
            reserved=self.reserved,
            sequence=self.sequence,
            timestamp_ms=self.timestamp_ms,
            nonce=self.nonce,
            key_id=self.key_id,
            account_hash=self.account_hash,
            prev_checkpoint_hash=self.prev_checkpoint_hash,
            payload_len=self.payload_len,
            svm_commitment=commitment,
            reserved2=self.reserved2,
        )

    def aad_bytes(self) -> bytes:
        """Header bytes authenticated as AEAD AAD, commitment zeroed."""
        return self.with_commitment(b"\x00" * SVM_COMMITMENT_SIZE).pack()

    @classmethod
    def parse(cls, blob: BytesLike) -> FixedHeader128:
        raw = _as_bytes(blob)
        if len(raw) < HEADER_SIZE:
            raise PacketError("packet shorter than 128-byte header")
        (
            magic,
            version,
            flags,
            reserved,
            sequence,
            timestamp_ms,
            nonce,
            key_id,
            account_hash,
            prev_checkpoint_hash,
            payload_len,
            svm_commitment,
            reserved2,
        ) = _HEADER_STRUCT.unpack(raw[:HEADER_SIZE])
        header = cls(
            magic=magic,
            version=version,
            flags=flags,
            reserved=reserved,
            sequence=sequence,
            timestamp_ms=timestamp_ms,
            nonce=nonce,
            key_id=key_id,
            account_hash=account_hash,
            prev_checkpoint_hash=prev_checkpoint_hash,
            payload_len=payload_len,
            svm_commitment=svm_commitment,
            reserved2=reserved2,
        )
        if header.magic != MAGIC:
            raise PacketError("bad packet magic")
        if header.version != VERSION:
            raise PacketError("unsupported packet version")
        return header


@dataclass(frozen=True)
class OpenedPacket:
    header: FixedHeader128
    plaintext: bytes
    raw: bytes


def _rotl32(value: int, shift: int) -> int:
    return ((value << shift) | (value >> (32 - shift))) & 0xFFFFFFFF


def _quarter_round(state: list[int], a: int, b: int, c: int, d: int) -> None:
    state[a] = (state[a] + state[b]) & 0xFFFFFFFF
    state[d] ^= state[a]
    state[d] = _rotl32(state[d], 16)
    state[c] = (state[c] + state[d]) & 0xFFFFFFFF
    state[b] ^= state[c]
    state[b] = _rotl32(state[b], 12)
    state[a] = (state[a] + state[b]) & 0xFFFFFFFF
    state[d] ^= state[a]
    state[d] = _rotl32(state[d], 8)
    state[c] = (state[c] + state[d]) & 0xFFFFFFFF
    state[b] ^= state[c]
    state[b] = _rotl32(state[b], 7)


def _chacha20_block(key: bytes, counter: int, nonce: bytes) -> bytes:
    constants = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)
    key_words = list(struct.unpack("<8I", key))
    nonce_words = list(struct.unpack("<3I", nonce))
    state = [*constants, *key_words, counter & 0xFFFFFFFF, *nonce_words]
    working = state[:]
    for _ in range(10):
        _quarter_round(working, 0, 4, 8, 12)
        _quarter_round(working, 1, 5, 9, 13)
        _quarter_round(working, 2, 6, 10, 14)
        _quarter_round(working, 3, 7, 11, 15)
        _quarter_round(working, 0, 5, 10, 15)
        _quarter_round(working, 1, 6, 11, 12)
        _quarter_round(working, 2, 7, 8, 13)
        _quarter_round(working, 3, 4, 9, 14)
    mixed = [(working[i] + state[i]) & 0xFFFFFFFF for i in range(16)]
    return struct.pack("<16I", *mixed)


def _chacha20_xor(key: bytes, nonce: bytes, data: bytes, counter: int = 1) -> bytes:
    out = bytearray()
    offset = 0
    block_counter = counter
    while offset < len(data):
        block = _chacha20_block(key, block_counter, nonce)
        take = min(64, len(data) - offset)
        chunk = data[offset : offset + take]
        out.extend(a ^ b for a, b in zip(chunk, block, strict=False))
        offset += take
        block_counter = (block_counter + 1) & 0xFFFFFFFF
    return bytes(out)


def _poly1305(message: bytes, key: bytes) -> bytes:
    r = int.from_bytes(key[:16], "little")
    r &= 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF
    s = int.from_bytes(key[16:], "little")
    modulus = (1 << 130) - 5
    acc = 0
    for offset in range(0, len(message), 16):
        block = message[offset : offset + 16]
        n = int.from_bytes(block + b"\x01", "little")
        acc = (acc + n) * r % modulus
    acc = (acc + s) & ((1 << 128) - 1)
    return acc.to_bytes(16, "little")


def _pad16(data: bytes) -> bytes:
    rem = len(data) % 16
    if rem == 0:
        return b""
    return b"\x00" * (16 - rem)


def _aead_seal_stdlib(key: bytes, nonce: bytes, plaintext: bytes, aad: bytes) -> bytes:
    otk = _chacha20_block(key, 0, nonce)[:32]
    ciphertext = _chacha20_xor(key, nonce, plaintext, counter=1)
    mac_data = (
        aad
        + _pad16(aad)
        + ciphertext
        + _pad16(ciphertext)
        + struct.pack("<Q", len(aad))
        + struct.pack("<Q", len(ciphertext))
    )
    return ciphertext + _poly1305(mac_data, otk)


def _aead_open_stdlib(key: bytes, nonce: bytes, blob: bytes, aad: bytes) -> bytes:
    if len(blob) < TAG_SIZE:
        raise PacketError("ciphertext shorter than Poly1305 tag")
    ciphertext, tag = blob[:-TAG_SIZE], blob[-TAG_SIZE:]
    otk = _chacha20_block(key, 0, nonce)[:32]
    mac_data = (
        aad
        + _pad16(aad)
        + ciphertext
        + _pad16(ciphertext)
        + struct.pack("<Q", len(aad))
        + struct.pack("<Q", len(ciphertext))
    )
    expected = _poly1305(mac_data, otk)
    if not hmac.compare_digest(expected, tag):
        raise PacketError("AEAD authentication failed")
    return _chacha20_xor(key, nonce, ciphertext, counter=1)


def _normalize_key(key: BytesLike) -> bytes:
    raw = _as_bytes(key)
    if len(raw) == KEY_SIZE:
        return raw
    if not raw:
        raise PacketError("AEAD key must be non-empty")
    return hashlib.sha3_256(raw).digest()


def aead_seal(key: BytesLike, nonce: bytes, plaintext: bytes, aad: bytes) -> bytes:
    secret = _normalize_key(key)
    if len(nonce) != NONCE_SIZE:
        raise PacketError("nonce must be 12 bytes")
    if _CryptoChaCha is not None:
        return _CryptoChaCha(secret).encrypt(nonce, plaintext, aad)
    return _aead_seal_stdlib(secret, nonce, plaintext, aad)


def aead_open(key: BytesLike, nonce: bytes, blob: bytes, aad: bytes) -> bytes:
    secret = _normalize_key(key)
    if len(nonce) != NONCE_SIZE:
        raise PacketError("nonce must be 12 bytes")
    if _CryptoChaCha is not None:
        try:
            return _CryptoChaCha(secret).decrypt(nonce, blob, aad)
        except Exception as exc:
            raise PacketError("AEAD authentication failed") from exc
    return _aead_open_stdlib(secret, nonce, blob, aad)


def compute_svm_commitment(
    header: FixedHeader128,
    sealed_payload: bytes,
    *,
    environ: dict[str, str] | None = None,
) -> bytes:
    root = svm_key_root(environ)
    message = header.aad_bytes() + _as_bytes(sealed_payload)
    return hmac.new(root, message, hashlib.sha3_256).digest()


def verify_svm_commitment(
    packet: BytesLike,
    *,
    environ: dict[str, str] | None = None,
) -> bool:
    """Return True when the packet SVM HMAC matches. Fail closed on error."""
    try:
        raw = _as_bytes(packet)
        header = FixedHeader128.parse(raw)
        body = raw[HEADER_SIZE:]
        expected_len = header.payload_len + TAG_SIZE
        if len(body) != expected_len:
            return False
        expected = compute_svm_commitment(header, body, environ=environ)
        return hmac.compare_digest(header.svm_commitment, expected)
    except (PacketError, SvmKeyError, ValueError, TypeError):
        return False


def seal_packet(
    plaintext: BytesLike,
    key: BytesLike,
    *,
    sequence: int,
    key_id: str | bytes,
    account_hash: str | bytes = "",
    prev_checkpoint_hash: str | bytes = "",
    nonce: bytes | None = None,
    timestamp_ms: int | None = None,
    flags: int = 0,
    environ: dict[str, str] | None = None,
) -> bytes:
    payload = _as_bytes(plaintext)
    if nonce is None:
        nonce = os.urandom(NONCE_SIZE)
    nonce = _as_bytes(nonce)
    header = FixedHeader128(
        sequence=int(sequence),
        timestamp_ms=int(time.time() * 1000) if timestamp_ms is None else int(timestamp_ms),
        nonce=nonce,
        key_id=_clip16(key_id),
        account_hash=_clip16(account_hash),
        prev_checkpoint_hash=_clip16(prev_checkpoint_hash),
        payload_len=len(payload),
        flags=int(flags) & 0xFF,
    )
    sealed = aead_seal(key, nonce, payload, header.aad_bytes())
    commitment = compute_svm_commitment(header, sealed, environ=environ)
    return header.with_commitment(commitment).pack() + sealed


def open_packet(
    packet: BytesLike,
    key: BytesLike,
    *,
    environ: dict[str, str] | None = None,
) -> OpenedPacket:
    raw = _as_bytes(packet)
    header = FixedHeader128.parse(raw)
    body = raw[HEADER_SIZE:]
    if len(body) != header.payload_len + TAG_SIZE:
        raise PacketError("payload length does not match header")
    if not verify_svm_commitment(raw, environ=environ):
        raise PacketError("SVM commitment rejected")
    plaintext = aead_open(key, header.nonce, body, header.aad_bytes())
    if len(plaintext) != header.payload_len:
        raise PacketError("opened payload length mismatch")
    return OpenedPacket(header=header, plaintext=plaintext, raw=raw)


def looks_like_packet(blob: BytesLike) -> bool:
    raw = _as_bytes(blob)
    return len(raw) >= HEADER_SIZE and raw[:4] == MAGIC


__all__ = [
    "HEADER_SIZE",
    "MAGIC",
    "PACKET_CONTENT_TYPES",
    "PACKET_PATHS",
    "FixedHeader128",
    "OpenedPacket",
    "PacketError",
    "SvmKeyError",
    "aead_open",
    "aead_seal",
    "looks_like_packet",
    "open_packet",
    "seal_packet",
    "svm_key_root",
    "verify_svm_commitment",
]
