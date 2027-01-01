"""guild-system contract alignment: validate, don't generate.

`.rslz` stays the local source of truth. Unsigned merit candidates are
emitted for UNVERIFIED_EXTERNAL and CANDIDATE_DREAM. Signed attestations
are emitted only for LEARNED_STRUCTURAL Guild Master Crests and
checkpoint-verified completions. ``verify_attestation`` honors the
v0.3 signing-key lifecycle.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from resileos.agents.schemas import CANDIDATE_DREAM, LEARNED_STRUCTURAL, UNVERIFIED_EXTERNAL

SYNC_EVERY_DREAM_CYCLES = 5
MAX_ACTIVE_KEYS = 2
SIGNING_KEY_REGISTRY = "schemas/registry/signing-keys.v1.json"

# Canonical alias charset: hyphens, matching guild-system
# issuer_moniker / beneficiary_moniker (`^[a-z0-9-]+$`) plus the 2–32 length.
# Keep this the single runtime constant.
MONIKER_ALIAS_PATTERN = r"^[a-z0-9-]{2,32}$"
MONIKER_ID_PATTERN = r"^[a-z0-9_]{1,12}$"
GUILD_MONIKER_PATTERN = r"^[a-z0-9-]+$"
MONIKER_ALIAS_RE = re.compile(MONIKER_ALIAS_PATTERN)
MONIKER_ID_RE = re.compile(MONIKER_ID_PATTERN)
GUILD_MONIKER_RE = re.compile(GUILD_MONIKER_PATTERN)

# Tunable social/dream parameters. Dream cycles may SUGGEST changes; a human
# or quorum must approve before the live values move. Invariants below are
# never data-tunable.
SOCIAL_CONSENSUS_PARAMS: dict[str, float | int] = {
    "hub_n": 2,
    "hub_confidence": 0.75,
    "legion_n": 5,
    "legion_confidence": 0.80,
    "global_n": 3,
    "global_confidence": 0.90,
    "recency_days": 30,
    "heterogeneity_share": 0.30,
    "pause_invalid_ratio": 0.25,
    "pause_window_seconds": 3600,
    "report_frequency_minutes": 15,
    "merit_decay_rate": 0.05,
}

SOCIAL_INVARIANT_NAMES: tuple[str, ...] = (
    "subset_check",
    "creator_dedup",
    "rslz_gate_boundary_table",
    "residual_hash_verify",
    "ed25519_verify",
    "append_only_chain",
    "no_auto_resume",
)
SOCIAL_INVARIANTS = MappingProxyType({name: True for name in SOCIAL_INVARIANT_NAMES})

TIER_LIMITS: dict[str, dict[str, object]] = {
    "VISITOR": {
        "max_souls": 1,
        "max_party": 1,
        "max_worlds": 0,
        "steps": 50,
        "hdrift": 0,
        "tier_cap": "2d_medallion",
        "obols": 0,
        "state_steps": 50,
        "hdrift_escalations": 0,
        "render_tier_cap": "2d_medallion",
        "obol_slots": 0,
    },
    "COMPANION": {
        "max_souls": 3,
        "max_party": 1,
        "max_worlds": 1,
        "steps": 500,
        "hdrift": 1,
        "tier_cap": "25d_physics",
        "obols": 2,
        "state_steps": 500,
        "hdrift_escalations": 1,
        "render_tier_cap": "25d_physics",
        "obol_slots": 2,
    },
    "SPECIALIST": {
        "max_souls": 10,
        "max_party": 4,
        "max_worlds": 5,
        "steps": 5000,
        "hdrift": 5,
        "tier_cap": "3d_high_fidelity",
        "obols": 10,
        "state_steps": 5000,
        "hdrift_escalations": 5,
        "render_tier_cap": "3d_high_fidelity",
        "obol_slots": 10,
    },
    "ARCHITECT": {
        "max_souls": 50,
        "max_party": 16,
        "max_worlds": 50,
        "steps": 50000,
        "hdrift": 20,
        "tier_cap": "3d_high_fidelity",
        "obols": 50,
        "state_steps": 50000,
        "hdrift_escalations": 20,
        "render_tier_cap": "3d_high_fidelity",
        "obol_slots": 50,
    },
}

STEP_COSTS: dict[str, int] = {
    "chat_turn": 1,
    "dream_cycle": 5,
    "render_2d": 1,
    "render_25d": 3,
    "render_3d": 5,
    "cinema_sequence": 20,
    "procedural_world": 50,
    "party_step": 2,
    "clay_build": 100,
}

CREST_MAP: dict[str, str] = {
    "chiron_verified": "2d_articulated",
    "guild_cleared": "25d_physics",
    "guild_master": "3d_high_fidelity",
}

# Operational knobs. Dream-cycle tuning may change these after a human
# approval. ``scripts/gen_contracts.py`` is the only regenerator.
RELIABILITY_PARAMS: dict[str, float | int] = {
    "settlement_batch_size": 50,
    "merit_decay_ratio": 0.10,
    "pause_invalid_ratio": 0.25,
    "pause_window_seconds": 3600,
    "anomaly_window_seconds": 900,
    "dream_metrics_days": 7,
    "dream_idle_threshold_min": 15,
    "dream_min_turns": 5,
}

# Locked. Tuning never rewrites these, and gen_contracts refuses drift.
LOCKED_INVARIANTS: dict[str, object] = {
    "subset_check": "12subset9subset3",
    "creator_dedup": True,
    "rslz_gate_table": True,
    "residual_hash_verify": True,
    "ed25519_verify": True,
    "append_only_chain": True,
    "no_auto_resume": True,
    "waist": 36,
    "phi_ranking_only": True,
    "penrose_orientation_only": True,
    "fibonacci_marks": (8, 13),
    "hash_chain": "residual_hash>scene_graph_hash>render_hash",
}

try:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
except Exception:  # pragma: no cover
    InvalidSignature = Exception  # type: ignore[misc,assignment]
    Ed25519PublicKey = None  # type: ignore[misc,assignment]


def jcs(payload: Any) -> str:
    """RFC 8785-shaped canonical JSON for ASCII guild documents."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _parse_instant(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        if "T" not in text:
            parsed = datetime.fromisoformat(text)
            return parsed.replace(tzinfo=timezone.utc)
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        return None


