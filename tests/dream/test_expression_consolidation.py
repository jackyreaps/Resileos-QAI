"""Packet 1 dream-expression consolidation, Mouth invariants, and .rslz revert."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from resileos.dream.expression_consolidator import DreamExpressionConsolidator
from resileos.dream.mouth_router import InvariantViolation, MouthRouter
from resileos.dream.schemas import (
    AphroditeStyleRule,
    StudioVisualRecipe,
    VideoRecipe,
    VoiceRecipe,
    resolve_tier,
)
from resileos.mouth.egress_guard import render_with_aphrodite_guard
from resileos.spectral.types_and_proxy import TitanosReadView
from resileos.storage.rslz_store import RslzStore, StoreError
from resileos.studio.visual_recipe_graph import get_best_recipe, record_studio_signal

ROOT = Path(__file__).resolve().parents[2]


class FakeTitanos:
    def __init__(self, facts=None):
        self.facts = list(
            facts
            or [
                ("world:france", "capital", "world:paris"),
                ("world:alice", "works_at", "world:acme"),
                ("user:hub1", "stated", "checkpoint_hash is a string"),
                ("world:vault", "count", "42"),
            ]
        )
        self.learn_calls = 0

    def ask(self, node, relation, as_of=None):
        return {"status": "ABSTAINED", "value": None}

    def learn(self, *args, **kwargs):
        self.learn_calls += 1
        raise AssertionError("dream consolidation must not call learn")


def _view(facts=None, turns=None, studio=None, video=None, voice=None) -> TitanosReadView:
    raw = FakeTitanos(facts)
    return TitanosReadView.from_titanos(
        raw,
        turns=turns or [],
        studio_events=studio or [],
        video_events=video or [],
        voice_events=voice or [],
    )


def _rule(**overrides) -> AphroditeStyleRule:
    payload = dict(
        rule_id="test",
        hub_id="hub1",
        pattern_type="lexicon_alias",
        trigger_context="domain:security",
        source_phrase="SHA-256",
        preferred_expression="SHA-256 => the hash",
        attestation="LEARNED_STRUCTURAL",
        support_count=5,
        confidence=0.9,
        checkpoint_hash="abc",
    )
    payload.update(overrides)
    return AphroditeStyleRule(**payload)


def _studio_event(lighting: str, signal: str, **extra):
    row = {
        "hub_id": "hub-1",
        "modality": "medallion_avatar",
        "character_anchor": "hero",
        "signal": signal,
        "parameters": {
            "lighting": lighting,
            "tone_mapping": extra.get("tone_mapping", "aces"),
            "bloom": extra.get("bloom", "soft"),
            "ambient_occlusion": extra.get("ambient_occlusion", "ssao"),
            "contact_shadows": extra.get("contact_shadows", "on"),
            "volumetric_fog": extra.get("volumetric_fog", "low"),
            "color_grading": extra.get("color_grading", "warm"),
            "palette": extra.get("palette", ["#0F172A", "#38BDF8"]),
        },
        "render_tier": extra.get("render_tier", "2d_medallion"),
        "equipped_costume": extra.get("equipped_costume"),
    }
    return row


@pytest.fixture
def store():
    held = RslzStore()
    return held


@pytest.fixture
def consolidator(store):
    view = _view()
    return DreamExpressionConsolidator(view, store, MouthRouter())


class TestConsolidatorIsolation:
    def test_read_view_has_no_learn_or_write_path(self):
        view = _view()
        assert not hasattr(view, "learn")
        with pytest.raises(AttributeError):
            view.learn = lambda *a, **k: None  # type: ignore[attr-defined]

    def test_consolidator_never_mutates_core_facts(self, store):
        raw = FakeTitanos()
        view = TitanosReadView.from_titanos(raw, turns=[], studio_events=[])
        before = view.snapshot_facts()
        consolidator = DreamExpressionConsolidator(view, store, MouthRouter())
        consolidator.run_dream_cycle("hub1")
        assert view.snapshot_facts() == before
        assert raw.learn_calls == 0
        assert raw.facts[0][0] == "world:france"

    def test_style_and_visual_triples_stay_in_isolated_namespaces(self):
        rule = _rule(attestation="CANDIDATE_DREAM", preferred_expression="proof chain")
        visual = StudioVisualRecipe(
            recipe_id="vis1",
            hub_id="hub1",
            modality="medallion_avatar",
            character_anchor="hero",
            parameters={"lighting": "rim_amber"},
            keep_score=0.8,
            kept_count=4,
            discarded_count=1,
            attestation="CANDIDATE_DREAM",
            checkpoint_hash="abc",
        )
        video = VideoRecipe(
            recipe_id="vid1",
            style="plain",
            pacing="steady",
            shot_count=3,
            audio_mood="calm",
            voice_register="plain",
            transition_style="cut",
            keep_score=1.0,
            checkpoint_hash="abc",
        )
        voice = VoiceRecipe(
            recipe_id="voi1",
            soul_id="hub1",
            stt_engine="local",
            tts_voice="plain",
            tts_rate=1.0,
            prefers_voice=True,
            avg_response_len=12.0,
            keep_score=1.0,
            checkpoint_hash="abc",
        )
        assert rule.to_triple()[0].startswith("style:")
        assert visual.to_triple()[0].startswith("visual:")
        assert video.to_triple()[0].startswith("video:")
        assert voice.to_triple()[0].startswith("voice:")
        view = _view()
        subjects = {row["subject"] for row in view.get_facts("hub1")}
        assert not any(subject.startswith(("style:", "visual:", "video:", "voice:")) for subject in subjects)

    def test_candidates_are_not_auto_promoted(self, store):
        turns = [
            {"hub_id": "hub1", "confirmed": True, "user_text": "call hash sequence tamper-evident proof chain", "domain": "security"},
            {"hub_id": "hub1", "confirmed": True, "user_text": "call hash sequence tamper-evident proof chain", "domain": "security"},
        ]
        view = _view(turns=turns)
        consolidator = DreamExpressionConsolidator(view, store, MouthRouter())
        diff = consolidator.run_dream_cycle("hub1")
        assert diff.verbal_proposals
        assert all(rule.attestation == "CANDIDATE_DREAM" for rule in diff.verbal_proposals)
        assert store.active_items("hub1", "style") == []


class TestConflictGate:
    def test_conflicts_with_core_facts_is_deterministic_and_blocks_number_drift(self):
        view = _view()
        assert view.conflicts_with_core_facts("hub1", "vault count is 43") is True
        assert view.conflicts_with_core_facts("hub1", "tamper-evident proof chain") is False

    def test_negating_a_known_edge_is_blocked(self):
        view = _view()
        assert view.conflicts_with_core_facts("hub1", "alice does not work at acme") is True

    def test_conflicting_phrasing_is_not_staged(self, store):
        turns = [
            {"hub_id": "hub1", "confirmed": True, "preferred_expression": "vault count is 43", "pattern_type": "phrasing_template", "domain": "security"},
            {"hub_id": "hub1", "confirmed": True, "preferred_expression": "vault count is 43", "pattern_type": "phrasing_template", "domain": "security"},
        ]
        view = _view(turns=turns)
        diff = DreamExpressionConsolidator(view, store, MouthRouter()).run_dream_cycle("hub1")
        assert diff.verbal_proposals == []

    def test_conflicts_source_has_no_model_call(self):
        text = (ROOT / "src/resileos/spectral/types_and_proxy.py").read_text(encoding="utf-8")
        tree = ast.parse(text)
        fn = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "conflicts_with_core_facts")
        called = {n.attr for n in ast.walk(fn) if isinstance(n, ast.Attribute)} | {
            n.id for n in ast.walk(fn) if isinstance(n, ast.Name)
        }
        for banned in ("complete", "openai", "groq", "llm", "generate"):
            assert banned not in {name.lower() for name in called}


class TestMouthInvariant:
    def test_entity_stripped_blocks(self):
        raw = {
            "type": "proof",
            "domain": "security",
            "entities": ["SHA-256"],
            "numbers": [42],
            "edges": [("A", "derives", "B")],
            "raw_text": "SHA-256 confirms 42 blocks. A derives B.",
            "gate_status": "VERIFIED",
        }
        with pytest.raises(InvariantViolation):
            MouthRouter().render(raw, [_rule()])

    def test_fallback_to_raw_on_violation(self):
        raw = {"type": "lookup", "entities": ["X"], "numbers": [1], "edges": [], "raw_text": "X is 1."}
        bad = _rule(
            trigger_context="domain:general",
            preferred_expression="X => the item",
            source_phrase="X",
        )
        result = MouthRouter().render_safe(raw, [bad])
        assert result["display_text"] == "X is 1."

    def test_guard_preserves_numbers_entities_and_abstention(self):
        payload = {
            "base_text": "ABSTAINED: no row for widget 7.",
            "raw_text": "ABSTAINED: no row for widget 7.",
            "entities": ["widget"],
            "numbers": [7],
            "edges": [],
            "gate_status": "ABSTAINED",
            "invariant_tokens": ["ABSTAINED", "widget", "7"],
            "type": "abstention",
        }
        styled = render_with_aphrodite_guard(payload, [])
        assert "ABSTAINED" in styled
        assert "widget" in styled
        assert "7" in styled

    def test_safe_rule_rewrites_surface_only(self):
        raw = {
            "type": "proof",
            "domain": "security",
            "entities": ["SHA-256"],
            "numbers": [42],
            "edges": [("A", "derives", "B")],
            "raw_text": "SHA-256 confirms 42 blocks. A derives B.",
        }
        rule = _rule(preferred_expression="confirms => verifies", source_phrase="confirms")
        out = MouthRouter().render(raw, [rule])
        assert "SHA-256" in out["display_text"]
        assert "42" in out["display_text"]
        assert out["entities"] == ["SHA-256"]
        assert out["numbers"] == [42]


class TestVisualConvergence:
    def test_rim_amber_wins_over_flat_neon(self, store):
        events = [_studio_event("rim_amber", "KEEP")] * 4 + [_studio_event("flat_neon", "DISCARD")] * 2
        view = _view(studio=events)
        result = DreamExpressionConsolidator(view, store, MouthRouter()).run_consolidation_cycle("hub-1")
        recipe = result.visual_proposals[0]
        assert recipe.parameters["lighting"] == "rim_amber"
        assert recipe.keep_score == 0.667
        assert recipe.attestation == "CANDIDATE_DREAM"
        assert recipe.render_tier == "2d_medallion"
        for key in ("lighting", "tone_mapping", "bloom", "ambient_occlusion", "contact_shadows", "volumetric_fog", "color_grading"):
            assert key in recipe.parameters

    def test_keep_discard_margin_prefers_kept_value(self, store):
        events = [
            _studio_event("rim_amber", "KEEP"),
            _studio_event("rim_amber", "KEEP"),
            _studio_event("flat_neon", "DISCARD"),
        ]
        view = _view(studio=events)
        recipe = DreamExpressionConsolidator(view, store, MouthRouter()).run_dream_cycle("hub-1").visual_proposals[0]
        assert recipe.parameters["lighting"] == "rim_amber"

    def test_resolve_tier_and_costume_defaults(self):
        assert resolve_tier("2d_medallion", {}) == "2d_medallion"
        assert resolve_tier("3d_high_fidelity", {"low_power": True}) == "2d_medallion"
        assert resolve_tier("nope", {}) == "2d_medallion"
        recipe = StudioVisualRecipe(
            recipe_id="r",
            hub_id="h",
            modality="konva_scene",
            character_anchor="hero",
            parameters={},
            keep_score=1.0,
            kept_count=1,
            discarded_count=0,
            attestation="CANDIDATE_DREAM",
            checkpoint_hash="abc",
        )
        assert recipe.render_tier == "2d_medallion"
        assert recipe.equipped_costume is None


class TestCheckpointReversibility:
    def test_approve_then_revert_restores_bit_for_bit(self, store):
        turns = [
            {"hub_id": "hub1", "confirmed": True, "user_text": "call hash sequence tamper-evident proof chain", "domain": "security"},
            {"hub_id": "hub1", "confirmed": True, "user_text": "call hash sequence tamper-evident proof chain", "domain": "security"},
        ]
        view = _view(turns=turns)
        diff = DreamExpressionConsolidator(view, store, MouthRouter()).run_dream_cycle("hub1")
        item_id = diff.verbal_proposals[0].rule_id
        state_before = store.snapshot_state("hub1")
        bytes_before = store.snapshot_bytes("hub1")
        chain_before = len(store.chain("hub1"))
        store.approve_item("hub1", item_id, category="verbal")
        assert store.snapshot_state("hub1") != state_before
        store.revert_item("hub1", item_id, category="verbal")
        assert store.snapshot_state("hub1") == state_before
        assert store.snapshot_bytes("hub1") == bytes_before
        actions = [entry["action"] for entry in store.chain("hub1")]
        assert actions.count("approve") == 1
        assert actions.count("revert") == 1
        assert len(store.chain("hub1")) == chain_before + 2

    def test_approve_is_required_human_gate(self, store):
        with pytest.raises(StoreError):
            store.approve_item("hub1", "missing")

    def test_staged_revert_does_not_drop_checkpoints(self, store):
        turns = [
            {"hub_id": "hub1", "confirmed": True, "user_text": "call hash sequence tamper-evident proof chain", "domain": "security"},
            {"hub_id": "hub1", "confirmed": True, "user_text": "call hash sequence tamper-evident proof chain", "domain": "security"},
        ]
        view = _view(turns=turns)
        diff = DreamExpressionConsolidator(view, store, MouthRouter()).run_dream_cycle("hub1")
        before = store.current_checkpoint_hash("hub1")
        chain_len = len(store.chain("hub1"))
        store.revert_item("hub1", diff.verbal_proposals[0].rule_id, category="verbal")
        assert store.current_checkpoint_hash("hub1") == before
        assert len(store.chain("hub1")) == chain_len


class TestRecipeGraph:
    def test_record_and_lookup_learned_recipe(self, store):
        record_studio_signal(
            "hub1",
            modality="medallion_avatar",
            character_anchor="hero",
            parameters={"lighting": "rim_amber"},
            signal="KEEP",
            store=store,
        )
        assert get_best_recipe("hub1", "medallion_avatar", "hero", store=store) is None
        view = _view(studio=store.studio_events("hub1") + [_studio_event("rim_amber", "KEEP")])
        # Need two keeps? one keep is enough for visual distill.
        diff = DreamExpressionConsolidator(
            _view(studio=store.studio_events("hub1")),
            store,
            MouthRouter(),
        ).run_dream_cycle("hub1")
        recipe_id = diff.visual_proposals[0].recipe_id
        store.approve_item("hub1", recipe_id, category="visual")
        best = get_best_recipe("hub1", "medallion_avatar", "hero", store=store)
        assert best is not None
        assert best["parameters"]["lighting"] == "rim_amber"


class TestStandingInvariants:
    def test_dream_modules_never_call_learn_or_write_scars(self):
        for rel in (
            "src/resileos/dream/expression_consolidator.py",
            "src/resileos/dream/mouth_router.py",
            "src/resileos/dream/schemas.py",
            "src/resileos/storage/rslz_store.py",
            "src/resileos/studio/visual_recipe_graph.py",
            "src/resileos/mouth/egress_guard.py",
            "src/resileos/api/routes/hub_updates.py",
        ):
            tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
            used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {
                n.id for n in ast.walk(tree) if isinstance(n, ast.Name)
            }
            for banned in ("learn", "learn_fn", "write_scar", "add_scar"):
                assert banned not in used, (rel, banned)

    def test_world_engine_files_untouched_by_this_packet(self):
        text = (ROOT / "src/resileos/kin/world_engine.py").read_text(encoding="utf-8")
        assert "Never calls learn" in text
