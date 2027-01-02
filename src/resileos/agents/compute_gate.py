"""State-step admission. Verification is never priced or skipped."""
from __future__ import annotations

from typing import Any

from resileos.agents.contracts import STEP_COSTS

UNPRICED_VERIFICATION = frozenset(
    {
        "verify",
        "checkpoint",
        "checkpoint_hash",
        "conflicts_with_core_facts",
        "learned_structural",
        "necessity_audit",
    }
)

ACTION_OPERATION = {
    "read": "chat_turn",
    "monid_runner": "chat_turn",
    "preview_scene": "chat_turn",
    "world_query": "chat_turn",
    "export_asset": "chat_turn",
    "deploy_scene": "chat_turn",
    "party_step": "party_step",
    "render_2d": "render_2d",
    "render_25d": "render_25d",
    "render_3d": "render_3d",
    "cinema_sequence": "cinema_sequence",
}


class ComputeGateError(PermissionError):
    """Raised when a step cannot be admitted."""


def cost_for(operation: str) -> int:
    name = str(operation or "")
    if name in UNPRICED_VERIFICATION:
        return 0
    mapped = ACTION_OPERATION.get(name, name)
    if mapped in UNPRICED_VERIFICATION:
        return 0
    if mapped not in STEP_COSTS:
        raise ComputeGateError(f"operation {name!r} has no defined step cost")
    return int(STEP_COSTS[mapped])


class ComputeGate:
    """Admit an operation only when remaining state_steps cover the fixed cost."""

    def __init__(self, remaining_steps: int):
        self.remaining_steps = max(0, int(remaining_steps))

    def admit(self, operation: str, *, render_tier_cap: str | None = None, render_tier: str | None = None) -> dict[str, Any]:
        if render_tier and render_tier_cap:
            order = ("2d_medallion", "2d_articulated", "25d_physics", "3d_high_fidelity")
            if render_tier in order and render_tier_cap in order:
                if order.index(render_tier) > order.index(render_tier_cap):
                    raise ComputeGateError("render tier exceeds commitment cap")
        cost = cost_for(operation)
        if cost == 0:
            return {
                "admitted": True,
                "operation": operation,
                "cost": 0,
                "remaining_steps": self.remaining_steps,
            }
        if self.remaining_steps < cost:
            raise ComputeGateError("insufficient state_steps")
        self.remaining_steps -= cost
        return {
            "admitted": True,
            "operation": operation,
            "cost": cost,
            "remaining_steps": self.remaining_steps,
        }
