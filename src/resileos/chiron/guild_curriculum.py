"""Four specialized Guild mastery tracks for Chiron Academy."""
from __future__ import annotations

from resileos.chiron.guild_schemas import GuildTrialModule
from resileos.telemetry.metering import TRIAL_STEP_MULTIPLIER

FOUNDATIONAL_TRIAL_IDS: tuple[str, ...] = (
    "trial_01_memory_hall",
    "trial_02_studio_forge",
    "trial_03_spectral_labyrinth",
    "trial_04_styx_arena",
)

GUILD_TRACKS: tuple[GuildTrialModule, ...] = (
    GuildTrialModule(
        guild_trial_id="guild_agent_coder_01",
        sector="agent_sdk",
        title="Agent Engineering & Code Forge",
        description="Author a signed SoulCharter, wire a deterministic runner, and prove fail-closed Styx handling.",
        prerequisite_trial_id="foundational_graduation",
        step_cost_multiplier=TRIAL_STEP_MULTIPLIER,
        max_trial_steps=60,
        starter_kit_triples=(
            ("charter", "requires", "hmac-sha3-256"),
            ("runner", "mode", "deterministic"),
            ("styx", "policy", "fail-closed"),
        ),
        contextual_chips=("Write a Charter", "Run a Dry Test", "Check the Styx Boundary"),
        artifact_validator_key="validate_agent_code",
        minted_crest_skill_id="guild_agent_coder",
        sample_artifact={
            "charter": {
                "soul_id": "guild-practice",
                "allowed_domains": ["localhost"],
                "autonomous_actions": ["read"],
                "gated_actions": ["export_asset"],
                "max_steps_per_run": 8,
            },
            "runner_fn": "deterministic_echo",
            "fail_closed": True,
            "styx_leaks": [],
            "dry_run": {
                "passed": True,
                "tests": [
                    {"name": "read_ok", "passed": True},
                    {"name": "forbidden_export_fails_closed", "passed": True},
                ],
            },
        },
    ),
    GuildTrialModule(
        guild_trial_id="guild_site_architect_01",
        sector="web_forge",
        title="Web & App Site Builder",
        description="Assemble a multi-route site bundle that passes accessibility, route, and link checks.",
        prerequisite_trial_id="foundational_graduation",
        step_cost_multiplier=TRIAL_STEP_MULTIPLIER,
        max_trial_steps=60,
        starter_kit_triples=(
            ("site", "route", "/"),
            ("site", "route", "/about"),
            ("layout", "rule", "mouth-plain"),
        ),
        contextual_chips=("Add a Page", "Check Links", "Review Accessibility"),
        artifact_validator_key="validate_site_bundle",
        minted_crest_skill_id="guild_site_architect",
        sample_artifact={
            "manifest": {
                "lang": "en",
                "routes": [
                    {
                        "path": "/",
                        "title": "Home",
                        "links": ["/about"],
                        "images": [{"src": "hero.png", "alt": "Academy hall"}],
                    },
                    {
                        "path": "/about",
                        "title": "About",
                        "links": ["/"],
                        "images": [],
                    },
                ],
            }
        },
    ),
    GuildTrialModule(
        guild_trial_id="guild_cinema_director_01",
        sector="cinema_studio",
        title="Cinema, Animation & Image Studio",
        description="Chain four locked scenes that keep one character anchor and a verified visual recipe.",
        prerequisite_trial_id="foundational_graduation",
        step_cost_multiplier=TRIAL_STEP_MULTIPLIER,
        max_trial_steps=60,
        starter_kit_triples=(
            ("hero", "anchor", "glass-marble"),
            ("recipe", "lock", "keep"),
            ("sequence", "min_scenes", "4"),
        ),
        contextual_chips=("Lock Character Look", "Add a Scene", "Check Continuity"),
        artifact_validator_key="validate_cinema_sequence",
        minted_crest_skill_id="guild_cinema_director",
        sample_artifact={
            "character_anchor": "hero",
            "scenes": [
                {
                    "id": "s1",
                    "next": "s2",
                    "character_anchor": "hero",
                    "keep_score": 0.92,
                    "recipe_lock": True,
                    "camera": "wide",
                    "lighting": "soft",
                },
                {
                    "id": "s2",
                    "next": "s3",
                    "character_anchor": "hero",
                    "keep_score": 0.88,
                    "recipe_lock": True,
                    "camera": "medium",
                    "lighting": "soft",
                },
                {
                    "id": "s3",
                    "next": "s4",
                    "character_anchor": "hero",
                    "keep_score": 0.81,
                    "recipe_lock": True,
                    "camera": "close",
                    "lighting": "soft",
                },
                {
                    "id": "s4",
                    "next": "",
                    "character_anchor": "hero",
                    "keep_score": 0.79,
                    "recipe_lock": True,
                    "camera": "wide",
                    "lighting": "soft",
                },
            ],
        },
    ),
    GuildTrialModule(
        guild_trial_id="guild_math_prover_01",
        sector="math_proofs",
        title="Formal Math & Proof Communities",
        description="Submit a structural proof cone with clean axioms and zero folk gaps. Lean stays future and external.",
        prerequisite_trial_id="foundational_graduation",
        step_cost_multiplier=TRIAL_STEP_MULTIPLIER,
        max_trial_steps=60,
        starter_kit_triples=(
            ("add", "axiom", "peano"),
            ("comm", "depends_on", "add"),
            ("audit", "lean", "future_external"),
        ),
        contextual_chips=("Add a Definition", "Audit Dependencies", "Clear Folk Gaps"),
        artifact_validator_key="validate_math_proof",
        minted_crest_skill_id="guild_math_prover",
        sample_artifact={
            "headline_id": "add_comm",
            "sorry_count": 0,
            "lean": "future_external",
            "nodes": [
                {
                    "id": "def_add",
                    "provenance": "LEARNED_STRUCTURAL",
                    "axioms": ["peano"],
                    "depends_on": [],
                },
                {
                    "id": "lemma_comm",
                    "provenance": "LEARNED_STRUCTURAL",
                    "axioms": ["equality"],
                    "depends_on": ["def_add"],
                },
            ],
        },
    ),
)

GUILD_BY_ID = {module.guild_trial_id: module for module in GUILD_TRACKS}
GUILD_BY_SECTOR = {module.sector: module for module in GUILD_TRACKS}


def list_guild_tracks() -> list[GuildTrialModule]:
    return list(GUILD_TRACKS)


def get_guild_track(guild_trial_id: str) -> GuildTrialModule:
    module = GUILD_BY_ID.get(str(guild_trial_id or "").strip())
    if module is None:
        raise KeyError(guild_trial_id)
    return module


def get_guild_by_sector(sector: str) -> GuildTrialModule:
    module = GUILD_BY_SECTOR.get(str(sector or "").strip())
    if module is None:
        raise KeyError(sector)
    return module
