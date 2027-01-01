"""Deterministic hit/whoosh/joke/reveal/cut/fail → effect and dB map."""
from __future__ import annotations

from typing import Any

SFX_EVENTS = ("hit", "whoosh", "joke", "reveal", "cut", "fail")

SFX_TABLE: dict[str, dict[str, Any]] = {
    "hit": {"effect": "impact_thud", "db": -10.0, "hz": 90.0, "ms": 140},
    "whoosh": {"effect": "air_whoosh", "db": -12.0, "hz": 420.0, "ms": 220},
    "joke": {"effect": "rimshot_tick", "db": -14.0, "hz": 880.0, "ms": 90},
    "reveal": {"effect": "shimmer_rise", "db": -11.0, "hz": 660.0, "ms": 280},
    "cut": {"effect": "splice_click", "db": -16.0, "hz": 1200.0, "ms": 40},
    "fail": {"effect": "dull_drop", "db": -13.0, "hz": 70.0, "ms": 260},
}


def map_sfx(event: str) -> dict[str, Any]:
    """Same event name always returns the same effect and level."""
    name = str(event or "").strip().lower()
    row = SFX_TABLE.get(name)
    if row is None:
        raise ValueError(f"unknown SFX event {event!r}")
    return {
        "event": name,
        "effect": str(row["effect"]),
        "db": float(row["db"]),
        "hz": float(row["hz"]),
        "ms": int(row["ms"]),
    }


def map_timeline(events: list[Any] | None) -> list[dict[str, Any]]:
    mapped: list[dict[str, Any]] = []
    for index, item in enumerate(events or []):
        if isinstance(item, str):
            cue = map_sfx(item)
            cue["t"] = float(index)
            mapped.append(cue)
            continue
        if not isinstance(item, dict):
            raise TypeError("SFX timeline entries must be names or dicts")
        cue = map_sfx(str(item.get("event") or item.get("kind") or ""))
        cue["t"] = float(item.get("t", index) or 0.0)
        mapped.append(cue)
    mapped.sort(key=lambda row: (float(row["t"]), str(row["event"])))
    return mapped
