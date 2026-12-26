"""Atlas legion: world-bearing map under Apollo. Default adapter is Remotion.

Never calls learn. Never writes the scar matrix. Never sets verified=True.
Registered only through register_atlas_legion(enable=True). The PR 1 name
``world_engine`` remains a backward-compatible alias.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from resileos.studio.world import budget as _budget
from resileos.studio.world.adapters.base import RendererAdapter
from resileos.studio.world.adapters.remotion_adapter import RemotionAdapter
from resileos.studio.world.provenance import require_residual_hash
from resileos.studio.world.scene_builder import SceneBuilder
from resileos.studio.world.schema import SceneGraph

_DEFAULT_ADAPTER = RemotionAdapter()

# Tier limits per google's pricing doc; override from config if your tier differs.
_GENIE_CONCURRENCY_LIMIT = 2

_LEGION_CONSTRAINTS = {
    "action": "render world evidence",
    "writes_residual": False,
    "executes": True,
    "may_set_verified": False,
    "evidence_only": True,
}


def _packet_get(packet: Any, name: str, default: Any = None) -> Any:
    if isinstance(packet, dict):
        return packet.get(name, default)
    return getattr(packet, name, default)


def _packet_set(packet: Any, name: str, value: Any) -> None:
    if isinstance(packet, dict):
        packet[name] = value
    else:
        setattr(packet, name, value)


def _active_genie_sessions(opts: Optional[dict] = None) -> int:
    """Count in-flight Genie sessions from broker state, not a stale evidence flag."""
    broker = (opts or {}).get("session_broker")
    if broker is None:
        return 0
    if hasattr(broker, "active_count"):
        return int(broker.active_count())
    live = getattr(broker, "_live", None)
    if isinstance(live, dict):
        return sum(1 for rec in live.values() if not rec.get("completed"))
    return 0


def is_allowed(
    packet, graph, adapter_name: str, opts: Optional[dict] = None
) -> tuple[bool, str]:
    if _packet_get(packet, "risk_class") != "allow":
        return (
            False,
            f"risk_class={_packet_get(packet, 'risk_class')!r}; atlas requires 'allow'",
        )
    est = _budget.estimate(graph, adapter_name, opts)
    budget = _packet_get(packet, "budget_remaining") or {}
    have = budget.get("cost", 0.0) if isinstance(budget, dict) else 0.0
    need = est.get("cost_usd", 0.0)
    if need > have:
        return False, f"budget: need ${need:.2f}, have ${have:.2f}"

    if adapter_name == "genie":
        active = _active_genie_sessions(opts)
        if active >= _GENIE_CONCURRENCY_LIMIT:
            return False, f"genie concurrency: {active}/{_GENIE_CONCURRENCY_LIMIT} active"

    return True, "allowed"


def evidence_attach(packet, result, graph: Optional[SceneGraph] = None) -> None:
    """Attach evidence blob only. Never verified=True here; Apollo owns that."""
    evidence = _packet_get(packet, "evidence")
    if evidence is None:
        evidence = []
        _packet_set(packet, "evidence", evidence)
    residual_hashes = []
    if graph is not None:
        residual_hashes = list(graph.meta.get("residual_hashes") or [])
    session_id = None
    if isinstance(result.raw_meta, dict):
        session_id = result.raw_meta.get("session_id") or result.raw_meta.get(
            "upstream_genie_session_id"
        )
    # Evidence chain order: residual_hash → scene_graph_hash → (genie_session_id) → render_hash
    entry = {
        "type": "world_render",
        "residual_hashes": residual_hashes,
        "scene_graph_hash": result.graph_hash,
        "adapter": result.adapter,
        "artifact_uri": result.artifact_uri,
        "duration_or_frames": result.duration_or_frames,
        "compute_cost": result.compute_cost,
        "render_hash": result.render_hash,
        "verified": False,
    }
    if session_id:
        # Keep chain order by inserting session id before render_hash.
        ordered = {
            "type": entry["type"],
            "residual_hashes": entry["residual_hashes"],
            "scene_graph_hash": entry["scene_graph_hash"],
            "genie_session_id": session_id,
            "adapter": entry["adapter"],
            "artifact_uri": entry["artifact_uri"],
            "duration_or_frames": entry["duration_or_frames"],
            "compute_cost": entry["compute_cost"],
            "render_hash": entry["render_hash"],
            "verified": False,
        }
        entry = ordered
    evidence.append(entry)
    _packet_set(packet, "generative_source", result.adapter)
    _packet_set(packet, "generative_evidence_id", f"world:{result.render_hash[:16]}")
    _packet_set(packet, "generative_cost", dict(result.compute_cost))
    append = getattr(packet, "append", None)
    if callable(append) and not isinstance(packet, dict):
        append(
            {
                "event": "world_render",
                "adapter": result.adapter,
                "render_hash": result.render_hash,
            }
        )


def render_world(
    packet,
    triples: Optional[Iterable[dict]] = None,
    adapter: RendererAdapter = _DEFAULT_ADAPTER,
    cascade_address: Optional[str] = None,
    opts: Optional[dict] = None,
    graph: Optional[SceneGraph] = None,
    residual_hash: Optional[str] = None,
    project: Optional[dict[str, Any]] = None,
    frame: int = 12,
    seed: Any = None,
    environment: Optional[dict[str, Any]] = None,
):
    """
    Full pipeline: build -> gate -> render -> attach evidence.
    Never calls learn. Never writes scar matrix. Never sets verified=True.
    Pass graph= to reuse an existing graph (upscale path).
    residual_hash is required and fail-closed.
    """
    residual_hash = require_residual_hash(residual_hash)
    if graph is None:
        if project is None and triples is None:
            raise ValueError(
                "render_world requires a project or triples unless graph= is given"
            )
        graph = SceneBuilder.build(
            packet,
            triples,
            cascade_address=cascade_address,
            residual_hash=residual_hash,
            project=project,
            frame=frame,
            seed=seed,
            environment=environment,
        )
    allowed, reason = is_allowed(packet, graph, adapter.name, opts)
    if not allowed:
        raise PermissionError(f"atlas blocked: {reason}")
    result = adapter.render(graph, packet, **(opts or {}))
    evidence_attach(packet, result, graph)
    _budget.reconcile(packet, result)
    return graph, result


def atlas(seen: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    """Atlas world-map legion. Evidence only. Default adapter is Remotion."""
    triples = kwargs.get("triples")
    graph, result = render_world(
        seen,
        triples,
        cascade_address=kwargs.get("cascade_address"),
        opts=kwargs.get("opts"),
        graph=kwargs.get("graph"),
        residual_hash=kwargs.get("residual_hash"),
        project=kwargs.get("project"),
        frame=int(kwargs.get("frame") or 12),
        seed=kwargs.get("seed"),
        environment=kwargs.get("environment"),
    )
    return {
        "graph": graph.to_dict(),
        "adapter": result.adapter,
        "artifact_uri": result.artifact_uri,
        "render_hash": result.render_hash,
        "scene_graph_hash": result.graph_hash,
        "verified": False,
        "is_fact": False,
    }


# PR 1 callable name. Same legion body.
world_engine = atlas


def register_atlas_legion(*, enable: bool = False) -> list[str]:
    """Register Atlas on Apollo. Off unless enable is true. No new top-level Kin."""
    if not enable:
        return []
    from resileos.kin.legions import register_legion

    registered = [
        register_legion(
            "apollo",
            atlas,
            name="atlas",
            constraints=dict(_LEGION_CONSTRAINTS),
        )
    ]
    # Keep the PR 1 legion name so existing callers still resolve.
    registered.append(
        register_legion(
            "apollo",
            world_engine,
            name="world_engine",
            constraints=dict(_LEGION_CONSTRAINTS),
        )
    )
    return registered


def register_world_engine_legion(*, enable: bool = False) -> list[str]:
    """PR 1 alias for register_atlas_legion."""
    return register_atlas_legion(enable=enable)
