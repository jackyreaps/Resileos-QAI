"""Commons, moniker, legion, and consensus routes. Auth matches Packet 3/4."""
from __future__ import annotations

from typing import Any

from resileos.agents.contributor_standing import default_contributor_standing
from resileos.agents.load_shedder import default_load_shedder
from resileos.agents.moniker import MonikerError, default_moniker_registry, public_appearance
from resileos.agents.remix_chain import RemixError, default_remix_chain
from resileos.agents.soul_store import default_soul_store
from resileos.world.consensus import (
    ConsensusError,
    InvariantLocked,
    default_consensus_store,
)
from resileos.world.hub_dream import default_hub_dream
from resileos.world.legion import LegionError, default_legion_registry


def _soul_ref(soul_id: str) -> str:
    try:
        return default_soul_store().get(soul_id).character_anchor
    except Exception:
        return f"anchor:{soul_id}"


def register_social_routes(app: Any, auth_dep: Any) -> None:
    from fastapi import Body, Depends, HTTPException, Query

    deps = [Depends(auth_dep)]

    @app.get("/api/social/feed", dependencies=deps)
    def social_feed(
        hub_id: str = Query("anon"),
        asset_type: str = Query(""),
        legion: str = Query(""),
        share_level: str = Query(""),
    ) -> dict[str, Any]:
        posts = default_remix_chain().feed(
            hub_id,
            asset_type=asset_type or None,
            legion=legion or None,
            share_level=share_level or None,
        )
        return {"hub_id": hub_id, "posts": posts}

    @app.post("/api/social/post", dependencies=deps)
    def social_post(payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        body = dict(payload or {})
        hub_id = str(body.get("hub_id") or "anon")
        soul_id = str(body.get("soul_id") or "")
        if not soul_id:
            raise HTTPException(400, "soul_id is required")
        registry = default_moniker_registry()
        moniker = registry.get(hub_id, soul_id)
        if moniker is None:
            try:
                moniker = registry.upsert(
                    hub_id=hub_id,
                    soul_id=soul_id,
                    alias=str(body.get("alias") or "creator"),
                    display_alias=str(body.get("display_alias") or body.get("alias") or "creator"),
                    soul_ref=_soul_ref(soul_id),
                )
            except MonikerError as exc:
                raise HTTPException(400, str(exc)) from exc
        try:
            return default_remix_chain().create_post(
                hub_id=hub_id,
                moniker=moniker,
                asset_type=str(body.get("asset_type") or "visual"),
                asset_ref=str(body.get("asset_ref") or "asset"),
                diff=dict(body.get("diff") or {}),
                caption=str(body.get("caption") or ""),
                forked_from=body.get("forked_from"),
                original_author=body.get("original_author"),
            )
        except RemixError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/api/social/fork", dependencies=deps)
    def social_fork(payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        body = dict(payload or {})
        body["forked_from"] = body.get("forked_from") or body.get("post_id")
        return social_post(body)

    @app.get("/api/social/moniker", dependencies=deps)
    def social_moniker(hub_id: str = Query("anon"), soul_id: str = Query("")) -> dict[str, Any]:
        if not soul_id:
            raise HTTPException(400, "soul_id is required")
        row = default_moniker_registry().get(hub_id, soul_id)
        if row is None:
            return {"hub_id": hub_id, "soul_id": soul_id, "moniker": None}
        return {"hub_id": hub_id, "moniker": row.to_dict(), "appearance": public_appearance(row)}

    @app.put("/api/social/moniker", dependencies=deps)
    def social_moniker_update(payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        body = dict(payload or {})
        hub_id = str(body.get("hub_id") or "anon")
        soul_id = str(body.get("soul_id") or "")
        if not soul_id:
            raise HTTPException(400, "soul_id is required")
        existing = default_moniker_registry().get(hub_id, soul_id)
        try:
            row = default_moniker_registry().upsert(
                hub_id=hub_id,
                soul_id=soul_id,
                alias=str(body.get("alias") or (existing.alias if existing else "creator")),
                display_alias=str(
                    body.get("display_alias")
                    or body.get("alias")
                    or (existing.display_alias if existing else "creator")
                ),
                soul_ref=str(body.get("soul_ref") or (existing.soul_ref if existing else _soul_ref(soul_id))),
                share_individual=str(
                    body.get("share_individual") or (existing.share_individual if existing else "alias")
                ),
                share_group=str(body.get("share_group") or (existing.share_group if existing else "contribute")),
                legion=body.get("legion") if "legion" in body else (existing.legion if existing else None),
                tier_badge=str(body.get("tier_badge") or (existing.tier_badge if existing else "2d_medallion")),
                crest_count=int(body.get("crest_count") or (existing.crest_count if existing else 0)),
            )
        except MonikerError as exc:
            raise HTTPException(400, str(exc)) from exc
        owner_id = str(body.get("owner_id") or soul_id)
        default_contributor_standing().bind_soul(soul_id, owner_id)
        return {"moniker": row.to_dict(), "appearance": public_appearance(row)}

    @app.get("/api/social/consensus", dependencies=deps)
    def social_consensus(hub_id: str = Query("anon")) -> dict[str, Any]:
        store = default_consensus_store()
        patterns = store.list_patterns(hub_id)
        promoted = [row for row in patterns if row.get("status") == "promoted"]
        eye = "green"
        if any(row.get("status") == "candidate" for row in patterns):
            eye = "yellow"
        if any(row.get("status") == "reverted" for row in patterns) and not promoted:
            eye = "red"
        report = default_hub_dream().residual(hub_id)
        return {
            "hub_id": hub_id,
            "patterns": patterns,
            "promoted": promoted,
            "agent_eye": eye,
            "plain_english": (report.get("report") or {}).get("plain_english")
            or "Shared starting points show up after independent creators land on the same choice.",
            "authoritative": False,
        }

    @app.get("/api/social/consensus/{pattern_id}", dependencies=deps)
    def social_consensus_detail(pattern_id: str, hub_id: str = Query("anon")) -> dict[str, Any]:
        row = default_consensus_store().get_pattern(hub_id, pattern_id)
        if row is None:
            raise HTTPException(404, "unknown pattern")
        return {"hub_id": hub_id, "pattern": row, "why": row.get("why"), "authoritative": False}

    @app.post("/api/social/consensus/{pattern_id}/revert", dependencies=deps)
    def social_consensus_revert(pattern_id: str, payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        hub_id = str((payload or {}).get("hub_id") or "anon")
        try:
            row = default_consensus_store().revert_pattern(hub_id, pattern_id)
        except ConsensusError as exc:
            raise HTTPException(404, str(exc)) from exc
        return {"hub_id": hub_id, "pattern": row}

    @app.post("/api/social/consensus/{pattern_id}/override", dependencies=deps)
    def social_consensus_override(pattern_id: str, payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        body = dict(payload or {})
        hub_id = str(body.get("hub_id") or "anon")
        soul_value = body.get("value")
        row = default_consensus_store().get_pattern(hub_id, pattern_id)
        chosen = default_consensus_store().resolve_value(soul_value, (row or {}).get("value"))
        return {
            "hub_id": hub_id,
            "pattern_id": pattern_id,
            "value": chosen,
            "overridden": soul_value is not None,
            "authoritative": False,
        }

    @app.get("/api/social/legion", dependencies=deps)
    def social_legion(sector: str = Query("open")) -> dict[str, Any]:
        try:
            return default_legion_registry().info(sector)
        except LegionError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.post("/api/social/legion/join", dependencies=deps)
    def social_legion_join(payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        body = dict(payload or {})
        try:
            joined = default_legion_registry().join(str(body.get("sector") or ""), str(body.get("hub_id") or ""))
        except LegionError as exc:
            raise HTTPException(400, str(exc)) from exc
        soul_id = str(body.get("soul_id") or "")
        hub_id = str(body.get("hub_id") or "")
        if soul_id and hub_id:
            existing = default_moniker_registry().get(hub_id, soul_id)
            if existing is not None:
                default_moniker_registry().upsert(
                    hub_id=hub_id,
                    soul_id=soul_id,
                    alias=existing.alias,
                    display_alias=existing.display_alias,
                    soul_ref=existing.soul_ref,
                    share_individual=existing.share_individual,
                    share_group=existing.share_group,
                    legion=str(body.get("sector") or existing.legion or "open"),
                    tier_badge=existing.tier_badge,
                    crest_count=existing.crest_count,
                )
        return joined

    @app.get("/api/social/hub/residual", dependencies=deps)
    def social_hub_residual(hub_id: str = Query("anon")) -> dict[str, Any]:
        return default_hub_dream().residual(hub_id)

    @app.post("/api/social/hub/dream", dependencies=deps)
    def social_hub_dream(payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        hub_id = str((payload or {}).get("hub_id") or "anon")
        return default_hub_dream().run(hub_id, manual=True)

    @app.post("/api/social/recipe", dependencies=deps)
    def social_recipe(payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        body = dict(payload or {})
        soul_id = str(body.get("soul_id") or "")
        if not soul_id:
            raise HTTPException(400, "soul_id is required")
        return default_hub_dream().record_recipe(
            str(body.get("hub_id") or "anon"),
            soul_id,
            param=str(body.get("param") or "lighting"),
            value=body.get("value"),
            confidence=float(body.get("confidence") or 0.0),
            owner_id=str(body.get("owner_id") or soul_id),
        )

    @app.post("/api/social/parameters/suggest", dependencies=deps)
    def social_param_suggest(payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        from resileos.world.consensus import suggest_parameter_change

        body = dict(payload or {})
        try:
            suggestion = suggest_parameter_change(
                str(body.get("name") or ""),
                body.get("value"),
                reason=str(body.get("reason") or "Recent use drifted."),
            )
        except InvariantLocked as exc:
            raise HTTPException(403, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(400, str(exc)) from exc
        default_consensus_store().remember_suggestion(suggestion)
        return suggestion

    @app.post("/api/social/parameters/approve", dependencies=deps)
    def social_param_approve(payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        body = dict(payload or {})
        try:
            return default_consensus_store().approve_suggestion(
                str(body.get("name") or ""),
                body.get("value"),
                human_approved=bool(body.get("human_approved")),
            )
        except InvariantLocked as exc:
            raise HTTPException(403, str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc

    @app.get("/api/social/pause", dependencies=deps)
    def social_pause_state() -> dict[str, Any]:
        return default_load_shedder().state()
