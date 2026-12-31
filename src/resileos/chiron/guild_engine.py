"""Guild mastery engine: 0.25x academy metering, artifact grading, and sector commons."""
from __future__ import annotations

import base64
import copy
import hashlib
import json
from typing import Any

from resileos.agents.contracts import (
    configured_guild_signing_key_id,
    emit_attestation,
    emit_merit_candidate,
    load_guild_signing_private_key,
    load_signing_key_registry,
    select_active_signing_key,
    verify_attestation,
)
from resileos.agents.rslz_exporter import ExportRejected, contains_secret_material
from resileos.agents.schemas import (
    CANDIDATE_DREAM,
    LEARNED_STRUCTURAL,
    UNVERIFIED_EXTERNAL,
    HadesSkillSequence,
    SoulCharter,
    find_soul_skill,
)
from resileos.agents.soul_store import SoulStore, default_soul_store, signing_key
from resileos.agents.styx_ferry import StyxError, StyxFerryBoundary
from resileos.chiron.evaluator import TrialLocked, TrialStepCapExceeded, sandbox_hub_id
from resileos.chiron.guild_curriculum import (
    FOUNDATIONAL_TRIAL_IDS,
    get_guild_by_sector,
    get_guild_track,
    list_guild_tracks,
)
from resileos.chiron.guild_schemas import (
    SECTOR_ARTIFACT_TYPE,
    SECTOR_CREST,
    GuildTrialModule,
    SectorCommonsContribution,
    contribution_id_for,
)
from resileos.chiron.guild_validators import run_validator
from resileos.chiron.schemas import TrialProgressRecord
from resileos.storage.rslz_gate import default_gate_store
from resileos.storage.rslz_store import RslzStore, StoreError, default_store
from resileos.telemetry.metering import (
    TRIAL_STEP_MULTIPLIER,
    AcademyLedger,
    QuotaExceeded,
    default_academy_ledger,
)

GUILD_STEP_MULTIPLIER = TRIAL_STEP_MULTIPLIER


class CommonsPublishRejected(PermissionError):
    """Raised when a sector commons publish fails closed."""


def public_key_b64(private_key: Any) -> str:
    return base64.b64encode(private_key.public_key().public_bytes_raw()).decode("ascii")


