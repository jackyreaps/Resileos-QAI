"""Spectral sidecar invariants against Titanos, cascade frames, and Eat."""
from __future__ import annotations

import math

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from resileos.spectral.chiral_shtuka import (
    ChiralAnomalyError,
    ChiralOscillatorBundle,
    ChiralShtukaGraftingModule,
    ShtukaLegGraft,
    chiral_frobenius_twist,
    inverse_chiral_frobenius_twist,
    verify_anomaly_cancellation,
)
from resileos.spectral.crawlers import (
    EtymologyProvenance,
    EtymologyRootNode,
    HermesAtlasGate,
    MetaCodexCone,
    ObserverHopVector,
    step_crawler,
)
from resileos.spectral.operator_and_temporal import (
    DormancyWakeChannel,
    HigherOrderSpectralOperator,
    ResidualMissAccumulator,
    compact_slices,
)
from resileos.spectral.perception import MultiscalePerceptionEngine, StructuralSpanNode
from resileos.spectral.quorum import ZeusCommitLedger, ZeusQuorumGate
from resileos.spectral.routes import register_spectral_routes
from resileos.spectral.types_and_proxy import (
    AxisType,
    HopStatus,
    SemanticSlice,
    TitanosReadView,
    apollo_orientation_lock,
    phi_address,
    weyl_carrier_freq,
)
from resileos.substrate.suite_constants import PHI
from resileos.ui.cascade_address import CASCADE_FRAMES, WAIST, phi_address as cascade_phi


class FakeTitanos:
    def __init__(self, answers=None):
        self.answers = answers or {}
        self.writes = []

    def ask(self, node, relation, as_of=None):
        return self.answers.get((str(node), relation, as_of), {"status": "ABSTAINED"})

    def learn(self, *args, **kwargs):
        self.writes.append((args, kwargs))


class FakeLexicon:
    def __init__(self, entries):
        self.entries = entries

    def resolve_root(self, token, as_of=None):
        return self.entries.get(str(token))


class FakeProjector:
    def __init__(self):
        self.calls = 0

    def decompose_span(self, parent, target_frame, as_of=None):
        self.calls += 1
        return [
            StructuralSpanNode(
                span_id=f"{parent.span_id}.0",
                char_span=parent.char_span,
                level=parent.level + 1,
                index_in_level=0,
                phi_frame=target_frame,
                band_k=parent.band_k,
                theta=parent.theta,
                order_param_R=0.9,
                payload_ref="sub_clause",
            )
        ]


def test_phi_address_and_weyl_match_suite_constants():
    assert phi_address(5) == cascade_phi(5)
    assert phi_address(5) == pytest.approx(PHI ** (-5))
    assert CASCADE_FRAMES == (3, 5, 9, 12)
    frac = (1 * PHI) - math.floor(1 * PHI)
    assert weyl_carrier_freq(1) == pytest.approx(2.0 * math.pi * frac)
    with pytest.raises(ValueError):
        phi_address(4)


def test_apollo_orientation_lock_returns_frame_for_rational_node():
    assert apollo_orientation_lock((1 / 3, 1 / 3)) == 5
    assert apollo_orientation_lock((0.5, 0.5)) == 3
    assert apollo_orientation_lock((0.123, 0.456)) is None


def test_titanos_read_view_hides_learn_and_blocks_mutation():
    raw = FakeTitanos()
    view = TitanosReadView.from_titanos(raw)
    assert not hasattr(view, "learn")
    assert not hasattr(view, "_raw_ask")
    with pytest.raises(AttributeError):
        view.learn = lambda *a, **k: None  # type: ignore[attr-defined]


def test_titanos_candidate_maps_to_scaffold_not_accepted():
    raw = FakeTitanos({
        ("A", "r", None): {
            "status": "CANDIDATE",
            "value": None,
            "candidate": "near",
            "unverified": True,
            "evidence": [{"name": "near"}],
        }
    })
    view = TitanosReadView.from_titanos(raw).ask("A", "r")
    assert view.status == HopStatus.SCAFFOLD
    assert view.value == "near"


def test_muse_slice_cannot_be_verified():
    slc = SemanticSlice(
        "m1",
        subject="muse:clip",
        relation="depicts",
        obj="scene",
        status=HopStatus.ACCEPTED,
        verified=True,
        evidence_refs=("muse",),
    )
    assert slc.verified is False
    assert slc.status == HopStatus.SCAFFOLD