def _evidence(artifact_ref: str, log_ref: str) -> dict[str, str]:
    log_hash = _sha256_hex(log_ref)
    return {
        "method": "execution_reproducible",
        "log_ref": log_ref,
        "log_hash": log_hash,
    }


def emit_moniker_slug(slug: str) -> str:
    """Normalize an internal Soul slug to the guild hyphen moniker charset."""
    return str(slug or "").strip().replace("_", "-")


def emit_merit_candidate(
    *,
    artifact_ref: str,
    artifact_hash: str,
    attestation: str,
    issuer_guild: str = "resileos",
    issuer_moniker: str = "local-runtime",
    beneficiary_guild: str = "resileos",
    beneficiary_moniker: str = "local-soul",
    score: int = 0,
    log_ref: str = "rslz:local",
) -> dict[str, Any]:
    """Unsigned merit-candidate.v1 payload. Never includes a signature."""
    if attestation not in {UNVERIFIED_EXTERNAL, CANDIDATE_DREAM}:
        raise ValueError("merit candidates are only for UNVERIFIED_EXTERNAL or CANDIDATE_DREAM")
    digest = artifact_hash if len(artifact_hash) == 64 else _sha256_hex(artifact_hash or artifact_ref)
    payload = {
        "candidate_version": 1,
        "issuer_guild": issuer_guild,
        "issuer_moniker": emit_moniker_slug(issuer_moniker),
        "beneficiary_guild": beneficiary_guild,
        "beneficiary_moniker": emit_moniker_slug(beneficiary_moniker),
        "artifact_ref": artifact_ref,
        "artifact_hash": digest,
        "verification_evidence": _evidence(artifact_ref, log_ref),
        "score": int(score),
        "status": "candidate",
    }
    if "signature" in payload or "signing_key_id" in payload:
        raise RuntimeError("candidates must stay unsigned")
    return payload


