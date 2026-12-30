"""Sidecar types, cascade addressing, and a read-only Titanos proxy.

Addresses reuse the suite φ-power, the cascade frames (3, 5, 9, 12),
the waist of 36, and the Weyl carrier already used by BandCarriers.
Orientation and coherence never set ``verified``.
"""
from __future__ import annotations

import math
import re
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


_CORE_NAMESPACES = ("world:", "user:")
_ISOLATED_NAMESPACES = ("style:", "visual:", "video:", "voice:")
_NEGATION_MARKERS = ("does not", "never", "cannot", "is not", "do not", "don't")
_NUMBER_RE = re.compile(r"[-+]?(?:\d+\.\d+|\d+)")
_TYPE_RE = re.compile(
    r"\b([A-Za-z0-9_.:-]+)\s+is\s+(?:an?\s+)?([A-Za-z0-9_.:-]+)",
    re.IGNORECASE,
)


def _freeze_rows(rows: Any) -> tuple[tuple[Any, ...], ...]:
    frozen: list[tuple[Any, ...]] = []
    for row in rows or ():
        if isinstance(row, dict):
            frozen.append(
                (
                    row.get("subject") or row.get("s") or "",
                    row.get("relation") or row.get("r") or "",
                    row.get("obj") or row.get("o") or row.get("value") or "",
                    row.get("valid_from"),
                    row.get("valid_to"),
                    row.get("status") or "VERIFIED",
                )
            )
        elif isinstance(row, (list, tuple)) and len(row) >= 3:
            padded = tuple(row) + (None,) * max(0, 6 - len(row))
            frozen.append(padded[:6] if len(padded) >= 6 else padded)
        else:
            continue
    return tuple(frozen)


def _freeze_maps(rows: Any) -> tuple[dict[str, Any], ...]:
    out: list[dict[str, Any]] = []
    for row in rows or ():
        if isinstance(row, dict):
            out.append(dict(row))
    return tuple(out)


def _token(value: Any) -> str:
    return str(value or "").strip()


def _bare(value: Any) -> str:
    text = _token(value)
    for prefix in ("world:", "user:", "style:", "visual:", "video:", "voice:"):
        if text.startswith(prefix):
            return text[len(prefix) :]
    return text


def extract_numbers(text: Any) -> tuple[float, ...]:
    found: list[float] = []
    for match in _NUMBER_RE.findall(str(text or "")):
        try:
            found.append(float(match) if "." in match else float(int(match)))
        except ValueError:
            continue
    return tuple(found)


