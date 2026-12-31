"""Styx boundary: export scrub, clone isolation, charter HMAC, approval tokens."""
from __future__ import annotations

import time

import pytest

from resileos.agents.rslz_exporter import strip_for_rslz_export
from resileos.agents.schemas import (
    CostumeStylePack,
    SoulCharter,
    equip,
    research_fact_audit_blueprint,
    studio_director_blueprint,
    unequip,
)
from resileos.agents.soul_store import SoulStore
from resileos.agents.styx_ferry import StyxFerryBoundary, derive_slot_key, zero_secret_dict
from resileos.agents.task_executor import TaskExecutor
from resileos.world.diff import apply_diff
from resileos.world.scene_graph import Node, SceneGraph

KEY = b"styx-master-key-for-tests-32b!!"


def _signed_research(soul_id: str = "research_a") -> tuple[SoulStore, object]:
    store = SoulStore()
    store.signing_key = b"charter-signing-key-for-tests!!"
    manifest = research_fact_audit_blueprint(soul_id=soul_id)
    signed = store._sign(manifest)
    store.souls[soul_id] = signed
    store.vault[soul_id] = {}
    store.bound[soul_id] = set()
    store._ensure_chain(soul_id)
    return store, signed


def test_rslz_export_strips_secrets():
    payload = {
        "soul_id": "s1",
        "api_key": "sk-live-secret",
        "nested": {"cookie": "abc", "token": "xyz", "keep": "ok"},
        "human_label": "Monid API key",
    }
    cleaned = strip_for_rslz_export(payload)
    blob = str(cleaned).lower()
    assert "sk-live-secret" not in blob
    assert "api_key" not in cleaned
    assert "cookie" not in cleaned["nested"]
    assert cleaned["nested"]["keep"] == "ok"


def test_clone_cannot_decrypt_parent_vault():
    ferry = StyxFerryBoundary(KEY)
    blob = ferry.bind_secret("parent", "obol:monid_api_key", "super-secret")
    assert ferry.decrypt_secret("parent", "obol:monid_api_key", blob) == b"super-secret"
    with pytest.raises(Exception):
        ferry.decrypt_secret("clone", "obol:monid_api_key", blob)
    assert derive_slot_key(KEY, "parent", "obol:monid_api_key") != derive_slot_key(KEY, "clone", "obol:monid_api_key")

    store, parent = _signed_research("parent")
    store.ferry = ferry
    store.bind_obol("parent", "obol:monid_api_key", "super-secret")
    cloned = store.clone("parent")
    assert cloned.soul_id != parent.soul_id
    assert cloned.parent_soul_id == "parent"
    assert store.bound[cloned.soul_id] == set()
    assert store.ciphertext(cloned.soul_id, "obol:monid_api_key") is None
    parent_blob = store.ciphertext("parent", "obol:monid_api_key")
    with pytest.raises(Exception):
        ferry.decrypt_secret(cloned.soul_id, "obol:monid_api_key", parent_blob)


def test_tampered_charter_is_rejected():
    store, soul = _signed_research()
    executor = TaskExecutor(signing_key=store.signing_key, ferry=store.ferry)
    tampered = SoulCharter(
        soul_id=soul.soul_id,
        allowed_domains=soul.charter.allowed_domains + ("evil.example",),
        autonomous_actions=soul.charter.autonomous_actions,
        gated_actions=soul.charter.gated_actions,
        max_steps_per_run=soul.charter.max_steps_per_run,
        charter_signature=soul.charter.charter_signature,
    )
    bad = soul.from_dict({**soul.to_dict(), "charter": tampered.to_dict()})
    with pytest.raises(PermissionError):
        executor.execute_step(bad, {"action": "read"})


