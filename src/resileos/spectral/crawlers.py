"""1-D spectral crawlers, etymology discipline, and band capacity.

Hermes already owns context budget. Atlas already owns declared
capacity. This gate is the sidecar Fibonacci band throttle that sits
beside those roles; it does not replace ``HermesBudget`` or
``atlas_check``.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any, Callable, Optional, Protocol, Sequence
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

from resileos.spectral.types_and_proxy import (
    AxisType,
    HopStatus,
    ReadOnlyTitanos,
    RiskClass,
    SemanticSlice,
    apollo_orientation_lock,
    phi_address,
    scale_confidence_by_coherence,
    weyl_carrier_freq,
)
from resileos.ui.cascade_address import FIBONACCI_MARKS, WAIST


def fib(n: int) -> int:
    if n <= 0:
        return 0
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


@dataclass(frozen=True)
class MetaCodexCone:
    """Active transitive dependency cone for a headline claim."""

    headline_id: str
    allowed_nodes: frozenset[Any]
    lean_certified_nodes: frozenset[Any] = frozenset()
    require_lean_cert: bool = False

    def contains(self, node: Any) -> bool:
        return node in self.allowed_nodes

    def is_lean_verified(self, node: Any) -> bool:
        if not self.require_lean_cert:
            return True
        return node in self.lean_certified_nodes


class HermesAtlasGate:
    """Fibonacci lane capacity and monotonic band progression.

    Band k+1 opens only after band k records at least one non-vacuous
    ACCEPTED HOP or disciplined ETYMOLOGY slice. TREE / PHASE /
    SEMANTIC never unlock bands. Lane cap uses the waist Fibonacci
    marks already on the 36-lattice (8, 13), defaulting to 13.
    """

    def __init__(self, max_band: int = 8, hermes_lane_cap: int = FIBONACCI_MARKS[1]):
        self.max_band = max_band
        self.hermes_lane_cap = min(int(hermes_lane_cap), WAIST)
        self.verified_by_band: dict[int, int] = {1: 0}
        self.unverified_by_band: dict[int, int] = {1: 0}

    def can_open_band(self, band_k: int) -> bool:
        if band_k == 1:
            return True
        if band_k > self.max_band:
            return False
        return self.verified_by_band.get(band_k - 1, 0) >= 1

    def effective_budget(self, requested: int, band_k: int) -> int:
        if not self.can_open_band(band_k):
            return 0
        cap = min(fib(band_k), self.hermes_lane_cap)
        verified = self.verified_by_band.get(band_k, 0)
        unverified = self.unverified_by_band.get(band_k, 0)
        if unverified > verified and band_k > 1:
            return min(requested, 1)
        return min(requested, cap)

    def register_slice(self, slc: SemanticSlice) -> None:
        if slc.axis not in (AxisType.HOP, AxisType.ETYMOLOGY):
            return
        k = slc.band_k
        if slc.verified and not slc.is_vacuous and slc.status == HopStatus.ACCEPTED:
            self.verified_by_band[k] = self.verified_by_band.get(k, 0) + 1
            self.verified_by_band.setdefault(k + 1, 0)
            self.unverified_by_band.setdefault(k + 1, 0)
        else:
            self.unverified_by_band[k] = self.unverified_by_band.get(k, 0) + 1


class EtymologyProvenance(str, Enum):
    LEARNED_STRUCTURAL = "LEARNED_STRUCTURAL"
    HISTORICAL_ATTESTED = "HISTORICAL_ATTESTED"
    RETROFITTED_FOLK = "RETROFITTED_FOLK"


@dataclass(frozen=True)
class EtymologyRootNode:
    surface_form: str
    root_type_id: str
    provenance: EtymologyProvenance
    structural_invariants: tuple[str, ...] = ()
    independently_attested: bool = False
    attestation_refs: tuple[str, ...] = ()


class ReadOnlyEtymologyLexicon(Protocol):
    def resolve_root(
        self, token_or_node: Any, as_of: Optional[str] = None
    ) -> Optional[EtymologyRootNode]: ...


@dataclass(frozen=True)
class ObserverHopVector:
    """Immutable 1-D crawler state. hop_path holds Titanos nodes only."""

    crawler_id: str
    hop_path: tuple[Any, ...]
    root_path: tuple[str, ...] = ()
    tree_path: tuple[int, ...] = (0,)
    phi_frame: int = 5
    band_k: int = 1
    R: float = 1.0
    verified: bool = False
    as_of: Optional[str] = None
    budget: int = 1
    current_bundle: Any = None
    theta: float = 0.0
    status: HopStatus = HopStatus.ACTIVE


def _blocked_slice(
    c: ObserverHopVector,
    axis: AxisType,
    *,
    slice_id: str,
    relation: str,
    status: HopStatus,
    risk: RiskClass,
    obj: str = "",
    residual: float = 1.0,
    evidence_refs: tuple[str, ...] = (),
    is_vacuous: bool = False,
    phi_frame: Optional[int] = None,
) -> SemanticSlice:
    frame = c.phi_frame if phi_frame is None else phi_frame
    return SemanticSlice(
        slice_id=slice_id,
        axis=axis,
        subject=str(c.hop_path[-1]) if c.hop_path else "",
        relation=relation,
        obj=obj,
        span=(0, len(c.hop_path)),
        level_path=c.tree_path,
        phi_frame=frame,
        phi_weight=phi_address(frame),
        band_k=c.band_k,
        omega_k=weyl_carrier_freq(c.band_k),
        theta=c.theta,
        order_param_R=c.R,
        residual_energy=residual,
        evidence_refs=evidence_refs,
        confidence=0.0,
        risk_class=risk,
        status=status,
        as_of=c.as_of,
        verified=False,
        is_vacuous=is_vacuous,
    )


def step_crawler(
    c: ObserverHopVector,
    axis: AxisType,
    gate: HermesAtlasGate,
    *,
    cone: Optional[MetaCodexCone] = None,
    relation: Optional[str] = None,
    apollo_coord: Optional[tuple[float, float]] = None,
    tree_level_idx: Optional[tuple[int, int]] = None,
    titanos: Optional[ReadOnlyTitanos] = None,
    etymology_lexicon: Optional[ReadOnlyEtymologyLexicon] = None,
    necessity_audit: Callable[[Any], bool] = lambda _: False,
    tree_unbind: Optional[Callable[[Any, int, int], tuple[Any, float]]] = None,
    phase_sensor: Optional[Callable[[int, float, Optional[str]], tuple[float, float, float]]] = None,
    evidence_ranker: Optional[Callable[[tuple[Any, ...], float, float, Optional[str]], Sequence[str]]] = None,
) -> tuple[ObserverHopVector, SemanticSlice]:
    subject = str(c.hop_path[-1]) if c.hop_path else ""
    parked_states = (
        HopStatus.ABSTAINED,
        HopStatus.CONFLICT,
        HopStatus.SCAFFOLD,
        HopStatus.BLOCKED,
    )

    if c.status in parked_states or c.budget <= 0 or not gate.can_open_band(c.band_k):
        blocked_status = c.status if c.status in parked_states else HopStatus.BLOCKED
        c_next = replace(c, status=blocked_status)
        slc = _blocked_slice(
            c,
            axis,
            slice_id=f"{c.crawler_id}:blk:{len(c.hop_path)}",
            relation=relation or "",
            status=blocked_status,
            risk=(
                RiskClass.CONFLICT_SURFACE
                if blocked_status == HopStatus.CONFLICT
                else RiskClass.BLOCKED
            ),
        )
        gate.register_slice(slc)
        return c_next, slc

    if cone is not None and c.hop_path and not cone.contains(c.hop_path[-1]):
        c_next = replace(c, status=HopStatus.BLOCKED, verified=False)
        slc = _blocked_slice(
            c,
            axis,
            slice_id=f"{c.crawler_id}:cone_blk:{len(c.hop_path)}",
            relation=relation or "",
            status=HopStatus.BLOCKED,
            risk=RiskClass.BLOCKED,
        )
        gate.register_slice(slc)
        return c_next, slc

    active_frame = c.phi_frame
    if apollo_coord is not None:
        locked = apollo_orientation_lock(apollo_coord)
        if locked is not None:
            active_frame = locked

    omega_k = weyl_carrier_freq(c.band_k)
    p_weight = phi_address(active_frame)

    if axis == AxisType.HOP:
        if not relation or titanos is None:
            raise ValueError("HOP axis requires relation and ReadOnlyTitanos")
        if not c.hop_path:
            raise ValueError("HOP axis requires a non-empty hop_path")

        view = titanos.ask(c.hop_path[-1], relation, as_of=c.as_of)

        if view.status == HopStatus.CONFLICT:
            c_next = replace(
                c,
                phi_frame=active_frame,
                budget=c.budget - 1,
                verified=False,
                status=HopStatus.CONFLICT,
            )
            slc = SemanticSlice(
                slice_id=f"{c.crawler_id}:conf:{len(c.hop_path)}",
                axis=AxisType.HOP,
                subject=subject,
                relation=relation,
                obj="",
                span=(0, len(c.hop_path)),
                level_path=c.tree_path,
                phi_frame=active_frame,
                phi_weight=p_weight,
                band_k=c.band_k,
                omega_k=omega_k,
                theta=c.theta,
                order_param_R=c.R,
                residual_energy=1.0,
                evidence_refs=tuple(view.provenance),
                confidence=0.0,
                risk_class=RiskClass.CONFLICT_SURFACE,
                status=HopStatus.CONFLICT,
                as_of=c.as_of,
                verified=False,
            )
            gate.register_slice(slc)
            return c_next, slc

        if view.status != HopStatus.ACCEPTED or view.value is None:
            park = (
                HopStatus.SCAFFOLD
                if view.status == HopStatus.SCAFFOLD
                else HopStatus.ABSTAINED
            )
            c_next = replace(
                c,
                phi_frame=active_frame,
                budget=c.budget - 1,
                verified=False,
                status=park,
            )
            slc = SemanticSlice(
                slice_id=f"{c.crawler_id}:abs:{len(c.hop_path)}",
                axis=AxisType.HOP,
                subject=subject,
                relation=relation,
                obj="" if park == HopStatus.ABSTAINED else str(view.value or ""),
                span=(0, len(c.hop_path)),
                level_path=c.tree_path,
                phi_frame=active_frame,
                phi_weight=p_weight,
                band_k=c.band_k,
                omega_k=omega_k,
                theta=c.theta,
                order_param_R=c.R,
                residual_energy=0.0,
                evidence_refs=tuple(view.provenance) if park == HopStatus.SCAFFOLD else (),
                confidence=0.0,
                risk_class=RiskClass.GUARDED,
                status=park,
                as_of=c.as_of,
                verified=False,
                is_vacuous=park == HopStatus.SCAFFOLD,
            )
            gate.register_slice(slc)
            return c_next, slc

        if cone is not None and not cone.contains(view.value):
            c_next = replace(
                c,
                phi_frame=active_frame,
                budget=c.budget - 1,
                verified=False,
                status=HopStatus.BLOCKED,
            )
            slc = SemanticSlice(
                slice_id=f"{c.crawler_id}:out_cone:{len(c.hop_path)}",
                axis=AxisType.HOP,
                subject=subject,
                relation=relation,
                obj=str(view.value),
                span=(0, len(c.hop_path)),
                level_path=c.tree_path,
                phi_frame=active_frame,
                phi_weight=p_weight,
                band_k=c.band_k,
                omega_k=omega_k,
                theta=c.theta,
                order_param_R=c.R,
                residual_energy=1.0,
                evidence_refs=(),
                confidence=0.0,
                risk_class=RiskClass.BLOCKED,
                status=HopStatus.BLOCKED,
                as_of=c.as_of,
                verified=False,
            )
            gate.register_slice(slc)
            return c_next, slc

        is_necessary = necessity_audit(view.value) and (
            cone is None or cone.is_lean_verified(view.value)
        )
        if not is_necessary:
            c_next = replace(
                c,
                phi_frame=active_frame,
                budget=c.budget - 1,
                verified=False,
                status=HopStatus.SCAFFOLD,
            )
            slc = SemanticSlice(
                slice_id=f"{c.crawler_id}:scaf:{len(c.hop_path)}",
                axis=AxisType.HOP,
                subject=subject,
                relation=relation,
                obj=str(view.value),
                span=(0, len(c.hop_path)),
                level_path=c.tree_path,
                phi_frame=active_frame,
                phi_weight=p_weight,
                band_k=c.band_k,
                omega_k=omega_k,
                theta=c.theta,
                order_param_R=c.R,
                residual_energy=0.0,
                evidence_refs=(),
                confidence=0.0,
                risk_class=RiskClass.GUARDED,
                status=HopStatus.SCAFFOLD,
                as_of=c.as_of,
                verified=False,
                is_vacuous=True,
            )
            gate.register_slice(slc)
            return c_next, slc

        new_hops = c.hop_path + (view.value,)
        c_next = replace(
            c,
            hop_path=new_hops,
            phi_frame=active_frame,
            budget=c.budget - 1,
            verified=True,
            status=HopStatus.ACCEPTED,
        )
        slc = SemanticSlice(
            slice_id=f"{c.crawler_id}:hop:{len(new_hops)}",
            axis=AxisType.HOP,
            subject=subject,
            relation=relation,
            obj=str(view.value),
            span=(0, len(new_hops)),
            level_path=c.tree_path,
            phi_frame=active_frame,
            phi_weight=p_weight,
            band_k=c.band_k,
            omega_k=omega_k,
            theta=c.theta,
            order_param_R=c.R,
            residual_energy=0.0,
            evidence_refs=tuple(view.provenance) or (str(view.value),),
            confidence=scale_confidence_by_coherence(1.0, c.R),
            risk_class=RiskClass.LOW,
            status=HopStatus.ACCEPTED,
            as_of=c.as_of,
            verified=True,
            is_vacuous=False,
        )
        gate.register_slice(slc)
        return c_next, slc

    if axis == AxisType.ETYMOLOGY:
        if etymology_lexicon is None:
            raise ValueError("ETYMOLOGY axis requires ReadOnlyEtymologyLexicon")
        if not c.hop_path:
            raise ValueError("ETYMOLOGY axis requires a non-empty hop_path")
        root_node = etymology_lexicon.resolve_root(c.hop_path[-1], as_of=c.as_of)
        if root_node is None:
            c_next = replace(
                c,
                phi_frame=active_frame,
                budget=c.budget - 1,
                verified=False,
                status=HopStatus.ABSTAINED,
            )
            slc = SemanticSlice(
                slice_id=f"{c.crawler_id}:etym:abs:{len(c.hop_path)}",
                axis=AxisType.ETYMOLOGY,
                subject=subject,
                relation="has_root_type",
                obj="",
                span=(0, len(c.hop_path)),
                level_path=c.tree_path,
                phi_frame=active_frame,
                phi_weight=p_weight,
                band_k=c.band_k,
                omega_k=omega_k,
                theta=c.theta,
                order_param_R=c.R,
                residual_energy=0.0,
                evidence_refs=(),
                confidence=0.0,
                risk_class=RiskClass.GUARDED,
                status=HopStatus.ABSTAINED,
                as_of=c.as_of,
                verified=False,
            )
            gate.register_slice(slc)
            return c_next, slc

        is_scaffold = (
            (
                root_node.provenance == EtymologyProvenance.RETROFITTED_FOLK
                and not root_node.independently_attested
            )
            or (
                (
                    root_node.provenance == EtymologyProvenance.HISTORICAL_ATTESTED
                    or root_node.independently_attested
                )
                and not root_node.attestation_refs
            )
            or (
                root_node.provenance == EtymologyProvenance.LEARNED_STRUCTURAL
                and not root_node.structural_invariants
            )
        )
        if is_scaffold:
            c_next = replace(
                c,
                phi_frame=active_frame,
                budget=c.budget - 1,
                verified=False,
                status=HopStatus.SCAFFOLD,
            )
            slc = SemanticSlice(
                slice_id=f"{c.crawler_id}:etym:scaf:{root_node.root_type_id}",
                axis=AxisType.ETYMOLOGY,
                subject=subject,
                relation="has_root_type",
                obj=root_node.root_type_id,
                span=(0, len(c.hop_path)),
                level_path=c.tree_path,
                phi_frame=active_frame,
                phi_weight=p_weight,
                band_k=c.band_k,
                omega_k=omega_k,
                theta=c.theta,
                order_param_R=c.R,
                residual_energy=0.5,
                evidence_refs=(),
                confidence=0.0,
                risk_class=RiskClass.GUARDED,
                status=HopStatus.SCAFFOLD,
                as_of=c.as_of,
                verified=False,
                is_vacuous=True,
            )
            gate.register_slice(slc)
            return c_next, slc

        new_roots = c.root_path + (root_node.root_type_id,)
        ev_refs = (
            root_node.root_type_id,
            *root_node.structural_invariants,
            *root_node.attestation_refs,
        )
        c_next = replace(
            c,
            root_path=new_roots,
            phi_frame=active_frame,
            budget=c.budget - 1,
            verified=True,
            status=HopStatus.ACCEPTED,
        )
        slc = SemanticSlice(
            slice_id=f"{c.crawler_id}:etym:{root_node.root_type_id}",
            axis=AxisType.ETYMOLOGY,
            subject=subject,
            relation="has_root_type",
            obj=root_node.root_type_id,
            span=(0, len(c.hop_path)),
            level_path=c.tree_path,
            phi_frame=active_frame,
            phi_weight=p_weight,
            band_k=c.band_k,
            omega_k=omega_k,
            theta=c.theta,
            order_param_R=c.R,
            residual_energy=0.0,
            evidence_refs=ev_refs,
            confidence=scale_confidence_by_coherence(1.0, c.R),
            risk_class=RiskClass.LOW,
            status=HopStatus.ACCEPTED,
            as_of=c.as_of,
            verified=True,
            is_vacuous=False,
        )
        gate.register_slice(slc)
        return c_next, slc

    if axis == AxisType.TREE:
        if tree_level_idx is None or tree_unbind is None:
            raise ValueError("TREE axis requires (level, index) and tree_unbind")
        lvl, idx = tree_level_idx
        sub_bundle, res_energy = tree_unbind(c.current_bundle, lvl, idx)
        new_tree = c.tree_path + (idx,)
        verified = bool(c.verified)
        c_next = replace(
            c,
            tree_path=new_tree,
            phi_frame=active_frame,
            budget=c.budget - 1,
            current_bundle=sub_bundle,
            verified=verified,
        )
        slc = SemanticSlice(
            slice_id=f"{c.crawler_id}:tree:{len(new_tree)}",
            axis=AxisType.TREE,
            subject=subject,
            relation="unbinds_level_index",
            obj=f"{lvl}:{idx}",
            span=(lvl, idx),
            level_path=new_tree,
            phi_frame=active_frame,
            phi_weight=p_weight,
            band_k=c.band_k,
            omega_k=omega_k,
            theta=c.theta,
            order_param_R=c.R,
            residual_energy=res_energy,
            evidence_refs=tuple(str(h) for h in c.hop_path if c.verified),
            confidence=scale_confidence_by_coherence(0.8 if verified else 0.0, c.R),
            risk_class=RiskClass.LOW if verified else RiskClass.GUARDED,
            status=c.status,
            as_of=c.as_of,
            verified=verified,
            is_vacuous=False,
        )
        return c_next, slc

    if axis == AxisType.PHASE:
        if phase_sensor is None:
            raise ValueError("PHASE axis requires phase_sensor")
        theta_new, r_new, res_energy = phase_sensor(c.band_k, omega_k, c.as_of)
        verified = bool(c.verified)
        c_next = replace(
            c,
            phi_frame=active_frame,
            budget=c.budget - 1,
            theta=theta_new,
            R=r_new,
            verified=verified,
        )
        slc = SemanticSlice(
            slice_id=f"{c.crawler_id}:phase:{c.band_k}",
            axis=AxisType.PHASE,
            subject=subject,
            relation="phase_readout",
            obj=f"band:{c.band_k}",
            span=(0, len(c.hop_path)),
            level_path=c.tree_path,
            phi_frame=active_frame,
            phi_weight=p_weight,
            band_k=c.band_k,
            omega_k=omega_k,
            theta=theta_new,
            order_param_R=r_new,
            residual_energy=res_energy,
            evidence_refs=tuple(str(h) for h in c.hop_path if c.verified),
            confidence=scale_confidence_by_coherence(1.0 if verified else 0.2, r_new),
            risk_class=RiskClass.LOW if (verified and r_new >= 0.7) else RiskClass.GUARDED,
            status=c.status,
            as_of=c.as_of,
            verified=verified,
            is_vacuous=False,
        )
        return c_next, slc

    if axis == AxisType.SEMANTIC:
        if not c.verified or evidence_ranker is None:
            slc = SemanticSlice(
                slice_id=f"{c.crawler_id}:sem:empty",
                axis=AxisType.SEMANTIC,
                subject=subject,
                relation="ranks_evidence",
                obj="",
                span=(0, len(c.hop_path)),
                level_path=c.tree_path,
                phi_frame=active_frame,
                phi_weight=p_weight,
                band_k=c.band_k,
                omega_k=omega_k,
                theta=c.theta,
                order_param_R=c.R,
                residual_energy=0.0,
                evidence_refs=(),
                confidence=0.0,
                risk_class=RiskClass.GUARDED,
                status=c.status,
                as_of=c.as_of,
                verified=False,
                is_vacuous=False,
            )
            return replace(c, budget=c.budget - 1), slc
        ranked = tuple(evidence_ranker(c.hop_path, p_weight, c.R, c.as_of))
        slc = SemanticSlice(
            slice_id=f"{c.crawler_id}:sem:{len(ranked)}",
            axis=AxisType.SEMANTIC,
            subject=subject,
            relation="ranks_evidence",
            obj=f"ranked:{len(ranked)}",
            span=(0, len(ranked)),
            level_path=c.tree_path,
            phi_frame=active_frame,
            phi_weight=p_weight,
            band_k=c.band_k,
            omega_k=omega_k,
            theta=c.theta,
            order_param_R=c.R,
            residual_energy=0.0,
            evidence_refs=ranked,
            confidence=scale_confidence_by_coherence(1.0, c.R),
            risk_class=RiskClass.LOW,
            status=HopStatus.ACCEPTED,
            as_of=c.as_of,
            verified=True,
            is_vacuous=False,
        )
        return replace(c, budget=c.budget - 1), slc

    raise ValueError(f"Unsupported axis: {axis}")


HTTP_USER_AGENT = "ResileosBot/1.0 (+https://resileosai.fun)"
HTTP_TIMEOUT_SECONDS = 8.0
UNVERIFIED_EXTERNAL = "UNVERIFIED_EXTERNAL"


def _robots_url(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}/robots.txt"


def robots_allows(url: str, robots_txt: str, *, user_agent: str = HTTP_USER_AGENT) -> bool:
    parser = RobotFileParser()
    parser.parse(str(robots_txt or "").splitlines())
    return bool(parser.can_fetch(user_agent, url))


def fetch_http_page(
    url: str,
    *,
    timeout: float = HTTP_TIMEOUT_SECONDS,
    fetch_fn: Callable[..., dict[str, Any]] | None = None,
    robots_txt: str | None = None,
) -> dict[str, Any]:
    """Fetch one public page. Honors robots.txt, timeouts, and SSRF guards.

    The body is always tagged ``UNVERIFIED_EXTERNAL``. This path never
    calls Titanos.learn and never writes a residual.
    """
    target = str(url or "").strip()
    started = time.time()
    base = {
        "url": target,
        "attestation": UNVERIFIED_EXTERNAL,
        "taint": UNVERIFIED_EXTERNAL,
        "verified": False,
        "timeout_seconds": float(timeout),
    }
    parsed = urlparse(target)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return {**base, "status": "BLOCKED", "reason": "url must be public http(s)", "content": ""}

    def _call(href: str) -> dict[str, Any]:
        if fetch_fn is not None:
            return dict(fetch_fn(href, timeout=timeout) or {})
        from resileos.chat.assist import public_url

        if not public_url(href):
            return {"status": "BLOCKED", "content": "", "reason": "ssrf"}
        import httpx

        try:
            with httpx.Client(timeout=float(timeout), follow_redirects=False, trust_env=False) as client:
                resp = client.get(href, headers={"User-Agent": HTTP_USER_AGENT, "Accept": "text/html,text/plain"})
        except httpx.TimeoutException:
            return {"status": "TIMEOUT", "content": "", "reason": "timeout"}
        except httpx.HTTPError as exc:
            return {"status": "ERROR", "content": "", "reason": type(exc).__name__}
        if resp.status_code >= 400:
            return {"status": "ERROR", "content": "", "reason": f"http_{resp.status_code}"}
        return {"status": "SUCCESS", "content": resp.text[:400_000], "url": str(resp.url)}

    robots_body = robots_txt
    if robots_body is None:
        robots_page = _call(_robots_url(target))
        if robots_page.get("status") == "TIMEOUT":
            return {**base, "status": "TIMEOUT", "reason": "robots timeout", "content": ""}
        robots_body = str(robots_page.get("content") or "")
        if robots_page.get("status") == "BLOCKED":
            return {**base, "status": "BLOCKED", "reason": "robots blocked", "content": ""}
    if robots_body and not robots_allows(target, robots_body):
        return {**base, "status": "BLOCKED", "reason": "robots.txt disallows this path", "content": ""}
    page = _call(target)
    elapsed = time.time() - started
    status = str(page.get("status") or "ERROR")
    return {
        **base,
        "status": status,
        "reason": page.get("reason") or "",
        "content": str(page.get("content") or "") if status == "SUCCESS" else "",
        "final_url": page.get("url") or target,
        "elapsed_seconds": round(elapsed, 4),
        "robots_checked": True,
    }
