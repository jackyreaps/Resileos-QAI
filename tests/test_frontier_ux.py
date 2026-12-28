"""Frontier UX: conflict resolution, checkpoint forks, and signed proofs."""
from __future__ import annotations

import json
from pathlib import Path

from resileos.demo_hub import STARTERS, get_demo_hub, reset_demo_hub
from resileos.hub_conflict import reset_quarantine, resolve_user_conflict
from resileos.security.proof_receipt import build_receipt, verify_receipt
from resileos.security.rslz_snapshot import default_payload
from resileos.security.state_store import default_store
from resileos.telemetry.metering import default_meter

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "landing" / "public"


def setup_function():
    reset_demo_hub()
    reset_quarantine()
    default_store().reset()
    default_meter().reset()


def _bypass(monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    monkeypatch.setenv("RESILEOS_AUTH_BYPASS", "1")


def _seed_user_conflict(client_titanos, hub_id="ada"):
    subject = f"user:{hub_id}"
    client_titanos.learn(subject, "capital", "paris", valid_from="2000-01-01", valid_to="2099-12-31")
    client_titanos.learn(subject, "capital", "lyon", valid_from="2000-01-01", valid_to="2099-12-31")
    return subject


def test_demo_conflict_card_is_read_only_and_does_not_mutate_world():
    reset_demo_hub()
    before = get_demo_hub().fingerprint()
    from resileos.demo_hub import answer_demo

    reply = answer_demo(STARTERS[1]["prompt"])
    assert reply["status"] == "CONFLICT"
    assert len(reply["claims"]) == 2
    assert reply["claims"][0]["valid_from"]
    assert reply["resolve_allowed"] is False
    assert get_demo_hub().fingerprint() == before


def test_conflict_resolution_rejects_world_hubs_and_signed_out(client, monkeypatch):
    _bypass(monkeypatch)
    import app as app_module

    titan = app_module.titanos_singleton
    _seed_user_conflict(titan, "ada")
    before_demo = get_demo_hub().fingerprint()
    world_facts = [fact for fact in list(titan.facts) if str(fact[0]).startswith("world:")]

    signed_out = client.post(
        "/api/v1/memory/resolve",
        json={
            "hub_id": "ada",
            "action": "accept_left",
            "subject": "user:ada",
            "relation": "capital",
            "left_obj": "paris",
            "right_obj": "lyon",
        },
        headers={"X-Resileos-Trial": "1"},
    )
    assert signed_out.status_code == 401

    world = client.post(
        "/api/v1/memory/resolve",
        json={
            "hub_id": "world:demo",
            "action": "accept_left",
            "subject": "world:france",
            "relation": "capital",
            "left_obj": "world:paris",
            "right_obj": "world:lyon",
        },
        headers={"X-Resileos-Account": "acct-ada"},
    )
    assert world.status_code == 403
    assert get_demo_hub().fingerprint() == before_demo
    assert [fact for fact in list(titan.facts) if str(fact[0]).startswith("world:")] == world_facts


def test_conflict_resolution_succeeds_on_signed_in_user_hub(client, monkeypatch):
    _bypass(monkeypatch)
    import app as app_module

    titan = app_module.titanos_singleton
    _seed_user_conflict(titan, "ada")
    resolved = client.post(
        "/api/v1/memory/resolve",
        json={
            "hub_id": "ada",
            "action": "accept_left",
            "subject": "user:ada",
            "relation": "capital",
            "left_obj": "paris",
            "right_obj": "lyon",
        },
        headers={"X-Resileos-Account": "acct-ada"},
    )
    assert resolved.status_code == 200, resolved.text
    body = resolved.json()
    assert body["wrote"] is True
    objs = [row["obj"] for row in body["triples"] if row["relation"] == "capital"]
    assert "paris" in objs
    assert "lyon" not in objs

    _seed_user_conflict(titan, "bea")
    kept = resolve_user_conflict(
        titan,
        hub_id="bea",
        action="keep_both",
        subject="user:bea",
        relation="capital",
        left_obj="paris",
        right_obj="lyon",
        signed_in=True,
    )
    dates = {(row["obj"], row["valid_from"], row["valid_to"]) for row in kept["stored"] if row["relation"] == "capital"}
    assert len(dates) == 2
    windows = {(row["valid_from"], row["valid_to"]) for row in kept["stored"] if row["relation"] == "capital"}
    assert len(windows) == 2


def test_checkpoint_fork_preserves_append_only_chain(client, monkeypatch):
    _bypass(monkeypatch)
    headers = {"X-Resileos-Account": "acct-ada", "Content-Type": "application/json"}
    first = default_payload()
    first["vector"] = [0.1, 0.0, 0.0, 0.0]
    first["steps"] = 1
    first["checkpoint"] = "one"
    second = default_payload()
    second["vector"] = [0.2, 0.0, 0.0, 0.0]
    second["steps"] = 2
    second["checkpoint"] = "two"
    seeded = client.post("/api/v1/state/seed", json={"payload": first}, headers=headers)
    assert seeded.status_code == 200, seeded.text
    stepped = client.post("/api/v1/state/seed", json={"payload": second}, headers=headers)
    assert stepped.status_code == 200, stepped.text
    timeline = client.get("/api/v1/state/timeline", headers=headers)
    assert timeline.status_code == 200, timeline.text
    rows = timeline.json()["checkpoints"]
    assert len(rows) >= 2
    first = rows[0]["checkpoint_hash"]
    before = [row["checkpoint_hash"] for row in rows]

    exported = client.post("/api/v1/state/fork", json={"checkpoint_hash": first, "action": "export"}, headers=headers)
    assert exported.status_code == 200, exported.text
    snap = json.loads(exported.content.decode("utf-8"))
    assert snap["format"] == "rslz"
    after_export = client.get("/api/v1/state/timeline", headers=headers).json()["checkpoints"]
    assert [row["checkpoint_hash"] for row in after_export] == before

    branched = client.post("/api/v1/state/fork", json={"checkpoint_hash": first, "action": "branch"}, headers=headers)
    assert branched.status_code == 200, branched.text
    body = branched.json()
    after_branch = [row["checkpoint_hash"] for row in body["checkpoints"]]
    assert after_branch[: len(before)] == before
    assert len(after_branch) == len(before) + 1
    assert body["chain_intact"] is True
    for index in range(1, len(body["checkpoints"])):
        prev = body["checkpoints"][index]["prev_checkpoint_hash"]
        earlier = {row["checkpoint_hash"] for row in body["checkpoints"][:index]}
        earlier.update(row["prev_checkpoint_hash"] for row in body["checkpoints"][:index])
        assert prev in earlier


def test_signed_proof_receipt_round_trip_and_tamper(client, monkeypatch):
    _bypass(monkeypatch)
    refused = client.post("/api/v1/proof/share", json={"share": False, "query": STARTERS[0]["prompt"]})
    assert refused.status_code == 400

    shared = client.post(
        "/api/v1/proof/share",
        json={"share": True, "query": STARTERS[1]["prompt"], "demo": True},
    )
    assert shared.status_code == 200, shared.text
    receipt = shared.json()["receipt"]
    assert receipt["query"]
    assert receipt["hops"]
    assert len(receipt["checkpoint_hash"]) == 64
    assert receipt["signature"]
    checked = client.post("/api/v1/proof/verify", json={"receipt": receipt})
    assert checked.status_code == 200, checked.text
    assert checked.json()["valid"] is True

    tampered = dict(receipt)
    tampered["query"] = "changed"
    bad = client.post("/api/v1/proof/verify", json={"receipt": tampered})
    assert bad.status_code == 200
    assert bad.json()["valid"] is False
    assert bad.json()["reason"] == "tampered"

    lookup = client.post("/api/v1/proof/verify", json={"hash": receipt["checkpoint_hash"]})
    assert lookup.status_code == 400
    hashed = client.get("/api/v1/proof/verify", params={"hash": receipt["checkpoint_hash"]})
    assert hashed.status_code == 400

    local = verify_receipt(receipt)
    assert local["valid"] is True
    forged = build_receipt(
        query="private",
        hops=[{"hop": 1, "subject": "user:ada", "relation": "note", "obj": "secret"}],
        checkpoint_hash=receipt["checkpoint_hash"],
        hub_scope="user:ada",
    )
    assert forged["hops"][0]["subject"] == "user:hub"
    assert "secret" in forged["hops"][0]["obj"]
    assert "user:ada" not in json.dumps(forged["hops"])


def test_prefix_fallback_is_read_only(client, monkeypatch):
    _bypass(monkeypatch)
    before = get_demo_hub().fingerprint()
    found = client.get("/api/v1/demo/prefix", params={"q": "fra"})
    assert found.status_code == 200, found.text
    triples = found.json()["triples"]
    assert any("france" in str(row.get("subject")) for row in triples)
    assert get_demo_hub().fingerprint() == before
    timeline = client.get("/api/v1/demo/timeline")
    assert timeline.status_code == 200
    assert timeline.json()["read_only"] is True
    assert get_demo_hub().fingerprint() == before


def test_chat_and_proof_pages_expose_the_new_controls():
    chat = (PUBLIC / "chat.html").read_text(encoding="utf-8")
    frontier = (PUBLIC / "assets" / "chat-frontier.js").read_text(encoding="utf-8")
    proof = (PUBLIC / "proof.html").read_text(encoding="utf-8")
    assert 'id="checkpoint-bar"' in chat
    assert 'id="btn-search-recall"' in chat
    assert "/assets/chat-frontier.js" in chat
    assert "Accept Left" in frontier
    assert "Sign in to resolve in your hub" in frontier
    assert "Share Verified Proof" in frontier
    assert "Keep Both Date-Scoped" in frontier
    assert "checkpoint_hash" in proof
    assert "Fork .rslz" in proof
    html = (PUBLIC / "index.html").read_text(encoding="utf-8")
    assert "Golden Spiral" not in html
