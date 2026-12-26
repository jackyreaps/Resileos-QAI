"""Pure-Python LALS/ZRC masking adapter.

LALS (Lattice Affine Linear Scramble) applies a per-byte odd affine map
over GF(256). ZRC (Z-order Rotation Cipher) then permutes bytes with a
golden-ratio / Morton-style rotation derived from the mask key. Both
steps are deterministic and invertible.

The module talks to a backend protocol so a future Unix-domain-socket
``lean_bridge.py`` can replace the pure-Python implementation without
changing callers. Instance 1 ships only the pure-Python backend.
"""
from __future__ import annotations

import hashlib
import hmac
from typing import Protocol

from resileos.security.golden_rotation import PHI, golden_spiral_index

BytesLike = bytes | bytearray | memoryview


class LalsZrcBackend(Protocol):
    """Masking backend. A future Lean bridge implements the same methods."""

    name: str

    def mask(self, data: bytes, key: bytes) -> bytes: ...

    def unmask(self, data: bytes, key: bytes) -> bytes: ...


def _as_bytes(value: BytesLike) -> bytes:
    return bytes(value)


def _require_key(key: BytesLike) -> bytes:
    raw = _as_bytes(key)
    if not raw:
        raise ValueError("LALS/ZRC key must be non-empty")
    return raw


def _keystream(key: bytes, label: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(
            key,
            label + counter.to_bytes(4, "big"),
            hashlib.sha3_256,
        ).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def _odd_multipliers(key: bytes, length: int) -> list[int]:
    stream = _keystream(key, b"lals.affine.a.v1", length)
    # Odd bytes are units in GF(256) under multiplication mod 256? No:
    # multiplication mod 256 is invertible iff the multiplier is odd.
    return [(byte | 1) for byte in stream]


def _addends(key: bytes, length: int) -> list[int]:
    return list(_keystream(key, b"lals.affine.b.v1", length))


def _modinv_odd(a: int) -> int:
    """Inverse of an odd byte modulo 256 (extended Euclid)."""
    t, new_t = 0, 1
    r, new_r = 256, a & 0xFF
    while new_r:
        quotient = r // new_r
        t, new_t = new_t, t - quotient * new_t
        r, new_r = new_r, r - quotient * new_r
    if r != 1:
        raise ValueError("affine multiplier is not invertible")
    return t % 256


def _z_order_rotate_index(index: int, length: int, step: int) -> int:
    """Golden Z-order rotation of a byte index."""
    if length <= 0:
        return 0
    mixed = index ^ ((index * 0x9E3779B9) & 0xFFFFFFFF)
    rotated = golden_spiral_index(step + mixed, length)
    return (rotated + int(index * PHI)) % length


def _permutation(key: bytes, length: int) -> list[int]:
    """Deterministic permutation of ``range(length)`` from the mask key."""
    if length <= 1:
        return list(range(length))
    seed = int.from_bytes(
        hmac.new(key, b"zrc.perm.v1", hashlib.sha3_256).digest()[:8],
        "big",
    )
    order = list(range(length))
    for i in range(length - 1, 0, -1):
        j = _z_order_rotate_index(i, i + 1, seed + i)
        order[i], order[j] = order[j], order[i]
    return order


def _invert_permutation(order: list[int]) -> list[int]:
    inverse = [0] * len(order)
    for src, dst in enumerate(order):
        inverse[dst] = src
    return inverse


class PurePythonLalsZrcBackend:
    """Stdlib LALS affine scramble plus ZRC golden permutation."""

    name = "pure-python"

    def mask(self, data: bytes, key: bytes) -> bytes:
        payload = _as_bytes(data)
        secret = _require_key(key)
        n = len(payload)
        if n == 0:
            return b""
        multipliers = _odd_multipliers(secret, n)
        addends = _addends(secret, n)
        affine = bytes(
            ((multipliers[i] * payload[i]) + addends[i]) & 0xFF for i in range(n)
        )
        order = _permutation(secret, n)
        return bytes(affine[order[i]] for i in range(n))

    def unmask(self, data: bytes, key: bytes) -> bytes:
        payload = _as_bytes(data)
        secret = _require_key(key)
        n = len(payload)
        if n == 0:
            return b""
        order = _permutation(secret, n)
        inverse = _invert_permutation(order)
        unpermuted = bytes(payload[inverse[i]] for i in range(n))
        multipliers = _odd_multipliers(secret, n)
        addends = _addends(secret, n)
        plain = bytearray(n)
        for i in range(n):
            inv = _modinv_odd(multipliers[i])
            plain[i] = (inv * ((unpermuted[i] - addends[i]) & 0xFF)) & 0xFF
        return bytes(plain)


_BACKEND: LalsZrcBackend = PurePythonLalsZrcBackend()


def get_lals_zrc_backend() -> LalsZrcBackend:
    return _BACKEND


def set_lals_zrc_backend(backend: LalsZrcBackend | None) -> LalsZrcBackend:
    """Install a backend. ``None`` restores the pure-Python default.

    A later ``lean_bridge.py`` can call this after opening a Unix-domain
    socket. Callers of ``lals_zrc_mask`` / ``lals_zrc_unmask`` stay the same.
    """
    global _BACKEND
    previous = _BACKEND
    _BACKEND = PurePythonLalsZrcBackend() if backend is None else backend
    return previous


def bind_lean_bridge(backend: LalsZrcBackend) -> LalsZrcBackend:
    """Hook reserved for a future Unix-domain-socket Lean backend."""
    if backend is None:
        raise ValueError("lean bridge backend is required")
    return set_lals_zrc_backend(backend)


def lals_zrc_mask(data: BytesLike, key: BytesLike) -> bytes:
    return get_lals_zrc_backend().mask(_as_bytes(data), _require_key(key))


def lals_zrc_unmask(data: BytesLike, key: BytesLike) -> bytes:
    return get_lals_zrc_backend().unmask(_as_bytes(data), _require_key(key))


__all__ = [
    "LalsZrcBackend",
    "PurePythonLalsZrcBackend",
    "bind_lean_bridge",
    "get_lals_zrc_backend",
    "lals_zrc_mask",
    "lals_zrc_unmask",
    "set_lals_zrc_backend",
]
