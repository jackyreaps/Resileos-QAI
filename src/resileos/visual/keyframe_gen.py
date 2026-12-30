"""Precomputed eased keyframes. Same nodes → same frames."""
from __future__ import annotations

from typing import Any


def generate(
    nodes: list[dict[str, Any]],
    duration_ms: int = 800,
    steps: int = 24,
) -> list[dict[str, Any]]:
    """Ease each node from (sx, sy) to (x, y) with cubic ease-out."""
    if steps < 1:
        steps = 1
    frames: list[dict[str, Any]] = []
    for i in range(steps + 1):
        t = i / steps
        ease = 1.0 - (1.0 - t) ** 3
        frame_nodes = []
        for n in nodes:
            sx = n.get("sx", n["x"])
            sy = n.get("sy", n["y"])
            frame_nodes.append(
                {
                    "id": n["id"],
                    "x": sx + (n["x"] - sx) * ease,
                    "y": sy + (n["y"] - sy) * ease,
                }
            )
        frames.append(
            {
                "t": t,
                "ms": duration_ms * t,
                "nodes": frame_nodes,
            }
        )
    return frames
