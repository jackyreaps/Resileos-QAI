"""HTTP surface for compute shards, residual guard, and the dream tuner.

No ``from __future__ import annotations``: postponed annotations make
FastAPI treat request models as query parameters.
"""

from typing import Any, Optional

from resileos.agents.residual_guard import default_guard
from resileos.agents.shard_dispatcher import default_dispatcher
from resileos.dream.parameter_tuner import InvariantLocked, default_tuner


def register_reliability_routes(
    app: Any,
    auth_dep: Optional[Any] = None,
) -> None:
    try:
        from fastapi import Depends, HTTPException
        from pydantic import BaseModel, Field
    except ImportError as exc:
        raise ImportError("fastapi required to register reliability routes") from exc

    deps = [Depends(auth_dep)] if auth_dep is not None else []

    class NodeBody(BaseModel):
        node_id: str
        capacity: int = 8

    class ShardBody(BaseModel):
        shard_id: str = ""
        creator_id: str = "local"
        input: Any = None
        node_id: str = ""
        score: float = 1.0

    class CompleteBody(BaseModel):
        shard_id: str
        output: Any = None
        output_hash: str = ""
        node_id: str = ""

    class ResumeBody(BaseModel):
        human: bool = False
        node_id: Optional[str] = None
        quorum: bool = False

    class InspectBody(BaseModel):
        residual_hash: Optional[str] = None
        residual: Optional[dict[str, Any]] = None
        rendered: Optional[dict[str, Any]] = None
        scene_graph_hash: str = ""
        render_hash: str = ""
        tier: str = "2d_medallion"

    class MetricBody(BaseModel):
        name: str
        value: float

    class ApproveBody(BaseModel):
        suggestion_id: str
        human: bool = False
        overrides: dict[str, Any] = Field(default_factory=dict)

    def _ready_dispatcher():
        dispatcher = default_dispatcher()
        if not dispatcher.status()["nodes"]:
            dispatcher.register_node("local-a")
            dispatcher.register_node("local-b")
        return dispatcher

    @app.get("/api/v1/compute/status")
    def compute_status():
        return _ready_dispatcher().status()

    @app.post("/api/v1/compute/nodes", dependencies=deps)
    def compute_register(body: NodeBody):
        return default_dispatcher().register_node(body.node_id, capacity=body.capacity)

    @app.post("/api/v1/compute/dispatch", dependencies=deps)
    def compute_dispatch(body: ShardBody):
        return _ready_dispatcher().dispatch(body.model_dump())

    @app.post("/api/v1/compute/complete", dependencies=deps)
    def compute_complete(body: CompleteBody):
        payload = None
        if body.output is not None or body.output_hash:
            payload = {
                "output": body.output,
                "output_hash": body.output_hash,
                "node_id": body.node_id,
            }
        try:
            return _ready_dispatcher().complete(body.shard_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/v1/compute/resume", dependencies=deps)
    def compute_resume(body: ResumeBody):
        try:
            return _ready_dispatcher().resume(human=body.human, node_id=body.node_id, quorum=body.quorum)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/compute/decay", dependencies=deps)
    def compute_decay():
        dispatcher = _ready_dispatcher()
        changed = dispatcher.settlement.apply_decay()
        return {"decayed": changed, "settlement": dispatcher.settlement.snapshot()}

    @app.get("/api/v1/guard/status")
    def guard_status():
        return default_guard().status()

    @app.get("/api/v1/guard/report")
    def guard_report():
        return default_guard().temporal_report()

    @app.post("/api/v1/guard/inspect", dependencies=deps)
    def guard_inspect(body: InspectBody):
        return default_guard().inspect(
            residual_hash=body.residual_hash,
            residual=body.residual,
            rendered=body.rendered,
            scene_graph_hash=body.scene_graph_hash,
            render_hash=body.render_hash,
            tier=body.tier,
        )

    @app.get("/api/v1/tuner/status")
    def tuner_status():
        return default_tuner().status()

    @app.post("/api/v1/tuner/metrics", dependencies=deps)
    def tuner_metric(body: MetricBody):
        return default_tuner().record_metric(body.name, body.value)

    @app.post("/api/v1/tuner/suggest", dependencies=deps)
    def tuner_suggest():
        tuner = default_tuner()
        if not tuner.status()["metrics"]:
            tuner.record_metric("abstain_rate", 0.05)
            tuner.record_metric("invalid_ratio", 0.04)
        return tuner.suggest()

    @app.post("/api/v1/tuner/approve", dependencies=deps)
    def tuner_approve(body: ApproveBody):
        try:
            return default_tuner().approve(
                body.suggestion_id,
                human=body.human,
                overrides=body.overrides or None,
                apply=True,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except InvariantLocked as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
