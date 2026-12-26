"""Hercules — Chiral JEPA predictor and FEP reduction head.

Hercules grips the twin snakes, mirroring the chiral pair ψ+ ⊕ ψ−.
Context latent is ``state.psi_plus``; the target latent dual is
``state.psi_minus``. There is no EMA shadow network, no decoder, and
no VICReg loss.

This demigod serves; it does not rule. It never calls learn, never
writes scars, and never writes Titanos.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from resileos.harness.packet import ControlPacket
from resileos.substrate.chiral_shtuka import (
    MERSENNE_31,
    ChiralStateBundle,
    chiral_frobenius_twist,
    derive_frobenius_q,
    graft_at_legs,
)

_GROUP_ORDER = MERSENNE_31 - 1


def modular_abs_diff(x: int, p: int = MERSENNE_31) -> int:
    """Symmetric modular distance of ``x`` from 0, in ``[0, (p-1)//2]``."""
    residue = int(x) % int(p)
    return min(residue, int(p) - residue)


def _action_payload(action_val: int) -> int:
    """Map an action integer into F_p^× as ``(action_val % (p-1)) + 1``."""
    return (int(action_val) % _GROUP_ORDER) + 1


class ChiralJEPAPredictor:
    """Predict the target dual from the context latent by twist and graft."""

    def predict_latent(
        self,
        state: ChiralStateBundle,
        action_z: dict[int, tuple[int, int]],
        q: int,
        uniformizer_u: int,
    ) -> ChiralStateBundle:
        """Advance one JEPA step.

        Each ``action_z`` entry ``leg_idx: (k_order, action_val)`` activates
        leg ``i`` with balanced conjugate orders ``d_plus = +k_order``,
        ``d_minus = -k_order`` and payload
        ``z_i = (action_val % (p-1)) + 1``. An empty action returns the
        pure Frobenius twist.
        """
        twisted = chiral_frobenius_twist(state, q)
        if not action_z:
            return twisted
        active_legs: list[int] = []
        d_plus: list[int] = []
        d_minus: list[int] = []
        residual: list[int] = []
        for leg_idx, (k_order, action_val) in action_z.items():
            k = int(k_order)
            active_legs.append(int(leg_idx))
            d_plus.append(k)
            d_minus.append(-k)
            residual.append(_action_payload(action_val))
        return graft_at_legs(
            twisted,
            active_legs,
            residual,
            d_plus,
            d_minus,
            uniformizer_u,
        )

    def compute_jepa_energy(
        self,
        state: ChiralStateBundle,
        predicted: ChiralStateBundle,
        q: int,
    ) -> int:
        """Energy between twisted context and the predicted target dual."""
        return sum(
            modular_abs_diff(pow(xp, int(q), MERSENNE_31) - ym, MERSENNE_31)
            for xp, ym in zip(state.psi_plus, predicted.psi_minus)
        )


@dataclass
class FEPInferenceResult:
    """One active-inference step: next state, free energy, and escalation."""

    next_state: ChiralStateBundle
    free_energy: int
    active_legs: list[int]
    escalate_hdrift: bool
    control_packet: ControlPacket | None


class FEPReductionHead:
    """Surprise gate that grafts only the channels whose prediction missed."""

    def __init__(
        self,
        fep_surprise_threshold: int,
        hdrift_escalation_cap: int,
        max_active_legs: int | None = None,
    ) -> None:
        self.fep_surprise_threshold = int(fep_surprise_threshold)
        self.hdrift_escalation_cap = int(hdrift_escalation_cap)
        self.max_active_legs = None if max_active_legs is None else int(max_active_legs)

    def step_active_inference(
        self,
        state: ChiralStateBundle,
        observation_r: Sequence[int],
        q: int,
        uniformizer_u: int,
    ) -> FEPInferenceResult:
        """Twist, measure surprise, then graft or escalate to HDRIFT."""
        if len(observation_r) != state.n:
            raise ValueError("observation_r must have length n")
        twisted = chiral_frobenius_twist(state, q)
        pred_readout = twisted.readout_interference()
        eps = [
            modular_abs_diff(int(obs) - int(pred), MERSENNE_31)
            for obs, pred in zip(observation_r, pred_readout)
        ]
        active_legs = [
            j for j, e in enumerate(eps) if e > self.fep_surprise_threshold
        ]
        free_energy = sum(eps[i] for i in active_legs)
        too_many_legs = (
            self.max_active_legs is not None
            and len(active_legs) > self.max_active_legs
        )
        if free_energy > self.hdrift_escalation_cap or too_many_legs:
            packet = _escalation_packet(
                free_energy=free_energy,
                active_legs=active_legs,
                cap=self.hdrift_escalation_cap,
                max_active_legs=self.max_active_legs,
            )
            return FEPInferenceResult(
                next_state=state,
                free_energy=free_energy,
                active_legs=active_legs,
                escalate_hdrift=True,
                control_packet=packet,
            )
        if not active_legs:
            return FEPInferenceResult(
                next_state=twisted,
                free_energy=free_energy,
                active_legs=active_legs,
                escalate_hdrift=False,
                control_packet=None,
            )
        d_plus = [1] * len(active_legs)
        d_minus = [-1] * len(active_legs)
        next_state = graft_at_legs(
            twisted,
            active_legs,
            observation_r,
            d_plus,
            d_minus,
            uniformizer_u,
        )
        return FEPInferenceResult(
            next_state=next_state,
            free_energy=free_energy,
            active_legs=active_legs,
            escalate_hdrift=False,
            control_packet=None,
        )


def _escalation_packet(
    *,
    free_energy: int,
    active_legs: list[int],
    cap: int,
    max_active_legs: int | None,
) -> ControlPacket:
    """Structured HDRIFT escalation. Bounded fields only; no scar writes."""
    packet = ControlPacket(id="hercules-hdrift")
    packet.risk_class = "ask"
    packet.verified = False
    packet.confidence = 0.0
    packet.state = {
        "source": "hercules",
        "signal": "hdrift_escalation",
        "escalate_hdrift": True,
        "free_energy": int(free_energy),
        "hdrift_escalation_cap": int(cap),
        "active_legs": list(active_legs),
        "n_active_legs": len(active_legs),
        "max_active_legs": max_active_legs,
    }
    packet.evidence = [
        {
            "source": "hercules-fep",
            "result": {
                "free_energy": int(free_energy),
                "n_active_legs": len(active_legs),
            },
        }
    ]
    packet.append(
        {
            "event": "hdrift_escalation",
            "source": "hercules",
            "free_energy": int(free_energy),
            "n_active_legs": len(active_legs),
        }
    )
    return packet


class Hercules:
    """Demigod facade over the chiral JEPA predictor and FEP head."""

    name = "hercules"

    def __init__(
        self,
        fep_surprise_threshold: int = 0,
        hdrift_escalation_cap: int = 1_000_000,
        max_active_legs: int | None = None,
        spiral_step: int = 1,
    ) -> None:
        self.predictor = ChiralJEPAPredictor()
        self.fep = FEPReductionHead(
            fep_surprise_threshold=fep_surprise_threshold,
            hdrift_escalation_cap=hdrift_escalation_cap,
            max_active_legs=max_active_legs,
        )
        self.spiral_step = int(spiral_step)
        self.q, self.q_inv = derive_frobenius_q(self.spiral_step)

    def predict_latent(
        self,
        state: ChiralStateBundle,
        action_z: dict[int, tuple[int, int]],
        q: int | None = None,
        uniformizer_u: int = 3,
    ) -> ChiralStateBundle:
        return self.predictor.predict_latent(
            state,
            action_z,
            self.q if q is None else int(q),
            uniformizer_u,
        )

    def compute_jepa_energy(
        self,
        state: ChiralStateBundle,
        predicted: ChiralStateBundle,
        q: int | None = None,
    ) -> int:
        return self.predictor.compute_jepa_energy(
            state,
            predicted,
            self.q if q is None else int(q),
        )

    def step_active_inference(
        self,
        state: ChiralStateBundle,
        observation_r: Sequence[int],
        q: int | None = None,
        uniformizer_u: int = 3,
    ) -> FEPInferenceResult:
        return self.fep.step_active_inference(
            state,
            observation_r,
            self.q if q is None else int(q),
            uniformizer_u,
        )

    def refuse_learn(self, *_args: Any, **_kwargs: Any) -> None:
        """Hercules cannot call learn."""
        from resileos.kin.demigods.hierarchy import refuse_learn

        refuse_learn()


def make_hercules(
    fep_surprise_threshold: int = 0,
    hdrift_escalation_cap: int = 1_000_000,
    max_active_legs: int | None = None,
    spiral_step: int = 1,
) -> Hercules:
    """Factory matching the other Kin constructors."""
    return Hercules(
        fep_surprise_threshold=fep_surprise_threshold,
        hdrift_escalation_cap=hdrift_escalation_cap,
        max_active_legs=max_active_legs,
        spiral_step=spiral_step,
    )
