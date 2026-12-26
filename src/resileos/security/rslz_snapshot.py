"""Portable ``.rslz`` state snapshots.

A snapshot is canonical JSON plus a server-only HMAC-SHA3-256 signature.
Metadata binds the payload to a Golden Spiral ``key_id``, the exporting
``account_hash``, and ``prev_checkpoint_hash``. Import is fail-closed:
oversize bodies, non-finite numbers, out-of-bound norms, non-PSD
matrices, dimension mismatches, bad signatures, and cross-account
imports (unless ``portable_public`` is true) are rejected.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import time
from typing import Any, Mapping

import numpy as np

from resileos.security.golden_rotation import (
    account_hash as hash_account,
    key_id as golden_key_id,
    prev_checkpoint_hash as hash_checkpoint,
)

FORMAT = "rslz"
MAGIC = "RSLZ"
VERSION = 1
DEFAULT_MAX_BYTES = 1_048_576
DEFAULT_MAX_DIM = 256
DEFAULT_MAX_VECTOR_NORM = 1.0e6
DEFAULT_MAX_MATRIX_NORM = 1.0e6
PSD_TOL = 1.0e-8
GENESIS_CHECKPOINT = b"resileos.rslz.genesis.v1"

_DEV_SIGNING_FALLBACK = hashlib.sha3_256(b"resileos-dev-snapshot-signing-v1").digest()
_PRODUCTION_MARKERS = frozenset({"prod", "production"})
_SIGNING_ENV = "RESILEOS_SNAPSHOT_SIGNING_SECRET"
_HEX64 = frozenset("0123456789abcdef")


class SnapshotError(ValueError):
    """Raised when a snapshot cannot be built, signed, or imported."""

    def __init__(self, message: str, *, status: int = 400, code: str = "snapshot_rejected"):
        super().__init__(message)
        self.status = int(status)
        self.code = str(code)


class SnapshotKeyError(RuntimeError):
    """Raised when the snapshot signing secret is missing in production."""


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


def _decode_secret(raw: str) -> bytes:
    text = raw.strip()
    if len(text) == 64 and all(c in "0123456789abcdefABCDEF" for c in text):
        return bytes.fromhex(text)
    return hashlib.sha3_256(text.encode("utf-8")).digest()


def signing_secret(environ: Mapping[str, str] | None = None) -> bytes:
    """Return the 32-byte snapshot signing secret.

    ``RESILEOS_SNAPSHOT_SIGNING_SECRET`` wins when set. A deterministic
    development fallback is used only outside production. Production
    fails closed when the secret is unset.
    """
    env = _env_map(environ)
    raw = str(env.get(_SIGNING_ENV, "")).strip()
    if raw:
        return _decode_secret(raw)
    if _is_production(env):
        raise SnapshotKeyError(f"{_SIGNING_ENV} is required in production")
    return _DEV_SIGNING_FALLBACK


def max_payload_bytes(environ: Mapping[str, str] | None = None) -> int:
    env = _env_map(environ)
    raw = str(env.get("RESILEOS_RSLZ_MAX_BYTES", "")).strip()
    if not raw:
        return DEFAULT_MAX_BYTES
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_MAX_BYTES
    return value if value > 0 else DEFAULT_MAX_BYTES


def max_dim(environ: Mapping[str, str] | None = None) -> int:
    env = _env_map(environ)
    raw = str(env.get("RESILEOS_RSLZ_MAX_DIM", "")).strip()
    if not raw:
        return DEFAULT_MAX_DIM
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_MAX_DIM
    return value if value > 0 else DEFAULT_MAX_DIM


def _is_hex64(value: Any) -> bool:
    text = str(value or "").strip().lower()
    return len(text) == 64 and all(c in _HEX64 for c in text)


def canonical_json(obj: Any) -> str:
    """Deterministic JSON: sorted keys, compact separators, no NaN/Inf."""
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def canonical_bytes(obj: Any) -> bytes:
    return canonical_json(obj).encode("utf-8")


def genesis_checkpoint_hash() -> str:
    return hash_checkpoint(GENESIS_CHECKPOINT)


def snapshot_key_id(
    *,
    epoch: int = 0,
    environ: Mapping[str, str] | None = None,
) -> str:
    return golden_key_id(signing_secret(environ), epoch=int(epoch))


def default_payload(dim: int = 4) -> dict[str, Any]:
    n = int(dim)
    if n <= 0:
        raise SnapshotError("dim must be > 0")
    eye = np.eye(n, dtype=np.float64)
    return {
        "dim": n,
        "vector": [0.0] * n,
        "covariance": eye.tolist(),
        "metric": eye.tolist(),
        "checkpoint": "genesis",
        "steps": 0,
        "hdrift_escalations": 0,
    }


def _reject_nonfinite(value: Any, path: str) -> None:
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return
    if isinstance(value, int) and not isinstance(value, bool):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise SnapshotError(f"non-finite number at {path}", code="non_finite")
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            _reject_nonfinite(item, f"{path}.{key}")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _reject_nonfinite(item, f"{path}[{index}]")
        return
    raise SnapshotError(f"unsupported value at {path}", code="invalid_payload")


def _as_float_vector(value: Any, *, dim: int, name: str) -> np.ndarray:
    if not isinstance(value, (list, tuple)):
        raise SnapshotError(f"{name} must be a list", code="dimension_mismatch")
    if len(value) != dim:
        raise SnapshotError(
            f"{name} length {len(value)} does not match dim {dim}",
            code="dimension_mismatch",
        )
    try:
        arr = np.asarray(value, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise SnapshotError(f"{name} must be numeric", code="invalid_payload") from exc
    if arr.shape != (dim,):
        raise SnapshotError(f"{name} must be a length-{dim} vector", code="dimension_mismatch")
    if not np.all(np.isfinite(arr)):
        raise SnapshotError(f"{name} contains a non-finite number", code="non_finite")
    return arr


def _as_square_matrix(value: Any, *, dim: int, name: str) -> np.ndarray:
    if not isinstance(value, (list, tuple)) or len(value) != dim:
        raise SnapshotError(
            f"{name} must be a {dim}x{dim} matrix",
            code="dimension_mismatch",
        )
    rows: list[list[float]] = []
    for index, row in enumerate(value):
        if not isinstance(row, (list, tuple)) or len(row) != dim:
            raise SnapshotError(
                f"{name}[{index}] must have length {dim}",
                code="dimension_mismatch",
            )
        rows.append(list(row))
    try:
        arr = np.asarray(rows, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise SnapshotError(f"{name} must be numeric", code="invalid_payload") from exc
    if arr.shape != (dim, dim):
        raise SnapshotError(f"{name} must be {dim}x{dim}", code="dimension_mismatch")
    if not np.all(np.isfinite(arr)):
        raise SnapshotError(f"{name} contains a non-finite number", code="non_finite")
    return arr


def _require_psd(matrix: np.ndarray, name: str) -> None:
    if not np.allclose(matrix, matrix.T, atol=PSD_TOL, rtol=0.0):
        raise SnapshotError(f"{name} must be symmetric", code="not_psd")
    try:
        eigenvalues = np.linalg.eigvalsh(matrix)
    except np.linalg.LinAlgError as exc:
        raise SnapshotError(f"{name} eigenvalue check failed", code="not_psd") from exc
    if not np.all(np.isfinite(eigenvalues)):
        raise SnapshotError(f"{name} eigenvalues are non-finite", code="non_finite")
    if float(np.min(eigenvalues)) < -PSD_TOL:
        raise SnapshotError(f"{name} is not positive semidefinite", code="not_psd")


def validate_payload(
    payload: Any,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Validate dimensions, finite values, norms, and PSD matrices."""
    if not isinstance(payload, Mapping):
        raise SnapshotError("payload must be an object", code="invalid_payload")
    _reject_nonfinite(payload, "payload")
    try:
        dim = int(payload.get("dim"))
    except (TypeError, ValueError) as exc:
        raise SnapshotError("payload.dim must be an integer", code="dimension_mismatch") from exc
    limit = max_dim(environ)
    if dim <= 0 or dim > limit:
        raise SnapshotError(
            f"payload.dim must be in 1..{limit}",
            code="dimension_mismatch",
        )
    vector = _as_float_vector(payload.get("vector"), dim=dim, name="payload.vector")
    covariance = _as_square_matrix(
        payload.get("covariance"), dim=dim, name="payload.covariance"
    )
    metric = _as_square_matrix(payload.get("metric"), dim=dim, name="payload.metric")
    vector_norm = float(np.linalg.norm(vector))
    if vector_norm > DEFAULT_MAX_VECTOR_NORM:
        raise SnapshotError("payload.vector exceeds the norm bound", code="norm_bound")
    if float(np.linalg.norm(covariance, ord="fro")) > DEFAULT_MAX_MATRIX_NORM:
        raise SnapshotError("payload.covariance exceeds the norm bound", code="norm_bound")
    if float(np.linalg.norm(metric, ord="fro")) > DEFAULT_MAX_MATRIX_NORM:
        raise SnapshotError("payload.metric exceeds the norm bound", code="norm_bound")
    _require_psd(covariance, "payload.covariance")
    _require_psd(metric, "payload.metric")
    steps = payload.get("steps", 0)
    hdrift = payload.get("hdrift_escalations", 0)
    try:
        steps_i = int(steps)
        hdrift_i = int(hdrift)
    except (TypeError, ValueError) as exc:
        raise SnapshotError("steps and hdrift_escalations must be integers") from exc
    if steps_i < 0 or hdrift_i < 0:
        raise SnapshotError("steps and hdrift_escalations must be >= 0")
    checkpoint = str(payload.get("checkpoint") or "genesis")
    return {
        "dim": dim,
        "vector": [float(x) for x in vector.tolist()],
        "covariance": [[float(x) for x in row] for row in covariance.tolist()],
        "metric": [[float(x) for x in row] for row in metric.tolist()],
        "checkpoint": checkpoint,
        "steps": steps_i,
        "hdrift_escalations": hdrift_i,
    }