def test_approval_token_single_use_and_ttl():
    ferry = StyxFerryBoundary(KEY)
    now = 1_700_000_000.0
    token = ferry.mint_approval_token("studio", "export_asset", now=now)
    assert ferry.verify_and_consume_approval_token(token, soul_id="studio", action="export_asset", now=now + 10)
    assert not ferry.verify_and_consume_approval_token(token, soul_id="studio", action="export_asset", now=now + 11)
    expired = ferry.mint_approval_token("studio", "export_asset", now=now)
    assert not ferry.verify_and_consume_approval_token(
        expired, soul_id="studio", action="export_asset", now=now + 301
    )


def test_secret_ctx_zeroed_on_success_and_exception():
    store, soul = _signed_research()
    store.bind_obol(soul.soul_id, "obol:monid_api_key", "live-secret-value")
    executor = TaskExecutor(
        signing_key=store.signing_key,
        ferry=store.ferry,
        vault_lookup=store.ciphertext,
    )
    result = executor.execute_step(soul, {"action": "monid_runner", "domain": "api.monid.ai", "query": "athens"})
    assert result["status"] == "COMPLETED"
    assert executor.last_secret_ctx == {}
    with pytest.raises(RuntimeError):
        executor.execute_step(
            soul,
            {"action": "monid_runner", "domain": "api.monid.ai"},
            raise_inside=True,
        )
    assert executor.last_secret_ctx == {}
    ctx = {"slot": bytearray(b"abc")}
    zero_secret_dict(ctx)
    assert ctx == {}


def test_unverified_external_taint_blocks_promotion():
    store, soul = _signed_research()
    executor = TaskExecutor(signing_key=store.signing_key, ferry=store.ferry)
    result = executor.execute_step(soul, {"action": "monid_runner", "domain": "api.monid.ai", "query": "x"})
    assert result["taint"] == "UNVERIFIED_EXTERNAL"
    assert result["output"]["promotable"] is False
    assert executor.promote_skill(soul, result["output"], result["checkpoint_hash"]) is False
    assert result["event"] == "AGENT_STEP_EXECUTED"


def test_costume_style_pack_is_immutable_and_anchor_stays_put():
    costume = CostumeStylePack(
        costume_id="analyst_coat",
        character_anchor="anchor:research_analyst",
        mesh_ref="mesh:coat",
    )
    with pytest.raises(Exception):
        costume.costume_id = "other"  # type: ignore[misc]
    graph = SceneGraph(
        nodes=[
            Node(
                node_id="anchor:research_analyst",
                parent=None,
                transform=(0, 0, 0, 0, 0, 0, 1, 1, 1),
                mesh_ref="mesh:analyst",
                visibility="visible",
                collider="box",
            )
        ]
    )
    scene = graph.to_dict()
    before = dict(scene["anchor:research_analyst"])
    delta = equip(scene, costume, "anchor:research_analyst")
    dressed = apply_diff(scene, delta)
    assert dressed["anchor:research_analyst"] == before
    assert "costume:analyst_coat" in dressed
    off = unequip(dressed, costume, "anchor:research_analyst")
    bare = apply_diff(dressed, off)
    assert bare["anchor:research_analyst"] == before
    assert "costume:analyst_coat" not in bare
    assert scene["anchor:research_analyst"] == before


def test_gated_action_awaits_approval():
    store = SoulStore()
    store.signing_key = b"charter-signing-key-for-tests!!"
    soul = store._sign(studio_director_blueprint("studio"))
    executor = TaskExecutor(signing_key=store.signing_key, ferry=store.ferry)
    paused = executor.execute_step(soul, {"action": "export_asset"})
    assert paused["status"] == "AWAITING_APPROVAL"
    token = store.ferry.mint_approval_token("studio", "export_asset")
    done = executor.execute_step(soul, {"action": "export_asset"}, approval_token=token)
    assert done["status"] == "COMPLETED"


def test_out_of_charter_domain_blocked():
    store, soul = _signed_research()
    executor = TaskExecutor(signing_key=store.signing_key, ferry=store.ferry)
    blocked = executor.execute_step(soul, {"action": "read", "domain": "evil.example"})
    assert blocked["status"] == "BLOCKED"
