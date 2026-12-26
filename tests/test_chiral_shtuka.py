"""Acceptance tests for the pure-Python Chiral Shtuka algebraic core."""
from __future__ import annotations

import math
import random

import pytest

from resileos.substrate.chiral_shtuka import (
    MERSENNE_31,
    PHI_64,
    ChiralAnomalyError,
    ChiralStateBundle,
    chiral_frobenius_twist,
    derive_frobenius_q,
    graft_at_legs,
)


def _random_state(rng: random.Random, n: int) -> ChiralStateBundle:
    plus = [rng.randrange(1, MERSENNE_31) for _ in range(n)]
    minus = [rng.randrange(1, MERSENNE_31) for _ in range(n)]
    return ChiralStateBundle(psi_plus=plus, psi_minus=minus)


def test_field_constants():
    assert MERSENNE_31 == 0x7FFFFFFF
    assert PHI_64 == 0x9E3779B97F4A7C15


def test_derive_frobenius_q_is_deterministic_and_coprime():
    q1, inv1 = derive_frobenius_q(7)
    q2, inv2 = derive_frobenius_q(7)
    assert (q1, inv1) == (q2, inv2)
    assert 2 <= q1 <= MERSENNE_31 - 2
    assert math.gcd(q1, MERSENNE_31 - 1) == 1
    assert (q1 * inv1) % (MERSENNE_31 - 1) == 1
    q0 = ((7 * PHI_64) % (MERSENNE_31 - 2)) + 2
    q = q0
    while math.gcd(q, MERSENNE_31 - 1) != 1:
        q += 1
        if q > MERSENNE_31 - 2:
            q = 2
    assert q1 == q


def test_bundle_rejects_mismatch_and_empty():
    with pytest.raises(ValueError):
        ChiralStateBundle(psi_plus=[1, 2], psi_minus=[1])
    with pytest.raises(ValueError):
        ChiralStateBundle(psi_plus=[], psi_minus=[])


def test_zero_maps_to_multiplicative_identity():
    state = ChiralStateBundle(psi_plus=[0, MERSENNE_31, -MERSENNE_31], psi_minus=[0, 5, 9])
    assert state.psi_plus == [1, 1, 1]
    assert all(1 <= x <= MERSENNE_31 - 1 for x in state.psi_plus + state.psi_minus)


def test_pack_from_floats_even_odd_and_odd_length_pad():
    even = ChiralStateBundle.pack_from_floats([0.5, -1.25, 2.0, 3.5])
    assert even.n == 2
    scale = 1_000_000
    expected_plus = [
        ((int(round(0.5 * scale)) % (MERSENNE_31 - 1)) + 1),
        ((int(round(2.0 * scale)) % (MERSENNE_31 - 1)) + 1),
    ]
    expected_minus = [
        ((int(round(-1.25 * scale)) % (MERSENNE_31 - 1)) + 1),
        ((int(round(3.5 * scale)) % (MERSENNE_31 - 1)) + 1),
    ]
    assert even.psi_plus == expected_plus
    assert even.psi_minus == expected_minus

    odd = ChiralStateBundle.pack_from_floats([1.0, 2.0, 3.0])
    assert odd.n == 2
    assert odd.psi_minus[-1] == 1


def test_readout_interference():
    state = ChiralStateBundle(psi_plus=[10, 3], psi_minus=[4, 8])
    assert state.readout_interference() == [(10 - 4) % MERSENNE_31, (3 - 8) % MERSENNE_31]


def test_frobenius_twist_roundtrip_across_randomized_states():
    rng = random.Random(20261226)
    q, q_inv = derive_frobenius_q(11)
    for _ in range(10_000):
        n = rng.randint(1, 6)
        state = _random_state(rng, n)
        restored = chiral_frobenius_twist(
            chiral_frobenius_twist(state, q, q_inv),
            q_inv,
            q,
        )
        assert restored == state


def test_twist_rejects_non_coprime_q():
    state = ChiralStateBundle(psi_plus=[3], psi_minus=[5])
    with pytest.raises(ValueError):
        chiral_frobenius_twist(state, 2)


def test_anomaly_error_on_unbalanced_orders():
    state = ChiralStateBundle(psi_plus=[5, 7], psi_minus=[11, 13])
    twisted = chiral_frobenius_twist(state, derive_frobenius_q(1)[0])
    with pytest.raises(ChiralAnomalyError, match="Unbalanced chiral leg orders"):
        graft_at_legs(
            twisted,
            active_legs=[0],
            residual_r=[3],
            d_plus=[1],
            d_minus=[1],
            uniformizer_u=3,
        )
    with pytest.raises(ChiralAnomalyError):
        graft_at_legs(
            twisted,
            active_legs=[0, 1],
            residual_r=[2, 4],
            d_plus=[1, 2],
            d_minus=[-1, 0],
            uniformizer_u=3,
        )


def test_unmodified_channels_match_pure_frobenius():
    rng = random.Random(99)
    q, _ = derive_frobenius_q(3)
    state = _random_state(rng, 6)
    twisted = chiral_frobenius_twist(state, q)
    active = [1, 4]
    grafted = graft_at_legs(
        twisted,
        active_legs=active,
        residual_r=[9, 8],
        d_plus=[2, -1],
        d_minus=[-2, 1],
        uniformizer_u=5,
    )
    for j in range(state.n):
        if j not in active:
            assert grafted.psi_plus[j] == twisted.psi_plus[j]
            assert grafted.psi_minus[j] == twisted.psi_minus[j]
    assert grafted.psi_plus[1] != twisted.psi_plus[1] or grafted.psi_minus[1] != twisted.psi_minus[1]


def test_graft_accepts_full_channel_residual_vector():
    q, _ = derive_frobenius_q(4)
    state = ChiralStateBundle(psi_plus=[5, 7, 9], psi_minus=[11, 13, 15])
    twisted = chiral_frobenius_twist(state, q)
    residual = [0, 0, 0]
    residual[1] = 21
    grafted = graft_at_legs(
        twisted,
        active_legs=[1],
        residual_r=residual,
        d_plus=[1],
        d_minus=[-1],
        uniformizer_u=3,
    )
    assert grafted.psi_plus[0] == twisted.psi_plus[0]
    assert grafted.psi_plus[2] == twisted.psi_plus[2]


def test_uniformizer_zero_rejected():
    twisted = ChiralStateBundle(psi_plus=[5], psi_minus=[7])
    with pytest.raises(ValueError):
        graft_at_legs(twisted, [0], [3], [1], [-1], uniformizer_u=0)
    with pytest.raises(ValueError):
        graft_at_legs(twisted, [0], [3], [1], [-1], uniformizer_u=MERSENNE_31)
