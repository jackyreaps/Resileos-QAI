"""Deterministic world-brief compiler. No network model call.

Turns a short creator brief into locations, lore triples, and a quest
using genre templates plus tokens pulled from the brief.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

from resileos.worlds.schemas import COVER_RECIPES, WORLD_GENRES, WorldQuestTrigger

_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9_]{2,}")

_GENRE_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("mystery_investigation", ("mystery", "clue", "detective", "investigate", "vault", "seal")),
    ("rpg_campaign", ("rpg", "quest", "campaign", "dragon", "party", "dungeon")),
    ("logic_arena", ("logic", "proof", "puzzle", "arena", "theorem")),
    ("specialist_hub", ("guild", "specialist", "atelier", "clinic", "studio")),
    ("collaborative_sandbox", ("sandbox", "collab", "build", "together", "hub")),
)

_TEMPLATES: dict[str, dict[str, Any]] = {
    "mystery_investigation": {
        "locations": ("harbor", "archive", "oracle_vault"),
        "cover": COVER_RECIPES[1],
        "triples": (
            ("harbor", "contains", "notice_board"),
            ("notice_board", "reveals", "bronze_seal_mark"),
            ("archive", "holds", "tide_ledger"),
            ("tide_ledger", "names", "keeper_mira"),
            ("keeper_mira", "guards", "oracle_vault"),
        ),
        "quest": ("quest:unlock_oracle_vault", "Unlock the Oracle Vault", ["bronze_seal_mark", "keeper_mira"]),
    },
    "rpg_campaign": {
        "locations": ("village", "ridge", "keep"),
        "cover": COVER_RECIPES[0],
        "triples": (
            ("village", "contains", "elder_map"),
            ("elder_map", "reveals", "ridge_pass"),
            ("ridge", "holds", "signal_fire"),
            ("signal_fire", "opens", "keep_gate"),
            ("keep", "guards", "oath_stone"),
        ),
        "quest": ("quest:claim_oath_stone", "Claim the Oath Stone", ["ridge_pass", "keep_gate"]),
    },
    "logic_arena": {
        "locations": ("gate", "lattice", "podium"),
        "cover": COVER_RECIPES[2],
        "triples": (
            ("gate", "contains", "axiom_card"),
            ("axiom_card", "implies", "mid_lemma"),
            ("lattice", "holds", "mid_lemma"),
            ("mid_lemma", "implies", "final_seal"),
            ("podium", "requires", "final_seal"),
        ),
        "quest": ("quest:close_the_proof", "Close the Proof", ["mid_lemma", "final_seal"]),
    },
    "collaborative_sandbox": {
        "locations": ("meadow", "workshop", "commons"),
        "cover": COVER_RECIPES[3],
        "triples": (
            ("meadow", "contains", "shared_marker"),
            ("workshop", "holds", "build_kit"),
            ("commons", "hosts", "open_table"),
            ("shared_marker", "connects", "open_table"),
            ("build_kit", "enables", "first_shelter"),
        ),
        "quest": ("quest:raise_first_shelter", "Raise the First Shelter", ["build_kit", "first_shelter"]),
    },
    "specialist_hub": {
        "locations": ("atelier", "library", "review_hall"),
        "cover": COVER_RECIPES[4],
        "triples": (
            ("atelier", "contains", "kit_index"),
            ("library", "holds", "method_scroll"),
            ("method_scroll", "teaches", "review_rite"),
            ("review_hall", "requires", "review_rite"),
            ("kit_index", "lists", "method_scroll"),
        ),
        "quest": ("quest:earn_review_rite", "Earn the Review Rite", ["method_scroll", "review_rite"]),
    },
}


def infer_genre(brief: str, fallback: str = "collaborative_sandbox") -> str:
    text = str(brief or "").lower()
    for genre, hints in _GENRE_HINTS:
        if any(hint in text for hint in hints):
            return genre
    return fallback if fallback in WORLD_GENRES else "collaborative_sandbox"


def _tokens(brief: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for match in _TOKEN.findall(str(brief or "")):
        token = match.lower()
        if token in seen or token in {"the", "and", "with", "from", "that", "this", "world"}:
            continue
        seen.add(token)
        out.append(token)
    return out


def draft_from_brief(
    brief: str,
    *,
    genre: str | None = None,
    title: str | None = None,
    creator_handle: str = "creator",
) -> dict[str, Any]:
    """Return a creator-ready world draft compiled from a brief."""
    chosen = genre if genre in WORLD_GENRES else infer_genre(brief)
    template = _TEMPLATES[chosen]
    tokens = _tokens(brief)
    triples = [list(item) for item in template["triples"]]
    if tokens:
        extra_loc = tokens[0]
        extra_fact = tokens[1] if len(tokens) > 1 else f"{extra_loc}_mark"
        triples.append([extra_loc, "contains", extra_fact])
        triples.append([template["locations"][0], "connects", extra_loc])
    trigger_id, quest_title, required = template["quest"]
    if tokens and len(tokens) > 1:
        required = list(required) + [tokens[1] if len(tokens) > 1 else tokens[0]]
        required = list(dict.fromkeys(required))
    digest = hashlib.sha3_256(str(brief or chosen).encode("utf-8")).hexdigest()[:8]
    quest = WorldQuestTrigger(
        trigger_id=trigger_id,
        title=quest_title,
        required_derivations=list(required),
        reward_trophy_id=f"trophy:{chosen}:{digest}",
        reward_xp_steps=10,
    )
    world_title = title or (brief.strip().split(".")[0][:48] if brief.strip() else f"{chosen.replace('_', ' ').title()}")
    return {
        "title": world_title or "Untitled World",
        "summary": (brief.strip() or f"A {chosen.replace('_', ' ')} world compiled from the starter template.")[:280],
        "genre": chosen,
        "cover_recipe_id": template["cover"],
        "world_triples": triples,
        "quest_triggers": [quest.to_dict()],
        "recommended_soul_skills": ["skill:fact_audit"] if chosen == "mystery_investigation" else [],
        "creator_handle": creator_handle,
        "assist": {
            "engine": "world_brief_compiler",
            "model_call": False,
            "genre_inferred": chosen,
            "tokens": tokens[:8],
        },
    }
