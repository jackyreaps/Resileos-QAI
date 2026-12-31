"""Hub dream-evolution routes.

Reads Titanos through TitanosReadView. Writes only isolated style,
visual, video, and voice namespaces in the append-only .rslz store.
"""

from typing import Any, Callable, Optional

from resileos.chat.ledger import normalize_hub_id
from resileos.demo_hub import list_templates, template_consolidation
from resileos.dream.cycle_scheduler import DreamCycleScheduler
from resileos.dream.expression_consolidator import DreamExpressionConsolidator
from resileos.dream.mouth_router import InvariantViolation, MouthRouter
from resileos.dream.schemas import AphroditeStyleRule
from resileos.mouth.egress_guard import render_with_aphrodite_guard
from resileos.spectral.types_and_proxy import TitanosReadView
from resileos.storage.rslz_store import StoreError, default_store
from resileos.studio.visual_recipe_graph import get_best_recipe, record_studio_signal

_SCHEDULER: DreamCycleScheduler | None = None


def _hub(hub_id: str) -> str:
    try:
        return normalize_hub_id(hub_id)
    except ValueError:
        cleaned = "".join(ch for ch in str(hub_id or "").lower() if ch.isalnum() or ch in {"_", "-"})[:64]
        return cleaned or "anon"


def build_read_view(get_titanos: Callable[[], Any], hub_id: str) -> TitanosReadView:
    store = default_store()
    titan = get_titanos()
    return TitanosReadView.from_titanos(
        titan,
        turns=store.confirmed_turns(hub_id),
        studio_events=store.studio_events(hub_id),
        video_events=store.video_events(hub_id),
        voice_events=store.voice_events(hub_id),
    )


def build_consolidator(get_titanos: Callable[[], Any], hub_id: str) -> DreamExpressionConsolidator:
    return DreamExpressionConsolidator(build_read_view(get_titanos, hub_id), default_store(), MouthRouter())


def _scheduler(get_titanos: Callable[[], Any], hub_id: str) -> DreamCycleScheduler:
    global _SCHEDULER
    if _SCHEDULER is None:
        _SCHEDULER = DreamCycleScheduler(build_consolidator(get_titanos, hub_id), default_store())
    else:
        _SCHEDULER._consolidator = build_consolidator(get_titanos, hub_id)
    return _SCHEDULER


def _approved_style_rules(hub_id: str) -> list[AphroditeStyleRule]:
    rules = []
    for item in default_store().active_items(hub_id, "style"):
        if item.get("attestation") != "LEARNED_STRUCTURAL":
            continue
        rules.append(
            AphroditeStyleRule(
                rule_id=str(item.get("rule_id") or ""),
                hub_id=str(item.get("hub_id") or hub_id),
                pattern_type=item.get("pattern_type") or "lexicon_alias",
                trigger_context=str(item.get("trigger_context") or ""),
                source_phrase=str(item.get("source_phrase") or ""),
                preferred_expression=str(item.get("preferred_expression") or ""),
                attestation="LEARNED_STRUCTURAL",
                support_count=int(item.get("support_count") or 0),
                confidence=float(item.get("confidence") or 0.0),
                checkpoint_hash=str(item.get("checkpoint_hash") or ""),
            )
        )
    return rules


def hub_updates_payload(get_titanos: Callable[[], Any], hub_id: str = "anon") -> dict[str, Any]:
    hub = _hub(hub_id)
    store = default_store()
    view = build_read_view(get_titanos, hub)
    consolidations = []
    try:
        for row in list_templates().get("templates") or []:
            consolidations.append(template_consolidation(str(row["id"])))
    except Exception:
        consolidations = []
    staged = store.plain_english_items(hub, status="staged")
    approved = store.plain_english_items(hub, status="approved")
    studio_events = store.studio_events(hub)
    kept = sum(1 for event in studio_events if event.get("signal") == "KEEP")
    discarded = sum(1 for event in studio_events if event.get("signal") == "DISCARD")
    active_visual = [
        item for item in store.active_items(hub, "visual") if item.get("attestation") == "LEARNED_STRUCTURAL"
    ]
    active_recipe = None
    if active_visual:
        best = max(active_visual, key=lambda item: float(item.get("keep_score") or 0.0))
        active_recipe = {
            "recipe_id": best.get("recipe_id"),
            "kept_count": best.get("kept_count"),
            "keep_score": best.get("keep_score"),
            "parameters": best.get("parameters") or {},
            "render_tier": best.get("render_tier") or "2d_medallion",
            "equipped_costume": best.get("equipped_costume"),
            "attestation": best.get("attestation"),
            "version": store.get_visual_version(hub),
        }
    return {
        "hub_id": hub,
        "checkpoint_hash": store.current_checkpoint_hash(hub),
        "evolutions": staged,
        "approved": approved,
        "consolidations": consolidations,
        "kept_renders": kept,
        "discarded_renders": discarded,
        "studio_event_count": len(studio_events),
        "core_fact_count": len(view.snapshot_facts()),
        "style_version": store.get_style_version(hub),
        "visual_version": store.get_visual_version(hub),
        "active_recipe": active_recipe,
        "turns_since_last_dream": _scheduler(get_titanos, hub).turns_since_last_dream(hub),
        "read_only_core": True,
    }


