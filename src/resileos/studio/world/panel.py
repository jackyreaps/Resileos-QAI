"""Studio world-engine hooks. Fallback adapters load only on explicit opt-in.

The drafted ``src/resileos/studio/ui/world_panel.py`` path does not exist.
The Studio screen is ``landing/public/assets/studio-app.js``; this module
is the Python surface those hooks call. ``studio_ops`` / ``run_muse`` are
not wired here.
"""
from __future__ import annotations

from typing import Any, Optional


def _packet_get(packet: Any, name: str, default: Any = None) -> Any:
    if isinstance(packet, dict):
        return packet.get(name, default)
    return getattr(packet, name, default)


def can_build_world(packet) -> bool:
    return _packet_get(packet, "risk_class") == "allow" and bool(
        _packet_get(packet, "verified")
    )


def can_open_in_genie(packet) -> bool:
    budget = _packet_get(packet, "budget_remaining") or {}
    have = budget.get("cost", 0.0) if isinstance(budget, dict) else 0.0
    return _packet_get(packet, "risk_class") == "allow" and have > 0.0


def on_build_world(
    packet,
    triples=None,
    cascade_address=None,
    residual_hash=None,
    project=None,
    frame=12,
):
    from resileos.kin.world_engine import render_world
    from resileos.kin.world_verify import verify_render

    graph, result = render_world(
        packet,
        triples,
        cascade_address=cascade_address,
        residual_hash=residual_hash,
        project=project,
        frame=frame,
    )
    ok, errs = verify_render(
        packet,
        graph,
        result,
        triple_source=triples,
        residual_hash=residual_hash,
        project=project,
        frame=frame,
    )
    return {"graph": graph, "result": result, "verified": ok, "errors": errs}


def on_open_in_genie(
    packet,
    triples,
    api_call,
    seconds=60.0,
    reference_image=None,
    residual_hash=None,
    session_broker=None,
):
    """Opt-in Genie path. Not used by the default Remotion render."""
    from resileos.kin.world_engine import render_world
    from resileos.studio.world.fallbacks import resolve_world_fallback

    adapter = resolve_world_fallback("genie", enable=True, api_call=api_call)
    opts = {"seconds": seconds, "reference_image": reference_image}
    if session_broker is not None:
        opts["session_broker"] = session_broker
    graph, result = render_world(
        packet,
        triples,
        adapter=adapter,
        opts=opts,
        residual_hash=residual_hash,
    )
    return {"graph": graph, "result": result}


def on_upscale(
    packet,
    graph,
    *,
    session_id: str,
    clip: bytes,
    clip_seconds: float,
    source_resolution: str,
    target: str,
    sdk,
    residual_hash: Optional[str] = None,
    opts: Optional[dict] = None,
):
    """Upscale an existing graph. Propagates session_id as upstream_session_id."""
    from resileos.kin.world_engine import render_world
    from resileos.studio.world.fallbacks import resolve_world_fallback

    adapter = resolve_world_fallback("gemini_omni_upscale", enable=True, sdk=sdk)
    merged = dict(opts or {})
    merged["upstream_session_id"] = session_id
    merged["clip"] = clip
    merged["clip_seconds"] = clip_seconds
    merged["source_resolution"] = source_resolution
    merged["target"] = target
    return render_world(
        packet,
        adapter=adapter,
        graph=graph,
        opts=merged,
        residual_hash=residual_hash,
    )
