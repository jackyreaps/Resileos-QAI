"""Sidecar types, cascade addressing, and a read-only Titanos proxy.

Addresses reuse the suite φ-power, the cascade frames (3, 5, 9, 12),
the waist of 36, and the Weyl carrier already used by BandCarriers.
Orientation and coherence never set ``verified``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any, Callable, Optional, Protocol

from resileos.substrate.suite_constants import PHI
from resileos.ui.cascade_address import CASCADE_FRAMES, WAIST, phi_address

# Apollo 8-fold rational intersections (slopes ±2, ±1/2).
APOLLO_RATIONAL_NODES: frozenset[tuple[float, float]] = frozenset({
    (0.5, 0.5),
    (1 / 3, 1 / 3), (2 / 3, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 2 / 3),
    (0.5, 0.25), (0.5, 0.75), (0.25, 0.5), (0.75, 0.5),
    (0.4, 0.2), (0.6, 0.2), (0.4, 0.8), (0.6, 0.8),
    (0.2, 0.4), (0.2, 0.6), (0.8, 0.4), (0.8, 0.6),
})

# Titanos Answer.status values that the sidecar can name.
_TITANOS_STATUS_MAP: dict[str, "HopStatus"] = {}


def weyl_carrier_freq(band_k: int) -> float:
    """Golden-ratio Weyl carrier: 2π · frac(k · φ), same as BandCarriers."""
    frac = (band_k * PHI) - math.floor(band_k * PHI)
    return 2.0 * math.pi * frac


def apollo_orientation_lock(
    coord: tuple[float, float], tol: float = 1e-6
) -> Optional[int]:
    """Map an Apollo rational coordinate onto a cascade frame, or None."""
    for rx, ry in APOLLO_RATIONAL_NODES:
        if abs(coord[0] - rx) <= tol and abs(coord[1] - ry) <= tol:
            dist = math.hypot(rx - 0.5, ry - 0.5)
            if dist == 0.0:
                return 3
            if dist <= 0.26:
                return 5
            if dist <= 0.37:
                return 9
            return 12
    return None


def waist_36_sector(theta: float, band_k: int) -> int:
    """Project phase plus Weyl band index onto the waist ring of 36."""
    raw = ((theta / (2.0 * math.pi)) * WAIST) + band_k
    return int(math.floor(raw)) % WAIST


def scale_confidence_by_coherence(
    raw_conf: float, order_param_R: float, floor: float = 0.25
) -> float:
    """Attenuate candidate confidence when Kuramoto R is low.

    Same floor form as Titanos ``_order_parameter_scale``. Measured
    signal only; never promotes an unverified candidate to verified.
    """
    r_clamped = max(0.0, min(1.0, order_param_R))
    return raw_conf * (floor + (1.0 - floor) * r_clamped)


class AxisType(str, Enum):
    HOP = "HOP"
    TREE = "TREE"
    PHASE = "PHASE"
    SEMANTIC = "SEMANTIC"
    ETYMOLOGY = "ETYMOLOGY"


class HopStatus(str, Enum):
    ACTIVE = "ACTIVE"
    ACCEPTED = "ACCEPTED"
    ABSTAINED = "ABSTAINED"
    CONFLICT = "CONFLICT"
    SCAFFOLD = "SCAFFOLD"
    BLOCKED = "BLOCKED"


class RiskClass(str, Enum):
    """Sidecar risk labels. Distinct from ControlPacket allow/ask/deny."""

    LOW = "LOW"
    GUARDED = "GUARDED"
    CONFLICT_SURFACE = "CONFLICT_SURFACE"
    BLOCKED = "BLOCKED"


_TITANOS_STATUS_MAP.update({
    "ACCEPTED": HopStatus.ACCEPTED,
    "ABSTAINED": HopStatus.ABSTAINED,
    "CONFLICT": HopStatus.CONFLICT,
    "SCAFFOLD": HopStatus.SCAFFOLD,
    "BLOCKED": HopStatus.BLOCKED,
    "CANDIDATE": HopStatus.SCAFFOLD,
    "NO_ROWS": HopStatus.ABSTAINED,
    "NONE_CHANNEL": HopStatus.ABSTAINED,
})


def muse_evidence(subject: str = "", relation: str = "", obj: str = "",
                  evidence_refs: tuple[str, ...] = ()) -> bool:
    """True when a slice is Muse generative evidence."""
    tokens = [subject, relation, obj, *evidence_refs]
    for token in tokens:
        text = str(token or "").strip().lower()
        if text == "muse" or text.startswith("muse:") or text.startswith("muse/"):
            return True
        if " muse" in f" {text} " or text.endswith(":muse"):
            return True
    return False


def enforce_muse_unverified(slc: "SemanticSlice") -> "SemanticSlice":
    """Muse output is evidence only and never verified."""
    if not muse_evidence(slc.subject, slc.relation, slc.obj, slc.evidence_refs):
        return slc
    return replace(
        slc,
        verified=False,
        status=HopStatus.SCAFFOLD if slc.status == HopStatus.ACCEPTED else slc.status,
        is_vacuous=True if slc.status in (HopStatus.ACCEPTED, HopStatus.SCAFFOLD) else slc.is_vacuous,
        risk_class=RiskClass.GUARDED if slc.risk_class == RiskClass.LOW else slc.risk_class,
    )


@dataclass(frozen=True)
class SemanticSlice:
    """Immutable sidecar envelope sitting beside Titanos."""

    slice_id: str
    axis: AxisType = AxisType.HOP
    subject: str = ""
    relation: str = ""
    obj: str = ""
    span: tuple[int, int] = (0, 0)
    level_path: tuple[int, ...] = (0,)
    phi_frame: int = 5
    phi_weight: float = field(default_factory=lambda: phi_address(5))
    band_k: int = 1
    omega_k: float = field(default_factory=lambda: weyl_carrier_freq(1))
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

    def __post_init__(self) -> None:
        if self.phi_frame not in CASCADE_FRAMES:
            raise ValueError(
                f"Invalid control frame {self.phi_frame}. "
                f"Expected one of {list(CASCADE_FRAMES)}"
            )
        if muse_evidence(self.subject, self.relation, self.obj, self.evidence_refs):
            object.__setattr__(self, "verified", False)
            if self.status == HopStatus.ACCEPTED:
                object.__setattr__(self, "status", HopStatus.SCAFFOLD)
            if self.status in (HopStatus.ACCEPTED, HopStatus.SCAFFOLD):
                object.__setattr__(self, "is_vacuous", True)
            if self.risk_class == RiskClass.LOW:
                object.__setattr__(self, "risk_class", RiskClass.GUARDED)


@dataclass(frozen=True)
class AskView:
    """Typed adapter over Titanos Answer.status / Answer.value."""

    status: HopStatus
    value: Any = None
    provenance: tuple[str, ...] = ()


class ReadOnlyTitanos(Protocol):
    def ask(self, node: Any, relation: str, as_of: Optional[str] = None) -> AskView: ...


def _provenance_from_answer(raw: Any) -> tuple[str, ...]:
    if isinstance(raw, dict):
        prov = raw.get("provenance", ())
        if prov:
            return tuple(str(p) for p in prov)
        evidence = raw.get("evidence") or ()
        path = raw.get("path") or ()
        refs = [str(p) for p in evidence] + [str(p) for p in path]
        return tuple(refs)
    prov = getattr(raw, "provenance", None)
    if prov:
        return tuple(str(p) for p in prov)
    refs: list[str] = []
    for item in getattr(raw, "evidence", ()) or ():
        refs.append(str(item))
    for item in getattr(raw, "path", ()) or ():
        refs.append(str(item))
    return tuple(refs)


class TitanosReadView:
    """Capability-reduced wrapper around a Titanos ask callable.

    Stores a plain callable, not a bound method, so ``learn`` and
    internal graph handles are not attributes of the proxy.
    """

    __slots__ = ("_ask_fn", "_status_map")

    def __init__(
        self,
        ask_fn: Callable[..., Any],
        status_map: Optional[dict[str, HopStatus]] = None,
    ):
        if not callable(ask_fn):
            raise TypeError("ask_fn must be callable")
        object.__setattr__(self, "_ask_fn", ask_fn)
        object.__setattr__(self, "_status_map", status_map or dict(_TITANOS_STATUS_MAP))

    @classmethod
    def from_titanos(
        cls,
        raw_titanos: Any,
        status_map: Optional[dict[str, HopStatus]] = None,
    ) -> "TitanosReadView":
        if not hasattr(raw_titanos, "ask") or not callable(raw_titanos.ask):
            raise TypeError("Underlying Titanos object must expose .ask(...)")

        def ask_fn(node: Any, relation: str, as_of: Optional[str] = None) -> Any:
            return raw_titanos.ask(node, relation, as_of=as_of)

        return cls(ask_fn, status_map)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("TitanosReadView is immutable and strictly read-only")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("TitanosReadView is immutable and strictly read-only")

    def ask(self, node: Any, relation: str, as_of: Optional[str] = None) -> AskView:
        raw = self._ask_fn(node, relation, as_of=as_of)
        if isinstance(raw, AskView):
            return raw

        raw_status = getattr(raw, "status", None) if not isinstance(raw, dict) else raw.get("status")
        raw_val = getattr(raw, "value", None) if not isinstance(raw, dict) else raw.get("value")
        unverified = bool(
            getattr(raw, "unverified", False) if not isinstance(raw, dict) else raw.get("unverified")
        )
        candidate = (
            getattr(raw, "candidate", None) if not isinstance(raw, dict) else raw.get("candidate")
        )

        if isinstance(raw_status, HopStatus):
            mapped_status = raw_status
        elif isinstance(raw_status, str):
            mapped_status = self._status_map.get(raw_status.upper(), HopStatus.ABSTAINED)
        else:
            mapped_status = HopStatus.ABSTAINED

        # Titanos CANDIDATE / unverified neighbour is witnessed evidence,
        # never an accepted hop.
        if unverified or (isinstance(raw_status, str) and raw_status.upper() == "CANDIDATE"):
            mapped_status = HopStatus.SCAFFOLD
            if raw_val is None:
                raw_val = candidate

        if mapped_status == HopStatus.ACCEPTED and raw_val is None:
            mapped_status = HopStatus.ABSTAINED

        return AskView(
            status=mapped_status,
            value=raw_val,
            provenance=_provenance_from_answer(raw),
        )