class ChironGuildEngine:
    GUILD_STEP_MULTIPLIER = GUILD_STEP_MULTIPLIER

    def __init__(
        self,
        rslz_store: RslzStore | None = None,
        metering_ledger: AcademyLedger | None = None,
        signing_key_bytes: bytes | None = None,
        soul_store: SoulStore | None = None,
        styx_ferry: StyxFerryBoundary | None = None,
        attestation_registry: dict[str, Any] | None = None,
        attestation_private_key: Any = None,
        attestation_signing_key_id: str | None = None,
    ) -> None:
        self.rslz_store = rslz_store if rslz_store is not None else default_store()
        self.metering_ledger = metering_ledger if metering_ledger is not None else default_academy_ledger()
        self.signing_key = signing_key_bytes if signing_key_bytes is not None else signing_key()
        self.soul_store = soul_store if soul_store is not None else default_soul_store()
        self.styx_ferry = styx_ferry if styx_ferry is not None else self.soul_store.ferry
        self.attestation_registry = (
            dict(attestation_registry) if attestation_registry is not None else load_signing_key_registry()
        )
        self._attest_key = (
            attestation_private_key if attestation_private_key is not None else load_guild_signing_private_key()
        )
        self.attestation_signing_key_id = (
            str(attestation_signing_key_id).strip()
            if attestation_signing_key_id
            else configured_guild_signing_key_id()
        )

    def foundational_graduated(self, soul_id: str) -> bool:
        for trial_id in FOUNDATIONAL_TRIAL_IDS:
            raw = self.rslz_store.get_trial_progress(soul_id, trial_id)
            if not raw or str(raw.get("status") or "") != "GRADUATED":
                return False
        return True

    def _blank_progress(self, soul_id: str, trial_id: str, status: str = "AVAILABLE") -> TrialProgressRecord:
        return TrialProgressRecord(
            soul_id=soul_id,
            trial_id=trial_id,
            status=status,  # type: ignore[arg-type]
            steps_consumed=0.0,
            objectives_met=(),
        )

    def _load_progress(self, soul_id: str, trial_id: str) -> TrialProgressRecord | None:
        raw = self.rslz_store.get_trial_progress(soul_id, trial_id)
        if not raw:
            return None
        return TrialProgressRecord.from_dict(raw)

    def _status_for(self, soul_id: str, module: GuildTrialModule) -> TrialProgressRecord:
        current = self._load_progress(soul_id, module.guild_trial_id)
        if current is not None and current.status in {"GRADUATED", "IN_PROGRESS"}:
            return current
        if self.foundational_graduated(soul_id):
            return current or self._blank_progress(soul_id, module.guild_trial_id, "AVAILABLE")
        return self._blank_progress(soul_id, module.guild_trial_id, "LOCKED")

    def signed_sample_artifact(self, module: GuildTrialModule, soul_id: str) -> dict[str, Any]:
        artifact = copy.deepcopy(module.sample_artifact)
        if module.artifact_validator_key == "validate_agent_code":
            charter_raw = dict(artifact.get("charter") or {})
            charter_raw["soul_id"] = soul_id or str(charter_raw.get("soul_id") or "guild-practice")
            signed = SoulCharter.from_dict(charter_raw).sign(self.signing_key)
            artifact["charter"] = signed.to_dict()
        return artifact

    def list_for_soul(self, soul_id: str) -> dict[str, Any]:
        rows = []
        unlocked = self.foundational_graduated(soul_id)
        for module in list_guild_tracks():
            progress = self._status_for(soul_id, module)
            crest = module.minted_crest_skill_id
            rows.append(
                {
                    "track": module.to_dict(),
                    "progress": progress.to_dict(),
                    "billing_rate": f"{int(self.GUILD_STEP_MULTIPLIER * 100)}% Academy Rate",
                    "sector_unlocked": self.has_sector_access(soul_id, module.sector),
                    "crest_skill_id": crest,
                    "sample_artifact": self.signed_sample_artifact(module, soul_id),
                    "community_count": len(self.rslz_store.list_sector_contributions(module.sector)),
                }
            )
        soul = None
        try:
            soul = self.soul_store.public_view(soul_id)
        except KeyError:
            soul = None
        return {
            "soul_id": soul_id,
            "soul": soul,
            "foundational_graduated": unlocked,
            "foundational_required": list(FOUNDATIONAL_TRIAL_IDS),
            "tracks": rows,
            "step_cost_multiplier": self.GUILD_STEP_MULTIPLIER,
            "skills": self.rslz_store.list_soul_skills(soul_id),
        }

    def start_trial(self, soul_id: str, module: GuildTrialModule) -> dict[str, Any]:
        progress = self._status_for(soul_id, module)
        if progress.status == "LOCKED":
            raise TrialLocked(f"{module.guild_trial_id} is locked until the foundational trials graduate")
        hub = sandbox_hub_id(soul_id, module.guild_trial_id)
        self.rslz_store.reset_and_seed_sandbox(hub, module.starter_kit_triples)
        if progress.status == "GRADUATED":
            record = progress
        else:
            record = TrialProgressRecord(
                soul_id=soul_id,
                trial_id=module.guild_trial_id,
                status="IN_PROGRESS",
                steps_consumed=0.0,
                objectives_met=(),
            )
            self.rslz_store.save_trial_progress(soul_id, record)
        return {
            "sandbox_hub_id": hub,
            "track": module.to_dict(),
            "progress": record.to_dict(),
            "billing_rate": f"{int(self.GUILD_STEP_MULTIPLIER * 100)}% Academy Rate",
            "contextual_chips": list(module.contextual_chips),
            "sample_artifact": self.signed_sample_artifact(module, soul_id),
        }

    def apply_chip(self, soul_id: str, module: GuildTrialModule, chip: str) -> dict[str, Any]:
        label = str(chip or "").strip()
        if label not in module.contextual_chips:
            raise ValueError(f"unknown guild action {chip!r}")
        hub = sandbox_hub_id(soul_id, module.guild_trial_id)
        telemetry = self.rslz_store.get_sandbox_telemetry(hub, soul_id)
        chips_done = list(telemetry.get("guild_chips") or [])
        if label not in chips_done:
            chips_done.append(label)
        telemetry["guild_chips"] = chips_done
        self.rslz_store.save_sandbox_telemetry(hub, telemetry)
        return telemetry

    def submit_guild_artifact(
        self,
        user_id: str,
        soul_id: str,
        guild_trial_id: str,
        artifact_payload: dict[str, Any] | None,
        raw_steps_used: int = 1,
        *,
        action: str | None = None,
    ) -> dict[str, Any]:
        module = get_guild_track(guild_trial_id)
        current = self._status_for(soul_id, module)
        if current.status == "LOCKED":
            raise TrialLocked(f"{module.guild_trial_id} is locked until the foundational trials graduate")
        if current.status != "IN_PROGRESS" and current.status != "GRADUATED":
            raise RuntimeError("start the guild trial before submitting an artifact")
        if action:
            self.apply_chip(soul_id, module, action)

        billed = round(max(int(raw_steps_used), 0) * module.step_cost_multiplier, 3)
        new_total = round(current.steps_consumed + billed, 3)
        if current.status != "GRADUATED" and new_total > module.max_trial_steps:
            raise TrialStepCapExceeded(
                f"Guild trial step cap ({module.max_trial_steps}) reached. Reset the sandbox to retry."
            )
        if billed and current.status != "GRADUATED":
            self.metering_ledger.charge_academy_steps(
                user_id=user_id,
                soul_id=soul_id,
                trial_id=module.guild_trial_id,
                billed_steps=billed,
            )

        artifact = dict(artifact_payload or self.signed_sample_artifact(module, soul_id))
        audit = run_validator(module.artifact_validator_key, artifact, signing_key=self.signing_key)
        if current.status == "GRADUATED":
            return {
                "status": "GUILD_CREST_MINTED",
                "guild_trial_id": module.guild_trial_id,
                "billed_steps": 0.0,
                "diagnostics": audit.get("diagnostics") or [],
                "progress": current.to_dict(),
                "sector_unlocked": module.sector,
            }
        if not audit.get("passed"):
            updated = TrialProgressRecord(
                soul_id=soul_id,
                trial_id=module.guild_trial_id,
                status="IN_PROGRESS",
                steps_consumed=new_total,
                objectives_met=(),
            )
            self.rslz_store.save_trial_progress(soul_id, updated)
            return {
                "status": "NEEDS_REVISION",
                "guild_trial_id": module.guild_trial_id,
                "billed_steps": billed,
                "diagnostics": audit.get("diagnostics") or [],
                "progress": updated.to_dict(),
            }

        cp_hash = self._checkpoint_hash(soul_id)
        updated = TrialProgressRecord(
            soul_id=soul_id,
            trial_id=module.guild_trial_id,
            status="IN_PROGRESS",
            steps_consumed=new_total,
            objectives_met=(module.artifact_validator_key, "artifact_verified"),
        ).sign_receipt(self.signing_key, cp_hash)
        self._mint_guild_crest(soul_id, module, cp_hash, str(audit.get("audit_digest") or ""))
        signed = self._sign_completion(soul_id, module, artifact, cp_hash)
        self.rslz_store.save_trial_progress(soul_id, updated)
        return {
            "status": "GUILD_CREST_MINTED",
            "guild_trial_id": module.guild_trial_id,
            "sector_unlocked": module.sector,
            "billed_steps": billed,
            "crest": {
                "skill_id": module.minted_crest_skill_id,
                "attestation": LEARNED_STRUCTURAL,
                "last_verified_checkpoint": cp_hash,
            },
            "checkpoint_hash": cp_hash,
            "receipt": updated.graduation_receipt_hash,
            "attestation": signed,
            "diagnostics": ["Artifact audit passed. Guild Crest minted."],
            "progress": updated.to_dict(),
        }

    def reset_trial(self, soul_id: str, guild_trial_id: str) -> dict[str, Any]:
        module = get_guild_track(guild_trial_id)
        hub = sandbox_hub_id(soul_id, guild_trial_id)
        current = self._load_progress(soul_id, guild_trial_id)
        from resileos.storage.rslz_gate import reset_trial_sandbox

        reset_trial_sandbox(hub)
        if current is not None and current.status == "GRADUATED":
            kept = current
        else:
            kept = self._blank_progress(
                soul_id,
                guild_trial_id,
                "AVAILABLE" if self.foundational_graduated(soul_id) else "LOCKED",
            )
            if kept.status == "AVAILABLE":
                self.rslz_store.save_trial_progress(soul_id, kept)
        return {
            "sandbox_hub_id": hub,
            "wiped": True,
            "progress": kept.to_dict(),
            "skills": self.rslz_store.list_soul_skills(soul_id),
            "badges_preserved": True,
        }

    def has_sector_access(self, soul_id: str, sector: str) -> bool:
        crest = SECTOR_CREST.get(str(sector or ""))
        if not crest:
            return False
        skills = self.rslz_store.list_soul_skills(soul_id)
        minted = find_soul_skill(skills, crest)
        return bool(minted) and str(minted.get("attestation") or "") == LEARNED_STRUCTURAL

    def diagnose_artifact(self, contribution: dict[str, Any] | None) -> dict[str, Any]:
        row = dict(contribution or {})
        signed = row.get("signed_attestation") if isinstance(row.get("signed_attestation"), dict) else {}
        attestation = str(row.get("attestation") or "")
        signature_ok = bool(signed) and verify_attestation(signed, self.attestation_registry)
        strip_ok = str(row.get("strip_status") or "") == "scrubbed" and not contains_secret_material(
            row.get("rslz_payload") or {}
        )
        checkpoint = str(row.get("checkpoint_hash") or "")
        checkpoint_ok = len(checkpoint) == 64
        publishable = (
            attestation == LEARNED_STRUCTURAL and signature_ok and strip_ok and checkpoint_ok
        )
        return {
            "contribution_id": row.get("contribution_id"),
            "signature": "valid" if signature_ok else "missing_or_invalid",
            "attestation": attestation or "missing",
            "strip": "scrubbed" if strip_ok else "rejected",
            "checkpoint": "verified" if checkpoint_ok else "missing",
            "publishable": publishable,
        }

    def list_commons(self, sector: str) -> dict[str, Any]:
        get_guild_by_sector(sector)
        rows = []
        for item in self.rslz_store.list_sector_contributions(sector):
            packed = dict(item)
            packed["diagnostics"] = self.diagnose_artifact(item)
            rows.append(packed)
        return {"sector": sector, "hub_id": self.rslz_store.commons_hub(sector), "artifacts": rows}

    def publish_to_sector_commons(
        self,
        soul_id: str,
        sector: str,
        title: str,
        raw_rslz_payload: dict[str, Any],
        *,
        attestation: str = LEARNED_STRUCTURAL,
        artifact_type: str | None = None,
    ) -> dict[str, Any]:
        module = get_guild_by_sector(sector)
        if not self.has_sector_access(soul_id, sector):
            raise CommonsPublishRejected(
                f"Soul '{soul_id}' must complete the {sector} Guild Trial before publishing to Sector Commons."
            )
        tag = str(attestation or "")
        if tag in {UNVERIFIED_EXTERNAL, CANDIDATE_DREAM}:
            emit_merit_candidate(
                artifact_ref=f"sector:{sector}:{soul_id}",
                artifact_hash=hashlib.sha3_256(str(title).encode("utf-8")).hexdigest(),
                attestation=tag,
            )
            raise CommonsPublishRejected(
                "Unsigned merit-candidates cannot publish as attested Sector Commons artifacts."
            )
        if tag != LEARNED_STRUCTURAL:
            raise CommonsPublishRejected("Only LEARNED_STRUCTURAL artifacts can publish to Sector Commons.")

        try:
            clean_payload = self.styx_ferry.strip_for_rslz_export(raw_rslz_payload)
        except (ExportRejected, StyxError, ValueError) as exc:
            raise CommonsPublishRejected(f"Styx export strip failed closed: {exc}") from exc
        if contains_secret_material(clean_payload):
            raise CommonsPublishRejected("Scrubbed payload still contains secret material.")

        cp_hash = self._checkpoint_hash(soul_id)
        if len(cp_hash) != 64:
            raise CommonsPublishRejected("checkpoint_hash verification is required")
        artifact_hash = hashlib.sha3_256(
            json.dumps(clean_payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        signed = self._sign_outbound_attestation(
            artifact_ref=f"sector:{sector}:{soul_id}:{title}",
            artifact_hash=artifact_hash,
            checkpoint_hash=cp_hash,
            soul_id=soul_id,
        )
        if not verify_attestation(signed, self.attestation_registry):
            raise CommonsPublishRejected("Signed attestation.v1 alignment failed.")

        contrib_id = contribution_id_for(sector, soul_id, cp_hash, title)
        entry = SectorCommonsContribution(
            contribution_id=contrib_id,
            sector=module.sector,
            author_soul_id=soul_id,
            title=str(title),
            artifact_type=artifact_type or SECTOR_ARTIFACT_TYPE[module.sector],  # type: ignore[arg-type]
            rslz_payload=clean_payload if isinstance(clean_payload, dict) else {"payload": clean_payload},
            attestation=LEARNED_STRUCTURAL,
            checkpoint_hash=cp_hash,
            signed_attestation=signed,
            strip_status="scrubbed",
        )
        saved = self.rslz_store.save_sector_contribution(sector, entry)
        saved["diagnostics"] = self.diagnose_artifact(saved)
        return saved

    def import_commons_artifact(self, soul_id: str, sector: str, contribution_id: str) -> dict[str, Any]:
        get_guild_by_sector(sector)
        original = self.rslz_store.get_sector_contribution(sector, contribution_id)
        if original is None:
            raise KeyError(contribution_id)
        diagnostics = self.diagnose_artifact(original)
        if diagnostics.get("signature") != "valid" or not diagnostics.get("publishable"):
            raise CommonsPublishRejected("Commons import failed closed: attestation is unsigned, unlisted, or unverifiable.")
        before = copy.deepcopy(original)
        fork_payload = {
            "fork_of": contribution_id,
            "sector": sector,
            "source_hub": self.rslz_store.commons_hub(sector),
            "rslz_payload": copy.deepcopy(original.get("rslz_payload") or {}),
            "title": original.get("title"),
            "read_only_source": True,
        }
        saved = self.rslz_store.save_commons_fork(soul_id, contribution_id, fork_payload)
        after = self.rslz_store.get_sector_contribution(sector, contribution_id)
        if after != before:
            raise StoreError("commons import mutated the shared copy")
        return {
            "fork_hub_id": self.rslz_store.fork_hub(soul_id),
            "contribution_id": contribution_id,
            "fork": saved,
            "commons_unchanged": True,
            "diagnostics": self.diagnose_artifact(original),
        }

    def _checkpoint_hash(self, soul_id: str) -> str:
        try:
            return str(self.soul_store.current_checkpoint(soul_id))
        except KeyError:
            return str(default_gate_store().current_checkpoint_hash(soul_id))

    def _mint_guild_crest(self, soul_id: str, module: GuildTrialModule, cp_hash: str, audit_digest: str) -> None:
        skill = HadesSkillSequence(
            skill_id=module.minted_crest_skill_id,
            intent_signature=f"guild:{module.sector}:{module.guild_trial_id}",
            verified_steps=(module.guild_trial_id, module.sector, audit_digest or "verified"),
            success_count=1,
            last_verified_checkpoint=cp_hash,
            attestation=LEARNED_STRUCTURAL,
        )
        try:
            self.soul_store.append_soul_skill(soul_id, skill)
        except KeyError:
            self.rslz_store.append_soul_skill(soul_id, skill)

    def _sign_outbound_attestation(
        self,
        *,
        artifact_ref: str,
        artifact_hash: str,
        checkpoint_hash: str,
        soul_id: str,
    ) -> dict[str, Any]:
        if self._attest_key is None:
            raise CommonsPublishRejected(
                "Guild signing key is not configured. Set RESILEOS_GUILD_SIGNING_KEY before publishing to Sector Commons."
            )
        try:
            entry = select_active_signing_key(
                self.attestation_registry,
                self.attestation_signing_key_id or None,
            )
        except ValueError as exc:
            raise CommonsPublishRejected(str(exc)) from exc
        if public_key_b64(self._attest_key) != str(entry.get("public_key") or ""):
            raise CommonsPublishRejected("Configured guild signing key does not match the active registry public key.")
        signed = emit_attestation(
            artifact_ref=artifact_ref,
            artifact_hash=artifact_hash,
            attestation=LEARNED_STRUCTURAL,
            checkpoint_hash=checkpoint_hash,
            signing_key_id=str(entry.get("signing_key_id") or ""),
            private_key=self._attest_key,
            beneficiary_moniker=soul_id,
        )
        return signed

    def _sign_completion(
        self,
        soul_id: str,
        module: GuildTrialModule,
        artifact: dict[str, Any],
        checkpoint_hash: str,
    ) -> dict[str, Any] | None:
        """Internal graduation draft. Outbound commons attestations use the registry key."""
        artifact_hash = hashlib.sha3_256(
            json.dumps(artifact, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        try:
            return self._sign_outbound_attestation(
                artifact_ref=f"guild:{module.guild_trial_id}:{soul_id}",
                artifact_hash=artifact_hash,
                checkpoint_hash=checkpoint_hash,
                soul_id=soul_id,
            )
        except CommonsPublishRejected:
            return None


_ENGINE: ChironGuildEngine | None = None


def default_guild_engine() -> ChironGuildEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = ChironGuildEngine()
    return _ENGINE


def set_guild_engine(engine: ChironGuildEngine | None) -> None:
    global _ENGINE
    _ENGINE = engine


AcademyQuotaExceeded = QuotaExceeded
