"""Hercules Feats, helical cycles, floating-consensus retention, and P:D planning."""
from __future__ import annotations

import json

import pytest

from resileos.kin.demigods import list_demigods, make_hercules
from resileos.kin.demigods.hercules import (
    FloatingConsensusCache,
    OnlinePDPlanner,
    tiered_sptf,
)
from resileos.kin.wiring import get_hercules, hercules_telemetry
from resileos.security.golden_rotation import account_hash
from resileos.security.rslz_snapshot import default_payload
from resileos.security.state_store import EphemeralStateStore, default_store
from resileos.substrate.chiral_shtuka import (
    FEAT_NESTING,
    MERSENNE_31,
    ChiralAnomalyError,
    ChiralStateBundle,
    conjugate_balance_sum,
    conjugate_pair,
    feat_frame_for_cycle,
    feat_rank_weight,
    require_conjugate_balance,
    residual_energy_kept,
    run_helical_cycle,
)
from resileos.ui.cascade_address import EPSILON, frame_weight


def _seed_state(n: int = 6) -> ChiralStateBundle:
    plus = [((i * 17) % (MERSENNE_31 - 1)) + 1 for i in range(n)]
    minus = [((i * 31 + 5) % (MERSENNE_31 - 1)) + 1 for i in range(n)]
    return ChiralStateBundle(psi_plus=plus, psi_minus=minus)


def _observation(state: ChiralStateBundle) -> list[int]:
    return [((v + 11) % (MERSENNE_31 - 1)) + 1 for v in state.readout_interference()]


def test_feat_nesting_and_rank_order_are_locked():
    assert FEAT_NESTING == "12 ⊂ 9 ⊂ 3"
    assert feat_frame_for_cycle(0) == 12
    assert feat_frame_for_cycle(4) == 12
    assert feat_frame_for_cycle(5) == 9
    assert feat_frame_for_cycle(8) == 9
    assert feat_frame_for_cycle(9) == 3
    w3 = feat_rank_weight(3)
    w9 = feat_rank_weight(9)
    w12 = feat_rank_weight(12)
    assert w3 == frame_weight(3) == 1.0
    assert w3 > w9 > w12
    # Ranking only: never compared with the residual floor.
    assert w12 != EPSILON
    assert residual_energy_kept(EPSILON) is True
    assert residual_energy_kept(EPSILON / 2.0) is False


def test_helical_cycle_preserves_conjugate_balance():
    hercules = make_hercules(spiral_step=2)
    state = _seed_state(6)
    observation = _observation(state)
    seen_frames: list[int] = []
    for _ in range(10):
        result = hercules.step_helical_feat(
            state,
            observation,
            residual_energy=0.5,
        )
        assert conjugate_balance_sum(result.d_plus, result.d_minus) == 0
        assert result.conjugate_sum == 0
        assert all(x != 0 for x in result.next_state.psi_plus)
        assert all(y != 0 for y in result.next_state.psi_minus)
        seen_frames.append(result.frame)
        state = result.next_state
        observation = _observation(state)
    assert hercules.helical_cycle_count == 10
    assert seen_frames[:4] == [12, 12, 12, 12]
    assert seen_frames[4:8] == [9, 9, 9, 9]
    assert seen_frames[8:] == [3, 3]
    assert hercules.active_feat_layer == 3
    assert hercules.last_conjugate_sum == 0


def test_run_helical_cycle_direct_and_unbalanced_rejected():
    state = _seed_state(4)
    observation = _observation(state)
    q = make_hercules().q
    result = run_helical_cycle(state, observation, q, 3, cycle=1)
    assert result.conjugate_sum == 0
    assert result.frame == 12
    plus, minus = conjugate_pair(2)
    assert plus + minus == 0
    with pytest.raises(ChiralAnomalyError):
        require_conjugate_balance([1, 2], [1, -2])


