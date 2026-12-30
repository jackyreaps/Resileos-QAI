"""Token-bounded compression of structured internal results."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_json(obj: Any) -> str:
    return json.dumps(
        _canonicalize(obj),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def digest(output: Any, max_tokens: int = 200) -> str:
    """Return canonical JSON, or a hash-prefixed summary when large."""
    raw = canonical_json(output)
    budget = max(1, int(max_tokens)) * 4
    if len(raw) <= budget:
        return raw
    digest_hex = hashlib.sha3_256(raw.encode("utf-8")).hexdigest()
    conclusion = "n/a"
    keys: list[str] = []
    if isinstance(output, dict):
        conclusion = str(output.get("conclusion", output.get("status", "n/a")))
        keys = [str(k) for k in sorted(output, key=str)[:8]]
    return (
        f"Result: {conclusion}\n"
        f"Key: {keys}\n"
        f"Hash: {digest_hex[:16]}\n"
        f"SHA3-256: {digest_hex}"
    )


def _canonicalize(obj: Any) -> Any:
    if hasattr(obj, "to_dict"):
        return _canonicalize(obj.to_dict())
    if isinstance(obj, dict):
        return {str(k): _canonicalize(obj[k]) for k in sorted(obj, key=str)}
    if isinstance(obj, (list, tuple)):
        return [_canonicalize(x) for x in obj]
    if isinstance(obj, float):
        r = round(obj, 12)
        return 0.0 if r == 0.0 else r
    if isinstance(obj, (str, int, bool)) or obj is None:
        return obj
    return str(obj)
