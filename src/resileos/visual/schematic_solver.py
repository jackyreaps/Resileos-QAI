"""Deterministic PBD layout. Fixed timestep. Same input → same output."""
from __future__ import annotations

import math
from typing import Any


def solve_layout(
    nodes: list[dict[str, Any]],
    edges: list[tuple[Any, Any]] | list[list[Any]],
    w: float,
    h: float,
    iterations: int = 200,
) -> list[dict[str, Any]]:
    """Place nodes with repulsion, springs, and centering.

    Verlet previous positions start at the current position so the first
    step has zero velocity. Forces accumulate into ``fx``/``fy`` and never
    overwrite ``px``/``py``.
    """
    pos = _golden_spiral(nodes, w, h)
    for _ in range(iterations):
        for p in pos:
            p["fx"] = 0.0
            p["fy"] = 0.0
        _repulsion(pos, 800.0)
        _springs(pos, edges, 120.0)
        _center(pos, w, h, 0.01)
        _verlet(pos)
        _clamp(pos, w, h)
    return [{"id": p["id"], "x": p["x"], "y": p["y"]} for p in pos]


def _golden_spiral(
    nodes: list[dict[str, Any]], w: float, h: float
) -> list[dict[str, Any]]:
    ga = math.pi * (3.0 - 5.0**0.5)
    placed: list[dict[str, Any]] = []
    for i, n in enumerate(nodes):
        r = 10.0 + i * 15.0
        x = w / 2.0 + r * math.cos(i * ga)
        y = h / 2.0 + r * math.sin(i * ga)
        placed.append(
            {
                "id": n["id"],
                "x": x,
                "y": y,
                "px": x,
                "py": y,
                "fx": 0.0,
                "fy": 0.0,
            }
        )
    return placed


def _repulsion(pos: list[dict[str, Any]], strength: float) -> None:
    n = len(pos)
    for i in range(n):
        for j in range(i + 1, n):
            dx = pos[i]["x"] - pos[j]["x"]
            dy = pos[i]["y"] - pos[j]["y"]
            d2 = dx * dx + dy * dy + 1.0
            f = strength / d2
            pos[i]["fx"] += dx * f
            pos[i]["fy"] += dy * f
            pos[j]["fx"] -= dx * f
            pos[j]["fy"] -= dy * f


def _springs(
    pos: list[dict[str, Any]],
    edges: list[tuple[Any, Any]] | list[list[Any]],
    rest: float,
) -> None:
    idx = {n["id"]: i for i, n in enumerate(pos)}
    for edge in edges:
        a, b = edge[0], edge[1]
        i, j = idx.get(a), idx.get(b)
        if i is None or j is None:
            continue
        dx = pos[j]["x"] - pos[i]["x"]
        dy = pos[j]["y"] - pos[i]["y"]
        d = (dx * dx + dy * dy) ** 0.5 or 1.0
        f = 0.01 * (d - rest)
        pos[i]["fx"] += dx / d * f
        pos[i]["fy"] += dy / d * f
        pos[j]["fx"] -= dx / d * f
        pos[j]["fy"] -= dy / d * f


def _center(pos: list[dict[str, Any]], w: float, h: float, s: float) -> None:
    cx, cy = w / 2.0, h / 2.0
    for p in pos:
        p["fx"] += (cx - p["x"]) * s
        p["fy"] += (cy - p["y"]) * s


def _verlet(pos: list[dict[str, Any]], damping: float = 0.9) -> None:
    for p in pos:
        vx = (p["x"] - p["px"]) * damping
        vy = (p["y"] - p["py"]) * damping
        p["px"], p["py"] = p["x"], p["y"]
        p["x"] += vx + p["fx"]
        p["y"] += vy + p["fy"]


def _clamp(pos: list[dict[str, Any]], w: float, h: float) -> None:
    xmin, xmax = 20.0, max(20.0, w - 20.0)
    ymin, ymax = 20.0, max(20.0, h - 20.0)
    for p in pos:
        p["x"] = max(xmin, min(xmax, p["x"]))
        p["y"] = max(ymin, min(ymax, p["y"]))
