"""Live world presence, roles, and activity, filtered by the two sharing axes."""
from __future__ import annotations

import time
from typing import Any

from resileos.agents.moniker import (
    SHARE_GROUP,
    SHARE_INDIVIDUAL,
    Moniker,
    default_moniker_registry,
    public_appearance,
)
from resileos.storage.rslz_gate import default_gate_store, write

SOURCE = "world_forge"
ROLES = ("owner", "builder", "visitor", "npc")


class PresenceError(PermissionError):
    """Raised when a world role or sharing axis refuses an action."""


def presence_hub(world_id: str) -> str:
    return f"world:presence:{str(world_id).strip()}"


def _moniker_for(world_id: str, soul_id: str, alias: str, soul_ref: str) -> Moniker:
    registry = default_moniker_registry()
    existing = registry.get(world_id, soul_id)
    if existing is not None:
        return existing
    safe_alias = alias or "visitor"
    try:
        return registry.upsert(
            hub_id=world_id,
            soul_id=soul_id,
            alias=safe_alias,
            display_alias=safe_alias,
            soul_ref=soul_ref or f"anchor:{soul_id}",
            legion="world",
        )
    except Exception:
        return registry.upsert(
            hub_id=world_id,
            soul_id=soul_id,
            alias="visitor",
            display_alias="visitor",
            soul_ref=soul_ref or f"anchor:{soul_id}",
            legion="world",
        )


def visible_actor(actor: dict[str, Any], viewer_soul_id: str) -> dict[str, Any] | None:
    """Hide private-group actors from everyone except themselves."""
    soul_id = str(actor.get("soul_id") or "")
    group = str(actor.get("share_group") or "contribute")
    if group == "private" and soul_id != str(viewer_soul_id or ""):
        return None
    appearance = dict(actor.get("appearance") or {})
    row = {
        "soul_id": soul_id if str(actor.get("share_individual") or "") == "full" else appearance.get("id"),
        "role": actor.get("role"),
        "cursor": actor.get("cursor") if group != "private" or soul_id == viewer_soul_id else None,
        "avatar": actor.get("avatar"),
        "appearance": appearance,
        "share_individual": actor.get("share_individual"),
        "share_group": group,
        "updated_at": actor.get("updated_at"),
    }
    if group == "contribute":
        row["note"] = ""
    elif group == "open":
        row["note"] = str(actor.get("note") or "")
    return row