def test_radix_prefix_dedup_savings_and_host_pool():
    cache = FloatingConsensusCache()
    payload = {"truth": "shared-prefix-payload", "n": 7}
    cache.insert("s1", "hub/local/truth", payload, verified=True)
    cache.insert("s2", "hub/local/truth", payload, verified=True)
    cache.insert("s3", "hub/local/other", {"truth": "branch", "n": 1}, verified=False)
    summary = cache.summary()
    assert summary["savings_ratio"] > 0.0
    assert summary["stored_bytes"] < summary["naive_bytes"]
    assert summary["host_dedup_entries"] <= 3
    match = cache.match_prefix("hub/local/truth")
    assert match["complete"] is True
    assert match["verified"] is True
    assert match["payload"] == payload
    # Two live sessions share the verified prefix.
    assert match["refcount"] >= 2


def test_branch_refcount_retention_and_compaction_eviction():
    cache = FloatingConsensusCache()
    shared = {"truth": "consensus", "v": 1}
    cache.insert("live", "cloud/hub/truth", shared, verified=True)
    cache.insert("dead", "cloud/hub/truth/tail", {"tail": True}, verified=False)
    cache.insert("keep", "cloud/hub/other", {"other": True}, verified=False)
    before = cache.match_prefix("cloud/hub/truth")
    assert before["verified"] is True
    released = cache.release_session("dead", reason="finished")
    assert released["released"] is True
    assert "dead" in cache.summary()["evicted_branches"]
    # Shared verified truth survives the finished branch.
    after = cache.match_prefix("cloud/hub/truth")
    assert after["complete"] is True
    assert after["verified"] is True
    assert after["payload"] == shared
    # Compaction drops a unique unverified tail without touching consensus.
    cache.insert("long", "cloud/hub/truth/tail/deep", {"deep": True}, verified=False)
    compacted = cache.compact_session("long", "cloud/hub/truth")
    assert compacted["evicted_nodes"] >= 0
    still = cache.match_prefix("cloud/hub/truth")
    assert still["verified"] is True
    assert still["payload"] == shared
    gone = cache.match_prefix("cloud/hub/truth/tail/deep")
    assert gone["complete"] is False


def test_dp_delta_strengthens_verified_consensus():
    cache = FloatingConsensusCache()
    payload = {"truth": "alpha", "score": 1}
    cache.insert("encoder", "waist/36/feat", payload, verified=True)
    first = cache.match_prefix("waist/36/feat")
    assert first["strength"] == 1
    delta = cache.emit_dp_delta("decoder", "waist/36/feat", {"truth": "alpha", "score": 2})
    assert delta["kind"] == "D->P"
    assert delta["payload_duplicated"] is False
    assert delta["strength"] == 2
    again = cache.emit_dp_delta("decoder-2", "waist/36/feat", {"truth": "alpha", "score": 3})
    assert again["strength"] == 3
    match = cache.match_prefix("waist/36/feat")
    # Shared prefix payload is not replaced by the decode delta.
    assert match["payload"] == payload
    assert match["strength"] == 3
    assert cache.summary()["dp_delta_count"] >= 2
    # Releasing decoders keeps the verified consensus truth.
    cache.release_session("decoder")
    cache.release_session("decoder-2")
    kept = cache.match_prefix("waist/36/feat")
    assert kept["verified"] is True
    assert kept["payload"] == payload


def test_online_pd_planner_adapts_without_offline_profile():
    planner = OnlinePDPlanner()
    assert planner.observations == 0
    cheap_prefix = planner.cost_qc(8, 2)
    long_prefix = planner.cost_qc(8, 200)
    assert long_prefix > cheap_prefix
    start = planner.plan(q=4, c=4, t_out=1)
    start_ratio = start["pd_split_ratio"]
    for _ in range(8):
        planner.observe(q=4, c=4, t_out=12, p_time=1.0, d_time=9.0)
    assert planner.observations == 8
    assert planner.p_share < 0.5
    assert planner.p_share / (1.0 - planner.p_share) < start_ratio
    # Decode-heavy observations move budget toward derive/decode.
    assert planner.d_ema > planner.p_ema


