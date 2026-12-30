"""AABB + sphere collision. Frozen nodes are never mutated in place."""
from __future__ import annotations

from dataclasses import replace
from typing import Iterable

from resileos.world.scene_graph import Node


def check_collision(a: Node, b: Node) -> bool:
    """Overlap test. ``collider == "none"`` never collides. Scale is respected."""
    if a.collider == "none" or b.collider == "none":
        return False
    if a.collider == "sphere" and b.collider == "sphere":
        return _sphere_sphere(a, b)
    if a.collider == "sphere":
        return _sphere_aabb(a, b)
    if b.collider == "sphere":
        return _sphere_aabb(b, a)
    return _aabb_aabb(a, b)


def resolve(nodes: list[Node], iterations: int = 3) -> list[Node]:
    """Position-based separation. Returns new Node instances."""
    current = list(nodes)
    for _ in range(iterations):
        for i in range(len(current)):
            for j in range(i + 1, len(current)):
                if check_collision(current[i], current[j]):
                    current[i], current[j] = _push_apart(current[i], current[j])
    return current


def physics_step(payload: dict) -> dict:
    """One deterministic physics step from a dict payload."""
    raw_nodes = payload.get("nodes", [])
    nodes = [_coerce_node(n) for n in raw_nodes]
    iterations = int(payload.get("iterations", 3))
    resolved = resolve(nodes, iterations=iterations)
    return {"nodes": [n.to_dict() for n in resolved]}


def _coerce_node(raw: Node | dict) -> Node:
    if isinstance(raw, Node):
        return raw
    return Node.from_dict(raw)


def _center(node: Node) -> tuple[float, float, float]:
    t = node.transform
    return (
        float(t[0]) if len(t) > 0 else 0.0,
        float(t[1]) if len(t) > 1 else 0.0,
        float(t[2]) if len(t) > 2 else 0.0,
    )


def _scale(node: Node) -> tuple[float, float, float]:
    t = node.transform
    sx = abs(float(t[6])) if len(t) > 6 else 1.0
    sy = abs(float(t[7])) if len(t) > 7 else 1.0
    sz = abs(float(t[8])) if len(t) > 8 else 1.0
    return (sx, sy, sz)


def _half(node: Node) -> tuple[float, float, float]:
    sx, sy, sz = _scale(node)
    return (sx * 0.5, sy * 0.5, sz * 0.5)


def _radius(node: Node) -> float:
    hx, hy, hz = _half(node)
    return max(hx, hy, hz)


def _aabb_aabb(a: Node, b: Node) -> bool:
    ax, ay, az = _center(a)
    bx, by, bz = _center(b)
    ahx, ahy, ahz = _half(a)
    bhx, bhy, bhz = _half(b)
    return (
        abs(ax - bx) < (ahx + bhx)
        and abs(ay - by) < (ahy + bhy)
        and abs(az - bz) < (ahz + bhz)
    )


def _sphere_sphere(a: Node, b: Node) -> bool:
    ax, ay, az = _center(a)
    bx, by, bz = _center(b)
    dx, dy, dz = ax - bx, ay - by, az - bz
    r = _radius(a) + _radius(b)
    return (dx * dx + dy * dy + dz * dz) < (r * r)


def _sphere_aabb(sphere: Node, box: Node) -> bool:
    sx, sy, sz = _center(sphere)
    bx, by, bz = _center(box)
    hx, hy, hz = _half(box)
    cx = min(max(sx, bx - hx), bx + hx)
    cy = min(max(sy, by - hy), by + hy)
    cz = min(max(sz, bz - hz), bz + hz)
    dx, dy, dz = sx - cx, sy - cy, sz - cz
    r = _radius(sphere)
    return (dx * dx + dy * dy + dz * dz) < (r * r)


def _push_apart(a: Node, b: Node) -> tuple[Node, Node]:
    ax, ay, az = _center(a)
    bx, by, bz = _center(b)
    dx, dy, dz = ax - bx, ay - by, az - bz
    dist2 = dx * dx + dy * dy + dz * dz
    if dist2 == 0.0:
        dx, dy, dz = 1.0, 0.0, 0.0
        dist2 = 1.0
    dist = dist2**0.5
    overlap = _overlap_depth(a, b, dist)
    push = overlap * 0.5 + 1e-9
    nx, ny, nz = dx / dist, dy / dist, dz / dist
    return (
        _moved(a, ax + nx * push, ay + ny * push, az + nz * push),
        _moved(b, bx - nx * push, by - ny * push, bz - nz * push),
    )


def _overlap_depth(a: Node, b: Node, dist: float) -> float:
    if a.collider == "sphere" and b.collider == "sphere":
        return max(0.0, _radius(a) + _radius(b) - dist)
    ahx, ahy, ahz = _half(a)
    bhx, bhy, bhz = _half(b)
    ax, ay, az = _center(a)
    bx, by, bz = _center(b)
    ox = (ahx + bhx) - abs(ax - bx)
    oy = (ahy + bhy) - abs(ay - by)
    oz = (ahz + bhz) - abs(az - bz)
    return max(0.0, min(ox, oy, oz))


def _moved(node: Node, x: float, y: float, z: float) -> Node:
    t = list(node.transform)
    while len(t) < 9:
        t.append(0.0 if len(t) < 6 else 1.0)
    t[0], t[1], t[2] = x, y, z
    return replace(node, transform=tuple(t))


def nodes_from_iterable(items: Iterable[Node | dict]) -> list[Node]:
    return [_coerce_node(item) for item in items]
