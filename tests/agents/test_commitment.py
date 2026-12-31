"""Commitment gates, party least privilege, and taint propagation."""
from __future__ import annotations

import pytest

from resileos.agents.commitment import (
    TIER_LIMITS,
    CommitmentState,
    check_gate,
    form_party,
    promote,
    truth_verification_budget,
)
from resileos.agents.contracts import STEP_COSTS
from resileos.agents.party_orchestrator import PartyOrchestrator
from resileos.agents.schemas import research_fact_audit_blueprint, studio_director_blueprint
from resileos.agents.soul_store import SoulStore
from resileos.agents.task_executor import TaskExecutor
from resileos.agents.compute_gate import ComputeGate


def test_tier_limits_match_guild_contract():
    assert TIER_LIMITS["VISITOR"]["max_souls"] == 1
    assert TIER_LIMITS["VISITOR"]["steps"] == 50
    assert TIER_LIMITS["COMPANION"]["obols"] == 2
    assert TIER_LIMITS["SPECIALIST"]["max_party"] == 4
    assert TIER_LIMITS["ARCHITECT"]["steps"] == 50000
    assert STEP_COSTS["party_step"] == 2


def test_form_party_uses_max_party_not_max_souls():
    visitor = CommitmentState(tier="VISITOR")
    companion = CommitmentState(tier="COMPANION")
    specialist = CommitmentState(tier="SPECIALIST")
    assert TIER_LIMITS["COMPANION"]["max_souls"] == 3
    assert TIER_LIMITS["COMPANION"]["max_party"] == 1
    assert check_gate(visitor, "form_party", party_size=2) is False
    assert check_gate(companion, "form_party", party_size=2) is False
    with pytest.raises(PermissionError):
        form_party(companion, ["a", "b"])
    formed = form_party(specialist, ["a", "b"])
    assert formed["formed"] is True


def test_payment_does_not_change_truth_checks():
    poor = CommitmentState(tier="VISITOR", paid_credits=0)
    rich = CommitmentState(tier="VISITOR", paid_credits=10_000)
    assert truth_verification_budget(poor) == truth_verification_budget(rich)
    assert truth_verification_budget(rich)["pay_to_win"] is False
    promote(poor)
    assert poor.tier == "COMPANION"


def test_compute_gate_refuses_when_budget_exhausted():
    gate = ComputeGate(1)
    gate.admit("chat_turn")
    with pytest.raises(PermissionError):
        gate.admit("chat_turn")


def _party_souls():
    store = SoulStore()
    store.signing_key = b"charter-signing-key-for-tests!!"
    research = store._sign(research_fact_audit_blueprint("research"))
    studio = store._sign(studio_director_blueprint("studio"))
    return store, research, studio


def test_party_orchestrator_least_privilege_and_taint():
    store, research, studio = _party_souls()
    executor = TaskExecutor(signing_key=store.signing_key, ferry=store.ferry)
    party = PartyOrchestrator(
        {"research": research, "studio": studio},
        executor,
        commitment=CommitmentState(tier="SPECIALIST"),
    )
    routed = party.route("fact_audit", ["research", "studio"])
    assert routed.soul_id == "research"
    blocked = party.execute_party_step(
        ["research", "studio"],
        {"action": "export_asset", "intent_signature": "studio_direct"},
    )
    assert blocked["status"] == "BLOCKED"
    done = party.execute_party_step(
        ["research", "studio"],
        {"action": "monid_runner", "intent_signature": "fact_audit", "domain": "api.monid.ai", "query": "q"},
    )
    assert done["taint"] == "UNVERIFIED_EXTERNAL"
    assert done["receipt"]["digest"]
    handed = party.handoff("research", "studio", done)
    assert handed["taint"] == "UNVERIFIED_EXTERNAL"
    assert handed["authority_transferred"] is False
    assert handed["promotable"] is False
