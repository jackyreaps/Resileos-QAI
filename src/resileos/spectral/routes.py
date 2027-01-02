"""FastAPI routes for the spectral sidecar.

Read routes receive only TitanosReadView. The commit route is the only
one that may receive a learn callable, and the live app binds that
callable through Eat.

No ``from __future__ import annotations``: postponed annotations make
FastAPI treat request models as query parameters.
"""

from dataclasses import asdict, is_dataclass, replace
from enum import Enum
from typing import Any, Callable, Optional

from resileos.spectral.crawlers import (
    HermesAtlasGate,
    ObserverHopVector,
    fetch_http_page,
    step_crawler,
)
from resileos.spectral.operator_and_temporal import DormancyWakeChannel, compact_slices
from resileos.spectral.quorum import ZeusCommitLedger, ZeusQuorumGate
from resileos.spectral.types_and_proxy import (
    AxisType,
    HopStatus,
    ReadOnlyTitanos,
    RiskClass,
    SemanticSlice,
    TitanosReadView,
    phi_address,
    weyl_carrier_freq,
)


def _jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value) and not isinstance(value, type):
        return {k: _jsonable(v) for k, v in asdict(value).items()}
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


def register_spectral_routes(
    app: Any,
    *,
    get_titanos: Callable[[], Any],
    auth_dep: Optional[Any] = None,
    get_learn_fn: Optional[Callable[[], Callable[..., Any]]] = None,
    save: Optional[Callable[[], None]] = None,
) -> None:
    """Register /api/v1/spectral/* on the existing FastAPI app."""
    try:
        from fastapi import Depends, HTTPException
        from pydantic import BaseModel, Field
    except ImportError as exc:
        raise ImportError("fastapi required to register spectral routes") from exc

    deps = [Depends(auth_dep)] if auth_dep is not None else []
    if save is not None:
        app.state.spectral_save = save

    gate_holder: dict[str, HermesAtlasGate] = {}
    channel_holder: dict[str, DormancyWakeChannel] = {}
    quorum_holder: dict[str, ZeusQuorumGate] = {}
    ledger_holder: dict[str, ZeusCommitLedger] = {}

    def get_titanos_read_view() -> ReadOnlyTitanos:
        return TitanosReadView.from_titanos(get_titanos())

    def get_hermes_atlas_gate() -> HermesAtlasGate:
        if "g" not in gate_holder:
            gate_holder["g"] = HermesAtlasGate()
        return gate_holder["g"]

    def get_dormancy_wake_channel() -> DormancyWakeChannel:
        if "c" not in channel_holder:
            from resileos.spectral.operator_and_temporal import HigherOrderSpectralOperator

            channel_holder["c"] = DormancyWakeChannel(HigherOrderSpectralOperator())
        return channel_holder["c"]

    def get_zeus_quorum_gate() -> ZeusQuorumGate:
        if "q" not in quorum_holder:
            quorum_holder["q"] = ZeusQuorumGate()
        return quorum_holder["q"]

    def get_zeus_commit_ledger() -> ZeusCommitLedger:
        if "l" not in ledger_holder:
            if get_learn_fn is None:
                raise RuntimeError("spectral commit requires a learn_fn bound through Eat")
            ledger_holder["l"] = ZeusCommitLedger(learn_fn=get_learn_fn())
        return ledger_holder["l"]

    class CrawlStepRequest(BaseModel):
        crawler_id: str
        axis: AxisType
        hop_path: list[Any]
        root_path: list[str] = Field(default_factory=list)
        tree_path: list[int] = Field(default_factory=lambda: [0])
        phi_frame: int = 5
        band_k: int = 1
        R: float = 1.0
        verified: bool = False
        as_of: Optional[str] = None
        budget: int = 1
        relation: Optional[str] = None
        apollo_coord: Optional[tuple[float, float]] = None

    class SemanticSliceDTO(BaseModel):
        slice_id: str
        axis: AxisType = AxisType.HOP
        subject: str = ""
        relation: str = ""
        obj: str = ""
        span: tuple[int, int] = (0, 0)
        level_path: tuple[int, ...] = (0,)
        phi_frame: int = 5
        phi_weight: float = Field(default_factory=lambda: phi_address(5))
        band_k: int = 1
        omega_k: float = Field(default_factory=lambda: weyl_carrier_freq(1))
        theta: float = 0.0
        order_param_R: float = 1.0
        residual_energy: float = 0.0
        evidence_refs: tuple[str, ...] = ()
        confidence: float = 0.0
        risk_class: RiskClass = RiskClass.GUARDED
        status: HopStatus = HopStatus.ACTIVE
        as_of: Optional[str] = None
        valid_from: Optional[str] = None
        qd_ter_dilation: float = 1.0
        verified: bool = False
        is_vacuous: bool = False
        suffix_hash: str = ""

        def to_domain(self) -> SemanticSlice:
            payload = self.model_dump()
            payload["evidence_refs"] = tuple(payload.get("evidence_refs") or ())
            payload["span"] = tuple(payload.get("span") or (0, 0))
            payload["level_path"] = tuple(payload.get("level_path") or (0,))
            return SemanticSlice(**payload)

    class ZeusCommitRequest(BaseModel):
        slices: list[SemanticSliceDTO]
        valid_to: Optional[str] = None
        packet_hash: str = ""

    class DormancyTickRequest(BaseModel):
        elapsed_ticks: int = 1
        qd_ter_dilation: float = 1.0

    class DreamCycleRequest(BaseModel):
        target_frame: int = 3
        band_k: int = 1
        as_of: Optional[str] = None

    class CompactRequest(BaseModel):
        slices: list[SemanticSliceDTO]

    class HttpCrawlRequest(BaseModel):
        url: str
        timeout: float = 8.0

    @app.get("/api/v1/spectral/status")
    def spectral_status():
        return {
            "ok": True,
            "service": "spectral",
            "routes": [
                "/api/v1/spectral/status",
                "/api/v1/spectral/crawl/step",
                "/api/v1/spectral/crawl/http",
                "/api/v1/spectral/context/compact",
                "/api/v1/spectral/temporal/dormancy",
                "/api/v1/spectral/temporal/dream",
                "/api/v1/spectral/temporal/wake",
                "/api/v1/spectral/zeus/commit",
            ],
        }

    @app.post("/api/v1/spectral/crawl/http", dependencies=deps)
    def crawl_http(req: HttpCrawlRequest):
        timeout = min(max(float(req.timeout), 1.0), 15.0)
        page = fetch_http_page(req.url, timeout=timeout)
        return page

    @app.post("/api/v1/spectral/crawl/step", dependencies=deps)
    def crawl_step(
        req: CrawlStepRequest,
        titanos_view: ReadOnlyTitanos = Depends(get_titanos_read_view),
        gate: HermesAtlasGate = Depends(get_hermes_atlas_gate),
        channel: DormancyWakeChannel = Depends(get_dormancy_wake_channel),
    ):
        if hasattr(titanos_view, "learn"):
            raise RuntimeError("SECURITY INVARIANT VIOLATION: ReadOnlyTitanos exposes .learn")
        crawler = ObserverHopVector(
            crawler_id=req.crawler_id,
            hop_path=tuple(req.hop_path),
            root_path=tuple(req.root_path),
            tree_path=tuple(req.tree_path),
            phi_frame=req.phi_frame,
            band_k=req.band_k,
            R=req.R,
            verified=req.verified,
            as_of=req.as_of,
            budget=req.budget,
        )
        try:
            c_next, slc = step_crawler(
                crawler,
                req.axis,
                gate,
                relation=req.relation,
                apollo_coord=req.apollo_coord,
                titanos=titanos_view,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        existing_ids = {item.slice_id for item in channel.buffer}
        if slc.slice_id in existing_ids:
            slc = replace(slc, slice_id=f"{slc.slice_id}:{len(channel.buffer)}")
        channel.ingest(slc)
        crawler_payload = asdict(c_next)
        crawler_payload.pop("current_bundle", None)
        return {"crawler": _jsonable(crawler_payload), "slice": _jsonable(slc)}

    @app.post("/api/v1/spectral/context/compact", dependencies=deps)
    def context_compact(req: CompactRequest):
        try:
            res = compact_slices(tuple(s.to_domain() for s in req.slices))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return _jsonable(res)

    @app.post("/api/v1/spectral/temporal/dormancy", dependencies=deps)
    def temporal_dormancy(
        req: DormancyTickRequest,
        channel: DormancyWakeChannel = Depends(get_dormancy_wake_channel),
    ):
        evolved = channel.step_dormancy(
            elapsed_ticks=req.elapsed_ticks, qd_ter_dilation=req.qd_ter_dilation
        )
        return {"regime": channel.regime.value, "slices": [_jsonable(s) for s in evolved]}

    @app.post("/api/v1/spectral/temporal/dream", dependencies=deps)
    def temporal_dream(
        req: DreamCycleRequest,
        channel: DormancyWakeChannel = Depends(get_dormancy_wake_channel),
    ):
        report = channel.run_dream_cycle(
            target_frame=req.target_frame, band_k=req.band_k, as_of=req.as_of
        )
        payload = _jsonable(report)
        try:
            from resileos.improve.signals import note_temporal_report

            note_temporal_report(payload if isinstance(payload, dict) else {})
        except Exception:
            pass
        return {"regime": channel.regime.value, "report": payload}

    @app.post("/api/v1/spectral/temporal/wake", dependencies=deps)
    def temporal_wake(
        channel: DormancyWakeChannel = Depends(get_dormancy_wake_channel),
    ):
        regime, active = channel.wake_up()
        return {"regime": regime.value, "slices": [_jsonable(s) for s in active]}

    @app.post("/api/v1/spectral/zeus/commit", dependencies=deps)
    def zeus_commit(
        req: ZeusCommitRequest,
        quorum: ZeusQuorumGate = Depends(get_zeus_quorum_gate),
        ledger: ZeusCommitLedger = Depends(get_zeus_commit_ledger),
    ):
        for dto in req.slices:
            quorum.add(dto.to_domain())
        decision = quorum.decide(valid_to=req.valid_to, packet_hash=req.packet_hash)
        if not decision.approved or decision.candidate is None:
            status_code = 409 if "Blocked by surfaced status" in decision.reason else 422
            raise HTTPException(status_code=status_code, detail=decision.reason)
        stored_decision, wrote_now = ledger.execute_decision(decision)
        if not stored_decision.approved:
            raise HTTPException(status_code=422, detail=stored_decision.reason)
        if wrote_now and hasattr(app.state, "spectral_save") and callable(app.state.spectral_save):
            app.state.spectral_save()
        return {
            "status": "committed" if wrote_now else "already_committed",
            "wrote_now": wrote_now,
            "decision": _jsonable(stored_decision),
        }

    # Test helpers: expose the same Depends callables the packet tests override.
    app.state.spectral_deps = {
        "get_titanos_read_view": get_titanos_read_view,
        "get_hermes_atlas_gate": get_hermes_atlas_gate,
        "get_dormancy_wake_channel": get_dormancy_wake_channel,
        "get_zeus_quorum_gate": get_zeus_quorum_gate,
        "get_zeus_commit_ledger": get_zeus_commit_ledger,
    }
