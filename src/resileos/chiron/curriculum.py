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

def _app_trial(
    *,
    trial_id: str,
    order_index: int,
    app_target: str,
    title: str,
    subtitle: str,
    href: str,
    chips: tuple[str, str],
    skill: str,
) -> ChironTrialSpec:
    return ChironTrialSpec(
        trial_id=trial_id,
        order_index=order_index,
        app_target=app_target,  # type: ignore[arg-type]
        title=title,
        subtitle=subtitle,
        step_cost_multiplier=TRIAL_STEP_MULTIPLIER,
        max_trial_steps=25,
        seeded_world_triples=(("practice", "room", app_target),),
        contextual_chips=chips,
        completion_predicate={"min_practice_steps": 2},
        reward_skill_id=skill,
        href=href,
        objectives=(
            {"id": "min_practice_steps", "label": "Finish both practice steps in the live app"},
        ),
    )


APP_TRIALS: tuple[ChironTrialSpec, ...] = (
    _app_trial(trial_id="trial_05_souls_talk", order_index=5, app_target="souls_talk", title="Talk with a Soul", subtitle="Open a Soul, speak or type, and keep the reply.", href="/souls?trial=trial_05_souls_talk", chips=("Open a Soul", "Send a turn"), skill="skill:chiron_soul_talk"),
    _app_trial(trial_id="trial_06_hubs_share", order_index=6, app_target="hubs_share", title="Share a hub", subtitle="Open a starter hub and set how a person and a group share.", href="/hubs?trial=trial_06_hubs_share", chips=("Open a starter hub", "Set sharing"), skill="skill:chiron_hub_share"),
    _app_trial(trial_id="trial_07_commons_remix", order_index=7, app_target="commons_remix", title="Remix in Commons", subtitle="Read a shared look and remix one.", href="/commons?trial=trial_07_commons_remix", chips=("Read the feed", "Remix a look"), skill="skill:chiron_commons_remix"),
    _app_trial(trial_id="trial_08_guild_tracks", order_index=8, app_target="guild_tracks", title="Open a guild track", subtitle="See a mastery track and its sector commons.", href="/academy/guilds?trial=trial_08_guild_tracks", chips=("Open a track", "Read the commons"), skill="skill:chiron_guild_track"),
    _app_trial(trial_id="trial_09_proof_receipt", order_index=9, app_target="proof_receipt", title="Check a receipt", subtitle="Open Proof and verify a shared receipt.", href="/proof?trial=trial_09_proof_receipt", chips=("Open Proof", "Verify a receipt"), skill="skill:chiron_proof_check"),
    _app_trial(trial_id="trial_10_files_keep", order_index=10, app_target="files_keep", title="Keep a file", subtitle="Open Files and see a private upload.", href="/files?trial=trial_10_files_keep", chips=("Open Files", "See a private file"), skill="skill:chiron_files_keep"),
    _app_trial(trial_id="trial_11_cinema_cut", order_index=11, app_target="cinema_cut", title="Cut a cinema beat", subtitle="Open the cinema timeline and preview a beat.", href="/studio/cinema?trial=trial_11_cinema_cut", chips=("Open cinema", "Preview a beat"), skill="skill:chiron_cinema_cut"),
    _app_trial(trial_id="trial_12_play_world", order_index=12, app_target="play_world", title="Play the small world", subtitle="Move and gather a star.", href="/game?trial=trial_12_play_world", chips=("Move", "Gather a star"), skill="skill:chiron_play_world"),
    _app_trial(trial_id="trial_13_video_board", order_index=13, app_target="video_board", title="Step a storyboard", subtitle="Open Video and step one frame.", href="/video?trial=trial_13_video_board", chips=("Open Video", "Step a frame"), skill="skill:chiron_video_board"),
    _app_trial(trial_id="trial_14_docs_read", order_index=14, app_target="docs_read", title="Read the docs", subtitle="Open Docs and find the Chat guide.", href="/docs?trial=trial_14_docs_read", chips=("Open Docs", "Find Chat"), skill="skill:chiron_docs_read"),
    _app_trial(trial_id="trial_15_improve_report", order_index=15, app_target="improve_report", title="Report a problem", subtitle="Open the improvement queue.", href="/improve?trial=trial_15_improve_report", chips=("Open improvements", "Read a report"), skill="skill:chiron_improve_report"),
)

TRIALS = TRIALS + APP_TRIALS

TRIAL_BY_ID = {spec.trial_id: spec for spec in TRIALS}


def list_trials() -> list[ChironTrialSpec]:
    return list(TRIALS)


def get_trial(trial_id: str) -> ChironTrialSpec:
    spec = TRIAL_BY_ID.get(str(trial_id or "").strip())
    if spec is None:
        raise KeyError(trial_id)
    return spec
