"""Higher-order coupling, content-addressed compaction, and dormancy.

Dream replay never calls Titanos.learn. Compaction never hides
CONFLICT, ABSTAINED, SCAFFOLD, or BLOCKED slices, and never folds
across differing as_of timestamps.
"""
from __future__ import annotations

import cmath
import hashlib
import math
from dataclasses import asdict, dataclass, field, replace
from enum import Enum
from typing import Any, Callable, Optional, Sequence

from resileos.spectral.types_and_proxy import (
    AxisType,
    HopStatus,
    RiskClass,
    SemanticSlice,
    phi_address,
    waist_36_sector,
    weyl_carrier_freq,
)
from resileos.ui.cascade_address import CASCADE_FRAMES

DYADIC_OPS: dict[str, Callable[[int], int]] = {
    "9/4": lambda x: ((x << 3) + x) >> 2,
    "3/4": lambda x: ((x << 1) + x) >> 2,
    "1/2": lambda x: x >> 1,
    "1/4": lambda x: x >> 2,
    "1/8": lambda x: x >> 3,
}


@dataclass
class ResidualMissAccumulator:
    """Q12 shift-add projection with residual miss re-injection."""

    scale_bits: int = 12
    residual_buffer: list[int] = field(default_factory=list)

    def project_and_accumulate(
        self,
        state_vec: Sequence[int],
        ratio_key: str,
        exact_reference: Optional[Sequence[float]] = None,
    ) -> tuple[list[int], float]:
        if ratio_key not in DYADIC_OPS:
            raise ValueError(
                f"Unsupported dyadic ratio '{ratio_key}'. Valid: {list(DYADIC_OPS)}"
            )

        n = len(state_vec)
        if len(self.residual_buffer) != n:
            self.residual_buffer = [0] * n

        shift_fn = DYADIC_OPS[ratio_key]
        scale = 1 << self.scale_bits
        projected: list[int] = []
        sq_err_sum = 0.0

        for i, val in enumerate(state_vec):
            compensated = max(0, val + self.residual_buffer[i])
            out_fixed = shift_fn(compensated)
            projected.append(out_fixed)

            if exact_reference is not None:
                exact_fixed = int(round(exact_reference[i] * scale))
                miss = exact_fixed - out_fixed
                self.residual_buffer[i] = miss
                sq_err_sum += (miss / scale) ** 2
            else:
                self.residual_buffer[i] = compensated - out_fixed

        residual_energy = math.sqrt(sq_err_sum / max(1, n))
        return projected, residual_energy


def _normalize_for_hash(val: Any) -> Any:
    if isinstance(val, Enum):
        return val.value
    if isinstance(val, (tuple, list)):
        return tuple(_normalize_for_hash(x) for x in val)
    if isinstance(val, dict):
        return tuple(sorted((k, _normalize_for_hash(v)) for k, v in val.items()))
    return val


def compute_slice_content_hash(slc: SemanticSlice, downstream_hash: str = "") -> str:
    """Content-addressed Merkle suffix digest over every field except suffix_hash."""
    payload = {
        k: _normalize_for_hash(v)
        for k, v in asdict(slc).items()
        if k != "suffix_hash"
    }
    canonical = repr(sorted(payload.items())) + "|" + downstream_hash
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def stamp_merkle_suffixes(ledger: Sequence[SemanticSlice]) -> tuple[SemanticSlice, ...]:
    if not ledger:
        return ()
    stamped: list[SemanticSlice] = [ledger[-1]] * len(ledger)
    next_hash = ""
    for idx in range(len(ledger) - 1, -1, -1):
        digest = compute_slice_content_hash(ledger[idx], downstream_hash=next_hash)
        stamped[idx] = replace(ledger[idx], suffix_hash=digest)
        next_hash = digest
    return tuple(stamped)


@dataclass(frozen=True)
class CompactionResult:
    compacted_ledger: tuple[SemanticSlice, ...]
    hades_checkpoints: tuple[SemanticSlice, ...]
    reused_suffix_count: int
    preserved_non_verified_count: int