class WorldPresence:
    def __init__(self) -> None:
        self._rev: dict[str, int] = {}
        self._activity_seq: dict[str, int] = {}

    def reset(self) -> None:
        self._rev.clear()
        self._activity_seq.clear()

    def join(
        self,
        *,
        world_id: str,
        soul_id: str,
        role: str,
        alias: str = "visitor",
        soul_ref: str = "",
        share_individual: str | None = None,
        share_group: str | None = None,
        cursor: dict[str, float] | None = None,
        avatar: str = "medallion",
    ) -> dict[str, Any]:
        wanted_role = role if role in ROLES else "visitor"
        moniker = _moniker_for(world_id, soul_id, alias, soul_ref)
        if share_individual or share_group:
            individual = share_individual or moniker.share_individual
            group = share_group or moniker.share_group
            if individual not in SHARE_INDIVIDUAL or group not in SHARE_GROUP:
                raise PresenceError("sharing axes are invalid")
            moniker = default_moniker_registry().upsert(
                hub_id=world_id,
                soul_id=soul_id,
                alias=moniker.alias,
                display_alias=moniker.display_alias,
                soul_ref=moniker.soul_ref,
                share_individual=individual,
                share_group=group,
                legion=moniker.legion or "world",
                tier_badge=moniker.tier_badge,
                crest_count=moniker.crest_count,
            )
        actor = {
            "world_id": world_id,
            "soul_id": soul_id,
            "role": wanted_role,
            "cursor": cursor or {"x": 0.0, "y": 0.0},
            "avatar": avatar,
            "note": "",
            "share_individual": moniker.share_individual,
            "share_group": moniker.share_group,
            "appearance": public_appearance(moniker),
            "updated_at": time.time(),
        }
        self._write_actor(world_id, soul_id, actor)
        self.record_activity(world_id, soul_id, "join", f"{wanted_role} entered")
        return actor

    def heartbeat(
        self,
        *,
        world_id: str,
        soul_id: str,
        cursor: dict[str, float] | None = None,
        note: str = "",
    ) -> dict[str, Any]:
        current = self.get_actor(world_id, soul_id)
        if current is None:
            raise KeyError(soul_id)
        current["cursor"] = cursor or current.get("cursor") or {"x": 0.0, "y": 0.0}
        if str(current.get("share_group") or "") == "open":
            current["note"] = str(note or "")[:80]
        current["updated_at"] = time.time()
        self._write_actor(world_id, soul_id, current)
        return current

    def set_role(self, world_id: str, soul_id: str, role: str, *, actor_soul_id: str) -> dict[str, Any]:
        owner = self.get_actor(world_id, actor_soul_id)
        if owner is None or owner.get("role") != "owner":
            raise PresenceError("only the world owner can change roles")
        if role not in ROLES:
            raise PresenceError("unknown world role")
        current = self.get_actor(world_id, soul_id)
        if current is None:
            raise KeyError(soul_id)
        current["role"] = role
        current["updated_at"] = time.time()
        self._write_actor(world_id, soul_id, current)
        self.record_activity(world_id, actor_soul_id, "role", f"{soul_id} is now {role}")
        return current

    def leave(self, world_id: str, soul_id: str) -> None:
        current = self.get_actor(world_id, soul_id)
        if current is None:
            return
        current["role"] = "left"
        current["updated_at"] = time.time()
        self._write_actor(world_id, soul_id, current)
        self.record_activity(world_id, soul_id, "leave", "left the world")

    def snapshot(self, world_id: str, viewer_soul_id: str) -> dict[str, Any]:
        actors = []
        for actor in self.list_actors(world_id):
            if actor.get("role") == "left":
                continue
            visible = visible_actor(actor, viewer_soul_id)
            if visible is not None:
                actors.append(visible)
        return {
            "world_id": world_id,
            "actors": actors,
            "activity": self.list_activity(world_id, viewer_soul_id),
        }

    def list_actors(self, world_id: str) -> list[dict[str, Any]]:
        facts = default_gate_store().facts(presence_hub(world_id), "world:")
        latest: dict[str, dict[str, Any]] = {}
        for value in facts.values():
            if not isinstance(value, dict) or not value.get("soul_id") or "cursor" not in value:
                continue
            soul_id = str(value["soul_id"])
            prev = latest.get(soul_id)
            if prev is None or float(value.get("updated_at") or 0) >= float(prev.get("updated_at") or 0):
                latest[soul_id] = dict(value)
        return [latest[key] for key in sorted(latest)]

    def get_actor(self, world_id: str, soul_id: str) -> dict[str, Any] | None:
        for actor in self.list_actors(world_id):
            if str(actor.get("soul_id")) == str(soul_id):
                return dict(actor)
        return None

    def record_activity(self, world_id: str, soul_id: str, kind: str, text: str) -> dict[str, Any]:
        seq = int(self._activity_seq.get(world_id) or 0) + 1
        self._activity_seq[world_id] = seq
        actor = self.get_actor(world_id, soul_id) or {}
        row = {
            "seq": seq,
            "world_id": world_id,
            "soul_id": soul_id,
            "kind": kind,
            "text": str(text or "")[:120],
            "appearance": actor.get("appearance") or {"as": "anon"},
            "share_group": actor.get("share_group") or "contribute",
            "share_individual": actor.get("share_individual") or "alias",
            "timestamp": time.time(),
        }
        write(presence_hub(world_id), "world:", f"activity:{seq}", row, SOURCE, user_approved=True)
        return row

    def list_activity(self, world_id: str, viewer_soul_id: str) -> list[dict[str, Any]]:
        facts = default_gate_store().facts(presence_hub(world_id), "world:")
        rows = []
        for value in facts.values():
            if not isinstance(value, dict) or "seq" not in value:
                continue
            group = str(value.get("share_group") or "contribute")
            if group == "private" and str(value.get("soul_id") or "") != str(viewer_soul_id or ""):
                continue
            item = dict(value)
            if group != "open":
                item["text"] = str(item.get("kind") or "activity")
            rows.append(item)
        rows.sort(key=lambda row: int(row.get("seq") or 0))
        return rows[-36:]

    def can_edit(self, world_id: str, soul_id: str) -> bool:
        actor = self.get_actor(world_id, soul_id)
        if actor is None:
            return False
        if actor.get("role") in {"owner", "builder"}:
            return str(actor.get("share_group") or "") != "private" or actor.get("role") == "owner"
        return False

    def _write_actor(self, world_id: str, soul_id: str, actor: dict[str, Any]) -> None:
        key = f"{world_id}:{soul_id}"
        rev = int(self._rev.get(key) or 0) + 1
        self._rev[key] = rev
        payload = dict(actor)
        payload["revision"] = rev
        write(presence_hub(world_id), "world:", f"actor:{soul_id}:r{rev}", payload, SOURCE, user_approved=True)


_PRESENCE: WorldPresence | None = None


def default_world_presence() -> WorldPresence:
    global _PRESENCE
    if _PRESENCE is None:
        _PRESENCE = WorldPresence()
    return _PRESENCE


def set_world_presence(presence: WorldPresence | None) -> None:
    global _PRESENCE
    _PRESENCE = presence
