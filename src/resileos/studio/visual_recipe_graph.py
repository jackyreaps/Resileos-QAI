"""Studio keep/discard telemetry and LEARNED_STRUCTURAL recipe lookup.

This module never calls learn, never writes scars, and never stores
recipes in the ``world:`` or ``user:`` factual namespaces.
"""
from __future__ import annotations

from typing import Any

from resileos.dream.schemas import resolve_tier
from resileos.storage.rslz_store import RslzStore, default_store


def record_studio_signal(
    hub_id: str,
    *,
    modality: str,
    character_anchor: str,
    parameters: dict[str, Any],
    signal: str,
    render_tier: str | None = None,
    equipped_costume: str | None = None,
    store: RslzStore | None = None,
) -> dict[str, Any]:
    held = store or default_store()
    event = {
        "hub_id": hub_id,
        "modality": modality,
        "character_anchor": character_anchor,
        "parameters": dict(parameters or {}),
        "signal": str(signal or "").upper(),
        "render_tier": resolve_tier(render_tier or "2d_medallion", {"render_tier": render_tier or "2d_medallion"}),
        "equipped_costume": equipped_costume,
    }
    if event["signal"] not in {"KEEP", "DISCARD"}:
        raise ValueError("signal must be KEEP or DISCARD")
    held.record_studio_event(hub_id, event)
    return event


def get_best_recipe(
    hub_id: str,
    modality: str,
    character_anchor: str,
    *,
    store: RslzStore | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    held = store or default_store()
    matches = [
        item
        for item in held.active_items(hub_id, "visual")
        if item.get("attestation") == "LEARNED_STRUCTURAL"
        and item.get("modality") == modality
        and item.get("character_anchor") == character_anchor
    ]
    if not matches:
        return None
    best = max(matches, key=lambda item: float(item.get("keep_score") or 0.0))
    merged = dict(best)
    params = dict(best.get("parameters") or {})
    if overrides:
        params.update(overrides)
    merged["parameters"] = params
    merged["render_tier"] = resolve_tier(str(best.get("render_tier") or "2d_medallion"), overrides or {})
    return merged
