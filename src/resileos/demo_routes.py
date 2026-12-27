"""Public HTTP routes for the read-only demo hub and chat memory edits."""
from __future__ import annotations

from typing import Any, Callable, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from resileos.chat.ledger import (
    delete_user_triple,
    edit_user_triple,
    list_user_ledger,
    user_subject,
)
from resileos.demo_hub import (
    answer_demo,
    export_demo_snapshot,
    get_demo_hub,
    hub_public_state,
)


class DemoAskBody(BaseModel):
    message: str = Field(default="", max_length=8000)
    demo: bool = True


class DemoCrawlBody(BaseModel):
    url: str = Field(default="", max_length=2048)


class MemoryConfirmBody(BaseModel):
    hub_id: str = "anon"
    relation: str
    obj: str


class MemoryEditBody(BaseModel):
    hub_id: str = "anon"
    relation: str
    obj: str
    new_relation: str | None = None
    new_obj: str | None = None


def register_demo_routes(
    app: FastAPI,
    auth_dep: Optional[Callable[..., Any]] = None,
    *,
    get_titanos: Callable[[], Any],
    save: Optional[Callable[[], None]] = None,
) -> None:
    deps = [Depends(auth_dep)] if auth_dep is not None else []

    @app.get("/api/v1/demo", dependencies=deps)
    def demo_state():
        return hub_public_state()

    @app.post("/api/v1/demo/ask", dependencies=deps)
    def demo_ask(body: DemoAskBody):
        text = (body.message or "").strip()
        if not text:
            raise HTTPException(400, "Type a message.")
        hub = get_demo_hub()
        before = hub.fingerprint()
        reply = answer_demo(text)
        if hub.fingerprint() != before:
            raise HTTPException(500, "demo hub mutated")
        return reply

    @app.api_route("/api/v1/demo/learn", methods=["POST", "PUT", "PATCH", "DELETE"], dependencies=deps)
    def demo_learn_blocked():
        raise HTTPException(403, "The demo sample is read-only.")

    @app.get("/api/v1/demo/world-status", dependencies=deps)
    def demo_world_status():
        from resileos.demo_crawl import world_status

        return world_status()

    @app.get("/api/v1/demo/crawl", dependencies=deps)
    def demo_crawl_remaining(request: Request):
        from resileos.demo_crawl import PROBE_LIMIT, remaining_probes, visitor_key

        visitor = visitor_key(request)
        return {
            "remaining": remaining_probes(visitor),
            "limit": PROBE_LIMIT,
            "read_only": True,
            "wrote": False,
        }

    @app.post("/api/v1/demo/crawl", dependencies=deps)
    async def demo_crawl(body: DemoCrawlBody, request: Request):
        from resileos.demo_crawl import (
            PROBE_LIMIT,
            consume_probe,
            remaining_probes,
            run_demo_crawl,
            visitor_key,
        )

        visitor = visitor_key(request)
        left = consume_probe(visitor)
        if left < 0:
            raise HTTPException(
                429,
                detail={
                    "code": "probe_exhausted",
                    "remaining": 0,
                    "limit": PROBE_LIMIT,
                    "detail": "Today's 3 free live probes are used. Sign in to save your .rslz hub.",
                },
            )
        result = await run_demo_crawl(body.url)
        result["remaining"] = remaining_probes(visitor)
        result["limit"] = PROBE_LIMIT
        return result

    @app.get("/api/v1/demo/export", dependencies=deps)
    def demo_export():
        body, snapshot = export_demo_snapshot()
        return Response(
            content=body,
            media_type="application/json",
            headers={
                "Content-Disposition": 'attachment; filename="demo.rslz"',
                "X-Resileos-Snapshot-Format": "rslz",
                "X-Resileos-Portable-Public": "1" if snapshot.get("portable_public") else "0",
            },
        )

    @app.get("/api/v1/memory", dependencies=deps)
    def memory_list(hub_id: str = Query(default="anon")):
        try:
            return list_user_ledger(get_titanos(), hub_id)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/api/v1/memory/confirm", dependencies=deps)
    def memory_confirm(body: MemoryConfirmBody):
        relation = (body.relation or "").strip()
        obj = (body.obj or "").strip()
        if not relation or not obj:
            raise HTTPException(400, "relation and obj are required")
        titan = get_titanos()
        try:
            subject = user_subject(body.hub_id)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        titan.learn(subject, relation, obj)
        if save is not None:
            try:
                save()
            except Exception:
                pass
        ledger = list_user_ledger(titan, body.hub_id)
        ledger["wrote"] = True
        ledger["confirmed"] = True
        return ledger

    @app.put("/api/v1/memory", dependencies=deps)
    def memory_edit(body: MemoryEditBody):
        try:
            ledger = edit_user_triple(
                get_titanos(),
                body.hub_id,
                body.relation,
                body.obj,
                new_relation=body.new_relation,
                new_obj=body.new_obj,
            )
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        if ledger.get("wrote") and save is not None:
            try:
                save()
            except Exception:
                pass
        return ledger

    @app.delete("/api/v1/memory", dependencies=deps)
    def memory_forget(
        hub_id: str = Query(default="anon"),
        relation: str = Query(...),
        obj: str = Query(...),
    ):
        try:
            ledger = delete_user_triple(get_titanos(), hub_id, relation, obj)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        if save is not None:
            try:
                save()
            except Exception:
                pass
        return ledger


__all__ = ["register_demo_routes"]