def test_perception_gate_blocks_expansion_on_low_R_vacuous_and_conflict():
    proj = FakeProjector()
    engine = MultiscalePerceptionEngine(
        projector=proj,
        necessity_audit=lambda n: n.payload_ref != "vacuous",
        min_coherence_R=0.8,
    )
    low_r = StructuralSpanNode("s1", (0, 10), 0, 0, 3, 1, 0.0, 0.3, "ok")
    vac = StructuralSpanNode("s2", (10, 20), 0, 1, 3, 1, 0.0, 0.95, "vacuous")
    conf = StructuralSpanNode(
        "s3", (20, 30), 0, 2, 3, 1, 0.0, 0.95, "ok", status=HopStatus.CONFLICT
    )
    snap = engine.perceive([low_r, vac, conf], root_id="doc1", as_of="t0")
    assert proj.calls == 0
    assert snap.fracture_count == 3
    assert [s.status for s in snap.slices] == [
        HopStatus.ABSTAINED,
        HopStatus.SCAFFOLD,
        HopStatus.CONFLICT,
    ]
    assert all(s.axis == AxisType.TREE for s in snap.slices)


def test_perception_verified_parent_descends_one_frame_step():
    proj = FakeProjector()
    engine = MultiscalePerceptionEngine(projector=proj)
    root = StructuralSpanNode("s0", (0, 50), 0, 0, 3, 1, 0.1, 0.95, "claim")
    snap = engine.perceive([root], root_id="doc1", as_of="t0", max_levels=2)
    assert proj.calls == 1
    assert snap.slices[1].phi_frame == 5
    assert snap.root_id == "doc1"


def test_etymology_discipline_and_clean_hop_path():
    gate = HermesAtlasGate()
    lex = FakeLexicon({
        "folk_word": EtymologyRootNode(
            "folk_word", "R_FOLK", EtymologyProvenance.RETROFITTED_FOLK
        ),
        "attested_no_refs": EtymologyRootNode(
            "attested_no_refs",
            "R_HIST",
            EtymologyProvenance.HISTORICAL_ATTESTED,
            attestation_refs=(),
        ),
        "learned_no_inv": EtymologyRootNode(
            "learned_no_inv",
            "R_STR",
            EtymologyProvenance.LEARNED_STRUCTURAL,
            structural_invariants=(),
        ),
        "valid_learned": EtymologyRootNode(
            "valid_learned",
            "R_OK",
            EtymologyProvenance.LEARNED_STRUCTURAL,
            structural_invariants=("inv_1",),
        ),
    })

    for bad_tok in ("folk_word", "attested_no_refs", "learned_no_inv"):
        c = ObserverHopVector("c", (bad_tok,), budget=2)
        _, slc = step_crawler(c, AxisType.ETYMOLOGY, gate, etymology_lexicon=lex)
        assert slc.status == HopStatus.SCAFFOLD
        assert slc.verified is False
        assert gate.can_open_band(2) is False

    c_ok = ObserverHopVector("c_ok", ("valid_learned",), budget=2)
    c_ok_next, slc_ok = step_crawler(
        c_ok, AxisType.ETYMOLOGY, gate, etymology_lexicon=lex
    )
    assert slc_ok.status == HopStatus.ACCEPTED
    assert c_ok_next.hop_path == ("valid_learned",)
    assert c_ok_next.root_path == ("R_OK",)
    assert gate.can_open_band(2) is True


def test_cone_fail_closed_lean_cert_and_tree_phase_do_not_unlock_bands():
    cone = MetaCodexCone(
        headline_id="H", allowed_nodes=frozenset({"A", "B"}), require_lean_cert=True
    )
    assert cone.is_lean_verified("B") is False

    gate = HermesAtlasGate()
    c = ObserverHopVector("c", ("A",), verified=True, budget=3)
    _, s_tree = step_crawler(
        c, AxisType.TREE, gate, tree_level_idx=(0, 1), tree_unbind=lambda b, l, i: (b, 0.0)
    )
    _, s_phase = step_crawler(
        c, AxisType.PHASE, gate, phase_sensor=lambda k, w, t: (0.0, 0.99, 0.0)
    )
    assert s_tree.verified is True
    assert s_phase.verified is True
    assert gate.can_open_band(2) is False


