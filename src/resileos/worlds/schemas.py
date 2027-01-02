"""Portable ``world:game`` manifests, quest triggers, and creator metrics."""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Mapping

WorldGenre = Literal[
    "mystery_investigation",
    "rpg_campaign",
    "logic_arena",
    "collaborative_sandbox",
    "specialist_hub",
]

WORLD_GENRES: tuple[WorldGenre, ...] = (
    "mystery_investigation",
    "rpg_campaign",
    "logic_arena",
    "collaborative_sandbox",
    "specialist_hub",
)

GENRE_LABELS: dict[str, str] = {
    "mystery_investigation": "Mystery Investigation",
    "rpg_campaign": "RPG Campaign",
    "logic_arena": "Logic Arena",
    "collaborative_sandbox": "Collaborative Sandbox",
    "specialist_hub": "Specialist Hub",
}

COVER_RECIPES: tuple[str, ...] = (
    "recipe:harbor_dusk",
    "recipe:oracle_vault",
    "recipe:logic_lattice",
    "recipe:sandbox_meadow",
    "recipe:guild_atelier",
)


def _as_triple(item: Any) -> tuple[str, str, str]:
    if isinstance(item, Mapping):
        return (
            str(item.get("subject") or item.get("s") or ""),
            str(item.get("relation") or item.get("r") or ""),
            str(item.get("object") or item.get("obj") or item.get("o") or ""),
        )
    values = list(item or ())
    while len(values) < 3:
        values.append("")
    return (str(values[0]), str(values[1]), str(values[2]))


def world_id_for(creator_id: str, slug: str, initial_cp: str) -> str:
    """Deterministic SHA3-256[:16] of ``(creator_id, slug, initial_cp)``."""
    blob = f"{creator_id}:{slug}:{initial_cp}".encode("utf-8")
    return hashlib.sha3_256(blob).hexdigest()[:16]


@dataclass(frozen=True)
class WorldQuestTrigger:
    trigger_id: str
    title: str
    required_derivations: list[str]
    reward_trophy_id: str
    reward_xp_steps: int = 10

    def to_dict(self) -> dict[str, Any]:
        return {
            "trigger_id": self.trigger_id,
            "title": self.title,
            "required_derivations": list(self.required_derivations),
            "reward_trophy_id": self.reward_trophy_id,
            "reward_xp_steps": int(self.reward_xp_steps),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "WorldQuestTrigger":
        row = dict(data or {})
        return cls(
            trigger_id=str(row.get("trigger_id") or ""),
            title=str(row.get("title") or ""),
            required_derivations=[str(item) for item in (row.get("required_derivations") or [])],
            reward_trophy_id=str(row.get("reward_trophy_id") or ""),
            reward_xp_steps=int(row.get("reward_xp_steps") or 10),
        )


@dataclass(frozen=True)
class WorldGameManifest:
    world_id: str
    creator_id: str
    creator_handle: str
    title: str
    summary: str
    genre: WorldGenre
    cover_recipe_id: str
    world_triples: list[tuple[str, str, str]]
    quest_triggers: list[WorldQuestTrigger] = field(default_factory=list)
    recommended_soul_skills: list[str] = field(default_factory=list)
    forked_from_world_id: str | None = None
    checkpoint_hash: str = ""
    slug: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["world_triples"] = [list(item) for item in self.world_triples]
        payload["quest_triggers"] = [item.to_dict() for item in self.quest_triggers]
        payload["recommended_soul_skills"] = list(self.recommended_soul_skills)
        return payload

    def to_rslz_bundle(self) -> dict[str, Any]:
        return {
            "namespace": f"world:game:{self.world_id}",
            "manifest": self.to_dict(),
            "triples": [list(item) for item in self.world_triples],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "WorldGameManifest":
        row = dict(data or {})
        genre = str(row.get("genre") or "collaborative_sandbox")
        if genre not in WORLD_GENRES:
            genre = "collaborative_sandbox"
        triples = [_as_triple(item) for item in (row.get("world_triples") or row.get("triples") or [])]
        quests = [
            item if isinstance(item, WorldQuestTrigger) else WorldQuestTrigger.from_dict(item)
            for item in (row.get("quest_triggers") or [])
        ]
        forked = row.get("forked_from_world_id")
        return cls(
            world_id=str(row.get("world_id") or ""),
            creator_id=str(row.get("creator_id") or ""),
            creator_handle=str(row.get("creator_handle") or ""),
            title=str(row.get("title") or ""),
            summary=str(row.get("summary") or ""),
            genre=genre,  # type: ignore[arg-type]
            cover_recipe_id=str(row.get("cover_recipe_id") or COVER_RECIPES[0]),
            world_triples=triples,
            quest_triggers=quests,
            recommended_soul_skills=[str(item) for item in (row.get("recommended_soul_skills") or [])],
            forked_from_world_id=str(forked) if forked else None,
            checkpoint_hash=str(row.get("checkpoint_hash") or ""),
            slug=str(row.get("slug") or ""),
        )


@dataclass(frozen=True)
class VerifiableCreatorMetrics:
    target_id: str
    target_type: Literal["world_shard", "soul_stack"]
    verified_quest_clears: int
    active_visiting_souls: int
    fork_remix_count: int
    structural_integrity_score: float
    popularity_rank_score: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
