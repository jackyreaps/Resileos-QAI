"""Portable `.rslz` Soul manifests, signed charters, and wardrobe packs.

SoulObol entries are zero-secret placeholders. Vault material never lives
on the manifest. Costume equip/unequip returns a SceneDiff and never
mutates ``character_anchor``.
"""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Iterable, Literal, Mapping

from resileos.world.diff import apply_diff, diff

ActionTier = Literal["AUTONOMOUS_READ", "GATED_WRITE", "FORBIDDEN"]
RenderTier = Literal["2d_medallion", "2d_articulated", "25d_physics", "3d_high_fidelity"]
SkillAttestation = Literal["LEARNED_STRUCTURAL", "CANDIDATE_DREAM", "UNVERIFIED_EXTERNAL"]

RENDER_TIERS: tuple[RenderTier, ...] = (
    "2d_medallion",
    "2d_articulated",
    "25d_physics",
    "3d_high_fidelity",
)
UNVERIFIED_EXTERNAL = "UNVERIFIED_EXTERNAL"
LEARNED_STRUCTURAL = "LEARNED_STRUCTURAL"
CANDIDATE_DREAM = "CANDIDATE_DREAM"


def normalize_skill_id(skill_id: str | None) -> str:
    """Return a badge id without an optional ``skill:`` prefix."""
    text = str(skill_id or "").strip()
    if text.startswith("skill:"):
        return text[len("skill:") :]
    return text


def skill_ids_match(left: str | None, right: str | None) -> bool:
    """True when two badge ids name the same skill, with or without ``skill:``."""
    wanted = normalize_skill_id(left)
    return bool(wanted) and wanted == normalize_skill_id(right)


def find_soul_skill(skills: Any, skill_id: str) -> dict[str, Any] | None:
    """Find a minted badge or crest by normalized skill id."""
    for item in skills or ():
        row = item.to_dict() if hasattr(item, "to_dict") else dict(item or {})
        if skill_ids_match(row.get("skill_id"), skill_id):
            return row
    return None


def _as_key_bytes(signing_key: bytes | str) -> bytes:
    if isinstance(signing_key, bytes):
        return signing_key if signing_key else hashlib.sha3_256(b"").digest()
    return hashlib.sha3_256(str(signing_key).encode("utf-8")).digest()


def _tuple_str(values: Iterable[Any] | None) -> tuple[str, ...]:
    if not values:
        return ()
    return tuple(str(item) for item in values)


