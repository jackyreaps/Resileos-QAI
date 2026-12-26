"""Golden Spiral / φ-based deterministic key rotation primitives.

Upcoming ``.rslz`` portable snapshots can reuse ``key_id``,
``account_hash``, and ``prev_checkpoint_hash`` without importing the
packet envelope. Rotation is a Weyl sequence on φ: successive epochs
land on incommensurate points of the unit interval, then HKDF-style
HMAC-SHA3-256 expands that point into a 32-byte working key.
"""
from __future__ import annotations

import hashlib
import hmac
import math

BytesLike = bytes | bytearray | memoryview | str

PHI = (1.0 + math.sqrt(5.0)) / 2.0
INV_PHI = PHI - 1.0  # φ^{-1} = φ - 1
TWO_PI = 2.0 * math.pi

_KEY_ID_DOMAIN = b"resileos.key_id.v1"
_ACCOUNT_DOMAIN = b"resileos.account.v1"
_CHECKPOINT_DOMAIN = b"resileos.checkpoint.v1"
_ROTATE_DOMAIN = b"resileos.golden.rotate.v1"
_DIGEST = hashlib.sha3_256


def _as_bytes(value: BytesLike) -> bytes:
    if isinstance(value, str):
        return value.encode("utf-8")
    return bytes(value)


def _digest(domain: bytes, material: bytes) -> bytes:
    return _DIGEST(domain + b"\x00" + material).digest()


def key_id(material: BytesLike, *, epoch: int = 0) -> str:
    """Stable hex identifier for a key, optionally bound to a rotation epoch."""
    payload = _as_bytes(material) + int(epoch).to_bytes(8, "big", signed=False)
    return _digest(_KEY_ID_DOMAIN, payload).hex()


def account_hash(account: BytesLike) -> str:
    """Domain-separated SHA3-256 hex digest of an account identifier."""
    return _digest(_ACCOUNT_DOMAIN, _as_bytes(account)).hex()


def prev_checkpoint_hash(checkpoint: BytesLike) -> str:
    """Domain-separated SHA3-256 hex digest of the previous checkpoint bytes."""
    return _digest(_CHECKPOINT_DOMAIN, _as_bytes(checkpoint)).hex()


def golden_fraction(step: int) -> float:
    """Fractional part of ``step * φ``, the 1-D golden-spiral coordinate."""
    n = int(step)
    if n < 0:
        raise ValueError("step must be >= 0")
    return (n * PHI) % 1.0


def golden_angle(step: int) -> float:
    """Golden-angle rotation in radians for ``step``."""
    return TWO_PI * golden_fraction(step)


def golden_spiral_index(step: int, modulus: int) -> int:
    """Map ``step`` onto ``[0, modulus)`` by the golden Weyl sequence."""
    if modulus <= 0:
        raise ValueError("modulus must be > 0")
    return int(golden_fraction(step) * modulus) % modulus


def golden_spiral_point(step: int) -> tuple[float, float]:
    """Unit-disk point on the golden spiral at ``step``.

    Radius grows with ``sqrt(step)`` and is then folded into ``(0, 1]``
    so successive keys stay on a bounded spiral rather than walking off
    to infinity.
    """
    n = int(step)
    if n < 0:
        raise ValueError("step must be >= 0")
    radius = math.sqrt(n + 1.0) * INV_PHI
    radius = radius - math.floor(radius)
    if radius == 0.0:
        radius = INV_PHI
    theta = golden_angle(n)
    return (radius * math.cos(theta), radius * math.sin(theta))


def rotate_key(
    root: BytesLike,
    *,
    step: int,
    key_id: str,
    account_hash: str = "",
    prev_checkpoint_hash: str = "",
    length: int = 32,
) -> bytes:
    """Derive a ``length``-byte working key for ``step`` from ``root``.

    The golden-spiral point and epoch are mixed into HMAC-SHA3-256 so
    the same root yields a distinct key at every rotation without
    storing intermediate material.
    """
    if length <= 0 or length > 64:
        raise ValueError("length must be in 1..64")
    n = int(step)
    if n < 0:
        raise ValueError("step must be >= 0")
    secret = _as_bytes(root)
    if not secret:
        raise ValueError("root must be non-empty")
    x, y = golden_spiral_point(n)
    info = b"|".join(
        [
            _ROTATE_DOMAIN,
            n.to_bytes(8, "big"),
            golden_spiral_index(n, 2**32).to_bytes(4, "big"),
            format(x, ".17g").encode("ascii"),
            format(y, ".17g").encode("ascii"),
            str(key_id).encode("utf-8"),
            str(account_hash).encode("utf-8"),
            str(prev_checkpoint_hash).encode("utf-8"),
        ]
    )
    out = bytearray()
    block = b""
    counter = 1
    while len(out) < length:
        block = hmac.new(
            secret,
            block + info + bytes([counter]),
            hashlib.sha3_256,
        ).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


__all__ = [
    "PHI",
    "INV_PHI",
    "account_hash",
    "golden_angle",
    "golden_fraction",
    "golden_spiral_index",
    "golden_spiral_point",
    "key_id",
    "prev_checkpoint_hash",
    "rotate_key",
]
