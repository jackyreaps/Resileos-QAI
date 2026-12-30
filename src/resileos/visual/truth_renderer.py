"""Titanos state → paint tokens. No LLM. No interpretation."""
from __future__ import annotations

from typing import Any

_COLOR_OK = "#38BDF8"
_COLOR_ABSTAIN = "#F59E0B"


def render(state: dict[str, Any]) -> dict[str, Any]:
    """Map proof/state fields onto deterministic paint tokens."""
    abstained = bool(state.get("abstained"))
    confidence = float(state.get("confidence", 0) or 0)
    color = _COLOR_ABSTAIN if abstained else _COLOR_OK
    pulse = (not abstained) and confidence > 0.9
    nodes = [
        {
            "id": entity,
            "color": color,
            "shape": "circle",
            "pulse": pulse,
        }
        for entity in state.get("entities", [])
    ]
    edges = [
        {
            "from": a,
            "to": c,
            "label": b,
            "style": "dashed" if abstained else "solid",
        }
        for a, b, c in state.get("edges", [])
    ]
    return {"nodes": nodes, "edges": edges}