def canonical_sorted_json(payload: Mapping[str, Any]) -> bytes:
    """Canonical sorted-key JSON used for charter HMAC input."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


@dataclass(frozen=True)
class SoulObol:
    """Zero-secret credential placeholder stored inside a portable Soul."""

    slot_id: str
    provider: str
    required_scopes: tuple[str, ...]
    human_label: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "slot_id": self.slot_id,
            "provider": self.provider,
            "required_scopes": list(self.required_scopes),
            "human_label": self.human_label,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SoulObol":
        return cls(
            slot_id=str(data.get("slot_id") or ""),
            provider=str(data.get("provider") or ""),
            required_scopes=_tuple_str(data.get("required_scopes") or ()),
            human_label=str(data.get("human_label") or ""),
        )


@dataclass(frozen=True)
class SoulCharter:
    """Fail-closed action and domain allow-list signed with HMAC-SHA3-256."""

    soul_id: str
    allowed_domains: tuple[str, ...]
    autonomous_actions: tuple[str, ...]
    gated_actions: tuple[str, ...]
    max_steps_per_run: int = 12
    charter_signature: str = ""

    def canonical_bytes(self) -> bytes:
        return canonical_sorted_json(
            {
                "allowed_domains": sorted(self.allowed_domains),
                "autonomous_actions": sorted(self.autonomous_actions),
                "gated_actions": sorted(self.gated_actions),
                "max_steps_per_run": int(self.max_steps_per_run),
                "soul_id": self.soul_id,
            }
        )

    def sign(self, signing_key: bytes | str) -> "SoulCharter":
        signature = hmac.new(_as_key_bytes(signing_key), self.canonical_bytes(), hashlib.sha3_256).hexdigest()
        return replace(self, charter_signature=signature)

    def verify(self, signing_key: bytes | str) -> bool:
        if not self.charter_signature:
            return False
        expected = hmac.new(_as_key_bytes(signing_key), self.canonical_bytes(), hashlib.sha3_256).hexdigest()
        return hmac.compare_digest(expected, str(self.charter_signature))

    def action_tier(self, action: str) -> ActionTier:
        name = str(action or "")
        if name in self.autonomous_actions:
            return "AUTONOMOUS_READ"
        if name in self.gated_actions:
            return "GATED_WRITE"
        return "FORBIDDEN"

    def allows_domain(self, domain: str | None) -> bool:
        if not domain:
            return True
        host = str(domain).strip().lower()
        allowed = {item.lower() for item in self.allowed_domains}
        if host in allowed:
            return True
        return any(host == item or host.endswith("." + item) for item in allowed)

    def to_dict(self) -> dict[str, Any]:
        return {
            "soul_id": self.soul_id,
            "allowed_domains": list(self.allowed_domains),
            "autonomous_actions": list(self.autonomous_actions),
            "gated_actions": list(self.gated_actions),
            "max_steps_per_run": int(self.max_steps_per_run),
            "charter_signature": self.charter_signature,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SoulCharter":
        return cls(
            soul_id=str(data.get("soul_id") or ""),
            allowed_domains=_tuple_str(data.get("allowed_domains") or ()),
            autonomous_actions=_tuple_str(data.get("autonomous_actions") or ()),
            gated_actions=_tuple_str(data.get("gated_actions") or ()),
            max_steps_per_run=int(data.get("max_steps_per_run") or 12),
            charter_signature=str(data.get("charter_signature") or ""),
        )


@dataclass(frozen=True)
class HadesSkillSequence:
    skill_id: str
    intent_signature: str
    verified_steps: tuple[str, ...]
    success_count: int
    last_verified_checkpoint: str
    attestation: str = LEARNED_STRUCTURAL

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "intent_signature": self.intent_signature,
            "verified_steps": list(self.verified_steps),
            "success_count": int(self.success_count),
            "last_verified_checkpoint": self.last_verified_checkpoint,
            "attestation": self.attestation,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "HadesSkillSequence":
        return cls(
            skill_id=str(data.get("skill_id") or ""),
            intent_signature=str(data.get("intent_signature") or ""),
            verified_steps=_tuple_str(data.get("verified_steps") or ()),
            success_count=int(data.get("success_count") or 0),
            last_verified_checkpoint=str(data.get("last_verified_checkpoint") or ""),
            attestation=str(data.get("attestation") or LEARNED_STRUCTURAL),
        )


@dataclass(frozen=True)
class CostumeStylePack:
    """Styx-safe costume descriptor. No pixels, no secrets."""

    costume_id: str
    character_anchor: str
    mesh_ref: str
    palette: tuple[str, ...] = ()
    style_weights: str = ""
    label: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "costume_id": self.costume_id,
            "character_anchor": self.character_anchor,
            "mesh_ref": self.mesh_ref,
            "palette": list(self.palette),
            "style_weights": self.style_weights,
            "label": self.label,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "CostumeStylePack":
        return cls(
            costume_id=str(data.get("costume_id") or ""),
            character_anchor=str(data.get("character_anchor") or ""),
            mesh_ref=str(data.get("mesh_ref") or ""),
            palette=_tuple_str(data.get("palette") or ()),
            style_weights=str(data.get("style_weights") or ""),
            label=str(data.get("label") or ""),
        )

    def scene_node(self) -> dict[str, Any]:
        return {
            "node_id": f"costume:{self.costume_id}",
            "parent": self.character_anchor,
            "transform": [0, 0, 0, 0, 0, 0, 1, 1, 1],
            "mesh_ref": self.mesh_ref,
            "visibility": "visible",
            "collider": "none",
            "costume_id": self.costume_id,
            "character_anchor": self.character_anchor,
            "palette": list(self.palette),
            "style_weights": self.style_weights,
        }


def _anchor_snapshot(scene: Mapping[str, Any], character_anchor: str) -> Any:
    node = scene.get(character_anchor)
    return copy.deepcopy(node)


def equip(
    scene: Mapping[str, Any],
    costume: CostumeStylePack,
    character_anchor: str,
) -> dict[str, Any]:
    """Return a SceneDiff that adds the costume. ``scene`` is not mutated."""
    if costume.character_anchor != character_anchor:
        raise ValueError("costume character_anchor does not match the Soul anchor")
    base = copy.deepcopy(dict(scene))
    if character_anchor not in base:
        raise KeyError(f"missing character_anchor {character_anchor}")
    after = copy.deepcopy(base)
    after[f"costume:{costume.costume_id}"] = costume.scene_node()
    delta = diff(base, after)
    rebuilt = apply_diff(base, delta)
    if rebuilt.get(character_anchor) != _anchor_snapshot(base, character_anchor):
        raise RuntimeError("equip mutated character_anchor")
    return delta


def unequip(
    scene: Mapping[str, Any],
    costume: CostumeStylePack,
    character_anchor: str,
) -> dict[str, Any]:
    """Return a SceneDiff that removes the costume. ``scene`` is not mutated."""
    if costume.character_anchor != character_anchor:
        raise ValueError("costume character_anchor does not match the Soul anchor")
    base = copy.deepcopy(dict(scene))
    after = copy.deepcopy(base)
    after.pop(f"costume:{costume.costume_id}", None)
    delta = diff(base, after)
    rebuilt = apply_diff(base, delta)
    if rebuilt.get(character_anchor) != _anchor_snapshot(base, character_anchor):
        raise RuntimeError("unequip mutated character_anchor")
    return delta


@dataclass(frozen=True)
class AgentSoulManifest:
    soul_id: str
    name: str
    role_title: str
    character_anchor: str
    aphrodite_profile_id: str
    charter: SoulCharter
    required_obols: tuple[SoulObol, ...]
    skills: tuple[HadesSkillSequence, ...]
    parent_soul_id: str | None
    checkpoint_hash: str
    default_tier: RenderTier = "2d_medallion"
    wardrobe: tuple[CostumeStylePack, ...] = ()
    voice_anchor: str = ""
    voice_rate: float = 1.0
    voice_register: str = "neutral"
    equipped_costume: str | None = None

    def to_rslz_namespaces(self) -> dict[str, Any]:
        return {
            f"soul:identity:{self.soul_id}": {
                "soul_id": self.soul_id,
                "name": self.name,
                "role_title": self.role_title,
                "character_anchor": self.character_anchor,
                "aphrodite_profile_id": self.aphrodite_profile_id,
                "parent_soul_id": self.parent_soul_id,
                "checkpoint_hash": self.checkpoint_hash,
                "default_tier": self.default_tier,
                "wardrobe": [item.to_dict() for item in self.wardrobe],
                "voice_anchor": self.voice_anchor,
                "voice_rate": self.voice_rate,
                "voice_register": self.voice_register,
                "equipped_costume": self.equipped_costume,
                "required_obols": [obol.to_dict() for obol in self.required_obols],
            },
            f"soul:charter:{self.soul_id}": self.charter.to_dict(),
            f"soul:skills:{self.soul_id}": [skill.to_dict() for skill in self.skills],
        }

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["charter"] = self.charter.to_dict()
        payload["required_obols"] = [obol.to_dict() for obol in self.required_obols]
        payload["skills"] = [skill.to_dict() for skill in self.skills]
        payload["wardrobe"] = [item.to_dict() for item in self.wardrobe]
        return payload

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AgentSoulManifest":
        charter_raw = data.get("charter") or {}
        charter = charter_raw if isinstance(charter_raw, SoulCharter) else SoulCharter.from_dict(charter_raw)
        obols = tuple(
            item if isinstance(item, SoulObol) else SoulObol.from_dict(item)
            for item in (data.get("required_obols") or ())
        )
        skills = tuple(
            item if isinstance(item, HadesSkillSequence) else HadesSkillSequence.from_dict(item)
            for item in (data.get("skills") or ())
        )
        wardrobe = tuple(
            item if isinstance(item, CostumeStylePack) else CostumeStylePack.from_dict(item)
            for item in (data.get("wardrobe") or ())
        )
        tier = str(data.get("default_tier") or "2d_medallion")
        if tier not in RENDER_TIERS:
            tier = "2d_medallion"
        return cls(
            soul_id=str(data.get("soul_id") or charter.soul_id),
            name=str(data.get("name") or ""),
            role_title=str(data.get("role_title") or ""),
            character_anchor=str(data.get("character_anchor") or ""),
            aphrodite_profile_id=str(data.get("aphrodite_profile_id") or ""),
            charter=charter,
            required_obols=obols,
            skills=skills,
            parent_soul_id=data.get("parent_soul_id"),
            checkpoint_hash=str(data.get("checkpoint_hash") or ""),
            default_tier=tier,  # type: ignore[arg-type]
            wardrobe=wardrobe,
            voice_anchor=str(data.get("voice_anchor") or ""),
            voice_rate=float(data.get("voice_rate") or 1.0),
            voice_register=str(data.get("voice_register") or "neutral"),
            equipped_costume=data.get("equipped_costume"),
        )


def _unsigned_manifest(**kwargs: Any) -> AgentSoulManifest:
    return AgentSoulManifest(**kwargs)


def research_fact_audit_blueprint(soul_id: str = "research_fact_audit") -> AgentSoulManifest:
    """Research & Fact-Audit Analyst. External reads stay UNVERIFIED_EXTERNAL."""
    charter = SoulCharter(
        soul_id=soul_id,
        allowed_domains=("api.monid.ai", "monid.ai"),
        autonomous_actions=("read", "monid_runner"),
        gated_actions=(),
        max_steps_per_run=12,
    )
    return _unsigned_manifest(
        soul_id=soul_id,
        name="Research & Fact-Audit Analyst",
        role_title="Research & Fact-Audit Analyst",
        character_anchor="anchor:research_analyst",
        aphrodite_profile_id="aphrodite:research_analyst",
        charter=charter,
        required_obols=(
            SoulObol(
                slot_id="obol:monid_api_key",
                provider="monid",
                required_scopes=("read",),
                human_label="Monid API key",
            ),
        ),
        skills=(
            HadesSkillSequence(
                skill_id="skill:fact_audit",
                intent_signature="fact_audit",
                verified_steps=("read", "monid_runner"),
                success_count=0,
                last_verified_checkpoint="",
                attestation=LEARNED_STRUCTURAL,
            ),
        ),
        parent_soul_id=None,
        checkpoint_hash="",
        default_tier="2d_medallion",
        wardrobe=(
            CostumeStylePack(
                costume_id="analyst_coat",
                character_anchor="anchor:research_analyst",
                mesh_ref="mesh:analyst_coat",
                palette=("#1F2937", "#38BDF8"),
                style_weights="style:analyst",
                label="Analyst coat",
            ),
        ),
        voice_anchor="voice:research_analyst",
        voice_rate=1.0,
        voice_register="neutral",
    )


def _academy_blueprint(
    *,
    soul_id: str,
    name: str,
    role_title: str,
    anchor: str,
    voice: str,
) -> AgentSoulManifest:
    charter = SoulCharter(
        soul_id=soul_id,
        allowed_domains=("localhost",),
        autonomous_actions=("read",),
        gated_actions=(),
        max_steps_per_run=12,
    )
    return _unsigned_manifest(
        soul_id=soul_id,
        name=name,
        role_title=role_title,
        character_anchor=anchor,
        aphrodite_profile_id=f"aphrodite:{soul_id}",
        charter=charter,
        required_obols=(),
        skills=(),
        parent_soul_id=None,
        checkpoint_hash="",
        default_tier="2d_articulated",
        wardrobe=(),
        voice_anchor=voice,
        voice_rate=1.0,
        voice_register="neutral",
    )


def research_guide_blueprint(soul_id: str = "research_guide") -> AgentSoulManifest:
    """Academy starter: Research Guide. Default render tier is 2d_articulated."""
    return _academy_blueprint(
        soul_id=soul_id,
        name="Research Guide",
        role_title="Research Guide",
        anchor="anchor:research_guide",
        voice="voice:research_guide",
    )


def worldbuilder_blueprint(soul_id: str = "worldbuilder") -> AgentSoulManifest:
    """Academy starter: Worldbuilder. Default render tier is 2d_articulated."""
    return _academy_blueprint(
        soul_id=soul_id,
        name="Worldbuilder",
        role_title="Worldbuilder",
        anchor="anchor:worldbuilder",
        voice="voice:worldbuilder",
    )


def executive_aide_blueprint(soul_id: str = "executive_aide") -> AgentSoulManifest:
    """Academy starter: Executive Aide. Default render tier is 2d_articulated."""
    return _academy_blueprint(
        soul_id=soul_id,
        name="Executive Aide",
        role_title="Executive Aide",
        anchor="anchor:executive_aide",
        voice="voice:executive_aide",
    )


def blank_slate_blueprint(soul_id: str = "blank_slate") -> AgentSoulManifest:
    """Academy starter: Blank Slate. Default render tier is 2d_articulated."""
    return _academy_blueprint(
        soul_id=soul_id,
        name="Blank Slate",
        role_title="Blank Slate",
        anchor="anchor:blank_slate",
        voice="voice:blank_slate",
    )


def studio_director_blueprint(soul_id: str = "3d_studio_director") -> AgentSoulManifest:
    """3D studio director. export_asset and deploy_scene stay gated."""
    charter = SoulCharter(
        soul_id=soul_id,
        allowed_domains=("localhost", "studio.local"),
        autonomous_actions=("read", "preview_scene", "world_query"),
        gated_actions=("export_asset", "deploy_scene"),
        max_steps_per_run=12,
    )
    return _unsigned_manifest(
        soul_id=soul_id,
        name="3D Studio Director",
        role_title="3D Studio Director",
        character_anchor="anchor:studio_director",
        aphrodite_profile_id="aphrodite:studio_director",
        charter=charter,
        required_obols=(
            SoulObol(
                slot_id="obol:blender",
                provider="modeler/blender",
                required_scopes=("model",),
                human_label="Blender modeler",
            ),
            SoulObol(
                slot_id="obol:tripo",
                provider="texturer/tripo",
                required_scopes=("texture",),
                human_label="Tripo texturer",
            ),
            SoulObol(
                slot_id="obol:elevenlabs",
                provider="audio/elevenlabs",
                required_scopes=("voice",),
                human_label="ElevenLabs audio",
            ),
        ),
        skills=(
            HadesSkillSequence(
                skill_id="skill:studio_direct",
                intent_signature="studio_direct",
                verified_steps=("preview_scene",),
                success_count=0,
                last_verified_checkpoint="",
                attestation=LEARNED_STRUCTURAL,
            ),
        ),
        parent_soul_id=None,
        checkpoint_hash="",
        default_tier="3d_high_fidelity",
        wardrobe=(
            CostumeStylePack(
                costume_id="director_visor",
                character_anchor="anchor:studio_director",
                mesh_ref="mesh:director_visor",
                palette=("#0F172A", "#F59E0B"),
                style_weights="style:director",
                label="Director visor",
            ),
        ),
        voice_anchor="voice:studio_director",
        voice_rate=0.95,
        voice_register="low",
    )


BLUEPRINTS: dict[str, Any] = {
    "research_fact_audit": research_fact_audit_blueprint,
    "3d_studio_director": studio_director_blueprint,
    "research_guide": research_guide_blueprint,
    "worldbuilder": worldbuilder_blueprint,
    "executive_aide": executive_aide_blueprint,
    "blank_slate": blank_slate_blueprint,
}

ACADEMY_ARCHETYPES: tuple[dict[str, str], ...] = (
    {"archetype_id": "research_guide", "label": "Research Guide"},
    {"archetype_id": "worldbuilder", "label": "Worldbuilder"},
    {"archetype_id": "executive_aide", "label": "Executive Aide"},
    {"archetype_id": "blank_slate", "label": "Blank Slate"},
)


def list_blueprints() -> list[dict[str, Any]]:
    rows = []
    for key, factory in BLUEPRINTS.items():
        manifest = factory()
        rows.append(
            {
                "blueprint_id": key,
                "name": manifest.name,
                "role_title": manifest.role_title,
                "default_tier": manifest.default_tier,
                "required_obols": [obol.to_dict() for obol in manifest.required_obols],
            }
        )
    return rows