def test_tiered_sptf_ranks_by_frame_weight_then_cost():
    planner = OnlinePDPlanner()
    jobs = [
        {"id": "detail", "frame": 12, "q": 2, "c": 2},
        {"id": "container-slow", "frame": 3, "q": 20, "c": 20},
        {"id": "container-fast", "frame": 3, "q": 2, "c": 1},
        {"id": "mid", "frame": 9, "q": 3, "c": 3},
    ]
    ordered = [job["id"] for job in tiered_sptf(jobs, planner)]
    assert ordered[0] == "container-fast"
    assert ordered[1] == "container-slow"
    assert ordered[2] == "mid"
    assert ordered[3] == "detail"
    # frame_weight is ranking only; it is not multiplied into cost.
    assert feat_rank_weight(3) > feat_rank_weight(12)


def test_residual_below_epsilon_does_not_retain_feat_payload():
    hercules = make_hercules()
    state = _seed_state(4)
    hercules.step_helical_feat(
        state,
        _observation(state),
        session_id="s-low",
        truth_prefix="hub/low",
        derived={"skip": True},
        verified=True,
        residual_energy=EPSILON / 4.0,
    )
    miss = hercules.consensus.match_prefix("hub/low")
    assert miss["complete"] is False
    hercules.step_helical_feat(
        state,
        _observation(state),
        session_id="s-keep",
        truth_prefix="hub/keep",
        derived={"keep": True},
        verified=True,
        residual_energy=EPSILON,
    )
    hit = hercules.consensus.match_prefix("hub/keep")
    assert hit["complete"] is True
    assert hit["verified"] is True


def test_telemetry_is_read_only_and_json_serializable():
    hercules = make_hercules(spiral_step=4)
    state = _seed_state(5)
    hercules.step_helical_feat(
        state,
        _observation(state),
        session_id="tele",
        truth_prefix="hub/tele",
        derived={"ok": True},
        verified=True,
        residual_energy=0.25,
        cached_prefix_len=3,
        decode_tokens=2,
    )
    snap = hercules.telemetry()
    encoded = json.dumps(snap, sort_keys=True)
    loaded = json.loads(encoded)
    for key in (
        "active_feat_layer",
        "helical_cycle_count",
        "pd_split_ratio",
        "floating_consensus_retention_count",
        "radix_prefix_dedup_savings_ratio",
        "evicted_branches",
    ):
        assert key in loaded
    assert loaded["helical_cycle_count"] == 1
    assert loaded["nesting"] == "12 ⊂ 9 ⊂ 3"
    assert loaded["frame_weight_role"] == "ranking_only"
    assert loaded["epsilon"] == 1.0 / 64.0
    assert loaded["conjugate_balance"] == 0
    # Mutating the returned dict must not rewrite Hercules state.
    snap["helical_cycle_count"] = 99
    assert hercules.telemetry()["helical_cycle_count"] == 1
    wired = hercules_telemetry()
    json.dumps(wired)
    assert "active_feat_layer" in wired


def test_free_tier_eviction_releases_branch_without_dropping_consensus():
    hercules = get_hercules()
    acct = account_hash("free-feats-user")
    payload = {"truth": "hosted-hub", "ok": True}
    hercules.bind_session(acct)
    hercules.consensus.insert(acct, "cloud/hub/hosted", payload, verified=True)
    hercules.consensus.insert("peer", "cloud/hub/hosted", payload, verified=True)
    store = default_store()
    store.put_payload(acct, default_payload(), tier="FREE", plan="free")
    assert store.contains(acct) is True
    assert store.logout(acct, tier="FREE", plan="free") is True
    assert store.contains(acct) is False
    kept = hercules.consensus.match_prefix("cloud/hub/hosted")
    assert kept["verified"] is True
    assert kept["payload"] == payload
    assert acct in hercules.consensus.summary()["evicted_branches"]
    # Isolated store TTL path still evicts FREE buffers.
    clock = {"now": 10.0}
    local = EphemeralStateStore(clock=lambda: clock["now"])
    local.put_payload(acct, default_payload(), tier="FREE", plan="free")
    clock["now"] = 10_000.0
    assert local.peek(acct) is None


def test_list_demigods_contract_unchanged():
    names = {item["name"] for item in list_demigods()}
    assert names == {"themis", "momus", "hephaestus", "nike", "atlas", "morpheus"}
    assert "hercules" not in names
    for item in list_demigods():
        assert set(item) == {"name", "description"}
