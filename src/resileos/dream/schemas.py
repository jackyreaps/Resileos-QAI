"""Frozen schemas for isolated dream-expression namespaces."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Mapping

PatternType = Literal["lexicon_alias", "phrasing_template", "tone_weight", "analogy_anchor"]
ModalityType = Literal["medallion_avatar", "konva_scene", "proof_diagram", "world_backdrop"]
AttestationType = Literal["CANDIDATE_DREAM", "LEARNED_STRUCTURAL", "REVERTED"]
RenderTier = Literal["2d_medallion", "2d_articulated", "25d_physics", "3d_high_fidelity"]

RENDER_TIERS: tuple[RenderTier, ...] = (
    "2d_medallion",
    "2d_articulated",
    "25d_physics",
    "3d_high_fidelity",
)
VISUAL_PARAMETER_KEYS: tuple[str, ...] = (
    "lighting",
    "tone_mapping",
    "bloom",
    "ambient_occlusion",
    "contact_shadows",
    "volumetric_fog",
    "color_grading",
    "palette",
    "camera",
    "konva_grid",
)
ISOLATED_NAMESPACES: tuple[str, ...] = ("style:", "visual:", "video:", "voice:")
CORE_NAMESPACES: tuple[str, ...] = ("world:", "user:")


def resolve_tier(default_tier: str, context: Mapping[str, Any] | None = None) -> RenderTier:
    """Pick a deterministic render tier from a default and optional context.

    Unknown values fall back to ``2d_medallion``. A low-power or reduced
    motion context clamps the result down to ``2d_medallion``.
    """
    ctx = dict(context or {})
    requested = str(ctx.get("render_tier") or ctx.get("tier") or default_tier or "").strip()
    chosen: RenderTier = requested if requested in RENDER_TIERS else (
        default_tier if default_tier in RENDER_TIERS else "2d_medallion"
    )
    if ctx.get("low_power") or ctx.get("prefers_reduced_motion"):
        return "2d_medallion"
    max_tier = str(ctx.get("max_tier") or "").strip()
    if max_tier in RENDER_TIERS:
        if RENDER_TIERS.index(chosen) > RENDER_TIERS.index(max_tier):  # type: ignore[arg-type]
            return max_tier  # type: ignore[return-value]
    return chosen  # type: ignore[return-value]


def _canonical_payload(obj: Any) -> str:
    return json.dumps(asdict(obj) if hasattr(obj, "__dataclass_fields__") else obj, sort_keys=True)


@dataclass(frozen=True)
class AphroditeStyleRule:
    rule_id: str
    hub_id: str
    pattern_type: PatternType
    trigger_context: str
    source_phrase: str
    preferred_expression: str
    attestation: AttestationType
    support_count: int
    confidence: float
    checkpoint_hash: str

    def to_triple(self) -> tuple[str, str, str]:
        return (
            f"style:{self.rule_id}",
            f"aphrodite:{self.pattern_type}:{self.attestation}",
            _canonical_payload(self),
        )


@dataclass(frozen=True)
class StudioVisualRecipe:
    recipe_id: str
    hub_id: str
    modality: ModalityType
    character_anchor: str
    parameters: dict[str, Any]
    keep_score: float
    kept_count: int
    discarded_count: int
    attestation: AttestationType
    checkpoint_hash: str
    render_tier: RenderTier = "2d_medallion"
    equipped_costume: str | None = None

    def to_triple(self) -> tuple[str, str, str]:
        return (
            f"visual:{self.recipe_id}",
            f"studio:{self.modality}:{self.attestation}",
            _canonical_payload(self),
        )


@dataclass(frozen=True)
class VideoRecipe:
    recipe_id: str
    style: str
    pacing: str
    shot_count: int
    audio_mood: str
    voice_register: str
    transition_style: str
    keep_score: float
    checkpoint_hash: str
    hub_id: str = ""
    attestation: AttestationType = "CANDIDATE_DREAM"

    def to_triple(self) -> tuple[str, str, str]:
        return (
            f"video:{self.recipe_id}",
            f"studio:video:{self.attestation}",
            _canonical_payload(self),
        )


@dataclass(frozen=True)
class VoiceRecipe:
    recipe_id: str
    soul_id: str
    stt_engine: str
    tts_voice: str
    tts_rate: float
    prefers_voice: bool
    avg_response_len: float
    keep_score: float
    checkpoint_hash: str
    hub_id: str = ""
    attestation: AttestationType = "CANDIDATE_DREAM"

    def to_triple(self) -> tuple[str, str, str]:
        return (
            f"voice:{self.recipe_id}",
            f"studio:voice:{self.attestation}",
            _canonical_payload(self),
        )


@dataclass(frozen=True)
class DreamEvolutionDiff:
    diff_id: str
    hub_id: str
    base_checkpoint_hash: str
    verbal_proposals: list[AphroditeStyleRule] = field(default_factory=list)
    visual_proposals: list[StudioVisualRecipe] = field(default_factory=list)
    video_proposals: list[VideoRecipe] = field(default_factory=list)
    voice_proposals: list[VoiceRecipe] = field(default_factory=list)
    plain_english_items: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "diff_id": self.diff_id,
            "hub_id": self.hub_id,
            "base_checkpoint_hash": self.base_checkpoint_hash,
            "verbal_proposals": [asdict(item) for item in self.verbal_proposals],
            "visual_proposals": [asdict(item) for item in self.visual_proposals],
            "video_proposals": [asdict(item) for item in self.video_proposals],
            "voice_proposals": [asdict(item) for item in self.voice_proposals],
            "plain_english_items": list(self.plain_english_items),
        }
