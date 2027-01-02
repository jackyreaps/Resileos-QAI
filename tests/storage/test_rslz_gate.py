"""Titanos single top gate: boundary, taint, conflict, approval, AST lock."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from resileos.storage.rslz_gate import (
    ApprovalRequired,
    BoundaryViolation,
    ConflictViolation,
    RslzGate,
    TaintViolation,
    TitanosKvStore,
    _allowed,
    gate_events,
    reset_gate_events,
    set_gate_store,
    write,
)

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "resileos"


@pytest.fixture(autouse=True)
def _fresh_gate():
    set_gate_store(TitanosKvStore())
    reset_gate_events()
    yield
    set_gate_store(TitanosKvStore())
    reset_gate_events()


BOUNDARY_ALLOW = [
    ("solver", "world:"),
    ("solver", "world:hub"),
    ("dream_cycle", "visual:"),
    ("dream_cycle", "style:recipe"),
    ("user", "world:"),
    ("user", "soul:identity"),
    ("neural_backend", "visual:frame"),
    ("hades", "soul:skills"),
    ("styx_ferry", "soul:charter"),
    ("chiron", "trial:"),
    ("chiron", "trial:soul:trial_01_memory_hall"),
    ("guild", "sector:"),
    ("guild", "sector:agent_sdk:commons"),
    ("world_forge", "world:"),
    ("world_forge", "world:game:abcd"),
    ("shard_dispatcher", "compute:"),
    ("merit_settlement", "compute:settlement"),
    ("load_shedder", "compute:pause"),
    ("residual_guard", "guard:"),
    ("dream_tuner", "dream:tuner"),
    ("improve", "improve:"),
    ("improve", "improve:queue"),
    ("moniker", "social:moniker"),
    ("moniker", "social:moniker:soul"),
    ("commons", "social:post"),
    ("consensus", "social:consensus"),
    ("hub_dream", "social:hub"),
    ("legion", "social:legion"),
]

BOUNDARY_DENY = [
    ("solver", "visual:"),
    ("solver", "style:"),
    ("solver", "soul:skills"),
    ("dream_cycle", "world:"),
    ("dream_cycle", "soul:skills"),
    ("neural_backend", "world:"),
    ("neural_backend", "style:"),
    ("hades", "soul:charter"),
    ("hades", "world:"),
    ("styx_ferry", "soul:skills"),
    ("styx_ferry", "visual:"),
    ("chiron", "world:"),
    ("chiron", "soul:skills"),
    ("chiron", "user:"),
    ("chiron", "sector:"),
    ("guild", "trial:"),
    ("guild", "world:"),
    ("guild", "soul:skills"),
    ("world_forge", "soul:skills"),
    ("world_forge", "user:"),
    ("world_forge", "sector:"),
    ("shard_dispatcher", "world:"),
    ("residual_guard", "compute:"),
    ("dream_tuner", "visual:"),
    ("unknown_agent", "world:"),
    ("", "world:"),
    ("improve", "world:"),
    ("improve", "visual:"),
    ("solver", "improve:"),
    ("moniker", "world:"),
    ("moniker", "social:post"),
    ("commons", "social:moniker"),
    ("commons", "soul:skills"),
    ("consensus", "visual:"),
    ("consensus", "soul:skills"),
    ("hub_dream", "visual:"),
    ("hub_dream", "social:consensus"),
    ("legion", "sector:"),
    ("dream_cycle", "social:consensus"),
    ("dream_cycle", "social:hub"),
    ("improve", "social:consensus"),
    ("moniker", "improve:"),
]


@pytest.mark.parametrize("source,namespace", BOUNDARY_ALLOW)
def test_allowed_boundary_rows(source, namespace):
    assert _allowed(source, namespace) is True


@pytest.mark.parametrize("source,namespace", BOUNDARY_DENY)
def test_disallowed_boundary_rows(source, namespace):
    assert _allowed(source, namespace) is False
    with pytest.raises(BoundaryViolation) as caught:
        write("hub-a", namespace, "k", {"v": 1}, source, user_approved=True)
    assert caught.value.source == source
    assert caught.value.namespace == namespace


def test_user_requires_approval_for_boundary():
    with pytest.raises(BoundaryViolation):
        write("hub-a", "world:", "core", {"fact": 1}, "user", user_approved=False)
    result = write("hub-a", "world:", "core", {"fact": 1}, "user", user_approved=True)
    assert result["status"] == "OK"


def test_taint_violation_on_world_and_skills():
    tainted = {"attestation": "UNVERIFIED_EXTERNAL", "claim": "imported"}
    dream = {"taint": "CANDIDATE_DREAM", "rule": "x"}
    with pytest.raises(TaintViolation):
        write("hub-a", "world:", "fact", tainted, "solver")
    with pytest.raises(TaintViolation):
        write("hub-a", "soul:skills", "seq", dream, "hades")
    ok = write("hub-a", "visual:", "recipe", tainted, "dream_cycle")
    assert ok["status"] == "OK"


def test_conflict_violation_on_world_and_identity():
    write("hub-a", "world:", "sky", {"subject": "sky", "relation": "color", "object": "blue"}, "solver")
    with pytest.raises(ConflictViolation) as caught:
        write("hub-a", "world:", "sky", {"subject": "sky", "relation": "color", "object": "green"}, "solver")
    assert caught.value.key == "sky"
    write(
        "hub-a",
        "soul:identity",
        "name",
        {"subject": "soul", "relation": "name", "object": "ada"},
        "user",
        user_approved=True,
    )
    with pytest.raises(ConflictViolation) as ident:
        write(
            "hub-a",
            "soul:identity",
            "name",
            {"subject": "soul", "relation": "name", "object": "grace"},
            "user",
            user_approved=True,
        )
    assert ident.value.key == "name"


def test_approval_required_for_learned_structural_promotion():
    promo = {"attestation": "LEARNED_STRUCTURAL", "rule": "keep"}
    with pytest.raises(ApprovalRequired) as caught:
        write("hub-a", "visual:", "rule-1", promo, "dream_cycle", user_approved=False)
    assert caught.value.key == "rule-1"
    approved = write("hub-a", "visual:", "rule-1", promo, "dream_cycle", user_approved=True)
    assert approved["status"] == "OK"


def test_checkpoint_append_and_gate_event_emission():
    store = TitanosKvStore()
    seen: list[dict] = []
    gate = RslzGate(store=store, on_event=seen.append)
    before = store.chain("hub-z")
    result = gate.write("hub-z", "world:", "ground", {"ok": True}, "solver")
    after = store.chain("hub-z")
    assert result["status"] == "OK"
    assert len(after) == len(before) + 1
    assert after[-1]["action"] == "gate_write"
    assert after[-1]["prev_hash"] == before[-1]["hash"]
    assert len(after[-1]["hash"]) == 64
    assert result["checkpoint_hash"] == after[-1]["hash"]
    outcomes = [event["outcome"] for event in gate.events]
    assert "OK" in outcomes
    assert any(event["outcome"] == "OK" for event in seen)
    with pytest.raises(BoundaryViolation):
        gate.write("hub-z", "visual:", "nope", {"ok": True}, "solver")
    assert any(event["outcome"] == "DENIED" for event in gate.events)
    write("hub-z", "world:", "ground", {"ok": True}, "solver", store=store)
    with pytest.raises(ConflictViolation):
        gate.write("hub-z", "world:", "ground", {"ok": False}, "solver")
    assert any(event["outcome"] == "CONFLICT" for event in gate_events())


def _is_direct_store_set(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    return (
        isinstance(func, ast.Attribute)
        and func.attr == "set"
        and isinstance(func.value, ast.Name)
        and func.value.id == "_store"
    )


def test_guild_sector_writes_stay_on_sector_hubs():
    promo = {
        "attestation": "LEARNED_STRUCTURAL",
        "contribution_id": "abc123",
        "title": "kit",
    }
    ok = write(
        "sector:agent_sdk:commons",
        "sector:",
        "abc123",
        promo,
        "guild",
        user_approved=True,
    )
    assert ok["status"] == "OK"
    with pytest.raises(BoundaryViolation):
        write("trial:soul:guild_agent_coder_01", "sector:", "leak", promo, "guild", user_approved=True)
    with pytest.raises(BoundaryViolation):
        write("sector:agent_sdk:commons", "trial:", "leak", promo, "chiron", user_approved=True)
    with pytest.raises(BoundaryViolation):
        write("user:alice", "sector:", "leak", promo, "guild", user_approved=True)
    with pytest.raises(TaintViolation):
        write(
            "sector:agent_sdk:commons",
            "sector:",
            "tainted",
            {"attestation": "UNVERIFIED_EXTERNAL", "claim": "imported"},
            "guild",
            user_approved=True,
        )


def test_no_direct_store_set_outside_rslz_gate():
    offenders: list[str] = []
    for path in sorted(SRC.rglob("*.py")):
        if path.name == "rslz_gate.py":
            continue
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        for node in ast.walk(tree):
            if _is_direct_store_set(node):
                offenders.append(f"{path.relative_to(ROOT)}:{getattr(node, 'lineno', '?')}")
    assert offenders == []
