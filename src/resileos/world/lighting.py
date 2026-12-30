"""Deterministic inverse-square radiance bake. No real-time GI."""
from __future__ import annotations

from typing import Any

from resileos.world.scene_graph import SceneGraph

_EPS = 1e-6


def bake_lighting(
    scene: SceneGraph | dict[str, Any],
    lights: list[dict[str, Any]],
    resolution: int = 32,
) -> dict[str, tuple[float, float, float]]:
    """Per-node RGB from inverse-square falloff. ``resolution`` is reserved."""
    _ = resolution
    nodes = _iter_nodes(scene)
    result: dict[str, tuple[float, float, float]] = {}
    for node_id, pos in nodes:
        color = [0.0, 0.0, 0.0]
        for light in lights:
            lp = light["position"]
            d2 = _dist2(pos, lp)
            falloff = float(light.get("intensity", 1.0)) / max(d2, _EPS)
            lc = light.get("color", (1.0, 1.0, 1.0))
            color[0] += float(lc[0]) * falloff
            color[1] += float(lc[1]) * falloff
            color[2] += float(lc[2]) * falloff
        result[node_id] = tuple(min(c, 1.0) for c in color)  # type: ignore[misc]
    return result


def _iter_nodes(
    scene: SceneGraph | dict[str, Any],
) -> list[tuple[str, tuple[float, float, float]]]:
    items: list[tuple[str, tuple[float, float, float]]] = []
    if isinstance(scene, SceneGraph):
        for node_id in sorted(scene.nodes):
            t = scene.nodes[node_id].transform
            items.append((node_id, (float(t[0]), float(t[1]), float(t[2]))))
        return items
    raw = scene.get("nodes", scene)
    if isinstance(raw, list):
        keyed = []
        for item in raw:
            node_id = str(item.get("node_id", item.get("id")))
            keyed.append((node_id, item))
        keyed.sort(key=lambda kv: kv[0])
        for node_id, item in keyed:
            t = item.get("transform", (0, 0, 0))
            items.append((node_id, (float(t[0]), float(t[1]), float(t[2]))))
        return items
    for node_id in sorted(raw):
        item = raw[node_id]
        t = item.get("transform", (0, 0, 0)) if isinstance(item, dict) else item.transform
        items.append((str(node_id), (float(t[0]), float(t[1]), float(t[2]))))
    return items


def _dist2(a: tuple, b: tuple) -> float:
    dx = float(a[0]) - float(b[0])
    dy = float(a[1]) - float(b[1])
    dz = float(a[2]) - float(b[2] if len(b) > 2 else 0.0)
    return dx * dx + dy * dy + dz * dz
