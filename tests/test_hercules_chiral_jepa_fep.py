"""Acceptance tests for Hercules Chiral JEPA predictor and FEP head."""
from __future__ import annotations

import random

import pytest

from resileos.harness.packet import ControlPacket
from resileos.kin.demigods import Hercules, make_hercules
from resileos.kin.demigods.hercules import (
    ChiralJEPAPredictor,
    FEPReductionHead,
    modular_abs_diff,
)
from resileos.kin.demigods.hierarchy import DemigodHierarchyError
from resileos.kin.wiring import get_hercules
from resileos.substrate.chiral_shtuka import (
    MERSENNE_31,
    ChiralStateBundle,
    chiral_frobenius_twist,
    derive_frobenius_q,
)


def _seed_state(n: int = 8) -> ChiralStateBundle:
    plus = [((i * 17) % (MERSENNE_31 - 1)) + 1 for i in range(n)]
    minus = [((i * 31 + 5) % (MERSENNE_31 - 1)) + 1 for i in range(n)]
    return ChiralStateBundle(psi_plus=plus, psi_minus=minus)


def test_modular_abs_diff_symmetric_range():
    assert modular_abs_diff(0) == 0
    assert modular_abs_diff(1) == 1
    assert modular_abs_diff(MERSENNE_31 - 1) == 1
    assert modular_abs_diff((MERSENNE_31 - 1) // 2) == (MERSENNE_31 - 1) // 2


def test_non_collapse_rollout_keeps_fp_star():
    rng = random.Random(7)
    predictor = ChiralJEPAPredictor()
    q, _ = derive_frobenius_q(5)
    state = _seed_state(8)
    u = 5
    for step in range(1_000):
        n_legs = rng.randint(0, 3)
        legs = rng.sample(range(state.n), n_legs)
        action_z = {
            leg: (rng.randint(-3, 3), rng.randint(-50, 50))
            for leg in legs
        }
        state = predictor.predict_latent(state, action_z, q, u)
        assert all(x != 0 for x in state.psi_plus)
        assert all(y != 0 for y in state.psi_minus)
        assert all(1 <= x < MERSENNE_31 for x in state.psi_plus)
        assert all(1 <= y < MERSENNE_31 for y in state.psi_minus)
        if step % 200 == 0:
            energy = predictor.compute_jepa_energy(state, state, q)
            assert energy >= 0


def test_zero_surprise_bypass():
    q, _ = derive_frobenius_q(2)
    state = _seed_state(6)
    twisted = chiral_frobenius_twist(state, q)
    observation = twisted.readout_interference()
    head = FEPReductionHead(
        fep_surprise_threshold=0,
        hdrift_escalation_cap=10**12,
        max_active_legs=6,
    )
    result = head.step_active_inference(state, observation, q, uniformizer_u=3)
    assert result.active_legs == []
    assert result.free_energy == 0
    assert result.escalate_hdrift is False
    assert result.control_packet is None
    assert result.next_state == twisted


def test_hdrift_escalation_on_free_energy_cap():
    q, _ = derive_frobenius_q(2)
    state = _seed_state(4)
    twisted = chiral_frobenius_twist(state, q)
    observation = [(v + 50_000) % MERSENNE_31 for v in twisted.readout_interference()]
    head = FEPReductionHead(
        fep_surprise_threshold=0,
        hdrift_escalation_cap=10,
        max_active_legs=None,
    )
    result = head.step_active_inference(state, observation, q, uniformizer_u=3)
    assert result.escalate_hdrift is True
    assert result.free_energy > head.hdrift_escalation_cap
    assert isinstance(result.control_packet, ControlPacket)
    assert result.control_packet.state["escalate_hdrift"] is True
    assert result.control_packet.state["signal"] == "hdrift_escalation"
    assert result.next_state == state


def test_hdrift_escalation_on_max_active_legs():
    q, _ = derive_frobenius_q(2)
    state = _seed_state(5)
    twisted = chiral_frobenius_twist(state, q)
    observation = [(v + 9) % MERSENNE_31 for v in twisted.readout_interference()]
    head = FEPReductionHead(
        fep_surprise_threshold=0,
        hdrift_escalation_cap=10**12,
        max_active_legs=1,
    )
    result = head.step_active_inference(state, observation, q, uniformizer_u=3)
    assert len(result.active_legs) > 1
    assert result.escalate_hdrift is True
    assert isinstance(result.control_packet, ControlPacket)
    assert result.control_packet.risk_class == "ask"


def test_hercules_demigod_wiring_and_facade():
    hercules = make_hercules(spiral_step=3)
    assert isinstance(hercules, Hercules)
    wired = get_hercules()
    assert isinstance(wired, Hercules)
    state = _seed_state(4)
    predicted = hercules.predict_latent(state, {1: (1, 4)})
    assert predicted.n == 4
    energy = hercules.compute_jepa_energy(state, predicted)
    assert isinstance(energy, int)
    twisted = chiral_frobenius_twist(state, hercules.q)
    result = hercules.step_active_inference(state, twisted.readout_interference())
    assert result.escalate_hdrift is False

    with pytest.raises(DemigodHierarchyError, match="cannot call learn"):
        hercules.refuse_learn()