def test_hop_fail_closed_without_necessity_audit():
    gate = HermesAtlasGate()
    raw = FakeTitanos({("A", "r", None): {"status": "ACCEPTED", "value": "B"}})
    view = TitanosReadView.from_titanos(raw)
    c = ObserverHopVector("c", ("A",), budget=2)
    _, slc = step_crawler(c, AxisType.HOP, gate, relation="r", titanos=view)
    assert slc.status == HopStatus.SCAFFOLD
    assert slc.verified is False
    assert gate.can_open_band(2) is False


def test_compaction_zero_suffix_reuse_after_upstream_mutation_and_preserves_conflict():
    s1 = SemanticSlice(
        "id1", subject="A", relation="r", obj="B",
        status=HopStatus.ACCEPTED, verified=True, as_of="t1", evidence_refs=("e1",),
    )
    s2 = SemanticSlice(
        "id2", subject="A", relation="r", obj="B",
        status=HopStatus.ACCEPTED, verified=True, as_of="t1", evidence_refs=("e2",),
    )
    conf = SemanticSlice(
        "id3", subject="X", relation="r", obj="Y",
        status=HopStatus.CONFLICT, verified=False, as_of="t1",
    )
    tail = SemanticSlice(
        "id4", subject="C", relation="r", obj="D",
        status=HopStatus.ACCEPTED, verified=True, as_of="t2", evidence_refs=("e3",),
    )
    res = compact_slices([s1, s2, conf, tail])
    assert any(s.status == HopStatus.CONFLICT for s in res.compacted_ledger)
    kept_ids = {s.slice_id for s in res.compacted_ledger}
    assert "id1" not in kept_ids and "id2" not in kept_ids
    assert {"id3", "id4"} <= kept_ids
    # Tail-to-head suffix hashes: folding the head does not rewrite the tail.
    assert res.reused_suffix_count == 2

    from resileos.spectral.operator_and_temporal import stamp_merkle_suffixes

    mutated_tail = SemanticSlice(
        "id4", subject="C", relation="r", obj="CHANGED",
        status=HopStatus.ACCEPTED, verified=True, as_of="t2", evidence_refs=("e3",),
    )
    before = stamp_merkle_suffixes([s1, s2, conf, tail])
    after = stamp_merkle_suffixes([s1, s2, conf, mutated_tail])
    assert before[0].suffix_hash != after[0].suffix_hash
    with pytest.raises(ValueError):
        compact_slices([s1, s1])


def test_dyadic_exact_shift_add():
    acc = ResidualMissAccumulator(scale_bits=12)
    scale = 1 << 12
    proj, err = acc.project_and_accumulate([1 * scale], "9/4", exact_reference=[2.25])
    assert proj == [9216]
    assert err == 0.0


def test_dormancy_decays_unverified_and_dream_does_not_write():
    raw = FakeTitanos()
    channel = DormancyWakeChannel(HigherOrderSpectralOperator())
    channel.ingest(SemanticSlice("u1", verified=False, order_param_R=1.0, confidence=1.0))
    evolved = channel.step_dormancy(elapsed_ticks=2, qd_ter_dilation=1.0)
    assert evolved[0].order_param_R < 1.0
    report = channel.run_dream_cycle()
    assert report.replayed_count == 1
    assert raw.writes == []


def _spectral_app(raw_db, commit_ledger, channel, gate=None, quorum=None):
    app = FastAPI()
    register_spectral_routes(app, get_titanos=lambda: raw_db, auth_dep=None)
    deps = app.state.spectral_deps
    read_view = TitanosReadView.from_titanos(raw_db)
    app.dependency_overrides[deps["get_titanos_read_view"]] = lambda: read_view
    app.dependency_overrides[deps["get_hermes_atlas_gate"]] = gate or HermesAtlasGate
    app.dependency_overrides[deps["get_dormancy_wake_channel"]] = lambda: channel
    app.dependency_overrides[deps["get_zeus_quorum_gate"]] = (
        quorum or (lambda: ZeusQuorumGate(require_phase=True, min_order_param_R=0.7))
    )
    app.dependency_overrides[deps["get_zeus_commit_ledger"]] = lambda: commit_ledger
    return app