def compact_slices(
    ledger: Sequence[SemanticSlice],
    target_frame: int = 3,
    coherence_floor: float = 0.5,
) -> CompactionResult:
    if target_frame not in CASCADE_FRAMES:
        raise ValueError(f"Invalid target_frame {target_frame}")

    ids = [s.slice_id for s in ledger]
    if len(ids) != len(set(ids)):
        raise ValueError(
            "SemanticSlice ledger slice_id values must be unique for suffix cache accounting."
        )

    baseline = stamp_merkle_suffixes(ledger)
    baseline_hashes = {s.slice_id: s.suffix_hash for s in baseline}

    kept: list[SemanticSlice] = []
    checkpoints: list[SemanticSlice] = []
    preserved_non_verified = 0
    edit_occurred = False

    i = 0
    n = len(baseline)
    while i < n:
        curr = baseline[i]

        if curr.status in (
            HopStatus.CONFLICT,
            HopStatus.ABSTAINED,
            HopStatus.SCAFFOLD,
            HopStatus.BLOCKED,
        ):
            kept.append(curr)
            preserved_non_verified += 1
            i += 1
            continue

        if not curr.verified and curr.order_param_R < coherence_floor:
            checkpoints.append(curr)
            edit_occurred = True
            i += 1
            continue

        if (
            curr.verified
            and not curr.is_vacuous
            and i + 1 < n
            and baseline[i + 1].verified
            and not baseline[i + 1].is_vacuous
            and baseline[i + 1].axis == curr.axis
            and baseline[i + 1].subject == curr.subject
            and baseline[i + 1].relation == curr.relation
            and baseline[i + 1].obj == curr.obj
            and baseline[i + 1].as_of == curr.as_of
            and baseline[i + 1].band_k == curr.band_k
        ):
            nxt = baseline[i + 1]
            merged_refs = tuple(dict.fromkeys(curr.evidence_refs + nxt.evidence_refs))
            folded = replace(
                curr,
                slice_id=f"fold:{curr.slice_id}+{nxt.slice_id}",
                phi_frame=target_frame,
                phi_weight=phi_address(target_frame),
                theta=nxt.theta,
                order_param_R=min(curr.order_param_R, nxt.order_param_R),
                residual_energy=curr.residual_energy + nxt.residual_energy,
                evidence_refs=merged_refs,
                confidence=min(curr.confidence, nxt.confidence),
            )
            checkpoints.extend([curr, nxt])
            kept.append(folded)
            edit_occurred = True
            i += 2
            continue

        kept.append(curr)
        i += 1

    restamped = stamp_merkle_suffixes(kept)
    reused_suffix = 0
    if edit_occurred:
        for slc in restamped:
            if slc.slice_id in baseline_hashes and slc.suffix_hash == baseline_hashes[slc.slice_id]:
                reused_suffix += 1

    return CompactionResult(
        compacted_ledger=restamped,
        hades_checkpoints=tuple(checkpoints),
        reused_suffix_count=reused_suffix,
        preserved_non_verified_count=preserved_non_verified,
    )


@dataclass(frozen=True)
class CoupledOperatorState:
    order_param_R: float
    mean_phase_psi: float
    waist_sector: int
    total_residual_energy: float
    active_axes: tuple[AxisType, ...]
    has_conflict: bool
    verified_ratio: float
    lifted_slice: SemanticSlice


class HigherOrderSpectralOperator:
    """Lift orthogonal slices into a φ-weighted oscillator state."""

    def __init__(self, scale_bits: int = 12):
        self.accumulator = ResidualMissAccumulator(scale_bits=scale_bits)

    def couple(
        self,
        slices: Sequence[SemanticSlice],
        *,
        band_k: int = 1,
        target_frame: int = 5,
        as_of: Optional[str] = None,
    ) -> CoupledOperatorState:
        if not slices:
            empty_slc = SemanticSlice(
                slice_id="coupled:empty",
                axis=AxisType.PHASE,
                phi_frame=target_frame,
                phi_weight=phi_address(target_frame),
                band_k=band_k,
                omega_k=weyl_carrier_freq(band_k),
                order_param_R=0.0,
                status=HopStatus.ABSTAINED,
                as_of=as_of,
                verified=False,
            )
            return CoupledOperatorState(
                order_param_R=0.0,
                mean_phase_psi=0.0,
                waist_sector=0,
                total_residual_energy=0.0,
                active_axes=(),
                has_conflict=False,
                verified_ratio=0.0,
                lifted_slice=empty_slc,
            )

        has_conflict = any(s.status == HopStatus.CONFLICT for s in slices)
        verified_slices = [s for s in slices if s.verified and not s.is_vacuous]
        verified_ratio = len(verified_slices) / len(slices)
        complex_sum = 0j
        weight_sum = 0.0
        res_energy_sum = 0.0
        for s in slices:
            eff_weight = s.phi_weight * (
                1.0 if (s.verified and not s.is_vacuous) else 0.15
            )
            effective_theta = s.theta + weyl_carrier_freq(s.band_k)
            complex_sum += eff_weight * cmath.exp(1j * effective_theta)
            weight_sum += eff_weight
            res_energy_sum += s.residual_energy

        if weight_sum > 0.0:
            order_complex = complex_sum / weight_sum
            R = min(1.0, abs(order_complex))
            psi = cmath.phase(order_complex)
        else:
            R = 0.0
            psi = 0.0

        scale = 1 << self.accumulator.scale_bits
        q_vec = [int(round(R * scale)), int(round(verified_ratio * scale))]
        _, dyadic_err = self.accumulator.project_and_accumulate(q_vec, "3/4")
        total_res = res_energy_sum + dyadic_err
        sector = waist_36_sector(psi % (2.0 * math.pi), band_k)
        all_verified = (
            (not has_conflict)
            and (len(verified_slices) > 0)
            and (verified_ratio >= 0.5)
        )
        merged_refs = tuple(
            dict.fromkeys(ref for s in verified_slices for ref in s.evidence_refs)
        )
        lifted_status = (
            HopStatus.CONFLICT if has_conflict
            else (HopStatus.ACCEPTED if all_verified else HopStatus.ABSTAINED)
        )
        lifted_slice = SemanticSlice(
            slice_id=f"coupled:b{band_k}:f{target_frame}:sec{sector}",
            axis=AxisType.PHASE,
            subject="higher_order_operator",
            relation="kuramoto_coupling",
            obj=f"R={R:.4f},sec={sector}",
            span=(0, len(slices)),
            level_path=tuple(sorted({lvl for s in slices for lvl in s.level_path})),
            phi_frame=target_frame,
            phi_weight=phi_address(target_frame),
            band_k=band_k,
            omega_k=weyl_carrier_freq(band_k),
            theta=psi,
            order_param_R=R,
            residual_energy=total_res,
            evidence_refs=merged_refs,
            confidence=R * verified_ratio if not has_conflict else 0.0,
            risk_class=(
                RiskClass.CONFLICT_SURFACE if has_conflict
                else (RiskClass.LOW if all_verified else RiskClass.GUARDED)
            ),
            status=lifted_status,
            as_of=as_of,
            verified=all_verified,
            is_vacuous=False,
        )
        return CoupledOperatorState(
            order_param_R=R,
            mean_phase_psi=psi,
            waist_sector=sector,
            total_residual_energy=total_res,
            active_axes=tuple(dict.fromkeys(s.axis for s in slices)),
            has_conflict=has_conflict,
            verified_ratio=verified_ratio,
            lifted_slice=lifted_slice,
        )


