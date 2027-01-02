"""Chiron Academy: 0.25x metering, sandbox isolation, deterministic grading, signed badges."""
from __future__ import annotations

import hashlib
import hmac

import pytest
from fastapi.testclient import TestClient

from resileos.agents.schemas import LEARNED_STRUCTURAL
from resileos.agents.soul_store import SoulStore, set_soul_store, signing_key
from resileos.chiron.curriculum import get_trial
from resileos.chiron.evaluator import ChironTrialEngine, TrialStepCapExceeded, set_engine
from resileos.chiron.schemas import verify_graduation_receipt
from resileos.storage.rslz_gate import (
    BoundaryViolation,
    TitanosKvStore,
    default_gate_store,
    set_gate_store,
    write,
)
from resileos.storage.rslz_store import RslzStore, set_store
from resileos.telemetry.metering import (
    TRIAL_STEP_MULTIPLIER,
    AcademyLedger,
    default_meter,
)


@pytest.fixture
def academy():
    set_gate_store(TitanosKvStore())
    store = RslzStore()
    set_store(store)
    souls = SoulStore()
    souls.seed_defaults()
    set_soul_store(souls)
    ledger = AcademyLedger()
    engine = ChironTrialEngine(
        rslz_store=store,
        metering_ledger=ledger,
        signing_key_bytes=signing_key(),
        soul_store=souls,
    )
    set_engine(engine)
    default_meter().reset()
    soul_id = souls.list_souls()[0]["soul_id"]
    yield {
        "engine": engine,
        "store": store,
        "souls": souls,
        "ledger": ledger,
        "soul_id": soul_id,
    }
    set_engine(None)
    set_soul_store(None)
    set_store(None)
    set_gate_store(TitanosKvStore())


def _complete_trial_01(engine: ChironTrialEngine, soul_id: str, user_id: str = "tester") -> None:
    spec = get_trial("trial_01_memory_hall")
    engine.start_trial(soul_id, spec)
    engine.evaluate(user_id, soul_id, spec.trial_id, action="Save a Rule")
    engine.evaluate(user_id, soul_id, spec.trial_id, action="Save a Rule")
    engine.evaluate(user_id, soul_id, spec.trial_id, action="Connect Clues")
    engine.evaluate(user_id, soul_id, spec.trial_id, action="Test a Contradiction")


