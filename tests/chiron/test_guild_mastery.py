"""Guild mastery: unlock gating, 0.25x metering, hades crests, and sector commons."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from resileos.agents.schemas import CANDIDATE_DREAM, LEARNED_STRUCTURAL, UNVERIFIED_EXTERNAL
from resileos.agents.soul_store import SoulStore, set_soul_store, signing_key
from resileos.chiron.curriculum import get_trial
from resileos.chiron.evaluator import ChironTrialEngine, TrialLocked, set_engine
from resileos.chiron.guild_curriculum import get_guild_track
from resileos.chiron.guild_engine import (
    ChironGuildEngine,
    CommonsPublishRejected,
    set_guild_engine,
)
from resileos.chiron.guild_validators import (
    validate_agent_code,
    validate_cinema_sequence,
    validate_math_proof,
    validate_site_bundle,
)
from resileos.storage.rslz_gate import (
    BoundaryViolation,
    TitanosKvStore,
    default_gate_store,
    gate_events,
    set_gate_store,
    write,
)
from resileos.storage.rslz_store import RslzStore, set_store
from resileos.telemetry.metering import TRIAL_STEP_MULTIPLIER, AcademyLedger, default_meter


def _graduate_foundational(engine: ChironTrialEngine, soul_id: str, user_id: str = "tester") -> None:
    t1 = get_trial("trial_01_memory_hall")
    engine.start_trial(soul_id, t1)
    engine.evaluate(user_id, soul_id, t1.trial_id, action="Save a Rule")
    engine.evaluate(user_id, soul_id, t1.trial_id, action="Save a Rule")
    engine.evaluate(user_id, soul_id, t1.trial_id, action="Connect Clues")
    engine.evaluate(user_id, soul_id, t1.trial_id, action="Test a Contradiction")

    t2 = get_trial("trial_02_studio_forge")
    engine.start_trial(soul_id, t2)
    engine.evaluate(user_id, soul_id, t2.trial_id, action="Forge Medallion Avatar")
    engine.evaluate(user_id, soul_id, t2.trial_id, action="Lock Lighting Style")

    t3 = get_trial("trial_03_spectral_labyrinth")
    engine.start_trial(soul_id, t3)
    engine.evaluate(user_id, soul_id, t3.trial_id, action="Audit Scroll A")
    engine.evaluate(user_id, soul_id, t3.trial_id, action="Inspect Root Evidence")
    engine.evaluate(user_id, soul_id, t3.trial_id, action="Quarantine Folk Trap")

    t4 = get_trial("trial_04_styx_arena")
    engine.start_trial(soul_id, t4)
    engine.evaluate(user_id, soul_id, t4.trial_id, action="Bind Practice Obol")
    engine.evaluate(user_id, soul_id, t4.trial_id, action="Run Autonomous Scan")
    engine.evaluate(user_id, soul_id, t4.trial_id, action="Approve Gated Action")


@pytest.fixture
def academy():
    set_gate_store(TitanosKvStore())
    store = RslzStore()
    set_store(store)
    souls = SoulStore()
    souls.seed_defaults()
    set_soul_store(souls)
    ledger = AcademyLedger()
    trial_engine = ChironTrialEngine(
        rslz_store=store,
        metering_ledger=ledger,
        signing_key_bytes=signing_key(),
        soul_store=souls,
    )
    guild_engine = ChironGuildEngine(
        rslz_store=store,
        metering_ledger=ledger,
        signing_key_bytes=signing_key(),
        soul_store=souls,
        styx_ferry=souls.ferry,
    )
    set_engine(trial_engine)
    set_guild_engine(guild_engine)
    default_meter().reset()
    soul_id = souls.list_souls()[0]["soul_id"]
    yield {
        "trial_engine": trial_engine,
        "engine": guild_engine,
        "store": store,
        "souls": souls,
        "ledger": ledger,
        "soul_id": soul_id,
    }
    set_guild_engine(None)
    set_engine(None)
    set_soul_store(None)
    set_store(None)
    set_gate_store(TitanosKvStore())


def test_guild_trials_stay_locked_until_foundational_graduation(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    listed = engine.list_for_soul(soul_id)
    assert listed["foundational_graduated"] is False
    assert all(row["progress"]["status"] == "LOCKED" for row in listed["tracks"])
    module = get_guild_track("guild_agent_coder_01")
    with pytest.raises(TrialLocked):
        engine.start_trial(soul_id, module)
    _graduate_foundational(academy["trial_engine"], soul_id)
    listed = engine.list_for_soul(soul_id)
    assert listed["foundational_graduated"] is True
    assert all(row["progress"]["status"] == "AVAILABLE" for row in listed["tracks"])


def test_guild_metering_is_quarter_rate_and_skips_production_quota(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    _graduate_foundational(academy["trial_engine"], soul_id)
    meter = default_meter()
    before = meter.snapshot("tester", tier="PRO_API")
    module = get_guild_track("guild_site_architect_01")
    engine.start_trial(soul_id, module)
    result = engine.submit_guild_artifact(
        "tester",
        soul_id,
        module.guild_trial_id,
        module.sample_artifact,
        raw_steps_used=4,
    )
    assert TRIAL_STEP_MULTIPLIER == 0.25
    assert result["billed_steps"] == 1.0
    receipt = academy["ledger"].receipts()[-1]
    assert receipt["billed_steps"] == 1.0
    assert receipt["production_quota_touched"] is False
    after = meter.snapshot("tester", tier="PRO_API")
    assert after["state_steps"] == before["state_steps"]
    assert after["hdrift_escalations"] == before["hdrift_escalations"]


def test_guild_sandbox_stays_on_trial_hubs(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    _graduate_foundational(academy["trial_engine"], soul_id)
    write(
        "user:alice",
        "world:",
        "home",
        {"subject": "alice", "relation": "lives_in", "object": "rome"},
        "solver",
    )
    before_user = default_gate_store().facts("user:alice")
    module = get_guild_track("guild_agent_coder_01")
    started = engine.start_trial(soul_id, module)
    assert started["sandbox_hub_id"] == f"trial:{soul_id}:{module.guild_trial_id}"
    engine.apply_chip(soul_id, module, "Write a Charter")
    assert default_gate_store().facts("user:alice") == before_user
    sandbox = default_gate_store().facts(started["sandbox_hub_id"])
    assert sandbox
    with pytest.raises(BoundaryViolation):
        write("user:alice", "trial:", "leak", {"sandbox": True}, "chiron", user_approved=True)
    with pytest.raises(BoundaryViolation):
        write(started["sandbox_hub_id"], "soul:skills", "guild_agent_coder", {"skill_id": "x"}, "chiron")


def test_crest_minting_goes_through_hades_only(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    _graduate_foundational(academy["trial_engine"], soul_id)
    module = get_guild_track("guild_agent_coder_01")
    engine.start_trial(soul_id, module)
    artifact = engine.signed_sample_artifact(module, soul_id)
    result = engine.submit_guild_artifact("tester", soul_id, module.guild_trial_id, artifact)
    assert result["status"] == "GUILD_CREST_MINTED"
    skills = academy["store"].list_soul_skills(soul_id)
    minted = next(item for item in skills if item["skill_id"] == "guild_agent_coder")
    assert minted["attestation"] == LEARNED_STRUCTURAL
    gate_row = default_gate_store().get(soul_id, "soul:skills", "guild_agent_coder")
    assert gate_row["skill_id"] == "guild_agent_coder"
    hades_writes = [
        event
        for event in gate_events()
        if event.get("source") == "hades" and event.get("key") == "guild_agent_coder" and event.get("outcome") == "OK"
    ]
    assert hades_writes
    with pytest.raises(BoundaryViolation):
        write(
            soul_id,
            "soul:skills",
            "guild_agent_coder",
            {"skill_id": "guild_agent_coder", "attestation": LEARNED_STRUCTURAL},
            "chiron",
            user_approved=True,
        )


def test_deterministic_validators_pass_and_fail_without_llm(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    agent = engine.signed_sample_artifact(get_guild_track("guild_agent_coder_01"), soul_id)
    assert validate_agent_code(agent, signing_key=signing_key())["passed"] is True
    broken_agent = dict(agent)
    broken_agent["fail_closed"] = False
    assert validate_agent_code(broken_agent, signing_key=signing_key())["passed"] is False

    site = get_guild_track("guild_site_architect_01").sample_artifact
    assert validate_site_bundle(site)["passed"] is True
    broken_site = {"manifest": {"lang": "en", "routes": [{"path": "/", "title": "Home", "links": ["/missing"]}]}}
    assert validate_site_bundle(broken_site)["passed"] is False

    cinema = get_guild_track("guild_cinema_director_01").sample_artifact
    assert validate_cinema_sequence(cinema)["passed"] is True
    broken_cinema = {"character_anchor": "hero", "scenes": cinema["scenes"][:2]}
    assert validate_cinema_sequence(broken_cinema)["passed"] is False

    math = get_guild_track("guild_math_prover_01").sample_artifact
    assert validate_math_proof(math)["passed"] is True
    folk = {
        "headline_id": "add_comm",
        "sorry_count": 0,
        "lean": "future_external",
        "nodes": [{"id": "folk", "provenance": "RETROFITTED_FOLK", "axioms": ["peano"], "depends_on": []}],
    }
    assert validate_math_proof(folk)["passed"] is False


def test_commons_publish_requires_strip_signed_attestation_and_crest(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    _graduate_foundational(academy["trial_engine"], soul_id)
    with pytest.raises(CommonsPublishRejected):
        engine.publish_to_sector_commons(
            soul_id,
            "web_forge",
            "Starter kit",
            {"route": "/", "token": "secret-token"},
        )
    module = get_guild_track("guild_site_architect_01")
    engine.start_trial(soul_id, module)
    engine.submit_guild_artifact("tester", soul_id, module.guild_trial_id, module.sample_artifact)
    published = engine.publish_to_sector_commons(
        soul_id,
        "web_forge",
        "Starter kit",
        {
            "route": "/",
            "title": "Home",
            "api_key": "should-not-leak",
            "titanos_index": {"scar": True},
            "body": "plain page",
        },
    )
    assert published["strip_status"] == "scrubbed"
    assert "api_key" not in published["rslz_payload"]
    assert "titanos_index" not in published["rslz_payload"]
    assert published["attestation"] == LEARNED_STRUCTURAL
    assert published["signed_attestation"]["signature"]
    assert published["diagnostics"]["publishable"] is True
    stored = default_gate_store().get("sector:web_forge:commons", "sector:", published["contribution_id"])
    assert stored["contribution_id"] == published["contribution_id"]
    guild_writes = [
        event
        for event in gate_events()
        if event.get("source") == "guild" and event.get("hub_id") == "sector:web_forge:commons"
    ]
    assert guild_writes

    with pytest.raises(CommonsPublishRejected):
        engine.publish_to_sector_commons(
            soul_id,
            "web_forge",
            "Imported rumor",
            {"claim": "unverified"},
            attestation=UNVERIFIED_EXTERNAL,
        )
    with pytest.raises(CommonsPublishRejected):
        engine.publish_to_sector_commons(
            soul_id,
            "web_forge",
            "Dream draft",
            {"claim": "candidate"},
            attestation=CANDIDATE_DREAM,
        )
    listed = engine.list_commons("web_forge")
    assert len(listed["artifacts"]) == 1


def test_import_fork_does_not_mutate_commons(academy):
    engine = academy["engine"]
    soul_id = academy["soul_id"]
    _graduate_foundational(academy["trial_engine"], soul_id)
    module = get_guild_track("guild_cinema_director_01")
    engine.start_trial(soul_id, module)
    engine.submit_guild_artifact("tester", soul_id, module.guild_trial_id, module.sample_artifact)
    published = engine.publish_to_sector_commons(
        soul_id,
        "cinema_studio",
        "Soft light rig",
        {"rig": "soft-light", "keep_score": 0.9},
    )
    before = default_gate_store().get("sector:cinema_studio:commons", "sector:", published["contribution_id"])
    imported = engine.import_commons_artifact(soul_id, "cinema_studio", published["contribution_id"])
    after = default_gate_store().get("sector:cinema_studio:commons", "sector:", published["contribution_id"])
    assert imported["commons_unchanged"] is True
    assert imported["fork_hub_id"] == f"trial:{soul_id}:fork"
    assert after == before
    fork = default_gate_store().get(f"trial:{soul_id}:fork", "trial:", published["contribution_id"])
    assert fork["fork_of"] == published["contribution_id"]
    fork["rslz_payload"]["rig"] = "mutated"
    academy["store"].save_commons_fork(soul_id, published["contribution_id"], fork)
    still = default_gate_store().get("sector:cinema_studio:commons", "sector:", published["contribution_id"])
    assert still["rslz_payload"]["rig"] == "soft-light"


@pytest.fixture
def client(monkeypatch, academy):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    yield TestClient(app_module.app)


def test_guild_http_routes_unlock_submit_publish_and_import(client, academy):
    soul_id = academy["soul_id"]
    locked = client.get(f"/api/guilds/{soul_id}/tracks")
    assert locked.status_code == 200
    assert locked.json()["foundational_graduated"] is False
    blocked = client.post(f"/api/guilds/{soul_id}/trials/guild_math_prover_01/start")
    assert blocked.status_code == 403

    _graduate_foundational(academy["trial_engine"], soul_id)
    listed = client.get("/api/guilds/tracks", params={"soul_id": soul_id})
    assert listed.status_code == 200
    assert listed.json()["step_cost_multiplier"] == 0.25
    assert len(listed.json()["tracks"]) == 4

    started = client.post(f"/api/guilds/{soul_id}/trials/guild_math_prover_01/start")
    assert started.status_code == 200
    sample = started.json()["sample_artifact"]
    submitted = client.post(
        "/api/guilds/guild_math_prover_01/submit",
        json={"soul_id": soul_id, "artifact": sample, "raw_steps": 4, "user_id": "tester"},
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "GUILD_CREST_MINTED"
    assert submitted.json()["billed_steps"] == 1.0

    published = client.post(
        "/api/sectors/math_proofs/commons/publish",
        json={
            "soul_id": soul_id,
            "title": "Commutativity lemma",
            "rslz_payload": {"lemma": "add_comm", "password": "nope", "nodes": sample["nodes"]},
        },
    )
    assert published.status_code == 200
    body = published.json()
    assert "password" not in body["rslz_payload"]
    assert body["diagnostics"]["signature"] == "valid"

    commons = client.get("/api/sectors/math_proofs/commons")
    assert commons.status_code == 200
    assert commons.json()["artifacts"]
    contribution_id = body["contribution_id"]
    before = commons.json()["artifacts"][0]
    imported = client.post(
        f"/api/sectors/math_proofs/commons/{contribution_id}/import",
        json={"soul_id": soul_id},
    )
    assert imported.status_code == 200
    assert imported.json()["commons_unchanged"] is True
    after = client.get("/api/sectors/math_proofs/commons").json()["artifacts"][0]
    assert after["rslz_payload"] == before["rslz_payload"]

    refused = client.post(
        "/api/sectors/math_proofs/commons/publish",
        json={
            "soul_id": soul_id,
            "title": "Unsigned rumor",
            "attestation": "UNVERIFIED_EXTERNAL",
            "rslz_payload": {"claim": "folk"},
        },
    )
    assert refused.status_code == 403