class TitanosReadView:
    """Capability-reduced wrapper around a Titanos ask callable.

    Stores a plain callable, not a bound method, so ``learn`` and
    internal graph handles are not attributes of the proxy. Dream
    consolidation reads confirmed turns, approved facts, and Studio
    telemetry through the same immutable view. Isolated expression
    namespaces never appear as core facts.
    """

    __slots__ = (
        "_ask_fn",
        "_status_map",
        "_facts",
        "_turns",
        "_studio_events",
        "_video_events",
        "_voice_events",
        "_chains",
    )

    def __init__(
        self,
        ask_fn: Callable[..., Any],
        status_map: Optional[dict[str, HopStatus]] = None,
        *,
        facts: Any = None,
        turns: Any = None,
        studio_events: Any = None,
        video_events: Any = None,
        voice_events: Any = None,
        chains: Any = None,
    ):
        if not callable(ask_fn):
            raise TypeError("ask_fn must be callable")
        object.__setattr__(self, "_ask_fn", ask_fn)
        object.__setattr__(self, "_status_map", status_map or dict(_TITANOS_STATUS_MAP))
        object.__setattr__(self, "_facts", _freeze_rows(facts))
        object.__setattr__(self, "_turns", _freeze_maps(turns))
        object.__setattr__(self, "_studio_events", _freeze_maps(studio_events))
        object.__setattr__(self, "_video_events", _freeze_maps(video_events))
        object.__setattr__(self, "_voice_events", _freeze_maps(voice_events))
        object.__setattr__(self, "_chains", _freeze_maps(chains))

    @classmethod
    def from_titanos(
        cls,
        raw_titanos: Any,
        status_map: Optional[dict[str, HopStatus]] = None,
        *,
        turns: Any = None,
        studio_events: Any = None,
        video_events: Any = None,
        voice_events: Any = None,
        chains: Any = None,
        facts: Any = None,
    ) -> "TitanosReadView":
        if not hasattr(raw_titanos, "ask") or not callable(raw_titanos.ask):
            raise TypeError("Underlying Titanos object must expose .ask(...)")

        def ask_fn(node: Any, relation: str, as_of: Optional[str] = None) -> Any:
            return raw_titanos.ask(node, relation, as_of=as_of)

        snapshot = facts if facts is not None else getattr(raw_titanos, "facts", ())
        return cls(
            ask_fn,
            status_map,
            facts=snapshot,
            turns=turns,
            studio_events=studio_events,
            video_events=video_events,
            voice_events=voice_events,
            chains=chains,
        )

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

    def snapshot_facts(self) -> tuple[tuple[Any, ...], ...]:
        """Return a copy of the frozen fact rows this view can see."""
        return tuple(tuple(row) for row in self._facts)

    def get_facts(
        self,
        hub_id: str | None = None,
        *,
        namespace: str | None = None,
        status_in: Any = None,
        scope: str | None = None,
    ) -> list[dict[str, Any]]:
        """Read core factual triples. Isolated expression namespaces are omitted."""
        wanted_ns = namespace or scope
        allowed_status = None
        if status_in is not None:
            allowed_status = {str(getattr(item, "value", item)).upper() for item in status_in}
        rows: list[dict[str, Any]] = []
        hub = _token(hub_id)
        user_subject = f"user:{hub}" if hub else ""
        for raw in self._facts:
            subject = _token(raw[0] if raw else "")
            relation = _token(raw[1] if len(raw) > 1 else "")
            obj = raw[2] if len(raw) > 2 else ""
            status = _token(raw[5] if len(raw) > 5 else "VERIFIED") or "VERIFIED"
            if any(subject.startswith(prefix) for prefix in _ISOLATED_NAMESPACES):
                continue
            if wanted_ns and not subject.startswith(str(wanted_ns)):
                continue
            if hub and subject.startswith("user:") and subject != user_subject:
                continue
            if allowed_status and status.upper() not in allowed_status and status.lower() not in {
                str(getattr(item, "value", item)).lower() for item in status_in
            }:
                continue
            rows.append(
                {
                    "subject": subject,
                    "relation": relation,
                    "obj": obj,
                    "value": obj,
                    "valid_from": raw[3] if len(raw) > 3 else None,
                    "valid_to": raw[4] if len(raw) > 4 else None,
                    "status": status,
                    "hub_id": hub_id,
                }
            )
        return rows

    def get_approved_user_facts(self, hub_id: str) -> list[dict[str, Any]]:
        return [
            row
            for row in self.get_facts(hub_id, namespace="user:")
            if str(row.get("status") or "VERIFIED").upper() in {"VERIFIED", "ACCEPTED", ""}
        ]

    def get_confirmed_interactions(self, hub_id: str) -> list[dict[str, Any]]:
        hub = _token(hub_id)
        rows = []
        for turn in self._turns:
            turn_hub = _token(turn.get("hub_id") or hub)
            if hub and turn_hub and turn_hub != hub:
                continue
            if turn.get("confirmed") is False:
                continue
            rows.append(dict(turn))
        return rows

    def get_confirmed_replies(self, last_n: int = 50) -> list[dict[str, Any]]:
        confirmed = [dict(turn) for turn in self._turns if turn.get("confirmed") is not False]
        if last_n <= 0:
            return confirmed
        return confirmed[-int(last_n) :]

    def get_studio_feedback_events(self, hub_id: str) -> list[dict[str, Any]]:
        return self._events_for(self._studio_events, hub_id)

    def get_video_feedback_events(self, hub_id: str) -> list[dict[str, Any]]:
        return self._events_for(self._video_events, hub_id)

    def get_voice_feedback_events(self, hub_id: str) -> list[dict[str, Any]]:
        return self._events_for(self._voice_events, hub_id)

    def get_chains(self, verified: bool = True) -> list[dict[str, Any]]:
        rows = [dict(row) for row in self._chains]
        if not verified:
            return rows
        return [row for row in rows if row.get("verified") is True]

    def get_edges(self, hub_id: str | None = None) -> list[dict[str, Any]]:
        edges = []
        for row in self.get_facts(hub_id):
            edges.append(
                {
                    "src": row["subject"],
                    "rel": row["relation"],
                    "dst": row["obj"],
                    "hub_id": hub_id,
                }
            )
        return edges

    def get_entities(self, hub_id: str | None = None) -> list[dict[str, Any]]:
        seen: dict[str, dict[str, Any]] = {}
        for row in self.get_facts(hub_id):
            for name in (row["subject"], row["obj"]):
                key = _token(name)
                if not key or key in seen:
                    continue
                inferred = "entity"
                if str(row["relation"]).lower() in {"is_a", "type", "kind"} and _token(name) == _token(row["subject"]):
                    inferred = _token(row["obj"]) or "entity"
                seen[key] = {"name": key, "type": inferred, "hub_id": hub_id}
        return list(seen.values())

    def conflicts_with_core_facts(self, hub_id: str, proposed_expression: str) -> bool:
        """Deterministic structural check. Never calls a model.

        Returns True (block) when the expression would alter a stored
        number, negate a stored edge, or reassign a stored entity type.
        Unsure cases fail closed.
        """
        text = _token(proposed_expression)
        if not text:
            return True
        lowered = text.lower()
        facts = [
            row
            for row in self.get_facts(hub_id)
            if str(row.get("subject") or "").startswith(_CORE_NAMESPACES)
            or str(row.get("subject") or "")
        ]
        core_facts = [
            row
            for row in facts
            if str(row.get("subject") or "").startswith(_CORE_NAMESPACES)
        ]
        if not core_facts:
            core_facts = facts

        proposed_numbers = extract_numbers(text)
        for fact in core_facts:
            fact_blob = f"{fact.get('subject')} {fact.get('relation')} {fact.get('obj')} {fact.get('value')}"
            fact_numbers = extract_numbers(fact_blob)
            mentions_fact = any(
                token and token.lower() in lowered
                for token in (_bare(fact.get("subject")), _bare(fact.get("obj")), _token(fact.get("relation")))
            )
            for pn in proposed_numbers:
                for fn in fact_numbers:
                    if str(pn) == str(fn) and pn != fn:
                        return True
                    if mentions_fact and pn != fn and fact_numbers:
                        return True

        if any(marker in lowered for marker in _NEGATION_MARKERS):
            for edge in self.get_edges(hub_id):
                src = _bare(edge.get("src")).lower()
                dst = _bare(edge.get("dst")).lower()
                if src and dst and src in lowered and dst in lowered:
                    return True

        for match in _TYPE_RE.finditer(text):
            name, claimed = match.group(1), match.group(2)
            for entity in self.get_entities(hub_id):
                entity_name = _token(entity.get("name"))
                if _bare(entity_name).lower() != _bare(name).lower() and entity_name.lower() != name.lower():
                    continue
                stored = _token(entity.get("type")).lower()
                if stored and stored not in {"entity", claimed.lower()} and claimed.lower() != stored:
                    return True
        return False

    def _events_for(self, rows: tuple[dict[str, Any], ...], hub_id: str) -> list[dict[str, Any]]:
        hub = _token(hub_id)
        out = []
        for row in rows:
            row_hub = _token(row.get("hub_id") or hub)
            if hub and row_hub and row_hub != hub:
                continue
            out.append(dict(row))
        return out
