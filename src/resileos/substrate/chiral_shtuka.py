"""Pure-Python Chiral Shtuka algebra over the Mersenne field F_p.

This module is the Instance A algebraic core: a coprime Frobenius
generator, a chiral state bundle in (F_p^×)^n, a zero-FLOP Frobenius
twist, and sparse gate-leg grafting with anomaly cancellation.

All arithmetic is integer modular arithmetic. There is no dense matrix
product, no floating-point kernel, and no third-party dependency.
Nothing here calls learn, writes scars, or touches Titanos.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

# p = 2^31 - 1, a Mersenne prime. Multiplicative group order is p - 1.
MERSENNE_31 = 0x7FFFFFFF
# 64-bit golden-ratio Weyl constant used to seed the Frobenius generator.
PHI_64 = 0x9E3779B97F4A7C15

_GROUP_ORDER = MERSENNE_31 - 1
_Q_MIN = 2
_Q_MAX = MERSENNE_31 - 2
_Q_SPAN = _Q_MAX - _Q_MIN + 1


class ChiralAnomalyError(ValueError):
    """Raised when a proposed graft unbalances chiral leg orders."""


def _as_fp_star(value: int) -> int:
    """Reduce ``value`` into F_p^×: residue in [1, p-1], with 0 mapped to 1."""
    residue = int(value) % MERSENNE_31
    return 1 if residue == 0 else residue


def _wrap_q(q: int) -> int:
    """Wrap an integer into the closed Frobenius window [2, p-2]."""
    return _Q_MIN + ((int(q) - _Q_MIN) % _Q_SPAN)


def derive_frobenius_q(spiral_step: int) -> tuple[int, int]:
    """Return a coprime Frobenius generator ``(q, q_inv)`` for ``spiral_step``.

    ``q0 = ((spiral_step * PHI_64) % (p - 2)) + 2``. The candidate then
    walks upward, wrapping in ``[2, p-2]``, until ``gcd(q, p-1) == 1``.
    ``q_inv`` is the modular inverse of ``q`` modulo ``p-1``, so the maps
    ``x |-> x^q`` and ``x |-> x^{q_inv}`` are exact mutual inverses on
    F_p^×.
    """
    q = ((int(spiral_step) * PHI_64) % (MERSENNE_31 - 2)) + 2
    start = q
    while math.gcd(q, _GROUP_ORDER) != 1:
        q = _wrap_q(q + 1)
        if q == start:
            raise RuntimeError("no coprime Frobenius generator in [2, p-2]")
    q_inv = pow(q, -1, _GROUP_ORDER)
    return q, q_inv


def _normalize_channel(values: Sequence[int], *, name: str) -> list[int]:
    if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
        raise ValueError(f"{name} must be a sequence of integers")
    return [_as_fp_star(v) for v in values]


@dataclass
class ChiralStateBundle:
    """Chiral pair ``ψ+ ⊕ ψ−`` with both channels in (F_p^×)^n."""

    psi_plus: list[int]
    psi_minus: list[int]

    def __post_init__(self) -> None:
        plus = _normalize_channel(self.psi_plus, name="psi_plus")
        minus = _normalize_channel(self.psi_minus, name="psi_minus")
        if len(plus) != len(minus):
            raise ValueError("psi_plus and psi_minus must have equal length n")
        if len(plus) == 0:
            raise ValueError("ChiralStateBundle requires n >= 1")
        self.psi_plus = plus
        self.psi_minus = minus

    @property
    def n(self) -> int:
        return len(self.psi_plus)

    @classmethod
    def pack_from_floats(
        cls,
        vec: Sequence[float],
        scale: int = 1_000_000,
    ) -> ChiralStateBundle:
        """Pack a real vector into a chiral bundle.

        Even indices ``2j`` land in ``psi_plus`` and odd indices ``2j+1``
        land in ``psi_minus`` via
        ``((int(round(v * scale)) % (p - 1)) + 1)``. An odd-length vector
        pads the trailing minus slot with the multiplicative identity 1.
        """
        if not isinstance(vec, Sequence) or isinstance(vec, (str, bytes)):
            raise ValueError("vec must be a sequence of floats")
        if len(vec) == 0:
            raise ValueError("pack_from_floats requires a non-empty vector")
        packed = [((int(round(float(v) * int(scale))) % _GROUP_ORDER) + 1) for v in vec]
        plus: list[int] = []
        minus: list[int] = []
        for index, value in enumerate(packed):
            if index % 2 == 0:
                plus.append(value)
            else:
                minus.append(value)
        if len(plus) > len(minus):
            minus.append(1)
        return cls(psi_plus=plus, psi_minus=minus)

    def readout_interference(self) -> list[int]:
        """Return the channel-wise interference ``(ψ+_i - ψ−_i) mod p``."""
        return [(a - b) % MERSENNE_31 for a, b in zip(self.psi_plus, self.psi_minus)]


def chiral_frobenius_twist(
    state: ChiralStateBundle,
    q: int,
    q_inv: int | None = None,
) -> ChiralStateBundle:
    """Apply the chiral Frobenius twist ``Φ_q ⊕ Φ_q^{-1}``.

    ``ψ+_i ← (ψ+_i)^q mod p`` and ``ψ−_i ← (ψ−_i)^{q_inv} mod p``.
    The cost is O(n) modular exponentiations.
    """
    q = int(q)
    if math.gcd(q, _GROUP_ORDER) != 1:
        raise ValueError(f"q={q} must be coprime to {_GROUP_ORDER}")
    if q_inv is None:
        q_inv = pow(q, -1, _GROUP_ORDER)
    else:
        q_inv = int(q_inv)
        if (q * q_inv) % _GROUP_ORDER != 1:
            raise ValueError("q_inv is not the modular inverse of q modulo p-1")
    next_plus = [pow(x, q, MERSENNE_31) for x in state.psi_plus]
    next_minus = [pow(y, q_inv, MERSENNE_31) for y in state.psi_minus]
    return ChiralStateBundle(psi_plus=next_plus, psi_minus=next_minus)


def _residual_at(
    residual_r: Sequence[int],
    active_legs: Sequence[int],
    n: int,
    m: int,
    i: int,
) -> int:
    """Resolve residual R for active-leg slot ``m`` at channel ``i``.

    ``residual_r`` may be indexed by leg position (``len == len(active_legs)``)
    or as a full channel vector (``len == n``). When both lengths match,
    the full channel vector is used so ``residual_r[i]`` is unambiguous.
    """
    if len(residual_r) == n:
        return int(residual_r[i])
    if len(residual_r) == len(active_legs):
        return int(residual_r[m])
    raise ValueError(
        "residual_r must have length n (full channel vector) or "
        "len(active_legs) (indexed by leg position)"
    )


def graft_at_legs(
    twisted: ChiralStateBundle,
    active_legs: Sequence[int],
    residual_r: Sequence[int],
    d_plus: Sequence[int],
    d_minus: Sequence[int],
    uniformizer_u: int,
) -> ChiralStateBundle:
    """Graft sparse gate legs onto an already-twisted chiral bundle.

    ``residual_r`` is accepted either as a full channel vector of length
    ``n`` or as a vector indexed by leg position of length
    ``len(active_legs)``. Channels outside ``active_legs`` stay bit-for-bit
    identical to ``twisted``.

    Anomaly cancellation requires the conjugate orders to cancel:
    ``sum(d_plus[m] + d_minus[m]) == 0``. Signed orders such as
    ``d_plus = +k``, ``d_minus = -k`` therefore pass, while an unbalanced
    pair raises ``ChiralAnomalyError``.
    """
    n = twisted.n
    if not (len(active_legs) == len(d_plus) == len(d_minus)):
        raise ValueError("active_legs, d_plus, and d_minus must have equal length")
    if len(residual_r) not in (n, len(active_legs)):
        raise ValueError(
            "residual_r must have length n (full channel vector) or "
            "len(active_legs) (indexed by leg position)"
        )

    legs = [int(i) for i in active_legs]
    seen: set[int] = set()
    for i in legs:
        if not (0 <= i < n):
            raise ValueError(f"leg index {i} out of range for n={n}")
        if i in seen:
            raise ValueError(f"duplicate leg index {i}")
        seen.add(i)

    if int(uniformizer_u) % MERSENNE_31 == 0:
        raise ValueError("uniformizer_u must be nonzero in F_p")
    u = _as_fp_star(uniformizer_u)

    # Conjugate cancellation: d_plus and d_minus are signed orders.
    if sum(int(dp) + int(dm) for dp, dm in zip(d_plus, d_minus)) != 0:
        raise ChiralAnomalyError(
            "Unbalanced chiral leg orders violate anomaly cancellation"
        )

    next_plus = list(twisted.psi_plus)
    next_minus = list(twisted.psi_minus)
    for m, i in enumerate(legs):
        residual = _residual_at(residual_r, legs, n, m, i) % MERSENNE_31
        residual = 1 if residual == 0 else residual
        residual_inv = pow(residual, -1, MERSENNE_31)
        u_plus = pow(u, int(d_plus[m]), MERSENNE_31)
        u_minus = pow(u, int(d_minus[m]), MERSENNE_31)
        next_plus[i] = (twisted.psi_plus[i] * u_plus * residual) % MERSENNE_31
        next_minus[i] = (twisted.psi_minus[i] * u_minus * residual_inv) % MERSENNE_31
        next_plus[i] = _as_fp_star(next_plus[i])
        next_minus[i] = _as_fp_star(next_minus[i])
    return ChiralStateBundle(psi_plus=next_plus, psi_minus=next_minus)


# Locked feat nesting on the waist of 36. Frame 5 is orientation only
# and is not a feat layer. ``frame_weight`` ranks these layers; it is
# never a visual gain. Residual energy is floored at ε = 1/64.
NESTED_FEAT_FRAMES: tuple[int, int, int] = (12, 9, 3)
FEAT_NESTING = "12 ⊂ 9 ⊂ 3"


def conjugate_pair(order: int) -> tuple[int, int]:
    """Return the balanced encode/decode orders ``(+k, -k)``."""
    k = int(order)
    return k, -k


def conjugate_balance_sum(
    d_plus: Sequence[int],
    d_minus: Sequence[int],
) -> int:
    """Return ``sum(d_plus + d_minus)``. Anomaly cancellation requires 0."""
    if len(d_plus) != len(d_minus):
        raise ValueError("d_plus and d_minus must have equal length")
    return sum(int(dp) + int(dm) for dp, dm in zip(d_plus, d_minus))


def require_conjugate_balance(
    d_plus: Sequence[int],
    d_minus: Sequence[int],
) -> None:
    """Raise ``ChiralAnomalyError`` unless conjugate orders cancel."""
    if conjugate_balance_sum(d_plus, d_minus) != 0:
        raise ChiralAnomalyError(
            "Unbalanced chiral leg orders violate anomaly cancellation"
        )


def feat_frame_for_cycle(cycle: int) -> int:
    """Map a helical cycle onto the locked nesting ``12 ⊂ 9 ⊂ 3``.

    Cycles 0..4 sit on frame 12 (detail labors), 5..8 on frame 9, and
    9+ on frame 3 (region container). The 5-frame is orientation only.
    """
    c = max(0, int(cycle))
    if c <= 4:
        return 12
    if c <= 8:
        return 9
    return 3


def feat_rank_weight(frame: int) -> float:
    """Ranking-only φ address ``φ^{-(frame-3)}``. Never a visual gain."""
    from resileos.ui.cascade_address import CASCADE_FRAMES, frame_weight

    if int(frame) not in CASCADE_FRAMES:
        raise ValueError(f"feat frame must be one of {CASCADE_FRAMES}")
    return float(frame_weight(int(frame)))


def residual_energy_kept(energy: float) -> bool:
    """Whether residual energy clears the debt-quantum floor ε = 1/64.

    This floor applies to residual energy only. It is never compared
    with ``frame_weight``.
    """
    from resileos.ui.cascade_address import keep_packet

    return bool(keep_packet(energy))


def _unique_legs(legs: Sequence[int] | None, n: int, *, fallback: int = 0) -> list[int]:
    if legs is None:
        chosen = list(range(n))
    else:
        chosen = [int(i) for i in legs]
    if not chosen:
        chosen = [int(fallback) % n]
    seen: set[int] = set()
    unique: list[int] = []
    for i in chosen:
        if not (0 <= i < n):
            raise ValueError(f"leg index {i} out of range for n={n}")
        if i in seen:
            continue
        seen.add(i)
        unique.append(i)
    return unique


@dataclass
class HelicalCycleResult:
    """One encode/prefill + derive/decode helical cycle."""

    next_state: ChiralStateBundle
    d_plus: list[int]
    d_minus: list[int]
    encode_legs: list[int]
    decode_legs: list[int]
    frame: int
    cycle: int
    conjugate_sum: int
    rank_weight: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "d_plus": list(self.d_plus),
            "d_minus": list(self.d_minus),
            "encode_legs": list(self.encode_legs),
            "decode_legs": list(self.decode_legs),
            "frame": int(self.frame),
            "cycle": int(self.cycle),
            "conjugate_sum": int(self.conjugate_sum),
            "rank_weight": float(self.rank_weight),
            "nesting": FEAT_NESTING,
        }


def run_helical_cycle(
    state: ChiralStateBundle,
    observation_r: Sequence[int],
    q: int,
    uniformizer_u: int,
    *,
    cycle: int = 1,
    encode_order: int = 1,
    decode_order: int = 1,
    encode_legs: Sequence[int] | None = None,
    decode_legs: Sequence[int] | None = None,
) -> HelicalCycleResult:
    """Advance one helical FEP / Chiral Shtuka cycle.

    Encode/prefill grafts ``d_plus = +k_enc``, ``d_minus = -k_enc``.
    Derive/decode then grafts ``d_plus = +k_dec``, ``d_minus = -k_dec``.
    Each graft, and the concatenated cycle, keeps
    ``sum(d_plus + d_minus) == 0``.
    """
    if len(observation_r) != state.n:
        raise ValueError("observation_r must have length n")
    n = state.n
    enc = _unique_legs(encode_legs, n)
    dec = _unique_legs(decode_legs, n)

    twisted = chiral_frobenius_twist(state, q)
    k_enc = int(encode_order) if int(encode_order) != 0 else 1
    d_plus_enc = [k_enc] * len(enc)
    d_minus_enc = [-k_enc] * len(enc)
    require_conjugate_balance(d_plus_enc, d_minus_enc)
    encoded = graft_at_legs(
        twisted,
        enc,
        observation_r,
        d_plus_enc,
        d_minus_enc,
        uniformizer_u,
    )

    derived = encoded.readout_interference()
    decode_set = set(dec)
    residual_dec = [
        int(observation_r[i]) if i in decode_set else int(derived[i])
        for i in range(n)
    ]
    k_dec = int(decode_order) if int(decode_order) != 0 else 1
    d_plus_dec = [k_dec] * len(dec)
    d_minus_dec = [-k_dec] * len(dec)
    require_conjugate_balance(d_plus_dec, d_minus_dec)
    decoded = graft_at_legs(
        encoded,
        dec,
        residual_dec,
        d_plus_dec,
        d_minus_dec,
        uniformizer_u,
    )
    d_plus = d_plus_enc + d_plus_dec
    d_minus = d_minus_enc + d_minus_dec
    total = conjugate_balance_sum(d_plus, d_minus)
    if total != 0:
        raise ChiralAnomalyError("helical cycle broke conjugate balance")
    frame = feat_frame_for_cycle(cycle)
    return HelicalCycleResult(
        next_state=decoded,
        d_plus=d_plus,
        d_minus=d_minus,
        encode_legs=enc,
        decode_legs=dec,
        frame=frame,
        cycle=int(cycle),
        conjugate_sum=total,
        rank_weight=feat_rank_weight(frame),
    )
