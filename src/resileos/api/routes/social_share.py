"""Minimal per-hub share axes, compatible with Packet 5 moniker routes.

Packet 5 (`/api/social/*`) owns the full commons. Until that lands, this
module stores ``share_individual`` and ``share_group`` on the same GET/PUT
``/api/social/moniker`` contract so the settings UI can ship now.
"""
from __future__ import annotations

from typing import Any

SHARE_INDIVIDUAL = ("anonymous", "alias", "full")
SHARE_GROUP = ("private", "contribute", "open")

_MONIKERS: dict[tuple[str, str], dict[str, Any]] = {}


def reset_share_store() -> None:
    _MONIKERS.clear()


def _key(hub_id: str, soul_id: str) -> tuple[str, str]:
    return (str(hub_id or "anon"), str(soul_id or "anon"))


def read_moniker(hub_id: str, soul_id: str) -> dict[str, Any]:
    stored = _MONIKERS.get(_key(hub_id, soul_id))
    if stored:
        return dict(stored)
    return {
        "hub_id": str(hub_id or "anon"),
        "soul_id": str(soul_id or "anon"),
        "alias": "",
        "share_individual": "alias",
        "share_group": "contribute",
        "source": "default",
    }


def write_moniker(hub_id: str, soul_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    current = read_moniker(hub_id, soul_id)
    individual = str(payload.get("share_individual") or current["share_individual"])
    group = str(payload.get("share_group") or current["share_group"])
    if individual not in SHARE_INDIVIDUAL:
        raise ValueError("share_individual must be anonymous, alias, or full")
    if group not in SHARE_GROUP:
        raise ValueError("share_group must be private, contribute, or open")
    alias = str(payload.get("alias") if "alias" in payload else current.get("alias") or "")
    row = {
        "hub_id": str(hub_id or "anon"),
        "soul_id": str(soul_id or "anon"),
        "alias": alias[:32],
        "share_individual": individual,
        "share_group": group,
        "source": "hub",
    }
    _MONIKERS[_key(hub_id, soul_id)] = row
    return dict(row)


def register_social_share_routes(app: Any, auth_dep: Any) -> None:
    from fastapi import Body, Depends, HTTPException, Query

    deps = [Depends(auth_dep)]

    @app.get("/api/social/moniker", dependencies=deps)
    def get_moniker(hub_id: str = Query("anon"), soul_id: str = Query("anon")) -> dict[str, Any]:
        return {"moniker": read_moniker(hub_id, soul_id)}

    @app.put("/api/social/moniker", dependencies=deps)
    def put_moniker(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        hub_id = str(payload.get("hub_id") or "anon")
        soul_id = str(payload.get("soul_id") or "anon")
        try:
            moniker = write_moniker(hub_id, soul_id, payload)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {"moniker": moniker}