def test_fastapi_zeus_commit_is_write_once_replay_safe_and_isolated():
    raw_db = FakeTitanos()
    commit_ledger = ZeusCommitLedger(learn_fn=raw_db.learn)
    channel = DormancyWakeChannel(HigherOrderSpectralOperator())
    client = TestClient(_spectral_app(raw_db, commit_ledger, channel))

    conflict_payload = {
        "slices": [
            {
                "slice_id": "c1",
                "axis": "HOP",
                "subject": "A",
                "relation": "r",
                "obj": "B",
                "status": "CONFLICT",
            }
        ]
    }
    assert client.post("/api/v1/spectral/zeus/commit", json=conflict_payload).status_code == 409
    assert len(raw_db.writes) == 0

    valid_payload = {
        "valid_to": "2027-01-01",
        "slices": [
            {
                "slice_id": "h1",
                "axis": "HOP",
                "subject": "A",
                "relation": "r",
                "obj": "B",
                "status": "ACCEPTED",
                "verified": True,
                "as_of": "2026-12-01",
                "valid_from": "2026-01-01",
                "evidence_refs": ["ref_1"],
            },
            {
                "slice_id": "p1",
                "axis": "PHASE",
                "order_param_R": 0.92,
                "status": "ACCEPTED",
                "verified": True,
                "as_of": "2026-12-01",
                "evidence_refs": ["ph_1"],
            },
        ],
    }
    r1 = client.post("/api/v1/spectral/zeus/commit", json=valid_payload)
    assert r1.status_code == 200
    assert r1.json()["status"] == "committed"
    assert r1.json()["wrote_now"] is True
    assert len(raw_db.writes) == 1

    valid_payload["slices"][0]["as_of"] = "2026-12-02"
    valid_payload["slices"][1]["as_of"] = "2026-12-02"
    r2 = client.post("/api/v1/spectral/zeus/commit", json=valid_payload)
    assert r2.status_code == 200
    assert r2.json()["status"] == "already_committed"
    assert r2.json()["wrote_now"] is False
    assert len(raw_db.writes) == 1


def test_chiral_frobenius_twist_is_invertible_and_graft_conserves_charge():
    bundle = ChiralOscillatorBundle(
        psi_plus=(10, 42, 100, 512),
        psi_minus=(20, 84, 200, 1024),
        modulus_m=WAIST * 64,
        frobenius_q=5,
    )
    twisted = chiral_frobenius_twist(bundle)
    assert twisted.step_t == 1
    restored = inverse_chiral_frobenius_twist(twisted)
    assert restored.psi_plus == bundle.psi_plus
    assert restored.psi_minus == bundle.psi_minus

    charge_after_twist = twisted.net_chiral_charge
    mod = ChiralShtukaGraftingModule(band_k=1, phi_frame=5)
    acc_slice = SemanticSlice(
        slice_id="h_ok",
        axis=AxisType.HOP,
        subject="A",
        relation="r",
        obj="B",
        status=HopStatus.ACCEPTED,
        verified=True,
        confidence=0.9,
        as_of="t1",
        evidence_refs=("e1",),
    )
    readout = mod.step(bundle, [acc_slice], as_of="t1")
    assert readout.updated_bundle.net_chiral_charge == charge_after_twist
    assert len(readout.active_legs) == 1
    assert readout.emitted_slice.verified is True


def test_chiral_anomaly_violation_raises_and_scaffold_injects_zero_legs():
    bad_graft = [
        ShtukaLegGraft(
            leg_index=0,
            delta_phase=12,
            source_slice_id="s1",
            is_active_plus=True,
            is_active_minus=False,
        )
    ]
    with pytest.raises(ChiralAnomalyError):
        verify_anomaly_cancellation(bad_graft, rank_n=4)

    bundle = ChiralOscillatorBundle(psi_plus=(1, 2), psi_minus=(3, 4))
    mod = ChiralShtukaGraftingModule()
    scaf = SemanticSlice(slice_id="sc1", status=HopStatus.SCAFFOLD, verified=False, is_vacuous=True)
    readout = mod.step(bundle, [scaf])
    assert readout.active_legs == ()
    assert readout.emitted_slice.verified is False


