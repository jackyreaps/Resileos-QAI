"""Starter public worlds so the lobby is usable before anyone publishes."""
from __future__ import annotations

from typing import Any

from resileos.worlds.assist import _TEMPLATES
from resileos.worlds.schemas import COVER_RECIPES, WorldGameManifest, WorldQuestTrigger, world_id_for

SEED_CREATOR_ID = "resileos"
SEED_CREATOR_HANDLE = "resileos"
SEED_CHECKPOINT = "seed:worldforge:v1"

_SEED_COPY: dict[str, tuple[str, str]] = {
    "mystery_investigation": (
        "The Bronze Seal",
        "Follow harbor notices and the tide ledger to open the oracle vault.",
    ),
    "rpg_campaign": (
        "Ridge Oath",
        "Carry the elder map across the ridge and claim the oath stone.",
    ),
    "logic_arena": (
        "Lattice Proof",
        "Chain the axiom card through the mid lemma and close the proof.",
    ),
    "collaborative_sandbox": (
        "Open Meadow",
        "Share the build kit and raise the first shelter together.",
    ),
    "specialist_hub": (
        "Review Atelier",
        "Read the method scroll and earn the review rite.",
    ),
}


def seed_manifests() -> list[WorldGameManifest]:
    rows: list[WorldGameManifest] = []
    for genre, template in _TEMPLATES.items():
        title, summary = _SEED_COPY[genre]
        slug = genre.replace("_", "-")
        world_id = world_id_for(SEED_CREATOR_ID, slug, SEED_CHECKPOINT)
        trigger_id, quest_title, required = template["quest"]
        rows.append(
            WorldGameManifest(
                world_id=world_id,
                creator_id=SEED_CREATOR_ID,
                creator_handle=SEED_CREATOR_HANDLE,
                title=title,
                summary=summary,
                genre=genre,  # type: ignore[arg-type]
                cover_recipe_id=str(template.get("cover") or COVER_RECIPES[0]),
                world_triples=[tuple(item) for item in template["triples"]],  # type: ignore[misc]
                quest_triggers=[
                    WorldQuestTrigger(
                        trigger_id=trigger_id,
                        title=quest_title,
                        required_derivations=list(required),
                        reward_trophy_id=f"trophy:seed:{genre}",
                    )
                ],
                recommended_soul_skills=["skill:fact_audit"] if genre == "mystery_investigation" else [],
                checkpoint_hash=SEED_CHECKPOINT,
                slug=slug,
            )
        )
    return rows


def seed_bundles() -> list[dict[str, Any]]:
    return [item.to_rslz_bundle() for item in seed_manifests()]
