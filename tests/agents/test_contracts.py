"""guild-system candidate/attestation split and signing-key lifecycle."""
from __future__ import annotations

import base64

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from resileos.agents.contracts import (
    CREST_MAP,
    GUILD_MONIKER_PATTERN,
    MAX_ACTIVE_KEYS,
    MONIKER_ALIAS_PATTERN,
    SIGNING_KEY_REGISTRY,
    GuildSyncState,
    emit_attestation,
    emit_for_output,
    emit_merit_candidate,
    emit_moniker_slug,
    should_sync,
    verify_attestation,
    reset_sync_state,
    on_dream_complete,
)


def _keypair():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes_raw()
    return private, base64.b64encode(public).decode("ascii")


def _registry(public_b64: str, *, status: str = "active", extra_active: int = 0, deprecated_at=None, revoked_at=None):
    keys = [
        {
            "signing_key_id": "demo_alice_signing",
            "algorithm": "Ed25519",
            "public_key": public_b64,
            "issuer_guild": "demo",
            "issuer_moniker": "alice",
            "status": status,
            "active_from": "2026-11-04",
            "deprecated_at": deprecated_at,
            "revoked_at": revoked_at,
        }
    ]
    for index in range(extra_active):
        keys.append(
            {
                "signing_key_id": f"extra_active_{index}",
                "algorithm": "Ed25519",
                "public_key": public_b64,
                "issuer_guild": "demo",
                "issuer_moniker": "alice",
                "status": "active",
                "active_from": "2026-11-04",
                "deprecated_at": None,
                "revoked_at": None,
            }
        )
    return {"registry_version": 1, "max_active_keys": 2, "keys": keys}


def test_unsigned_candidates_for_tainted_and_dream_outputs():
    for attestation in ("UNVERIFIED_EXTERNAL", "CANDIDATE_DREAM"):
        payload = emit_merit_candidate(
            artifact_ref="soul:research:step",
            artifact_hash="a" * 64,
            attestation=attestation,
        )
        assert payload["status"] == "candidate"
        assert "signature" not in payload
        assert "signing_key_id" not in payload
        shaped = emit_for_output(
            attestation=attestation,
            artifact_ref="soul:research:step",
            artifact_hash="b" * 64,
        )
        assert shaped["status"] == "candidate"
        assert "signature" not in shaped


def test_signed_attestation_only_for_learned_structural():
    private, public_b64 = _keypair()
    signed = emit_attestation(
        artifact_ref="soul:research:crest",
        artifact_hash="c" * 64,
        attestation="LEARNED_STRUCTURAL",
        checkpoint_hash="d" * 64,
        signing_key_id="demo_alice_signing",
        private_key=private,
        issued_at="2026-11-05T00:00:00Z",
    )
    assert signed["signature"]
    assert signed["signature_algorithm"] == "Ed25519"
    registry = _registry(public_b64)
    assert verify_attestation(signed, registry) is True
    try:
        emit_attestation(
            artifact_ref="x",
            artifact_hash="c" * 64,
            attestation="UNVERIFIED_EXTERNAL",
            checkpoint_hash="d" * 64,
            signing_key_id="demo_alice_signing",
            private_key=private,
        )
        raise AssertionError("tainted output must not emit a signed attestation")
    except ValueError:
        pass


def test_verify_attestation_honors_key_lifecycle():
    private, public_b64 = _keypair()
    historical = emit_attestation(
        artifact_ref="soul:research:crest",
        artifact_hash="c" * 64,
        attestation="LEARNED_STRUCTURAL",
        checkpoint_hash="d" * 64,
        signing_key_id="demo_alice_signing",
        private_key=private,
        issued_at="2026-12-01T00:00:00Z",
    )
    later = emit_attestation(
        artifact_ref="soul:research:crest",
        artifact_hash="c" * 64,
        attestation="LEARNED_STRUCTURAL",
        checkpoint_hash="d" * 64,
        signing_key_id="demo_alice_signing",
        private_key=private,
        issued_at="2026-12-20T00:00:00Z",
    )
    assert verify_attestation(historical, _registry(public_b64, status="active")) is True
    deprecated = _registry(public_b64, status="deprecated", deprecated_at="2026-12-10T00:00:00Z")
    assert verify_attestation(historical, deprecated) is True
    assert verify_attestation(later, deprecated) is False
    revoked = _registry(public_b64, status="revoked", revoked_at="2026-12-21T00:00:00Z")
    assert verify_attestation(historical, revoked) is False
    overflow = _registry(public_b64, status="active", extra_active=2)
    assert verify_attestation(historical, overflow) is False
    assert MAX_ACTIVE_KEYS == 2
    assert SIGNING_KEY_REGISTRY == "schemas/registry/signing-keys.v1.json"
    assert CREST_MAP["guild_master"] == "3d_high_fidelity"


def test_batch_sync_every_five_dream_cycles_or_session_end():
    reset_sync_state()
    state = GuildSyncState()
    for _ in range(4):
        result = state.on_dream_complete({"soul_id": "s1"})
        assert result["should_sync"] is False
        assert result["source_of_truth"] == ".rslz"
    fifth = state.on_dream_complete({"soul_id": "s1"})
    assert fifth["should_sync"] is True
    ended = GuildSyncState()
    ended.on_dream_complete()
    assert ended.should_sync(session_end=True) is True
    reset_sync_state()
    on_dream_complete()
    assert should_sync() is False


def test_emit_boundary_normalizes_underscore_soul_slugs():
    assert MONIKER_ALIAS_PATTERN == r"^[a-z0-9-]{2,32}$"
    assert GUILD_MONIKER_PATTERN == r"^[a-z0-9-]+$"
    assert emit_moniker_slug("studio_director_ab12") == "studio-director-ab12"
    candidate = emit_merit_candidate(
        artifact_ref="soul:research:step",
        artifact_hash="a" * 64,
        attestation="CANDIDATE_DREAM",
        issuer_moniker="local_runtime",
        beneficiary_moniker="studio_director_ab12",
    )
    assert candidate["issuer_moniker"] == "local-runtime"
    assert candidate["beneficiary_moniker"] == "studio-director-ab12"
    assert "_" not in candidate["issuer_moniker"]
    assert "_" not in candidate["beneficiary_moniker"]
    private, public_b64 = _keypair()
    signed = emit_attestation(
        artifact_ref="soul:research:crest",
        artifact_hash="c" * 64,
        attestation="LEARNED_STRUCTURAL",
        checkpoint_hash="d" * 64,
        signing_key_id="demo_alice_signing",
        private_key=private,
        issuer_moniker="guild_master",
        beneficiary_moniker="clone_soul_99",
        issued_at="2026-11-05T00:00:00Z",
    )
    assert signed["issuer_moniker"] == "guild-master"
    assert signed["beneficiary_moniker"] == "clone-soul-99"
    assert verify_attestation(signed, _registry(public_b64)) is True
