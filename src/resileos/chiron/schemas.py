"""Chiron trial specs and HMAC-SHA3-256 signed progress receipts."""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Literal, Mapping

TrialAppTarget = Literal[
    "chat_memory",
    "studio_forge",
    "spectral_crawler",
    "styx_arena",
    "souls_talk",
    "hubs_share",
    "commons_remix",
    "guild_tracks",
    "proof_receipt",
    "files_keep",
    "cinema_cut",
    "play_world",
    "video_board",
    "docs_read",
    "improve_report",
]
TrialStatus = Literal["LOCKED", "AVAILABLE", "IN_PROGRESS", "GRADUATED"]


def _as_key_bytes(signing_key: bytes | str) -> bytes:
    if isinstance(signing_key, bytes):
        return signing_key if signing_key else hashlib.sha3_256(b"").digest()
    return hashlib.sha3_256(str(signing_key).encode("utf-8")).digest()


def receipt_message(soul_id: str, trial_id: str, checkpoint_hash: str, objectives_met: list[str] | tuple[str, ...]) -> bytes:
    payload = {
        "checkpoint_hash": str(checkpoint_hash),
        "objectives_met": sorted(str(item) for item in objectives_met),
        "soul_id": str(soul_id),
        "trial_id": str(trial_id),
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sign_graduation_receipt(
    signing_key: bytes | str,
    *,
    soul_id: str,
    trial_id: str,
    checkpoint_hash: str,
    objectives_met: list[str] | tuple[str, ...],
) -> str:
    """Full HMAC-SHA3-256 hex digest for a graduation receipt."""
    return hmac.new(
        _as_key_bytes(signing_key),
        receipt_message(soul_id, trial_id, checkpoint_hash, objectives_met),
        hashlib.sha3_256,
    ).hexdigest()


def verify_graduation_receipt(
    signing_key: bytes | str,
    receipt_hash: str,
    *,
    soul_id: str,
    trial_id: str,
    checkpoint_hash: str,
    objectives_met: list[str] | tuple[str, ...],
) -> bool:
    expected = sign_graduation_receipt(
        signing_key,
        soul_id=soul_id,
        trial_id=trial_id,
        checkpoint_hash=checkpoint_hash,
        objectives_met=objectives_met,
    )
    return hmac.compare_digest(expected, str(receipt_hash or ""))


@dataclass(frozen=True)
class ChironTrialSpec:
    trial_id: str
    order_index: int
    app_target: TrialAppTarget
    title: str
    subtitle: str
    step_cost_multiplier: float
    max_trial_steps: int
    seeded_world_triples: tuple[tuple[str, str, str], ...]
    contextual_chips: tuple[str, ...]
    completion_predicate: dict[str, Any]
    reward_skill_id: str
    href: str = "/chat"
    objectives: tuple[dict[str, str], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["seeded_world_triples"] = [list(item) for item in self.seeded_world_triples]
        payload["contextual_chips"] = list(self.contextual_chips)
        payload["objectives"] = [dict(item) for item in self.objectives]
        payload["completion_predicate"] = dict(self.completion_predicate)
        return payload


@dataclass(frozen=True)
class TrialProgressRecord:
    soul_id: str
    trial_id: str
    status: TrialStatus
    steps_consumed: float
    objectives_met: tuple[str, ...] = field(default_factory=tuple)
    graduation_receipt_hash: str = ""
    completed_at_checkpoint: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "soul_id": self.soul_id,
            "trial_id": self.trial_id,
            "status": self.status,
            "steps_consumed": float(self.steps_consumed),
            "objectives_met": list(self.objectives_met),
            "graduation_receipt_hash": self.graduation_receipt_hash,
            "completed_at_checkpoint": self.completed_at_checkpoint,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "TrialProgressRecord":
        row = dict(data or {})
        status = str(row.get("status") or "AVAILABLE")
        if status not in {"LOCKED", "AVAILABLE", "IN_PROGRESS", "GRADUATED"}:
            status = "AVAILABLE"
        objectives = row.get("objectives_met") or ()
        return cls(
            soul_id=str(row.get("soul_id") or ""),
            trial_id=str(row.get("trial_id") or ""),
            status=status,  # type: ignore[arg-type]
            steps_consumed=float(row.get("steps_consumed") or 0.0),
            objectives_met=tuple(str(item) for item in objectives),
            graduation_receipt_hash=str(row.get("graduation_receipt_hash") or ""),
            completed_at_checkpoint=str(row.get("completed_at_checkpoint") or ""),
        )

    def sign_receipt(self, signing_key: bytes, checkpoint_hash: str) -> "TrialProgressRecord":
        signature = sign_graduation_receipt(
            signing_key,
            soul_id=self.soul_id,
            trial_id=self.trial_id,
            checkpoint_hash=checkpoint_hash,
            objectives_met=self.objectives_met,
        )
        return replace(
            self,
            status="GRADUATED",
            graduation_receipt_hash=signature,
            completed_at_checkpoint=str(checkpoint_hash),
        )
