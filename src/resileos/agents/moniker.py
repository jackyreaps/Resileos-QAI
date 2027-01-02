"""Per-hub public alias. Not a global username.

``share_individual`` and ``share_group`` are independent axes stored
through the Titanos write gate. Soul credentials never leave the vault.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Mapping

from resileos.agents.contracts import MONIKER_ALIAS_RE, MONIKER_ID_RE, emit_moniker_slug
from resileos.storage.rslz_gate import default_gate_store, write

SHARE_INDIVIDUAL = ("anonymous", "alias", "full")
SHARE_GROUP = ("private", "contribute", "open")
LEGIONS = ("cinema", "code", "world", "open")


class MonikerError(ValueError):
    """Raised when a moniker field fails closed."""


def canonical_alias(raw: str) -> str:
    text = emit_moniker_slug(raw).lower()
    if not MONIKER_ALIAS_RE.match(text):
        raise MonikerError("alias must match the canonical moniker charset")
    return text


def moniker_id_for(soul_id: str, alias: str) -> str:
    digest = hashlib.sha3_256(f"{soul_id}{alias}".encode("utf-8")).hexdigest()[:12]
    if not MONIKER_ID_RE.match(digest):
        raise MonikerError("moniker_id derivation failed")
    return digest


def _display_alias(raw: str, canonical: str) -> str:
    text = str(raw or "").strip() or canonical
    if len(text) > 32:
        raise MonikerError("display_alias is too long")
    folded = emit_moniker_slug(text).lower()
    if folded != canonical:
        raise MonikerError("display_alias must be the case-preserving form of alias")
    return text


@dataclass(frozen=True)
class Moniker:
    moniker_id: str
    alias: str
    display_alias: str
    soul_ref: str
    hub_id: str
    soul_id: str
    share_individual: str
    share_group: str
    legion: str | None = None
    tier_badge: str = "2d_medallion"
    crest_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "moniker_id": self.moniker_id,
            "alias": self.alias,
            "display_alias": self.display_alias,
            "soul_ref": self.soul_ref,
            "hub_id": self.hub_id,
            "soul_id": self.soul_id,
            "share_individual": self.share_individual,
            "share_group": self.share_group,
            "legion": self.legion,
            "tier_badge": self.tier_badge,
            "crest_count": int(self.crest_count),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Moniker":
        legion = data.get("legion")
        return cls(
            moniker_id=str(data.get("moniker_id") or ""),
            alias=str(data.get("alias") or ""),
            display_alias=str(data.get("display_alias") or data.get("alias") or ""),
            soul_ref=str(data.get("soul_ref") or ""),
            hub_id=str(data.get("hub_id") or ""),
            soul_id=str(data.get("soul_id") or ""),
            share_individual=str(data.get("share_individual") or "alias"),
            share_group=str(data.get("share_group") or "contribute"),
            legion=str(legion) if legion else None,
            tier_badge=str(data.get("tier_badge") or "2d_medallion"),
            crest_count=int(data.get("crest_count") or 0),
        )


def public_appearance(moniker: Moniker) -> dict[str, Any]:
    """Who this Soul is in posts. Credentials are never included."""
    if moniker.share_individual == "anonymous":
        return {"id": moniker.moniker_id, "as": "anon"}
    badge: dict[str, Any] = {
        "id": moniker.moniker_id,
        "alias": moniker.display_alias,
        "tier": moniker.tier_badge,
        "as": moniker.share_individual,
    }
    if moniker.legion:
        badge["legion"] = moniker.legion
    if moniker.share_individual == "full":
        badge["soul_ref"] = moniker.soul_ref
    return badge


def post_moniker_label(moniker: Moniker) -> str:
    """Compact post identity that still fits the 200-byte remix envelope."""
    if moniker.share_individual == "anonymous":
        return moniker.moniker_id
    if moniker.share_individual == "full":
        return f"{moniker.display_alias}:{moniker.tier_badge}"
    return moniker.display_alias


class MonikerRegistry:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._rows: dict[tuple[str, str], Moniker] = {}

    def upsert(
        self,
        *,
        hub_id: str,
        soul_id: str,
        alias: str,
        soul_ref: str,
        display_alias: str | None = None,
        share_individual: str = "alias",
        share_group: str = "contribute",
        legion: str | None = None,
        tier_badge: str = "2d_medallion",
        crest_count: int = 0,
    ) -> Moniker:
        hub = str(hub_id or "").strip() or "anon"
        soul = str(soul_id or "").strip()
        if not soul:
            raise MonikerError("soul_id is required")
        ref = str(soul_ref or "").strip()
        if not ref:
            raise MonikerError("soul_ref is required")
        existing = self._rows.get((hub, soul))
        if existing is not None and existing.soul_ref != ref:
            raise MonikerError("soul_ref is immutable")
        canon = canonical_alias(alias)
        display = _display_alias(display_alias if display_alias is not None else alias, canon)
        individual = str(share_individual or "alias")
        group = str(share_group or "contribute")
        if individual not in SHARE_INDIVIDUAL:
            raise MonikerError("share_individual must be anonymous, alias, or full")
        if group not in SHARE_GROUP:
            raise MonikerError("share_group must be private, contribute, or open")
        legion_value = str(legion).strip() if legion else None
        if legion_value and legion_value not in LEGIONS:
            raise MonikerError("unknown legion")
        row = Moniker(
            moniker_id=moniker_id_for(soul, canon),
            alias=canon,
            display_alias=display,
            soul_ref=existing.soul_ref if existing is not None else ref,
            hub_id=hub,
            soul_id=soul,
            share_individual=individual,
            share_group=group,
            legion=legion_value if legion_value is not None else (existing.legion if existing else None),
            tier_badge=str(tier_badge or (existing.tier_badge if existing else "2d_medallion")),
            crest_count=int(crest_count if crest_count else (existing.crest_count if existing else 0)),
        )
        write(hub, "social:moniker", soul, row.to_dict(), "moniker", user_approved=True)
        self._rows[(hub, soul)] = row
        return row

    def get(self, hub_id: str, soul_id: str) -> Moniker | None:
        hub = str(hub_id or "").strip() or "anon"
        soul = str(soul_id or "").strip()
        cached = self._rows.get((hub, soul))
        if cached is not None:
            return cached
        stored = default_gate_store().get(hub, "social:moniker", soul)
        if isinstance(stored, dict):
            row = Moniker.from_dict(stored)
            self._rows[(hub, soul)] = row
            return row
        return None

    def list_hub(self, hub_id: str) -> list[Moniker]:
        hub = str(hub_id or "").strip() or "anon"
        facts = default_gate_store().facts(hub, "social:moniker")
        rows: list[Moniker] = []
        for value in facts.values():
            if isinstance(value, dict) and value.get("soul_id"):
                row = Moniker.from_dict(value)
                self._rows[(hub, row.soul_id)] = row
                rows.append(row)
        return rows


_REGISTRY: MonikerRegistry | None = None


def default_moniker_registry() -> MonikerRegistry:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = MonikerRegistry()
    return _REGISTRY


def set_moniker_registry(registry: MonikerRegistry | None) -> None:
    global _REGISTRY
    _REGISTRY = registry