class TemporalRegime(str, Enum):
    WAKE = "WAKE"
    DORMANT = "DORMANT"
    DREAM = "DREAM"


@dataclass(frozen=True)
class DreamConsolidationReport:
    replayed_count: int
    compaction: CompactionResult
    coupled_state: CoupledOperatorState
    surfaced_conflicts: tuple[SemanticSlice, ...]
    wake_ready_candidates: tuple[SemanticSlice, ...]


class DormancyWakeChannel:
    """Dormancy decay and offline dream replay. Read-only with respect to Titanos."""

    def __init__(
        self,
        operator: HigherOrderSpectralOperator,
        *,
        dormancy_decay_rate: float = 0.05,
        wake_coherence_threshold: float = 0.75,
    ):
        self.operator = operator
        self.dormancy_decay_rate = dormancy_decay_rate
        self.wake_coherence_threshold = wake_coherence_threshold
        self.regime: TemporalRegime = TemporalRegime.WAKE
        self.dormant_ticks: int = 0
        self.buffer: list[SemanticSlice] = []

    def ingest(self, slc: SemanticSlice) -> None:
        self.buffer.append(slc)

    def step_dormancy(
        self, elapsed_ticks: int = 1, qd_ter_dilation: float = 1.0
    ) -> list[SemanticSlice]:
        self.regime = TemporalRegime.DORMANT
        self.dormant_ticks += elapsed_ticks
        effective_dt = elapsed_ticks * max(0.01, qd_ter_dilation)
        decay = math.exp(-self.dormancy_decay_rate * effective_dt)
        evolved: list[SemanticSlice] = []
        for s in self.buffer:
            new_dilation = s.qd_ter_dilation * qd_ter_dilation
            if s.verified and not s.is_vacuous:
                evolved.append(replace(s, qd_ter_dilation=new_dilation))
            else:
                evolved.append(
                    replace(
                        s,
                        order_param_R=s.order_param_R * decay,
                        confidence=s.confidence * decay,
                        qd_ter_dilation=new_dilation,
                    )
                )
        self.buffer = evolved
        return list(self.buffer)

    def run_dream_cycle(
        self,
        *,
        target_frame: int = 3,
        band_k: int = 1,
        as_of: Optional[str] = None,
    ) -> DreamConsolidationReport:
        self.regime = TemporalRegime.DREAM
        replayed = len(self.buffer)
        compacted = compact_slices(
            self.buffer, target_frame=target_frame, coherence_floor=0.45
        )
        self.buffer = list(compacted.compacted_ledger)
        coupled = self.operator.couple(
            self.buffer,
            band_k=band_k,
            target_frame=target_frame,
            as_of=as_of,
        )
        conflicts = tuple(
            s for s in self.buffer
            if s.status in (
                HopStatus.CONFLICT,
                HopStatus.ABSTAINED,
                HopStatus.SCAFFOLD,
                HopStatus.BLOCKED,
            )
        )
        wake_candidates = tuple(
            s for s in self.buffer
            if s.verified
            and not s.is_vacuous
            and s.status == HopStatus.ACCEPTED
            and s.order_param_R >= self.wake_coherence_threshold
        )
        return DreamConsolidationReport(
            replayed_count=replayed,
            compaction=compacted,
            coupled_state=coupled,
            surfaced_conflicts=conflicts,
            wake_ready_candidates=wake_candidates,
        )

    def wake_up(self) -> tuple[TemporalRegime, list[SemanticSlice]]:
        self.regime = TemporalRegime.WAKE
        self.dormant_ticks = 0
        return self.regime, list(self.buffer)
