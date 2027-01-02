"""Minimal contributor standing hook for consensus independence.

Main has no Packet 7 temporal-report or contributor registry. This
in-memory table is the hook consensus uses until that registry lands.
Independence counts distinct owners in good standing, never raw Souls.
"""
from __future__ import annotations

from typing import Any

GOOD_STANDING = "good"
SUSPENDED = "suspended"
REVOKED = "revoked"


class ContributorStanding:
    """Owner/contributor registry used by creator-dedup consensus."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._owners: dict[str, str] = {}
        self._status: dict[str, str] = {}
        self._multiplier: dict[str, float] = {}

    def bind_soul(self, soul_id: str, owner_id: str) -> None:
        soul = str(soul_id or "").strip()
        owner = str(owner_id or "").strip() or soul
        if not soul:
            raise ValueError("soul_id is required")
        self._owners[soul] = owner
        self._status.setdefault(owner, GOOD_STANDING)
        self._multiplier.setdefault(owner, 1.0)

    def owner_of(self, soul_id: str) -> str:
        soul = str(soul_id or "").strip()
        return self._owners.get(soul, soul)

    def set_status(self, owner_id: str, status: str) -> None:
        owner = str(owner_id or "").strip()
        value = str(status or GOOD_STANDING).strip().lower()
        if value not in {GOOD_STANDING, SUSPENDED, REVOKED}:
            raise ValueError("status must be good, suspended, or revoked")
        self._status[owner] = value
        self._multiplier.setdefault(owner, 1.0)

    def set_multiplier(self, owner_id: str, multiplier: float) -> None:
        owner = str(owner_id or "").strip()
        self._multiplier[owner] = float(multiplier)
        self._status.setdefault(owner, GOOD_STANDING)

    def counts_as_supporter(self, soul_id: str) -> bool:
        owner = self.owner_of(soul_id)
        if self._status.get(owner, GOOD_STANDING) in {SUSPENDED, REVOKED}:
            return False
        if float(self._multiplier.get(owner, 1.0)) == 0.0:
            return False
        return True

    def independent_owners(self, soul_ids: list[str] | tuple[str, ...]) -> tuple[str, ...]:
        owners: list[str] = []
        seen: set[str] = set()
        for soul_id in soul_ids:
            if not self.counts_as_supporter(soul_id):
                continue
            owner = self.owner_of(soul_id)
            if owner in seen:
                continue
            seen.add(owner)
            owners.append(owner)
        return tuple(owners)

    def snapshot(self) -> dict[str, Any]:
        return {
            "owners": dict(self._owners),
            "status": dict(self._status),
            "multiplier": dict(self._multiplier),
        }


_STANDING: ContributorStanding | None = None


def default_contributor_standing() -> ContributorStanding:
    global _STANDING
    if _STANDING is None:
        _STANDING = ContributorStanding()
    return _STANDING


def set_contributor_standing(standing: ContributorStanding | None) -> None:
    global _STANDING
    _STANDING = standing