def _attestation_id(doc: Mapping[str, Any]) -> str:
    body = {k: v for k, v in doc.items() if k not in {"attestation_id", "signature"}}
    return "att_" + _sha256_hex(jcs(body))


def emit_attestation(
    *,
    artifact_ref: str,
    artifact_hash: str,
    attestation: str,
    checkpoint_hash: str,
    signing_key_id: str,
    private_key: Any,
    issuer_guild: str = "resileos",
    issuer_moniker: str = "guild-master",
    beneficiary_guild: str = "resileos",
    beneficiary_moniker: str = "local-soul",
    issued_at: str | None = None,
    log_ref: str = "rslz:checkpoint",
    scores: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """Signed attestation.v1 payload. LEARNED_STRUCTURAL + checkpoint only."""
    if attestation != LEARNED_STRUCTURAL:
        raise ValueError("only LEARNED_STRUCTURAL completions emit signed attestations")
    digest = str(checkpoint_hash or "")
    if len(digest) != 64:
        raise ValueError("checkpoint_hash verification is required")
    artifact = artifact_hash if len(artifact_hash) == 64 else _sha256_hex(artifact_hash or artifact_ref)
    dims = {
        "verification_strength": 5,
        "novelty": 1,
        "difficulty": 1,
        "downstream_use": 1,
        "robustness": 1,
        "teaching_value": 1,
    }
    if scores:
        dims.update({k: int(v) for k, v in scores.items() if k in dims})
    issued = issued_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    doc: dict[str, Any] = {
        "attestation_version": 1,
        "issuer_guild": issuer_guild,
        "issuer_moniker": emit_moniker_slug(issuer_moniker),
        "signing_key_id": signing_key_id,
        "beneficiary_guild": beneficiary_guild,
        "beneficiary_moniker": emit_moniker_slug(beneficiary_moniker),
        "artifact_ref": artifact_ref,
        "artifact_hash": artifact,
        "verification_evidence": {
            "method": "execution_reproducible",
            "log_ref": log_ref,
            "log_hash": digest if len(digest) == 64 else _sha256_hex(digest),
        },
        "six_dimension_score": dims,
        "issued_at": issued,
        "signature_algorithm": "Ed25519",
        "canonicalization": "rfc8785-jcs",
    }
    doc["attestation_id"] = _attestation_id(doc)
    unsigned = {k: v for k, v in doc.items() if k != "signature"}
    signature = private_key.sign(jcs(unsigned).encode("utf-8"))
    doc["signature"] = base64.b64encode(signature).decode("ascii")
    return doc


def registry_active_count(registry: Mapping[str, Any]) -> int:
    return sum(1 for key in registry.get("keys") or [] if str(key.get("status") or "") == "active")


def registry_lifecycle_ok(registry: Mapping[str, Any] | None) -> bool:
    if not isinstance(registry, Mapping):
        return False
    max_active = int(registry.get("max_active_keys") or MAX_ACTIVE_KEYS)
    if max_active > MAX_ACTIVE_KEYS:
        return False
    if registry_active_count(registry) > MAX_ACTIVE_KEYS:
        return False
    if registry_active_count(registry) > max_active:
        return False
    return True


def _lookup_key(registry: Mapping[str, Any], signing_key_id: str) -> dict[str, Any] | None:
    for entry in registry.get("keys") or []:
        if str(entry.get("signing_key_id") or "") == signing_key_id:
            return dict(entry)
    return None


def _deprecated_allows(entry: Mapping[str, Any], issued_at: str) -> bool:
    deprecated_at = _parse_instant(entry.get("deprecated_at"))
    issued = _parse_instant(issued_at)
    if deprecated_at is None or issued is None:
        return False
    return issued < deprecated_at


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def load_signing_key_registry(path: str | Path | None = None) -> dict[str, Any]:
    """Load the public guild-system signing-key registry. Missing files fail closed."""
    target = Path(path) if path is not None else _repo_root() / SIGNING_KEY_REGISTRY
    if not target.is_file():
        return {}
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return dict(payload) if isinstance(payload, dict) else {}


def key_is_expired(entry: Mapping[str, Any] | None, *, now: datetime | None = None) -> bool:
    if not isinstance(entry, Mapping):
        return True
    expires = _parse_instant(entry.get("expires_at"))
    if expires is None:
        return False
    current = now or datetime.now(timezone.utc)
    return current >= expires


def key_not_yet_active(entry: Mapping[str, Any] | None, *, now: datetime | None = None) -> bool:
    if not isinstance(entry, Mapping):
        return True
    active_from = _parse_instant(entry.get("active_from"))
    if active_from is None:
        return False
    current = now or datetime.now(timezone.utc)
    return current < active_from


def select_active_signing_key(
    registry: Mapping[str, Any] | None,
    signing_key_id: str | None = None,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return the ACTIVE registry key that may sign. Deprecated keys never sign."""
    if not registry_lifecycle_ok(registry):
        raise ValueError("signing-key registry is missing or exceeds max_active_keys")
    assert registry is not None
    wanted = str(signing_key_id or "").strip()
    candidates: list[dict[str, Any]] = []
    for raw in registry.get("keys") or []:
        entry = dict(raw)
        if wanted and str(entry.get("signing_key_id") or "") != wanted:
            continue
        status = str(entry.get("status") or "")
        if status != "active":
            continue
        if key_is_expired(entry, now=now) or key_not_yet_active(entry, now=now):
            continue
        candidates.append(entry)
    if wanted and not candidates:
        entry = _lookup_key(registry, wanted)
        if entry is None:
            raise ValueError(f"signing_key_id {wanted} is not in the registry")
        status = str(entry.get("status") or "")
        if status == "deprecated":
            raise ValueError(f"deprecated signing key {wanted} cannot sign")
        if status == "revoked":
            raise ValueError(f"revoked signing key {wanted} cannot sign")
        if key_is_expired(entry, now=now):
            raise ValueError(f"expired signing key {wanted} cannot sign")
        raise ValueError(f"signing key {wanted} is not active")
    if not candidates:
        raise ValueError("no active signing key is available")
    if not wanted and len(candidates) != 1:
        raise ValueError("signing_key_id is required when more than one active key exists")
    return candidates[0]


def load_guild_signing_private_key(raw: str | None = None) -> Any:
    """Load Ed25519 private key material from configuration. Never logs the secret."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    material = str(raw if raw is not None else os.environ.get("RESILEOS_GUILD_SIGNING_KEY") or "").strip()
    if not material:
        return None
    if len(material) == 64 and all(char in "0123456789abcdefABCDEF" for char in material):
        seed = bytes.fromhex(material)
    else:
        try:
            seed = base64.b64decode(material, validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError("RESILEOS_GUILD_SIGNING_KEY is not valid hex or base64") from exc
    if len(seed) != 32:
        raise ValueError("RESILEOS_GUILD_SIGNING_KEY must decode to 32 bytes")
    return Ed25519PrivateKey.from_private_bytes(seed)


def configured_guild_signing_key_id() -> str:
    return str(os.environ.get("RESILEOS_GUILD_SIGNING_KEY_ID") or "").strip()


def verify_attestation(
    doc: Mapping[str, Any] | None,
    registry: Mapping[str, Any] | None,
) -> bool:
    """Verify a signed attestation against the published key registry.

    Active keys verify. Deprecated keys verify only historical
    attestations issued before ``deprecated_at``. Revoked keys fail.
    Registries with more than ``max_active_keys`` (2) active entries fail.
    """
    if not isinstance(doc, Mapping) or not registry_lifecycle_ok(registry):
        return False
    assert registry is not None
    if str(doc.get("signature_algorithm") or "") != "Ed25519":
        return False
    if str(doc.get("canonicalization") or "") != "rfc8785-jcs":
        return False
    signature_b64 = str(doc.get("signature") or "")
    if len(signature_b64) != 88:
        return False
    key_id = str(doc.get("signing_key_id") or "")
    entry = _lookup_key(registry, key_id)
    if entry is None:
        return False
    if str(entry.get("algorithm") or "") != "Ed25519":
        return False
    status = str(entry.get("status") or "")
    if status == "revoked":
        return False
    if key_is_expired(entry):
        return False
    issued_at = str(doc.get("issued_at") or "")
    expires = _parse_instant(entry.get("expires_at"))
    issued = _parse_instant(issued_at)
    if expires is not None and issued is not None and issued >= expires:
        return False
    active_from = _parse_instant(entry.get("active_from"))
    if active_from is not None and issued is not None and issued < active_from:
        return False
    if status == "deprecated":
        if not _deprecated_allows(entry, issued_at):
            return False
    elif status != "active":
        return False
    if Ed25519PublicKey is None:
        return False
    try:
        public_raw = base64.b64decode(str(entry.get("public_key") or ""), validate=True)
        signature = base64.b64decode(signature_b64, validate=True)
        unsigned = {k: v for k, v in doc.items() if k != "signature"}
        Ed25519PublicKey.from_public_bytes(public_raw).verify(signature, jcs(unsigned).encode("utf-8"))
    except (InvalidSignature, ValueError, TypeError):
        return False
    expected_id = _attestation_id(doc)
    if str(doc.get("attestation_id") or "") != expected_id:
        return False
    return True


def emit_for_output(
    *,
    attestation: str,
    artifact_ref: str,
    artifact_hash: str,
    checkpoint_hash: str = "",
    signing_key_id: str = "",
    private_key: Any = None,
) -> dict[str, Any]:
    if attestation in {UNVERIFIED_EXTERNAL, CANDIDATE_DREAM}:
        return emit_merit_candidate(
            artifact_ref=artifact_ref,
            artifact_hash=artifact_hash,
            attestation=attestation,
        )
    if attestation == LEARNED_STRUCTURAL:
        if private_key is None:
            raise ValueError("signed attestations require a guild signing key")
        return emit_attestation(
            artifact_ref=artifact_ref,
            artifact_hash=artifact_hash,
            attestation=attestation,
            checkpoint_hash=checkpoint_hash,
            signing_key_id=signing_key_id,
            private_key=private_key,
        )
    raise ValueError(f"unsupported attestation {attestation}")


class GuildSyncState:
    """Batch-sync helper. `.rslz` remains the source of truth."""

    def __init__(self) -> None:
        self.dream_cycles = 0
        self.last_sync_cycle = 0
        self.session_ended = False
        self.pending: list[dict[str, Any]] = []

    def on_dream_complete(self, batch: Mapping[str, Any] | None = None) -> dict[str, Any]:
        self.dream_cycles += 1
        if batch:
            self.pending.append(dict(batch))
        due = self.should_sync()
        payload = {
            "dream_cycles": self.dream_cycles,
            "should_sync": due,
            "source_of_truth": ".rslz",
            "validate_dont_generate": True,
        }
        if due:
            payload["batch"] = self.flush()
        return payload

    def should_sync(self, *, session_end: bool = False) -> bool:
        if session_end or self.session_ended:
            return True
        return (self.dream_cycles - self.last_sync_cycle) >= SYNC_EVERY_DREAM_CYCLES

    def end_session(self) -> dict[str, Any]:
        self.session_ended = True
        return {
            "should_sync": True,
            "batch": self.flush(),
            "source_of_truth": ".rslz",
        }

    def flush(self) -> list[dict[str, Any]]:
        rows = list(self.pending)
        self.pending.clear()
        self.last_sync_cycle = self.dream_cycles
        self.session_ended = False
        return rows


_SYNC = GuildSyncState()


def on_dream_complete(batch: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return _SYNC.on_dream_complete(batch)


def should_sync(*, session_end: bool = False) -> bool:
    return _SYNC.should_sync(session_end=session_end)


def reset_sync_state() -> None:
    global _SYNC
    _SYNC = GuildSyncState()
