"""Chiral Frobenius twist and Shtuka leg grafting on the waist-aligned ring.

Operates on oscillator bundles and emits PHASE slices. SCAFFOLD and
ABSTAINED slices never inject charge. This module does not write Titanos.
"""
from __future__ import annotations

import cmath
import math
from dataclasses import dataclass, replace
from typing import Callable, Optional, Sequence

from resileos.spectral.types_and_proxy import (
    AxisType,
    HopStatus,
    RiskClass,
    SemanticSlice,
    phi_address,
    waist_36_sector,
    weyl_carrier_freq,
)
from resileos.ui.cascade_address import WAIST


@dataclass(frozen=True)
class ChiralOscillatorBundle:
    """Rank-2n oscillator state over Z_m, m defaulting to 36 × 64."""

    psi_plus: tuple[int, ...]
    psi_minus: tuple[int, ...]
    modulus_m: int = WAIST * 64
    frobenius_q: int = 5
    step_t: int = 0

    def __post_init__(self) -> None:
        if len(self.psi_plus) != len(self.psi_minus):
            raise ValueError("Chiral sectors psi_plus and psi_minus must have equal rank n.")
        if self.modulus_m <= 1:
            raise ValueError("modulus_m must be > 1.")
        if math.gcd(self.frobenius_q, self.modulus_m) != 1:
            raise ValueError(
                f"frobenius_q={self.frobenius_q} must be coprime to modulus_m={self.modulus_m} "
                "so inverse Frobenius automorphism exists."
            )

    @property
    def rank_n(self) -> int:
        return len(self.psi_plus)

    @property
    def net_chiral_charge(self) -> int:
        return (sum(self.psi_plus) + sum(self.psi_minus)) % self.modulus_m

    @classmethod
    def from_continuous(
        cls,
        even_angles: Sequence[float],
        odd_angles: Sequence[float],
        *,
        modulus_m: int = WAIST * 64,
        frobenius_q: int = 5,
    ) -> "ChiralOscillatorBundle":
        if len(even_angles) != len(odd_angles):
            raise ValueError("even_angles and odd_angles must have equal length n.")
        two_pi = 2.0 * math.pi
        p_plus = tuple(
            int(round(((a % two_pi) / two_pi) * modulus_m)) % modulus_m for a in even_angles
        )
        p_minus = tuple(
            int(round(((a % two_pi) / two_pi) * modulus_m)) % modulus_m for a in odd_angles
        )
        return cls(
            psi_plus=p_plus,
            psi_minus=p_minus,
            modulus_m=modulus_m,
            frobenius_q=frobenius_q,
            step_t=0,
        )


def chiral_frobenius_twist(bundle: ChiralOscillatorBundle) -> ChiralOscillatorBundle:
    """Apply k → (q k) mod m on plus and k → (q^{-1} k) mod m on minus."""
    m = bundle.modulus_m
    q = bundle.frobenius_q % m
    q_inv = pow(q, -1, m)
    twisted_plus = tuple((q * k) % m for k in bundle.psi_plus)
    twisted_minus = tuple((q_inv * k) % m for k in bundle.psi_minus)
    return replace(
        bundle,
        psi_plus=twisted_plus,
        psi_minus=twisted_minus,
        step_t=bundle.step_t + 1,
    )


def inverse_chiral_frobenius_twist(bundle: ChiralOscillatorBundle) -> ChiralOscillatorBundle:
    """Undo one twist without changing step_t accounting of the forward map."""
    m = bundle.modulus_m
    q = bundle.frobenius_q % m
    q_inv = pow(q, -1, m)
    plus = tuple((q_inv * k) % m for k in bundle.psi_plus)
    minus = tuple((q * k) % m for k in bundle.psi_minus)
    return replace(bundle, psi_plus=plus, psi_minus=minus, step_t=max(0, bundle.step_t - 1))


@dataclass(frozen=True)
class ShtukaLegGraft:
    leg_index: int
    delta_phase: int
    source_slice_id: str
    is_active_plus: bool = True
    is_active_minus: bool = True


class ChiralAnomalyError(ValueError):
    """Raised when a proposed graft unbalances chiral kernel support."""


def verify_anomaly_cancellation(grafts: Sequence[ShtukaLegGraft], rank_n: int) -> None:
    ker_diff = 0
    seen_indices: set[int] = set()
    for g in grafts:
        if not (0 <= g.leg_index < rank_n):
            raise IndexError(f"Leg index {g.leg_index} out of bounds for rank n={rank_n}.")
        if g.leg_index in seen_indices:
            raise ValueError(f"Duplicate leg index {g.leg_index} in active leg set.")
        seen_indices.add(g.leg_index)
        dim_ker_plus = (rank_n - 1) if g.is_active_plus else rank_n
        dim_ker_minus = (rank_n - 1) if g.is_active_minus else rank_n
        ker_diff += dim_ker_plus - dim_ker_minus
    if ker_diff != 0:
        raise ChiralAnomalyError(
            f"Chiral anomaly cancellation violated: sum(dim ker K+ - dim ker K-) = {ker_diff} != 0."
        )