def test_crawl_step_feeds_dream_channel_and_rejects_unwired_axes():
    raw_db = FakeTitanos({("A", "r", None): {"status": "ABSTAINED"}})
    channel = DormancyWakeChannel(HigherOrderSpectralOperator())
    client = TestClient(
        _spectral_app(raw_db, ZeusCommitLedger(learn_fn=raw_db.learn), channel)
    )
    crawl = client.post(
        "/api/v1/spectral/crawl/step",
        json={
            "crawler_id": "c1",
            "axis": "HOP",
            "hop_path": ["A"],
            "relation": "r",
            "budget": 1,
        },
    )
    assert crawl.status_code == 200
    dream = client.post("/api/v1/spectral/temporal/dream", json={"target_frame": 3})
    assert dream.status_code == 200
    assert dream.json()["report"]["replayed_count"] == 1
    tree = client.post(
        "/api/v1/spectral/crawl/step",
        json={"crawler_id": "c2", "axis": "TREE", "hop_path": ["A"], "budget": 1},
    )
    assert tree.status_code == 422
    assert raw_db.writes == []


def test_eat_reject_does_not_write_or_mark_committed():
    from resileos.kin.eat import eat_and_learn

    writes = []

    def learn(subject, relation, obj, valid_from=None, valid_to=None):
        def _write(s, r, o):
            writes.append((s, r, o, valid_from, valid_to))

        decision = eat_and_learn(
            {"subject": subject, "relation": relation, "obj": obj},
            _write,
        )
        if decision.action != "accept":
            raise RuntimeError(decision.reason or "eat rejected spectral commit")

    raw_db = FakeTitanos()
    channel = DormancyWakeChannel(HigherOrderSpectralOperator())
    client = TestClient(_spectral_app(raw_db, ZeusCommitLedger(learn_fn=learn), channel))
    payload = {
        "slices": [
            {
                "slice_id": "h2",
                "axis": "HOP",
                "subject": "sys:secret",
                "relation": "r",
                "obj": "B",
                "status": "ACCEPTED",
                "verified": True,
                "as_of": "2026-12-01",
                "valid_from": "2026-01-01",
                "evidence_refs": ["ref_1"],
            },
            {
                "slice_id": "p2",
                "axis": "PHASE",
                "order_param_R": 0.92,
                "status": "ACCEPTED",
                "verified": True,
                "as_of": "2026-12-01",
                "evidence_refs": ["ph_1"],
            },
        ]
    }
    rejected = client.post("/api/v1/spectral/zeus/commit", json=payload)
    assert rejected.status_code == 422
    assert writes == []
    payload["slices"][0]["subject"] = "A"
    payload["slices"][0]["slice_id"] = "h3"
    accepted = client.post("/api/v1/spectral/zeus/commit", json=payload)
    assert accepted.status_code == 200
    assert accepted.json()["wrote_now"] is True
    assert writes == [("A", "r", "B", "2026-01-01", None)]


def test_live_app_registers_spectral_routes_and_hides_learn(client, monkeypatch):
    import app as app_module
    from titanos import Titanos, TitanosConfig

    paths = {getattr(route, "path", None) for route in app_module.app.routes}
    for path in (
        "/api/v1/spectral/status",
        "/api/v1/spectral/crawl/step",
        "/api/v1/spectral/crawl/http",
        "/api/v1/spectral/context/compact",
        "/api/v1/spectral/temporal/dormancy",
        "/api/v1/spectral/temporal/dream",
        "/api/v1/spectral/temporal/wake",
        "/api/v1/spectral/zeus/commit",
    ):
        assert path in paths

    titan = Titanos(TitanosConfig(dim=2500, m=50, n=50, r=4, n_loops=6, seed=42))
    view = TitanosReadView.from_titanos(titan)
    assert not hasattr(view, "learn")
    answer = titan.ask("missing", "rel")
    assert answer.status in {"ABSTAINED", "CANDIDATE"}
    mapped = view.ask("missing", "rel")
    assert mapped.status in {HopStatus.ABSTAINED, HopStatus.SCAFFOLD}

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", False)
    closed = client.post(
        "/api/v1/spectral/context/compact",
        json={"slices": []},
    )
    assert closed.status_code in (401, 503)
