"""Multiscale structural perception and UI field snapshots.

Coarse-to-fine descent on cascade frames 3 → 5 → 9 → 12. ``verified``
on a TREE slice is local expansion permission only. It is not Titanos
world truth and cannot satisfy the Zeus commit gate without a verified
HOP candidate.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional, Protocol, Sequence

from resileos.spectral.types_and_proxy import (
    AxisType,
    HopStatus,
    RiskClass,
    SemanticSlice,
    phi_address,
    scale_confidence_by_coherence,
    waist_36_sector,
    weyl_carrier_freq,
)
from resileos.ui.cascade_address import CASCADE_FRAMES

SCALE_FRAME_LADDER: tuple[int, ...] = CASCADE_FRAMES


def next_finer_frame(current_frame: int) -> Optional[int]:
    """Step one scale finer along (3 → 5 → 9 → 12). None at the outer frame."""
    if current_frame not in SCALE_FRAME_LADDER:
        return None
    idx = SCALE_FRAME_LADDER.index(current_frame)
    if idx + 1 >= len(SCALE_FRAME_LADDER):
        return None
    return SCALE_FRAME_LADDER[idx + 1]


@dataclass(frozen=True)
class StructuralSpanNode:
    """A span inside a sentence, theorem, or paper at one cascade frame."""

    span_id: str
    char_span: tuple[int, int]
    level: int
    index_in_level: int
    phi_frame: int
    band_k: int
    theta: float
    order_param_R: float
    payload_ref: str
    status: HopStatus = HopStatus.ACTIVE
    is_vacuous: bool = False


class MultiscaleSpanProjector(Protocol):
    def decompose_span(
        self,
        parent: StructuralSpanNode,
        target_frame: int,
        as_of: Optional[str] = None,
    ) -> Sequence[StructuralSpanNode]: ...


@dataclass(frozen=True)
class UIFieldNode:
    slice_id: str
    char_span: tuple[int, int]
    level: int
    phi_frame: int
    radial_weight: float
    waist_sector: int
    theta: float
    coherence_R: float
    status: HopStatus
    risk_class: RiskClass
    is_fracture: bool


@dataclass(frozen=True)
class PerceptionFieldSnapshot:
    root_id: str
    as_of: Optional[str]
    max_depth_reached: int
    slices: tuple[SemanticSlice, ...]
    ui_nodes: tuple[UIFieldNode, ...]
    fracture_count: int
    mean_coherence_R: float


class MultiscalePerceptionEngine:
    """Perceive a span as a gated multiscale field.

    Expansion requires local ACCEPTED, non-vacuous, and min coherence.
    Parked branches stay visible as fractures.
    """

    def __init__(
        self,
        projector: MultiscaleSpanProjector,
        necessity_audit: Callable[[StructuralSpanNode], bool] = lambda _: True,
        min_coherence_R: float = 0.55,
    ):
        self.projector = projector
        self.necessity_audit = necessity_audit
        self.min_coherence_R = min_coherence_R

    def perceive(
        self,
        root_spans: Sequence[StructuralSpanNode],
        *,
        root_id: Optional[str] = None,
        as_of: Optional[str] = None,
        max_levels: int = 4,
    ) -> PerceptionFieldSnapshot:
        emitted_slices: list[SemanticSlice] = []
        ui_nodes: list[UIFieldNode] = []
        frontier: list[tuple[StructuralSpanNode, tuple[int, ...]]] = [
            (node, (node.index_in_level,)) for node in root_spans
        ]

        max_depth = 0
        fractures = 0

        while frontier:
            curr_node, level_path = frontier.pop(0)
            max_depth = max(max_depth, curr_node.level)

            is_non_vacuous = self.necessity_audit(curr_node)
            if curr_node.status == HopStatus.CONFLICT:
                effective_status = HopStatus.CONFLICT
                verified = False
                is_vac = False
            elif curr_node.status in (HopStatus.ABSTAINED, HopStatus.BLOCKED):
                effective_status = curr_node.status
                verified = False
                is_vac = False
            elif not is_non_vacuous or curr_node.is_vacuous:
                effective_status = HopStatus.SCAFFOLD
                verified = False
                is_vac = True
            elif curr_node.order_param_R < self.min_coherence_R:
                effective_status = HopStatus.ABSTAINED
                verified = False
                is_vac = False
            else:
                effective_status = HopStatus.ACCEPTED
                verified = True
                is_vac = False

            is_fracture = effective_status in (
                HopStatus.CONFLICT,
                HopStatus.ABSTAINED,
                HopStatus.SCAFFOLD,
                HopStatus.BLOCKED,
            )
            if is_fracture:
                fractures += 1

            p_weight = phi_address(curr_node.phi_frame)
            omega_k = weyl_carrier_freq(curr_node.band_k)
            sector = waist_36_sector(curr_node.theta, curr_node.band_k)
            conf = scale_confidence_by_coherence(
                1.0 if verified else 0.0, curr_node.order_param_R
            )
            risk = (
                RiskClass.CONFLICT_SURFACE if effective_status == HopStatus.CONFLICT
                else (RiskClass.LOW if verified else RiskClass.GUARDED)
            )

            slc = SemanticSlice(
                slice_id=f"perc:{curr_node.span_id}:L{curr_node.level}:F{curr_node.phi_frame}",
                axis=AxisType.TREE,
                subject=curr_node.span_id,
                relation="perceives_span",
                obj=curr_node.payload_ref,
                span=curr_node.char_span,
                level_path=level_path,
                phi_frame=curr_node.phi_frame,
                phi_weight=p_weight,
                band_k=curr_node.band_k,
                omega_k=omega_k,
                theta=curr_node.theta,
                order_param_R=curr_node.order_param_R,
                residual_energy=0.0 if verified else (
                    1.0 if effective_status == HopStatus.CONFLICT else 0.35
                ),
                evidence_refs=(curr_node.payload_ref,) if verified else (),
                confidence=conf,
                risk_class=risk,
                status=effective_status,
                as_of=as_of,
                verified=verified,
                is_vacuous=is_vac,
            )
            emitted_slices.append(slc)
            ui_nodes.append(
                UIFieldNode(
                    slice_id=slc.slice_id,
                    char_span=curr_node.char_span,
                    level=curr_node.level,
                    phi_frame=curr_node.phi_frame,
                    radial_weight=p_weight,
                    waist_sector=sector,
                    theta=curr_node.theta,
                    coherence_R=curr_node.order_param_R,
                    status=effective_status,
                    risk_class=risk,
                    is_fracture=is_fracture,
                )
            )

            finer_frame = next_finer_frame(curr_node.phi_frame)
            if verified and finer_frame is not None and (curr_node.level + 1) < max_levels:
                children = self.projector.decompose_span(
                    curr_node, finer_frame, as_of=as_of
                )
                for child in children:
                    frontier.append((child, level_path + (child.index_in_level,)))

        mean_R = (
            sum(n.coherence_R for n in ui_nodes) / len(ui_nodes) if ui_nodes else 0.0
        )
        root_label = root_id or (root_spans[0].span_id if root_spans else "empty")
        return PerceptionFieldSnapshot(
            root_id=root_label,
            as_of=as_of,
            max_depth_reached=max_depth,
            slices=tuple(emitted_slices),
            ui_nodes=tuple(ui_nodes),
            fracture_count=fractures,
            mean_coherence_R=mean_R,
        )
