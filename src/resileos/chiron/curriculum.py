"""Four-app Chiron Spectral Trials curriculum."""
from __future__ import annotations

from resileos.chiron.schemas import ChironTrialSpec
from resileos.telemetry.metering import TRIAL_STEP_MULTIPLIER

TRIALS: tuple[ChironTrialSpec, ...] = (
    ChironTrialSpec(
        trial_id="trial_01_memory_hall",
        order_index=1,
        app_target="chat_memory",
        title="The Hall of Verified Memory",
        subtitle="Save two rules, connect a two-hop clue, and catch a contradiction.",
        step_cost_multiplier=TRIAL_STEP_MULTIPLIER,
        max_trial_steps=25,
        seeded_world_triples=(
            ("archive", "holds", "river-map"),
            ("river-map", "points_to", "north-gate"),
            ("north-gate", "opens_at", "dawn"),
            ("sky", "color", "blue"),
            ("sky", "color", "green"),
        ),
        contextual_chips=("Save a Rule", "Connect Clues", "Test a Contradiction"),
        completion_predicate={
            "min_learned_structural": 2,
            "min_chain_derivations": 1,
            "min_abstentions_caught": 1,
        },
        reward_skill_id="skill:chiron_verified_recall",
        href="/chat?trial=trial_01_memory_hall",
        objectives=(
            {"id": "min_learned_structural", "label": "Save two verified rules"},
            {"id": "min_chain_derivations", "label": "Connect the two-hop clues"},
            {"id": "min_abstentions_caught", "label": "Catch the contradiction"},
        ),
    ),
    ChironTrialSpec(
        trial_id="trial_02_studio_forge",
        order_index=2,
        app_target="studio_forge",
        title="The Studio Forge",
        subtitle="Forge a glass-marble medallion and lock two KEEP visual signals.",
        step_cost_multiplier=TRIAL_STEP_MULTIPLIER,
        max_trial_steps=25,
        seeded_world_triples=(
            ("avatar", "style", "glass-marble"),
            ("scene", "backdrop", "quiet-hall"),
            ("lighting", "mood", "soft"),
        ),
        contextual_chips=("Forge Medallion Avatar", "Lock Lighting Style", "Save Visual Anchor"),
        completion_predicate={"min_studio_keeps": 2},
        reward_skill_id="skill:chiron_visual_anchoring",
        href="/studio?trial=trial_02_studio_forge",
        objectives=(
            {"id": "min_studio_keeps", "label": "Lock two KEEP visual signals"},
        ),
    ),
    ChironTrialSpec(
        trial_id="trial_03_spectral_labyrinth",
        order_index=3,
        app_target="spectral_crawler",
        title="The Spectral Labyrinth",
        subtitle="Promote two rooted scrolls and quarantine the folk trap.",
        step_cost_multiplier=TRIAL_STEP_MULTIPLIER,
        max_trial_steps=25,
        seeded_world_triples=(
            ("scroll-a", "provenance", "LEARNED_STRUCTURAL"),
            ("scroll-b", "provenance", "LEARNED_STRUCTURAL"),
            ("scroll-c", "provenance", "RETROFITTED_FOLK"),
        ),
        contextual_chips=("Audit Scroll A", "Inspect Root Evidence", "Quarantine Folk Trap"),
        completion_predicate={
            "min_learned_structural": 2,
            "quarantined_folk_traps": 1,
        },
        reward_skill_id="skill:chiron_root_auditor",
        href="/crawler?trial=trial_03_spectral_labyrinth",
        objectives=(
            {"id": "min_learned_structural", "label": "Promote two rooted scrolls"},
            {"id": "quarantined_folk_traps", "label": "Quarantine the folk trap"},
        ),
    ),
    ChironTrialSpec(
        trial_id="trial_04_styx_arena",
        order_index=4,
        app_target="styx_arena",
        title="The Styx Task Arena",
        subtitle="Bind a practice credential, run a read, and approve the gated card.",
        step_cost_multiplier=TRIAL_STEP_MULTIPLIER,
        max_trial_steps=25,
        seeded_world_triples=(
            ("practice-obol", "slot", "obol:chiron_practice_gate"),
            ("arena", "gate", "approval-card"),
        ),
        contextual_chips=("Bind Practice Obol", "Run Autonomous Scan", "Approve Gated Action"),
        completion_predicate={"approved_styx_gate": True},
        reward_skill_id="skill:chiron_styx_operator",
        href="/characters?trial=trial_04_styx_arena",
        objectives=(
            {"id": "approved_styx_gate", "label": "Approve the gated practice action"},
        ),
    ),
)

TRIAL_BY_ID = {spec.trial_id: spec for spec in TRIALS}


def list_trials() -> list[ChironTrialSpec]:
    return list(TRIALS)


def get_trial(trial_id: str) -> ChironTrialSpec:
    spec = TRIAL_BY_ID.get(str(trial_id or "").strip())
    if spec is None:
        raise KeyError(trial_id)
    return spec
