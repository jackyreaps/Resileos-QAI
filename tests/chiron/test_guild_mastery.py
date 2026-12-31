"""Guild mastery: unlock gating, 0.25x metering, hades crests, and sector commons."""
from __future__ import annotations

import hashlib

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from resileos.agents.contracts import emit_attestation, verify_attestation
from resileos.agents.schemas import (
    CANDIDATE_DREAM,
    LEARNED_STRUCTURAL,
    UNVERIFIED_EXTERNAL,
    find_soul_skill,
    normalize_skill_id,
    skill_ids_match,
)
from resileos.agents.soul_store import SoulStore, set_soul_store, signing_key
from resileos.chiron.curriculum import get_trial
from resileos.chiron.evaluator import ChironTrialEngine, TrialLocked, set_engine
from resileos.chiron.guild_curriculum import get_guild_track
from resileos.chiron.guild_engine import (
    ChironGuildEngine,
    CommonsPublishRejected,
    public_key_b64,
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


TEST_SIGNING_KEY_ID = "test_guild_master"


def _fixture_keypair():
    private = Ed25519PrivateKey.generate()
    return private, public_key_b64(private)


def _test_registry(public_b64: str, *, status: str = "active", expires_at=None, deprecated_at=None, revoked_at=None, key_id: str = TEST_SIGNING_KEY_ID):
    return {
        "registry_version": 1,
        "max_active_keys": 2,
        "keys": [
            {
                "signing_key_id": key_id,
                "algorithm": "Ed25519",
                "public_key": public_b64,
                "issuer_guild": "resileos",
                "issuer_moniker": "guild-master",
                "status": status,
                "active_from": "2026-01-01",
                "deprecated_at": deprecated_at,
                "revoked_at": revoked_at,
                "expires_at": expires_at,
            }
        ],
    }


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
    private_key, public_b64 = _fixture_keypair()
    registry = _test_registry(public_b64)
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
        attestation_registry=registry,
        attestation_private_key=private_key,
        attestation_signing_key_id=TEST_SIGNING_KEY_ID,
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
        "private_key": private_key,
        "public_b64": public_b64,
        "registry": registry,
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


def _mint_site_crest(academy) -> str:
    soul_id = academy["soul_id"]
    _graduate_foundational(academy["trial_engine"], soul_id)
    module = get_guild_track("guild_site_architect_01")
    academy["engine"].start_trial(soul_id, module)
    academy["engine"].submit_guild_artifact("tester", soul_id, module.guild_trial_id, module.sample_artifact)
    return soul_id


def test_normalize_skill_id_unifies_packet3_badges_and_packet4_crests(academy):
    assert normalize_skill_id("skill:chiron_verified_recall") == "chiron_verified_recall"
    assert normalize_skill_id("guild_agent_coder") == "guild_agent_coder"
    assert skill_ids_match("skill:guild_agent_coder", "guild_agent_coder")
    assert skill_ids_match("skill:chiron_verified_recall", "chiron_verified_recall")
    soul_id = academy["soul_id"]
    _graduate_foundational(academy["trial_engine"], soul_id)
    skills = academy["store"].list_soul_skills(soul_id)
    found = find_soul_skill(skills, "chiron_verified_recall")
    assert found is not None
    assert found["skill_id"] == "skill:chiron_verified_recall"
    module = get_guild_track("guild_agent_coder_01")
    academy["engine"].start_trial(soul_id, module)
    artifact = academy["engine"].signed_sample_artifact(module, soul_id)
    academy["engine"].submit_guild_artifact("tester", soul_id, module.guild_trial_id, artifact)
    skills = academy["store"].list_soul_skills(soul_id)
    crest = find_soul_skill(skills, "skill:guild_agent_coder")
    assert crest is not None
    assert crest["skill_id"] == "guild_agent_coder"
    assert academy["engine"].has_sector_access(soul_id, "agent_sdk") is True


def test_registry_key_signature_validates_on_commons_publish(academy):
    soul_id = _mint_site_crest(academy)
    published = academy["engine"].publish_to_sector_commons(
        soul_id,
        "web_forge",
        "Registry kit",
        {"route": "/", "title": "Home"},
    )
    signed = published["signed_attestation"]
    assert signed["signing_key_id"] == TEST_SIGNING_KEY_ID
    assert verify_attestation(signed, academy["registry"]) is True
    assert published["diagnostics"]["signature"] == "valid"


def test_soul_derived_key_signature_is_rejected_for_commons(academy):
    soul_id = _mint_site_crest(academy)
    soul_private = Ed25519PrivateKey.from_private_bytes(
        hashlib.sha3_256(b"resileos-guild-attestation-v1" + signing_key()).digest()
    )
    engine = academy["engine"]
    engine._attest_key = soul_private
    with pytest.raises(CommonsPublishRejected, match="does not match the active registry public key"):
        engine.publish_to_sector_commons(soul_id, "web_forge", "Soul signed", {"route": "/"})
    engine._attest_key = academy["private_key"]

    published = academy["engine"].publish_to_sector_commons(
        soul_id,
        "web_forge",
        "Good kit",
        {"route": "/"},
    )
    forged = emit_attestation(
        artifact_ref="sector:web_forge:soul",
        artifact_hash="a" * 64,
        attestation=LEARNED_STRUCTURAL,
        checkpoint_hash=published["checkpoint_hash"],
        signing_key_id=TEST_SIGNING_KEY_ID,
        private_key=soul_private,
        issued_at="2026-12-01T00:00:00Z",
    )
    planted = dict(published)
    planted["contribution_id"] = "soulforged000001"
    planted["signed_attestation"] = forged
    academy["store"].save_sector_contribution("web_forge", planted)
    assert verify_attestation(forged, academy["registry"]) is False
    with pytest.raises(CommonsPublishRejected):
        academy["engine"].import_commons_artifact(soul_id, "web_forge", "soulforged000001")


def test_revoked_expired_and_unlisted_keys_are_rejected(academy):
    soul_id = _mint_site_crest(academy)
    published = academy["engine"].publish_to_sector_commons(
        soul_id,
        "web_forge",
        "Lifecycle kit",
        {"route": "/"},
    )
    signed = published["signed_attestation"]
    revoked = _test_registry(academy["public_b64"], status="revoked", revoked_at="2026-12-01T00:00:00Z")
    expired = _test_registry(academy["public_b64"], expires_at="2020-01-01T00:00:00Z")
    unlisted = _test_registry(academy["public_b64"], key_id="someone_else")
    assert verify_attestation(signed, revoked) is False
    assert verify_attestation(signed, expired) is False
    assert verify_attestation(signed, unlisted) is False

    academy["engine"].attestation_registry = revoked
    with pytest.raises(CommonsPublishRejected):
        academy["engine"].import_commons_artifact(soul_id, "web_forge", published["contribution_id"])
    academy["engine"].attestation_registry = expired
    with pytest.raises(CommonsPublishRejected):
        academy["engine"].publish_to_sector_commons(soul_id, "web_forge", "Expired", {"route": "/"})
    academy["engine"].attestation_registry = unlisted
    with pytest.raises(CommonsPublishRejected):
        academy["engine"].publish_to_sector_commons(soul_id, "web_forge", "Unlisted", {"route": "/"})


def test_deprecated_key_cannot_sign_commons_publish(academy):
    soul_id = _mint_site_crest(academy)
    academy["engine"].attestation_registry = _test_registry(
        academy["public_b64"],
        status="deprecated",
        deprecated_at="2026-12-10T00:00:00Z",
    )
    with pytest.raises(CommonsPublishRejected, match="deprecated"):
        academy["engine"].publish_to_sector_commons(soul_id, "web_forge", "Deprecated", {"route": "/"})


def test_missing_guild_signing_key_fails_publish_closed(academy):
    soul_id = _mint_site_crest(academy)
    academy["engine"]._attest_key = None
    with pytest.raises(CommonsPublishRejected, match="not configured"):
        academy["engine"].publish_to_sector_commons(soul_id, "web_forge", "No key", {"route": "/"})
