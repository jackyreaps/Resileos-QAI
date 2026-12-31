"""Guild trial specs, sector commons contributions, and attestation envelopes."""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Mapping

GuildSectorType = Literal["agent_sdk", "web_forge", "cinema_studio", "math_proofs"]
GuildArtifactType = Literal["agent_tool", "site_template", "cinema_rig", "verified_proof_module"]
GuildTrialStatus = Literal["LOCKED", "AVAILABLE", "IN_PROGRESS", "GRADUATED"]

GUILD_SECTORS: tuple[GuildSectorType, ...] = (
    "agent_sdk",
    "web_forge",
    "cinema_studio",
    "math_proofs",
)
SECTOR_ARTIFACT_TYPE: dict[str, GuildArtifactType] = {
    "agent_sdk": "agent_tool",
    "web_forge": "site_template",
    "cinema_studio": "cinema_rig",
    "math_proofs": "verified_proof_module",
}
SECTOR_CREST: dict[str, str] = {
    "agent_sdk": "guild_agent_coder",
    "web_forge": "guild_site_architect",
    "cinema_studio": "guild_cinema_director",
    "math_proofs": "guild_math_prover",
}


def contribution_id_for(sector: str, soul_id: str, checkpoint_hash: str, title: str) -> str:
    material = f"{sector}:{soul_id}:{checkpoint_hash}:{title}".encode("utf-8")
    return hashlib.sha3_256(material).hexdigest()[:16]


@dataclass(frozen=True)
class GuildTrialModule:
    guild_trial_id: str
    sector: GuildSectorType
    title: str
    description: str
    prerequisite_trial_id: str | None
    step_cost_multiplier: float
    max_trial_steps: int
    starter_kit_triples: tuple[tuple[str, str, str], ...]
    contextual_chips: tuple[str, ...]
    artifact_validator_key: str
    minted_crest_skill_id: str
    href: str = "/academy/guilds"
    sample_artifact: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["starter_kit_triples"] = [list(item) for item in self.starter_kit_triples]
        payload["contextual_chips"] = list(self.contextual_chips)
        payload["sample_artifact"] = dict(self.sample_artifact)
        return payload


@dataclass(frozen=True)
class SectorCommonsContribution:
    contribution_id: str
    sector: GuildSectorType
    author_soul_id: str
    title: str
    artifact_type: GuildArtifactType
    rslz_payload: dict[str, Any]
    attestation: str = "LEARNED_STRUCTURAL"
    checkpoint_hash: str = ""
    signed_attestation: dict[str, Any] = field(default_factory=dict)
    strip_status: str = "scrubbed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "contribution_id": self.contribution_id,
            "sector": self.sector,
            "author_soul_id": self.author_soul_id,
            "title": self.title,
            "artifact_type": self.artifact_type,
            "rslz_payload": dict(self.rslz_payload),
            "attestation": self.attestation,
            "checkpoint_hash": self.checkpoint_hash,
            "signed_attestation": dict(self.signed_attestation),
            "strip_status": self.strip_status,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "SectorCommonsContribution":
        row = dict(data or {})
        sector = str(row.get("sector") or "agent_sdk")
        if sector not in GUILD_SECTORS:
            sector = "agent_sdk"
        artifact_type = str(row.get("artifact_type") or SECTOR_ARTIFACT_TYPE[sector])
        if artifact_type not in SECTOR_ARTIFACT_TYPE.values():
            artifact_type = SECTOR_ARTIFACT_TYPE[sector]
        return cls(
            contribution_id=str(row.get("contribution_id") or ""),
            sector=sector,  # type: ignore[arg-type]
            author_soul_id=str(row.get("author_soul_id") or ""),
            title=str(row.get("title") or ""),
            artifact_type=artifact_type,  # type: ignore[arg-type]
            rslz_payload=dict(row.get("rslz_payload") or {}),
            attestation=str(row.get("attestation") or ""),
            checkpoint_hash=str(row.get("checkpoint_hash") or ""),
            signed_attestation=dict(row.get("signed_attestation") or {}),
            strip_status=str(row.get("strip_status") or ""),
        )
