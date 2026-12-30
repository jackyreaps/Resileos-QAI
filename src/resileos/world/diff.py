"""Scene versioning. ``added`` is a dict; apply never mutates the base."""
from __future__ import annotations

import copy
from typing import Any


def diff(scene_a: dict[str, Any], scene_b: dict[str, Any]) -> dict[str, Any]:
    """Return added/removed/moved/changed so apply_diff can reconstruct B."""
    keys_a = set(scene_a)
    keys_b = set(scene_b)
    added = {k: copy.deepcopy(scene_b[k]) for k in sorted(keys_b - keys_a)}
    removed = sorted(keys_a - keys_b)
    moved: dict[str, tuple[Any, Any]] = {}
    changed: dict[str, dict[str, Any]] = {}
    for k in sorted(keys_a & keys_b):
        a = scene_a[k]
        b = scene_b[k]
        a_t = a.get("transform") if isinstance(a, dict) else None
        b_t = b.get("transform") if isinstance(b, dict) else None
        if a_t != b_t:
            moved[k] = (copy.deepcopy(a_t), copy.deepcopy(b_t))
        if isinstance(a, dict) and isinstance(b, dict):
            field_delta = {}
            for field in sorted(set(a) | set(b)):
                if field == "transform":
                    continue
                if a.get(field) != b.get(field):
                    field_delta[field] = copy.deepcopy(b.get(field))
            if field_delta:
                changed[k] = field_delta
        elif a != b:
            changed[k] = copy.deepcopy(b)
    return {
        "added": added,
        "removed": removed,
        "moved": moved,
        "changed": changed,
    }


def apply_diff(scene: dict[str, Any], delta: dict[str, Any]) -> dict[str, Any]:
    """Reconstruct a scene from base + diff without mutating ``scene``."""
    result = copy.deepcopy(scene)
    added = delta.get("added", {})
    if isinstance(added, dict):
        for k in sorted(added):
            result[k] = copy.deepcopy(added[k])
    else:
        raise TypeError("diff['added'] must be a dict of node_id → node_data")
    for k in delta.get("removed", []):
        result.pop(k, None)
    for k, pair in delta.get("moved", {}).items():
        if k not in result:
            continue
        new_t = pair[1] if isinstance(pair, (list, tuple)) and len(pair) == 2 else pair
        node = result[k]
        if isinstance(node, dict):
            node["transform"] = copy.deepcopy(new_t)
        result[k] = node
    for k, fields in delta.get("changed", {}).items():
        if k not in result:
            continue
        node = result[k]
        if isinstance(node, dict) and isinstance(fields, dict):
            for field, value in fields.items():
                node[field] = copy.deepcopy(value)
            result[k] = node
        else:
            result[k] = copy.deepcopy(fields)
    return result
