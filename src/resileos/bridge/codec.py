"""Lossless cross-domain spec compression. Same input → same output."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from resileos.bridge.domains import reverse_table, table_for

_SEP = "|"
_EQ = "="


def encode(spec: dict[str, Any], domain: str) -> str:
    """Full spec → compact string. Keys sorted for bit-stable output."""
    if not isinstance(spec, dict):
        raise TypeError("spec must be a dict")
    table = table_for(domain)
    parts = [domain]
    for key in sorted(spec, key=str):
        parts.append(f"{_escape(str(key))}{_EQ}{_encode_value(spec[key], table.get(key))}")
    return _SEP.join(parts)


def decode(encoded: str, hades_cache: Any = None) -> dict[str, Any]:
    """Compact string → full spec. Optional Hades-style cache hit/store."""
    cached = _cache_get(hades_cache, encoded)
    if cached is not None:
        return cached
    if not encoded:
        raise ValueError("empty encoding")
    chunks = _split_escaped(encoded, _SEP)
    domain = chunks[0]
    rev = reverse_table(domain)
    spec: dict[str, Any] = {}
    for chunk in chunks[1:]:
        if not chunk:
            continue
        key_raw, eq, value_raw = _partition_escaped(chunk, _EQ)
        if not eq:
            raise ValueError(f"malformed codec field: {chunk!r}")
        key = _unescape(key_raw)
        spec[key] = _decode_value(value_raw, rev.get(key))
    _cache_set(hades_cache, encoded, spec)
    return spec


def ref_hash(spec: dict[str, Any], domain: str, n: int = 12) -> str:
    """Stable SHA3-256 prefix of the canonical encoding."""
    digest = hashlib.sha3_256(encode(spec, domain).encode("utf-8")).hexdigest()
    return digest[:n]


def _encode_value(val: Any, mapping: dict[Any, str] | None) -> str:
    if val is None:
        return "n"
    if isinstance(val, bool):
        return "b1" if val else "b0"
    if isinstance(val, int) and not isinstance(val, bool):
        return f"i{val}"
    if isinstance(val, float):
        return "f" + format(val, ".17g")
    if isinstance(val, str):
        if mapping and val in mapping:
            return "v" + _escape(str(mapping[val]))
        return "s" + _escape(val)
    if isinstance(val, (list, tuple, dict)):
        blob = json.dumps(val, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return "j" + _escape(blob)
    return "s" + _escape(str(val))


def _decode_value(raw: str, mapping: dict[str, Any] | None) -> Any:
    if raw == "n":
        return None
    if raw == "b1":
        return True
    if raw == "b0":
        return False
    tag, rest = raw[:1], raw[1:]
    if tag == "i":
        return int(rest)
    if tag == "f":
        return float(rest)
    if tag == "v":
        code = _unescape(rest)
        if mapping and code in mapping:
            return mapping[code]
        return code
    if tag == "s":
        return _unescape(rest)
    if tag == "j":
        return json.loads(_unescape(rest))
    raise ValueError(f"unknown codec value tag in {raw!r}")


def _escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(_SEP, "\\p")
        .replace(_EQ, "\\e")
    )


def _unescape(text: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            nxt = text[i + 1]
            if nxt == "\\":
                out.append("\\")
            elif nxt == "p":
                out.append(_SEP)
            elif nxt == "e":
                out.append(_EQ)
            else:
                out.append(nxt)
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _split_escaped(text: str, sep: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            buf.append(ch)
            buf.append(text[i + 1])
            i += 2
            continue
        if ch == sep:
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return parts


def _partition_escaped(text: str, sep: str) -> tuple[str, str, str]:
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch == sep:
            return text[:i], sep, text[i + 1 :]
        i += 1
    return text, "", ""


def _cache_get(cache: Any, key: str) -> dict[str, Any] | None:
    if cache is None:
        return None
    if isinstance(cache, dict):
        hit = cache.get(key)
        return dict(hit) if isinstance(hit, dict) else None
    getter = getattr(cache, "get", None)
    if callable(getter):
        hit = getter(key)
        return dict(hit) if isinstance(hit, dict) else None
    return None


def _cache_set(cache: Any, key: str, value: dict[str, Any]) -> None:
    if cache is None:
        return
    stored = dict(value)
    if isinstance(cache, dict):
        cache[key] = stored
        return
    setter = getattr(cache, "set", None)
    if callable(setter):
        setter(key, stored)
