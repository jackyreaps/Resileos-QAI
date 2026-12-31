"""Styx-scrubbed `.rslz` export. Portable payloads carry zero secrets."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from resileos.agents.styx_ferry import FORBIDDEN_EXPORT_KEYS, StyxFerryBoundary

_SECRET_KEY_RE = re.compile(
    r"(token|api[_-]?key|secret|password|cookie|authorization|ciphertext|"
    r"vault|private[_-]?key|refresh[_-]?token|access[_-]?token|session[_-]?id|"
    r"master[_-]?key|obol[_-]?secret|bound[_-]?secret)",
    re.IGNORECASE,
)
_SECRET_VALUE_RE = re.compile(
    r"(sk-[A-Za-z0-9]{8,}|Bearer\s+[A-Za-z0-9._\-]+|api[_-]?key\s*[:=]\s*\S+)",
    re.IGNORECASE,
)


class ExportRejected(ValueError):
    """Raised when a payload still contains secrets after scrubbing checks."""


class SecurityViolation(PermissionError):
    """Raised when export would leak secrets. The file is not written."""


def _looks_like_secret_key(key: str) -> bool:
    if _SECRET_KEY_RE.search(str(key)):
        return True
    return any(re.search(pattern, str(key), re.IGNORECASE) for pattern in FORBIDDEN_EXPORT_KEYS)


def _scrub(value: Any, *, path: str = "") -> Any:
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            name = str(key)
            if _looks_like_secret_key(name):
                continue
            cleaned[name] = _scrub(item, path=f"{path}.{name}" if path else name)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [_scrub(item, path=path) for item in value]
    if isinstance(value, (bytes, bytearray, memoryview)):
        raise ExportRejected(f"refusing to export raw bytes at {path or 'root'}")
    if isinstance(value, str) and _SECRET_VALUE_RE.search(value):
        raise ExportRejected(f"refusing to export secret-looking value at {path or 'root'}")
    return copy.deepcopy(value)


def contains_secret_material(payload: Any) -> bool:
    """True when a forbidden key or secret-looking value remains."""
    if isinstance(payload, dict):
        for key, item in payload.items():
            if _looks_like_secret_key(str(key)):
                return True
            if contains_secret_material(item):
                return True
        return False
    if isinstance(payload, (list, tuple)):
        return any(contains_secret_material(item) for item in payload)
    if isinstance(payload, str) and _SECRET_VALUE_RE.search(payload):
        return True
    return False


def strip_for_rslz_export(payload: Any) -> Any:
    """Return a deep-scrubbed copy safe to write into a portable `.rslz`.

    Tokens, API keys, cookies, secrets, and vault ciphertexts are removed.
    Remaining secret-looking values fail closed.
    """
    scrubbed = _scrub(payload)
    if contains_secret_material(scrubbed):
        raise ExportRejected("exported .rslz payload still contains secret material")
    return scrubbed


def export_soul_manifest(manifest: Any, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    namespaces = manifest.to_rslz_namespaces() if hasattr(manifest, "to_rslz_namespaces") else dict(manifest)
    body = {
        "format": "rslz.soul.v1",
        "namespaces": namespaces,
        "soul": manifest.to_dict() if hasattr(manifest, "to_dict") else dict(manifest),
    }
    if extra:
        body["extra"] = extra
    return strip_for_rslz_export(body)


def _assert_no_secrets(payload: Any, vault: Any = None) -> None:
    blob = json.dumps(payload, default=str)
    if contains_secret_material(payload):
        raise SecurityViolation("export contains secret material")
    if _SECRET_VALUE_RE.search(blob):
        raise SecurityViolation("export contains a secret-looking value")
    if vault is not None:
        cipher_map = vault.ciphertext_map() if hasattr(vault, "ciphertext_map") else {}
        for blob_bytes in cipher_map.values():
            hexed = blob_bytes.hex()
            if hexed and hexed in blob:
                raise SecurityViolation("export contains vault ciphertext")
            try:
                plain = vault.get(next(name for name, raw in cipher_map.items() if raw == blob_bytes))
            except Exception:
                plain = b""
            if plain and plain.decode("utf-8", errors="ignore") in blob:
                raise SecurityViolation("export contains a vault secret")


def export(
    payload: Any,
    *,
    path: str | Path | None = None,
    vault: Any = None,
    ferry: StyxFerryBoundary | None = None,
) -> dict[str, Any]:
    """Scrub and optionally write a `.rslz` payload.

    ``_assert_no_secrets`` runs before any write. A violation raises
    ``SecurityViolation`` and leaves the destination untouched.
    """
    body = payload.to_dict() if hasattr(payload, "to_dict") else payload
    _assert_no_secrets(body, vault=vault)
    if ferry is not None:
        scrubbed = ferry.scrub_export(body)
    else:
        scrubbed = strip_for_rslz_export(body)
    _assert_no_secrets(scrubbed, vault=vault)
    result = scrubbed if isinstance(scrubbed, dict) else {"payload": scrubbed}
    if path is not None:
        destination = Path(path)
        destination.write_text(json.dumps(result, sort_keys=True, indent=2), encoding="utf-8")
    return result
