"""Z-order overlay composition. Deterministic layer stack."""
from __future__ import annotations

from typing import Any

_BLENDS = frozenset({"normal", "multiply", "screen", "overlay", "add"})


def compose(overlays: list[dict[str, Any]], w: int, h: int) -> dict[str, Any]:
    """Sort overlays by explicit z, then by input order, and emit layers."""
    indexed = list(enumerate(overlays))
    indexed.sort(key=lambda item: (int(item[1].get("z", item[0])), item[0]))
    layers = []
    for z, (_i, overlay) in enumerate(indexed):
        blend = overlay.get("blend", "normal")
        if blend not in _BLENDS:
            blend = "normal"
        opacity = float(overlay.get("opacity", 1.0))
        opacity = 0.0 if opacity < 0.0 else 1.0 if opacity > 1.0 else opacity
        layer = {
            "id": overlay["id"],
            "z": z,
            "opacity": opacity,
            "blend": blend,
            "transform": overlay.get("transform", "none"),
            "clip": overlay.get("clip", [0, 0, w, h]),
        }
        layers.append(layer)
    return {"canvas": [int(w), int(h)], "layers": layers}