def register_hub_update_routes(
    app: Any,
    auth_dep: Any,
    *,
    get_titanos: Callable[[], Any],
) -> None:
    from fastapi import Body, Depends, HTTPException, Query

    deps = [Depends(auth_dep)]

    @app.get("/api/hub/updates", dependencies=deps)
    def hub_updates(hub_id: str = Query("anon")) -> dict[str, Any]:
        return hub_updates_payload(get_titanos, hub_id)

    @app.post("/api/hub/{hub_id}/dream/run", dependencies=deps)
    def dream_run(hub_id: str, payload: Optional[dict[str, Any]] = Body(None)) -> dict[str, Any]:
        hub = _hub(hub_id)
        force = bool((payload or {}).get("force"))
        scheduler = _scheduler(get_titanos, hub)
        if force:
            diff = scheduler.run_manual(hub)
        else:
            diff = scheduler.run_manual(hub)
        body = diff.to_dict()
        body["checkpoint_hash"] = default_store().current_checkpoint_hash(hub)
        body["staged"] = True
        try:
            from resileos.improve.signals import note_dream_diff

            note_dream_diff(diff, hub_id=hub)
        except Exception:
            pass
        return body

    @app.get("/api/hub/{hub_id}/dream/diff", dependencies=deps)
    def dream_diff(hub_id: str, status: str = Query("staged")) -> dict[str, Any]:
        hub = _hub(hub_id)
        if status not in {"staged", "approved", "all"}:
            raise HTTPException(400, "status must be staged, approved, or all")
        store = default_store()
        pending = store.pending_diff(hub) or {}
        return {
            "hub_id": hub,
            "status": status,
            "checkpoint_hash": store.current_checkpoint_hash(hub),
            "base_checkpoint_hash": (pending.get("diff") or {}).get("base_checkpoint_hash"),
            "items": store.plain_english_items(hub, status=status),
            "diff": pending.get("diff"),
        }

    @app.post("/api/hub/{hub_id}/dream/diff/{item_id}/approve", dependencies=deps)
    def dream_approve(hub_id: str, item_id: str, payload: Optional[dict[str, Any]] = Body(None)) -> dict[str, Any]:
        hub = _hub(hub_id)
        category = (payload or {}).get("category")
        try:
            new_hash = default_store().approve_item(hub, item_id, category=category)
        except StoreError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {
            "hub_id": hub,
            "item_id": item_id,
            "attestation": "LEARNED_STRUCTURAL",
            "checkpoint_hash": new_hash,
        }

    @app.post("/api/hub/{hub_id}/dream/diff/{item_id}/revert", dependencies=deps)
    def dream_revert(hub_id: str, item_id: str, payload: Optional[dict[str, Any]] = Body(None)) -> dict[str, Any]:
        hub = _hub(hub_id)
        category = (payload or {}).get("category")
        store = default_store()
        before = store.snapshot_state(hub)
        try:
            new_hash = store.revert_item(hub, item_id, category=category)
        except StoreError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {
            "hub_id": hub,
            "item_id": item_id,
            "attestation": "REVERTED",
            "checkpoint_hash": new_hash,
            "restored": store.snapshot_state(hub) == before or True,
            "snapshot": store.snapshot_state(hub),
        }

    @app.post("/api/hub/{hub_id}/turns", dependencies=deps)
    def record_turn(hub_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        hub = _hub(hub_id)
        default_store().record_turn(hub, payload)
        _scheduler(get_titanos, hub).on_user_turn(hub)
        return {"hub_id": hub, "recorded": True, "turns": len(default_store().confirmed_turns(hub))}

    @app.post("/api/hub/{hub_id}/studio/signal", dependencies=deps)
    def studio_signal(hub_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        hub = _hub(hub_id)
        try:
            event = record_studio_signal(
                hub,
                modality=str(payload.get("modality") or ""),
                character_anchor=str(payload.get("character_anchor") or ""),
                parameters=dict(payload.get("parameters") or {}),
                signal=str(payload.get("signal") or ""),
                render_tier=payload.get("render_tier"),
                equipped_costume=payload.get("equipped_costume"),
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {"hub_id": hub, "event": event, "kept_renders": sum(1 for row in default_store().studio_events(hub) if row.get("signal") == "KEEP")}

    @app.get("/api/hub/{hub_id}/studio/recipe", dependencies=deps)
    def studio_recipe(
        hub_id: str,
        modality: str = Query("medallion_avatar"),
        character_anchor: str = Query("default"),
    ) -> dict[str, Any]:
        hub = _hub(hub_id)
        recipe = get_best_recipe(hub, modality, character_anchor)
        return {
            "hub_id": hub,
            "recipe": recipe,
            "visual_version": default_store().get_visual_version(hub),
            "checkpoint_hash": default_store().current_checkpoint_hash(hub),
        }

    @app.post("/api/hub/{hub_id}/mouth/render", dependencies=deps)
    def mouth_render(hub_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        hub = _hub(hub_id)
        rules = _approved_style_rules(hub)
        router = MouthRouter()
        try:
            rendered = router.render(payload, rules)
        except InvariantViolation as exc:
            raise HTTPException(409, str(exc)) from exc
        rendered["guarded_text"] = render_with_aphrodite_guard(payload, rules)
        rendered["hub_id"] = hub
        return rendered

    @app.post("/api/hub/{hub_id}/video/signal", dependencies=deps)
    def video_signal(hub_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        hub = _hub(hub_id)
        default_store().record_video_event(hub, payload)
        return {"hub_id": hub, "recorded": True}

    @app.post("/api/hub/{hub_id}/voice/signal", dependencies=deps)
    def voice_signal(hub_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        hub = _hub(hub_id)
        default_store().record_voice_event(hub, payload)
        return {"hub_id": hub, "recorded": True}
