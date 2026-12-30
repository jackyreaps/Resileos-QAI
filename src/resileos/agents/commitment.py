"""Additive 4-tier commitment progression. Zero pay-to-win on truth.

Quotas govern parallelism, dimensionality, and throughput only. Payment
never raises a commitment tier and never changes verification outcomes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from resileos.agents.contracts import CREST_MAP, TIER_LIMITS

COMMITMENT_TIERS: tuple[str, ...] = ("VISITOR", "COMPANION", "SPECIALIST", "ARCHITECT")

RENDER_TIER_ORDER: tuple[str, ...] = (
    "2d_medallion",
    "2d_articulated",
    "25d_physics",
    "3d_high_fidelity",
)


class CommitmentError(PermissionError):
    """Raised when a commitment gate refuses an action."""


@dataclass
class CommitmentState:
    tier: str = "VISITOR"
    souls: int = 0
    worlds: int = 0
    remaining_steps: int | None = None
    paid_credits: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.tier = normalize_tier(self.tier)
        if self.remaining_steps is None:
            self.remaining_steps = int(TIER_LIMITS[self.tier]["steps"])


def normalize_tier(tier: str | None) -> str:
    value = str(tier or "VISITOR").strip().upper()
    return value if value in TIER_LIMITS else "VISITOR"


def limits_for(tier: str | CommitmentState) -> dict[str, Any]:
    name = tier.tier if isinstance(tier, CommitmentState) else normalize_tier(str(tier))
    return dict(TIER_LIMITS[name])


def crest_render_tier(crest: str) -> str | None:
    return CREST_MAP.get(str(crest or ""))


def next_tier(tier: str) -> str | None:
    current = normalize_tier(tier)
    index = COMMITMENT_TIERS.index(current)
    if index + 1 >= len(COMMITMENT_TIERS):
        return None
    return COMMITMENT_TIERS[index + 1]


def promote(state: CommitmentState) -> CommitmentState:
    """Advance one commitment tier. Payment is ignored."""
    nxt = next_tier(state.tier)
    if nxt is None:
        return state
    state.tier = nxt
    state.remaining_steps = int(TIER_LIMITS[nxt]["steps"])
    return state


def truth_verification_budget(_state: CommitmentState | None = None) -> dict[str, bool]:
    """Truth checks are identical at every tier, including after payment."""
    return {
        "learned_structural_promotion": True,
        "conflicts_with_core_facts": True,
        "checkpoint_hash_verification": True,
        "pay_to_win": False,
    }


def check_gate(
    state: CommitmentState | Mapping[str, Any],
    action: str,
    *,
    render_tier: str | None = None,
    party_size: int | None = None,
    requested_souls: int | None = None,
) -> bool:
    snapshot = state if isinstance(state, CommitmentState) else CommitmentState(
        tier=str(state.get("tier") or "VISITOR"),
        souls=int(state.get("souls") or 0),
        worlds=int(state.get("worlds") or 0),
        remaining_steps=state.get("remaining_steps"),
        paid_credits=int(state.get("paid_credits") or 0),
    )
    limits = limits_for(snapshot)
    name = str(action or "")
    if name in {"learn", "verify", "checkpoint", "promote_truth"}:
        return True
    if name == "create_soul":
        wanted = snapshot.souls + 1 if requested_souls is None else int(requested_souls)
        return wanted <= int(limits["max_souls"])
    if name == "bind_obol":
        return int(limits["obols"]) > 0
    if name == "form_party":
        size = int(party_size or 0)
        if int(limits["max_party"]) < 2:
            return False
        return 2 <= size <= int(limits["max_party"])
    if name == "hold_world":
        return snapshot.worlds < int(limits["max_worlds"])
    if name == "render":
        cap = str(limits["tier_cap"])
        wanted = str(render_tier or "2d_medallion")
        if wanted not in RENDER_TIER_ORDER or cap not in RENDER_TIER_ORDER:
            return wanted == "2d_medallion"
        return RENDER_TIER_ORDER.index(wanted) <= RENDER_TIER_ORDER.index(cap)
    if name == "spend_steps":
        return int(snapshot.remaining_steps or 0) > 0
    return True


def form_party(state: CommitmentState, soul_ids: list[str] | tuple[str, ...]) -> dict[str, Any]:
    """Open a party only when the tier's ``max_party`` allows two or more Souls."""
    limits = limits_for(state)
    members = [str(item) for item in soul_ids]
    if limits["max_party"] < 2:
        raise CommitmentError("form_party refused: tier max_party is below 2")
    if len(members) < 2:
        raise CommitmentError("a party needs at least two Souls")
    if len(members) > int(limits["max_party"]):
        raise CommitmentError("party exceeds tier max_party")
    if len(set(members)) != len(members):
        raise CommitmentError("party members must be unique")
    return {
        "tier": state.tier,
        "members": members,
        "max_party": int(limits["max_party"]),
        "formed": True,
    }
