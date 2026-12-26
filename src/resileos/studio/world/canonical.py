"""Deterministic JSON and scene-graph hashing."""
from __future__ import annotations

import hashlib
import json
from typing import Any

FLOAT_PRECISION = 6


def _canonicalize(obj: Any) -> Any:
    """Recursively normalize to a canonical JSON-safe form."""
    if hasattr(obj, "to_dict"):
        return _canonicalize(obj.to_dict())
    if isinstance(obj, dict):
        return {str(k): _canonicalize(obj[k]) for k in sorted(obj.keys(), key=str)}
    if isinstance(obj, (list, tuple)):
        # Preserve order — nodes/edges are sorted by id in SceneBuilder.
        return [_canonicalize(x) for x in obj]
    if isinstance(obj, float):
        # Round to fixed precision; coerce -0.0 to 0.0 so hashes don't diverge.
        r = round(obj, FLOAT_PRECISION)
        if r == 0.0:
            r = 0.0
        return r
    if isinstance(obj, (str, int, bool)) or obj is None:
        return obj
    raise TypeError(f"canonicalize: unsupported type {type(obj).__name__}")


def canonical_json(obj: Any) -> str:
    """Deterministic JSON string. Same object → same bytes across machines."""
    return json.dumps(
        _canonicalize(obj),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def scene_graph_hash(graph) -> str:
    """SHA-256 over the canonical form, excluding the hash field itself."""
    d = graph.to_dict() if hasattr(graph, "to_dict") else graph
    # Strip any pre-existing hash so repeated calls are idempotent.
    meta = dict(d.get("meta", {}))
    meta.pop("scene_graph_hash", None)
    body = dict(d)
    body["meta"] = meta
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