def _unsigned_body(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    body = {key: snapshot[key] for key in snapshot if key != "signature"}
    return body


def sign_snapshot(
    body: Mapping[str, Any],
    *,
    environ: Mapping[str, str] | None = None,
) -> str:
    secret = signing_secret(environ)
    message = canonical_bytes(_unsigned_body(body))
    return hmac.new(secret, message, hashlib.sha3_256).hexdigest()


def verify_signature(
    snapshot: Mapping[str, Any],
    *,
    environ: Mapping[str, str] | None = None,
) -> None:
    signature = str(snapshot.get("signature") or "").strip().lower()
    if not _is_hex64(signature):
        raise SnapshotError("snapshot signature is missing or malformed", code="bad_signature")
    expected = sign_snapshot(snapshot, environ=environ)
    if not hmac.compare_digest(signature, expected):
        raise SnapshotError("snapshot signature rejected", code="bad_signature")


def build_snapshot(
    payload: Mapping[str, Any],
    *,
    account: str,
    prev_checkpoint: str | None = None,
    portable_public: bool = False,
    epoch: int = 0,
    created_at_ms: int | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build and sign a portable snapshot for ``account``."""
    clean = validate_payload(payload, environ=environ)
    acct = hash_account(account)
    prev = str(prev_checkpoint or "").strip().lower() or genesis_checkpoint_hash()
    if not _is_hex64(prev):
        prev = hash_checkpoint(prev)
    body = {
        "magic": MAGIC,
        "format": FORMAT,
        "version": VERSION,
        "key_id": snapshot_key_id(epoch=epoch, environ=environ),
        "account_hash": acct,
        "prev_checkpoint_hash": prev,
        "portable_public": bool(portable_public),
        "epoch": int(epoch),
        "created_at_ms": int(time.time() * 1000) if created_at_ms is None else int(created_at_ms),
        "payload": clean,
    }
    body["signature"] = sign_snapshot(body, environ=environ)
    encoded = canonical_bytes(body)
    if len(encoded) > max_payload_bytes(environ):
        raise SnapshotError("snapshot exceeds the payload size cap", status=413, code="oversize")
    return body


def parse_snapshot_bytes(
    raw: bytes,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    blob = bytes(raw)
    cap = max_payload_bytes(environ)
    if len(blob) > cap:
        raise SnapshotError(
            f"snapshot exceeds the {cap}-byte size cap",
            status=413,
            code="oversize",
        )
    if not blob.strip():
        raise SnapshotError("snapshot body is empty")
    try:
        parsed = json.loads(blob.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SnapshotError("snapshot is not valid JSON") from exc
    if isinstance(parsed, Mapping) and "snapshot" in parsed and "payload" not in parsed:
        parsed = parsed["snapshot"]
    if not isinstance(parsed, dict):
        raise SnapshotError("snapshot must be a JSON object")
    return parsed


def import_snapshot(
    raw: bytes | Mapping[str, Any],
    *,
    account: str,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Validate and return a snapshot payload bound to ``account``."""
    if isinstance(raw, Mapping):
        snapshot = dict(raw)
        _reject_nonfinite(snapshot, "snapshot")
        encoded = canonical_bytes(snapshot)
        if len(encoded) > max_payload_bytes(environ):
            raise SnapshotError(
                "snapshot exceeds the payload size cap",
                status=413,
                code="oversize",
            )
    else:
        snapshot = parse_snapshot_bytes(raw, environ=environ)
        _reject_nonfinite(snapshot, "snapshot")

    if str(snapshot.get("magic") or "") != MAGIC:
        raise SnapshotError("snapshot magic must be RSLZ")
    if str(snapshot.get("format") or "") != FORMAT:
        raise SnapshotError("snapshot format must be rslz")
    try:
        version = int(snapshot.get("version"))
    except (TypeError, ValueError) as exc:
        raise SnapshotError("snapshot version is invalid") from exc
    if version != VERSION:
        raise SnapshotError("unsupported snapshot version")

    for field in ("key_id", "account_hash", "prev_checkpoint_hash"):
        if not _is_hex64(snapshot.get(field)):
            raise SnapshotError(f"snapshot {field} must be 64 hex characters")

    expected_key = snapshot_key_id(epoch=int(snapshot.get("epoch") or 0), environ=environ)
    if str(snapshot.get("key_id")).lower() != expected_key:
        raise SnapshotError("snapshot key_id does not match the server Golden Spiral key")

    verify_signature(snapshot, environ=environ)

    portable = bool(snapshot.get("portable_public") is True)
    caller = hash_account(account)
    bound = str(snapshot.get("account_hash")).lower()
    if not portable and bound != caller:
        raise SnapshotError(
            "snapshot account_hash does not match the signed-in account",
            status=403,
            code="wrong_account",
        )

    payload = validate_payload(snapshot.get("payload"), environ=environ)
    return {
        "snapshot": snapshot,
        "payload": payload,
        "account_hash": bound,
        "portable_public": portable,
        "key_id": str(snapshot.get("key_id")).lower(),
        "prev_checkpoint_hash": str(snapshot.get("prev_checkpoint_hash")).lower(),
    }


def dumps_snapshot(snapshot: Mapping[str, Any]) -> bytes:
    return canonical_bytes(snapshot)


__all__ = [
    "DEFAULT_MAX_BYTES",
    "FORMAT",
    "MAGIC",
    "VERSION",
    "SnapshotError",
    "SnapshotKeyError",
    "build_snapshot",
    "canonical_json",
    "default_payload",
    "dumps_snapshot",
    "genesis_checkpoint_hash",
    "import_snapshot",
    "max_payload_bytes",
    "parse_snapshot_bytes",
    "sign_snapshot",
    "signing_secret",
    "snapshot_key_id",
    "validate_payload",
    "verify_signature",
]