def test_academy_metering_is_quarter_rate_and_skips_production_quota(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    meter = default_meter()
    before = meter.snapshot("tester", tier="PRO_API")
    spec = get_trial("trial_01_memory_hall")
    engine.start_trial(soul_id, spec)
    result = engine.evaluate("tester", soul_id, spec.trial_id, raw_steps=4, action="Save a Rule")
    assert TRIAL_STEP_MULTIPLIER == 0.25
    assert result["progress"]["steps_consumed"] == 1.0
    receipt = academy["ledger"].receipts()[-1]
    assert receipt["billed_steps"] == 1.0
    assert receipt["production_quota_touched"] is False
    after = meter.snapshot("tester", tier="PRO_API")
    assert after["state_steps"] == before["state_steps"]
    assert after["hdrift_escalations"] == before["hdrift_escalations"]


def test_trial_sandbox_never_writes_production_user_hub(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    write(
        "user:alice",
        "world:",
        "home",
        {"subject": "alice", "relation": "lives_in", "object": "rome"},
        "solver",
    )
    write(
        "org:acme",
        "world:",
        "hq",
        {"subject": "acme", "relation": "hq", "object": "paris"},
        "solver",
    )
    before_user = default_gate_store().facts("user:alice")
    before_org = default_gate_store().facts("org:acme")
    spec = get_trial("trial_01_memory_hall")
    engine.start_trial(soul_id, spec)
    engine.evaluate("tester", soul_id, spec.trial_id, action="Save a Rule")
    assert default_gate_store().facts("user:alice") == before_user
    assert default_gate_store().facts("org:acme") == before_org
    sandbox = default_gate_store().facts(f"trial:{soul_id}:{spec.trial_id}")
    assert sandbox
    with pytest.raises(BoundaryViolation):
        write("user:alice", "trial:", "leak", {"sandbox": True}, "chiron", user_approved=True)
    with pytest.raises(BoundaryViolation):
        write("org:acme", "world:", "leak", {"ok": True}, "chiron", user_approved=True)


def test_deterministic_predicates_require_state_not_llm(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    spec = get_trial("trial_01_memory_hall")
    engine.start_trial(soul_id, spec)
    mid = engine.evaluate("tester", soul_id, spec.trial_id, action="Save a Rule")
    assert mid["progress"]["status"] == "IN_PROGRESS"
    assert "min_learned_structural" not in mid["progress"]["objectives_met"]
    engine.evaluate("tester", soul_id, spec.trial_id, action="Save a Rule")
    engine.evaluate("tester", soul_id, spec.trial_id, action="Connect Clues")
    done = engine.evaluate("tester", soul_id, spec.trial_id, action="Test a Contradiction")
    assert done["progress"]["status"] == "GRADUATED"
    assert set(done["progress"]["objectives_met"]) == {
        "min_learned_structural",
        "min_chain_derivations",
        "min_abstentions_caught",
    }


def test_graduation_receipt_is_hmac_sha3_256_and_mints_via_hades_gate(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    _complete_trial_01(engine, soul_id)
    progress = engine._load_progress(soul_id, "trial_01_memory_hall")
    assert progress is not None
    assert progress.status == "GRADUATED"
    assert len(progress.graduation_receipt_hash) == 64
    assert verify_graduation_receipt(
        signing_key(),
        progress.graduation_receipt_hash,
        soul_id=soul_id,
        trial_id="trial_01_memory_hall",
        checkpoint_hash=progress.completed_at_checkpoint,
        objectives_met=progress.objectives_met,
    )
    expected = hmac.new(
        signing_key(),
        __import__("json").dumps(
            {
                "checkpoint_hash": progress.completed_at_checkpoint,
                "objectives_met": sorted(progress.objectives_met),
                "soul_id": soul_id,
                "trial_id": "trial_01_memory_hall",
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8"),
        hashlib.sha3_256,
    ).hexdigest()
    assert progress.graduation_receipt_hash == expected
    skills = academy["store"].list_soul_skills(soul_id)
    minted = next(item for item in skills if item["skill_id"] == "skill:chiron_verified_recall")
    assert minted["attestation"] == LEARNED_STRUCTURAL
    assert minted["last_verified_checkpoint"] == progress.completed_at_checkpoint
    soul = academy["souls"].get(soul_id)
    assert any(item.skill_id == "skill:chiron_verified_recall" for item in soul.skills)
    gate_row = default_gate_store().get(soul_id, "soul:skills", "skill:chiron_verified_recall")
    assert gate_row["attestation"] == LEARNED_STRUCTURAL


def test_step_cap_is_enforced_per_attempt(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    spec = get_trial("trial_01_memory_hall")
    engine.start_trial(soul_id, spec)
    engine.evaluate("tester", soul_id, spec.trial_id, raw_steps=100)
    with pytest.raises(TrialStepCapExceeded):
        engine.evaluate("tester", soul_id, spec.trial_id, raw_steps=1)


def test_reset_wipes_sandbox_and_preserves_badges(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    write(
        "user:alice",
        "world:",
        "keep",
        {"subject": "alice", "relation": "keeps", "object": "journal"},
        "solver",
    )
    _complete_trial_01(engine, soul_id)
    spec = get_trial("trial_01_memory_hall")
    sandbox = f"trial:{soul_id}:{spec.trial_id}"
    assert default_gate_store().facts(sandbox)
    reset = engine.reset_trial(soul_id, spec.trial_id)
    assert reset["wiped"] is True
    assert reset["badges_preserved"] is True
    assert default_gate_store().facts(sandbox) == {}
    skills = academy["store"].list_soul_skills(soul_id)
    assert any(item["skill_id"] == "skill:chiron_verified_recall" for item in skills)
    progress = engine._load_progress(soul_id, spec.trial_id)
    assert progress is not None and progress.status == "GRADUATED"
    assert default_gate_store().get("user:alice", "world:", "keep")["object"] == "journal"


def test_later_trials_stay_locked_until_prior_graduation(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    listed = engine.list_for_soul(soul_id)
    statuses = {row["trial"]["trial_id"]: row["progress"]["status"] for row in listed["trials"]}
    assert statuses["trial_01_memory_hall"] == "AVAILABLE"
    assert statuses["trial_02_studio_forge"] == "LOCKED"
    _complete_trial_01(engine, soul_id)
    listed = engine.list_for_soul(soul_id)
    statuses = {row["trial"]["trial_id"]: row["progress"]["status"] for row in listed["trials"]}
    assert statuses["trial_02_studio_forge"] == "AVAILABLE"


@pytest.fixture
def client(monkeypatch, academy):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    yield TestClient(app_module.app)


def test_chiron_http_routes_start_evaluate_reset(client, academy):
    soul_id = academy["soul_id"]
    listed = client.get(f"/api/chiron/{soul_id}/trials")
    assert listed.status_code == 200
    body = listed.json()
    assert len(body["trials"]) >= 4
    assert {row["trial"]["trial_id"] for row in body["trials"]} >= {
        "trial_01_memory_hall",
        "trial_02_studio_forge",
        "trial_03_spectral_labyrinth",
        "trial_04_styx_arena",
        "trial_05_souls_talk",
    }
    souls_trial = next(row for row in body["trials"] if row["trial"]["trial_id"] == "trial_05_souls_talk")
    assert souls_trial["progress"]["status"] == "LOCKED"
    assert body["step_cost_multiplier"] == 0.25
    started = client.post(f"/api/chiron/{soul_id}/trials/trial_01_memory_hall/start")
    assert started.status_code == 200
    assert started.json()["sandbox_hub_id"].startswith("trial:")
    assert started.json()["contextual_chips"]
    for chip in ("Save a Rule", "Save a Rule", "Connect Clues", "Test a Contradiction"):
        evaluated = client.post(
            f"/api/chiron/{soul_id}/trials/trial_01_memory_hall/evaluate",
            json={"action": chip, "raw_steps": 1},
        )
        assert evaluated.status_code == 200
    assert evaluated.json()["progress"]["status"] == "GRADUATED"
    assert evaluated.json()["receipt"]
    reset = client.post(f"/api/chiron/{soul_id}/trials/trial_01_memory_hall/reset")
    assert reset.status_code == 200
    assert reset.json()["badges_preserved"] is True
    skills = client.get(f"/api/chiron/{soul_id}/trials").json()["skills"]
    assert any(item["skill_id"] == "skill:chiron_verified_recall" for item in skills)


def test_academy_forge_defaults_to_2d_articulated(client):
    forged = client.post("/api/chiron/forge", json={"archetype_id": "research_guide"})
    assert forged.status_code == 200
    body = forged.json()
    assert body["default_tier"] == "2d_articulated"
    assert body["name"] == "Research Guide"
    archetypes = client.get("/api/chiron/archetypes")
    labels = [row["label"] for row in archetypes.json()["archetypes"]]
    assert labels == ["Research Guide", "Worldbuilder", "Executive Aide", "Blank Slate"]
