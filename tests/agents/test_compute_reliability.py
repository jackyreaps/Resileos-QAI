"""Packet 7/8: shard dispatch, settlement, residual guard, dream tuner."""
from __future__ import annotations

import pytest

from resileos.agents.load_shedder import LoadShedder
from resileos.agents.merit_settlement import MeritSettlement, creator_dedup, decay_merit
from resileos.agents.residual_guard import ResidualGuard, subset_check
from resileos.agents.shard_dispatcher import ShardDispatcher, shard_digest, verify_shard
from resileos.dream.parameter_tuner import InvariantLocked, ParameterTuner
from resileos.storage.rslz_gate import TitanosKvStore, set_gate_store


@pytest.fixture(autouse=True)
def _fresh_gate():
    set_gate_store(TitanosKvStore())
    yield
    set_gate_store(TitanosKvStore())


def test_verify_shard_is_deterministic():
    shard = {"shard_id": "s1", "node_id": "n1", "input": {"x": 1}}
    shard["input_hash"] = shard_digest(shard["input"])
    output = {"echo": shard["input"]}
    result = {"output": output, "output_hash": shard_digest(output), "node_id": "n1"}
    first = verify_shard(shard, result)
    second = verify_shard(shard, result)
    assert first == second
    assert first["ok"] is True
    bad = verify_shard(shard, {"output": output, "output_hash": "0" * 64, "node_id": "n1"})
    assert bad["ok"] is False


def test_settlement_waits_for_fifty_and_dedups_creators():
    settlement = MeritSettlement()
    for index in range(49):
        settlement.enqueue({"shard_id": f"s{index}", "creator_id": f"c{index % 3}", "score": 1})
    assert settlement.settle_ready() is None
    settlement.enqueue({"shard_id": "s49", "creator_id": "c0", "score": 1})
    receipt = settlement.settle_ready()
    assert receipt is not None
    assert receipt["batch_size"] == 50
    assert receipt["unique_creators"] == 3
    assert receipt["dropped_duplicates"] == 47
    rows = creator_dedup(
        [{"creator_id": "a"}, {"creator_id": "a"}, {"creator_id": "b"}]
    )
    assert [row["creator_id"] for row in rows] == ["a", "b"]


def test_merit_decay_is_ten_percent():
    assert decay_merit(100) == pytest.approx(90.0)
    settlement = MeritSettlement()
    settlement._balances["ada"] = 50.0
    settlement._last_touch["ada"] = 0.0
    changed = settlement.apply_decay(now=90000.0, idle_seconds=10.0)
    assert changed["ada"] == pytest.approx(45.0)


def test_load_shedder_pauses_one_node_then_global_and_human_resume():
    shedder = LoadShedder()
    shedder.observe_node("a", 0.10, now=100.0)
    shedder.observe_node("b", 0.40, now=100.0)
    assert shedder.new_dispatch_allowed("a") is True
    assert shedder.new_dispatch_allowed("b") is False
    shedder.observe_node("a", 0.40, now=120.0)
    assert shedder.state()["paused_global"] is True
    assert shedder.new_dispatch_allowed("a") is False
    with pytest.raises(PermissionError):
        shedder.resume(human=False, node_id="b")
    with pytest.raises(PermissionError):
        shedder.resume(human=True, quorum=False)
    resumed = shedder.resume(human=True, quorum=True)
    assert resumed["resumed"] == "global"
    assert shedder.new_dispatch_allowed("a") is True


def test_dispatcher_honors_pause_and_settles():
    shedder = LoadShedder()
    settlement = MeritSettlement()
    dispatcher = ShardDispatcher(shedder=shedder, settlement=settlement)
    dispatcher.register_node("n1")
    dispatched = dispatcher.dispatch({"shard_id": "one", "creator_id": "ada", "input": {"n": 1}})
    assert dispatched["status"] == "dispatched"
    done = dispatcher.complete("one")
    assert done["verdict"]["ok"] is True
    shedder.observe_node("n1", 0.9, now=1.0)
    paused = dispatcher.dispatch({"shard_id": "two", "creator_id": "ada", "input": {"n": 2}})
    assert paused["status"] == "paused"


def test_residual_guard_abstains_and_reports_window():
    seen: list[dict] = []
    guard = ResidualGuard(improve_hook=lambda row: seen.append(row) or {"queued": True})
    report = guard.inspect(residual_hash="", now=10.0)
    assert report["status"] == "ABSTAIN"
    assert report["gate"] == "ABSTAIN"
    temporal = guard.temporal_report(now=20.0)
    assert temporal["window_minutes"] == 15
    assert temporal["anomaly"] is True
    assert seen
    invented = guard.inspect(
        residual_hash="abc",
        residual={"nodes": {"a": {"id": "a"}}},
        rendered={"nodes": {"a": {"id": "a"}, "b": {"id": "b"}}},
        now=21.0,
    )
    assert invented["status"] == "ABSTAIN"
    assert subset_check({12: {1}, 9: {1, 2}, 3: {1, 2, 3}}) is True
    assert subset_check({12: {9}, 9: {1}, 3: {1}}) is False


def test_residual_guard_feeds_improve_queue():
    from resileos.improve.queue import default_queue, reset_queue

    reset_queue(fanout=False, batch_sec=0, cooldown_sec=0)
    guard = ResidualGuard()
    hooked = guard.report_anomaly({"title": "Residual anomaly", "summary": "hash mismatch", "fingerprint": "z"})
    assert hooked["queued"] is True
    items = default_queue().list_items()
    assert any("Residual" in str(item.get("title") or "") or "hash mismatch" in str(item.get("summary") or "") for item in items)


def test_reliability_http_routes_accept_json_bodies(monkeypatch):
    from fastapi.testclient import TestClient
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    monkeypatch.setenv("RESILEOS_AUTH_BYPASS", "1")
    client = TestClient(app_module.app)
    status = client.get("/api/v1/compute/status")
    assert status.status_code == 200
    dispatched = client.post("/api/v1/compute/dispatch", json={"creator_id": "ada", "input": {"n": 1}})
    assert dispatched.status_code == 200
    shard_id = dispatched.json()["shard"]["shard_id"]
    done = client.post("/api/v1/compute/complete", json={"shard_id": shard_id})
    assert done.status_code == 200
    assert done.json()["verdict"]["ok"] is True
    inspect = client.post("/api/v1/guard/inspect", json={"residual_hash": ""})
    assert inspect.status_code == 200
    assert inspect.json()["status"] == "ABSTAIN"
    spectral = client.get("/api/v1/spectral/status")
    assert spectral.status_code == 200
    assert spectral.json()["ok"] is True


def test_tuner_refuses_invariant_edits_and_requires_human():
    tuner = ParameterTuner()
    tuner.record_metric("abstain_rate", 0.3, now=1.0)
    suggestion = tuner.suggest(now=2.0)
    with pytest.raises(PermissionError):
        tuner.approve(suggestion["id"], human=False, apply=False)
    with pytest.raises(InvariantLocked):
        tuner.approve(
            suggestion["id"],
            human=True,
            overrides={"no_auto_resume": False},
            apply=False,
        )
    approved = tuner.approve(suggestion["id"], human=True, apply=False)
    assert approved["human"] is True
    assert approved["invariants"]["no_auto_resume"] is True