def select_gate_legs_from_slices(
    slices: Sequence[SemanticSlice],
    rank_n: int,
    modulus_m: int,
) -> tuple[ShtukaLegGraft, ...]:
    if rank_n <= 0:
        return ()

    grafts_by_idx: dict[int, ShtukaLegGraft] = {}
    for slc in slices:
        if slc.status not in (HopStatus.ACCEPTED, HopStatus.CONFLICT):
            continue
        if slc.status == HopStatus.ACCEPTED and (not slc.verified or slc.is_vacuous):
            continue

        sector = waist_36_sector(slc.theta, slc.band_k)
        leg_idx = (sector + slc.band_k) % rank_n

        if slc.status == HopStatus.CONFLICT:
            delta = (modulus_m // 2) % modulus_m
        else:
            delta = int(round(slc.phi_weight * slc.confidence * (modulus_m // 4))) % modulus_m

        if leg_idx in grafts_by_idx:
            prev = grafts_by_idx[leg_idx]
            combined_delta = (prev.delta_phase + delta) % modulus_m
            grafts_by_idx[leg_idx] = replace(
                prev,
                delta_phase=combined_delta,
                source_slice_id=f"{prev.source_slice_id}+{slc.slice_id}",
            )
        else:
            grafts_by_idx[leg_idx] = ShtukaLegGraft(
                leg_index=leg_idx,
                delta_phase=delta,
                source_slice_id=slc.slice_id,
                is_active_plus=True,
                is_active_minus=True,
            )

    return tuple(grafts_by_idx.values())


@dataclass(frozen=True)
class ChiralReadout:
    updated_bundle: ChiralOscillatorBundle
    phase_velocities: tuple[int, ...]
    order_param_R: float
    mean_phase_psi: float
    active_legs: tuple[int, ...]
    emitted_slice: SemanticSlice


class ChiralShtukaGraftingModule:
    """Twist, graft with conjugate shifts, then emit a PHASE slice."""

    def __init__(
        self,
        *,
        band_k: int = 1,
        phi_frame: int = 5,
        leg_selector: Callable[
            [Sequence[SemanticSlice], int, int], Sequence[ShtukaLegGraft]
        ] = select_gate_legs_from_slices,
    ):
        self.band_k = band_k
        self.phi_frame = phi_frame
        self.leg_selector = leg_selector

    def step(
        self,
        bundle: ChiralOscillatorBundle,
        residual_slices: Sequence[SemanticSlice],
        *,
        as_of: Optional[str] = None,
    ) -> ChiralReadout:
        m = bundle.modulus_m
        n = bundle.rank_n

        twisted = chiral_frobenius_twist(bundle)
        next_plus = list(twisted.psi_plus)
        next_minus = list(twisted.psi_minus)

        grafts = tuple(self.leg_selector(residual_slices, n, m))
        verify_anomaly_cancellation(grafts, n)

        active_indices: list[int] = []
        charge_before_graft = (
            sum(twisted.psi_plus) + sum(twisted.psi_minus)
        ) % m
        for g in grafts:
            if g.is_active_plus:
                next_plus[g.leg_index] = (next_plus[g.leg_index] + g.delta_phase) % m
            if g.is_active_minus:
                next_minus[g.leg_index] = (next_minus[g.leg_index] - g.delta_phase) % m
            active_indices.append(g.leg_index)

        updated = replace(
            twisted,
            psi_plus=tuple(next_plus),
            psi_minus=tuple(next_minus),
        )
        charge_after_graft = updated.net_chiral_charge
        if grafts and charge_after_graft != charge_before_graft:
            raise ChiralAnomalyError(
                "Conjugate graft shifts failed to conserve chiral charge after the twist."
            )

        velocities = tuple((p - q) % m for p, q in zip(updated.psi_plus, updated.psi_minus))
        two_pi = 2.0 * math.pi
        if n > 0:
            phasors = [cmath.exp(1j * ((v / m) * two_pi)) for v in velocities]
            mean_vec = sum(phasors) / n
            R = min(1.0, abs(mean_vec))
            psi = cmath.phase(mean_vec)
        else:
            R = 0.0
            psi = 0.0

        has_conflict = any(s.status == HopStatus.CONFLICT for s in residual_slices)
        verified_inputs = [
            s for s in residual_slices
            if s.verified and not s.is_vacuous and s.status == HopStatus.ACCEPTED
        ]
        is_verified = (not has_conflict) and (len(verified_inputs) > 0)
        merged_refs = tuple(
            dict.fromkeys(ref for s in verified_inputs for ref in s.evidence_refs)
        )

        sector = waist_36_sector(psi % two_pi, self.band_k)
        slc = SemanticSlice(
            slice_id=f"shtuka:t{updated.step_t}:b{self.band_k}:sec{sector}",
            axis=AxisType.PHASE,
            subject="chiral_shtuka_module",
            relation="chiral_frobenius_graft",
            obj=f"R={R:.4f},legs={len(active_indices)}",
            span=(0, n),
            level_path=(updated.step_t,),
            phi_frame=self.phi_frame,
            phi_weight=phi_address(self.phi_frame),
            band_k=self.band_k,
            omega_k=weyl_carrier_freq(self.band_k),
            theta=psi,
            order_param_R=R,
            residual_energy=max(0.0, 1.0 - R),
            evidence_refs=merged_refs,
            confidence=R if is_verified else 0.0,
            risk_class=(
                RiskClass.CONFLICT_SURFACE if has_conflict
                else (RiskClass.LOW if is_verified else RiskClass.GUARDED)
            ),
            status=(
                HopStatus.CONFLICT if has_conflict
                else (HopStatus.ACCEPTED if is_verified else HopStatus.ABSTAINED)
            ),
            as_of=as_of,
            verified=is_verified,
            is_vacuous=False,
        )
        return ChiralReadout(
            updated_bundle=updated,
            phase_velocities=velocities,
            order_param_R=R,
            mean_phase_psi=psi,
            active_legs=tuple(sorted(active_indices)),
            emitted_slice=slc,
        )
