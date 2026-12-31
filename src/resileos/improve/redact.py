"""Strip secrets, tokens, emails, and user content from report payloads."""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit, urlunsplit

_EMAIL = re.compile(r"\b[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}\b", re.I)
_BEARER = re.compile(r"(?i)\b(bearer\s+)[A-Z0-9._\-+/=]{8,}")
_ASSIGNED_SECRET = re.compile(
    r"(?i)\b(api[_-]?key|secret|token|password|passwd|authorization|webhook[_-]?secret)"
    r"(\s*[:=]\s*)([^\s,;]+)"
)
_LONG_TOKEN = re.compile(r"\b(?:sk|rk|whsec|ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_\-]{8,}\b")
_HEX_KEY = re.compile(r"\b[a-f0-9]{32,}\b", re.I)
_JWT = re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b")
_QUERY = re.compile(r"\?.*$")

_REDACTED = "[redacted]"


def redact_text(value: Any, *, limit: int = 1200) -> str:
    text = str(value or "")
    text = _EMAIL.sub(_REDACTED, text)
    text = _BEARER.sub(r"\1" + _REDACTED, text)
    text = _ASSIGNED_SECRET.sub(r"\1\2" + _REDACTED, text)
    text = _LONG_TOKEN.sub(_REDACTED, text)
    text = _JWT.sub(_REDACTED, text)
    text = _HEX_KEY.sub(_REDACTED, text)
    text = text.replace("\x00", "")
    if len(text) > limit:
        return text[: limit - 3] + "..."
    return text


def redact_path(path: Any) -> str:
    raw = str(path or "").strip() or "/"
    raw = _QUERY.sub("", raw)
    try:
        parts = urlsplit(raw)
        if parts.scheme or parts.netloc:
            raw = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    except ValueError:
        pass
    cleaned = redact_text(raw, limit=200)
    if not cleaned.startswith("/"):
        cleaned = "/" + cleaned.lstrip("/")
    return cleaned[:200]


def redact_obj(value: Any, *, depth: int = 0) -> Any:
    if depth > 6:
        return _REDACTED
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            name = str(key)
            if re.search(r"(?i)(secret|token|password|authorization|cookie|email|api[_-]?key)", name):
                out[name] = _REDACTED
            else:
                out[name] = redact_obj(item, depth=depth + 1)
        return out
    if isinstance(value, (list, tuple)):
        return [redact_obj(item, depth=depth + 1) for item in list(value)[:20]]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return redact_text(value)


def payload_has_secret_or_pii(blob: str) -> bool:
    text = str(blob or "")
    if _EMAIL.search(text):
        return True
    if _LONG_TOKEN.search(text) or _JWT.search(text):
        return True
    for match in _BEARER.finditer(text):
        if _REDACTED not in match.group(0):
            return True
    for match in _ASSIGNED_SECRET.finditer(text):
        if match.group(3) != _REDACTED:
            return True
    return False
