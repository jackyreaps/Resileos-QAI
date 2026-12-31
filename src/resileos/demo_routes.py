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
    answer_template,
    demo_timeline,
    export_demo_snapshot,
    export_template_snapshot,
    fork_template_into_user_hub,
    get_demo_hub,
    get_template,
    hub_public_state,
    list_templates,
    template_consolidation,
)
from resileos.hub_conflict import (
    ConflictError,
    attach_conflict_card,
    demo_prefix_rows,
    prefix_match,
    resolve_user_conflict,
)
from resileos.security.proof_receipt import (
    ProofError,
    build_receipt,
    hops_from_reply,
    verify_receipt,
)
from resileos.security.rslz_snapshot import genesis_checkpoint_hash
from resileos.security.state_store import default_store


class DemoAskBody(BaseModel):
    message: str = Field(default="", max_length=8000)
    demo: bool = True


class DemoCrawlBody(BaseModel):
    url: str = Field(default="", max_length=2048)


class MemoryConfirmBody(BaseModel):
    hub_id: str = "anon"
    relation: str = ""
    obj: str = ""
    subject: str | None = None
    from_web: bool = False
    url: str = Field(default="", max_length=2048)
    title: str = Field(default="", max_length=300)
    snippet: str = Field(default="", max_length=800)
    query: str = Field(default="", max_length=500)
    user_approved: bool = False


class TemplateAskBody(BaseModel):
    message: str = Field(default="", max_length=8000)


class TemplateForkBody(BaseModel):
    hub_id: str = "anon"


class MemoryEditBody(BaseModel):
    hub_id: str = "anon"
    relation: str
    obj: str
    new_relation: str | None = None
    new_obj: str | None = None


class ConflictResolveBody(BaseModel):
    hub_id: str = "anon"
    action: str
    subject: str = ""
    relation: str
    left_obj: str
    right_obj: str


class ProofShareBody(BaseModel):
    share: bool = False
    query: str = Field(default="", max_length=8000)
    hub_id: str = "anon"
    demo: bool = False


class ProofVerifyBody(BaseModel):
    receipt: dict[str, Any] | None = None
    hash: str | None = None
    lookup: str | None = None


def _header(request: Request, name: str) -> str:
    return str(request.headers.get(name) or "").strip()


def request_signed_in(request: Request) -> bool:
    """Trial and signed-out callers cannot resolve or write a user hub."""
    if _header(request, "x-resileos-trial") == "1":
        return False
    decision = getattr(request.state, "resileos_decision", None)
    if decision is None:
        try:
            from middleware.keyring import authenticate

            decision = authenticate(request.headers, increment=False)
            request.state.resileos_decision = decision
        except Exception:
            decision = None
    if decision is not None and str(getattr(decision, "kind", "") or "") == "trial":
        return False
    if _header(request, "x-resileos-account"):
        return True
    if decision is not None and str(getattr(decision, "kind", "") or "") in {"session", "key", "account"}:
        return True
    try:
        import app as app_module

        if bool(getattr(app_module, "_AUTH_BYPASS", False)) and _header(request, "x-resileos-account"):
            return True
        if bool(getattr(app_module, "_AUTH_BYPASS", False)) and not _header(request, "x-resileos-trial"):
            # Bypass without a trial stamp is treated as a signed-in test caller
            # only when an account header is present.
            return bool(_header(request, "x-api-key") or _header(request, "x-resileos-account"))
    except Exception:
        pass
    return False


def _conflict_http(exc: ConflictError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail={"detail": str(exc), "error": exc.code})


def _proof_http(exc: ProofError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail={"detail": str(exc), "error": exc.code})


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

    @app.get("/api/v1/demo/timeline", dependencies=deps)
    def demo_checkpoint_timeline():
        before = get_demo_hub().fingerprint()
        body = demo_timeline()
        if get_demo_hub().fingerprint() != before:
            raise HTTPException(500, "demo hub mutated")
        return body

    @app.get("/api/v1/demo/prefix", dependencies=deps)
    def demo_prefix(q: str = Query(default="", max_length=200)):
        return {
            "hub_id": "world:demo",
            "read_only": True,
            "query": q,
            "triples": prefix_match(demo_prefix_rows(), q),
        }

    @app.get("/api/v1/demo/templates", dependencies=deps)
    def demo_templates():
        before = get_demo_hub().fingerprint()
        body = list_templates()
        if get_demo_hub().fingerprint() != before:
            raise HTTPException(500, "demo hub mutated")
        return body

    @app.get("/api/v1/demo/templates/{template_id}", dependencies=deps)
    def demo_template_detail(template_id: str):
        try:
            return get_template(template_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.get("/api/v1/demo/templates/{template_id}/export", dependencies=deps)
    def demo_template_export(template_id: str):
        try:
            body, snapshot = export_template_snapshot(template_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        return Response(
            content=body,
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="{template_id}.rslz"',
                "X-Resileos-Snapshot-Format": "rslz",
                "X-Resileos-Snapshot-Bytes": str(len(body)),
                "X-Resileos-Portable-Public": "1" if snapshot.get("portable_public") else "0",
            },
        )

    @app.get("/api/v1/demo/templates/{template_id}/consolidation", dependencies=deps)
    def demo_template_consolidation(template_id: str):
        try:
            return template_consolidation(template_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.post("/api/v1/demo/templates/{template_id}/ask", dependencies=deps)
    def demo_template_ask(template_id: str, body: TemplateAskBody):
        text = (body.message or "").strip()
        if not text:
            raise HTTPException(400, "Type a message.")
        try:
            return answer_template(template_id, text)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.post("/api/v1/demo/templates/{template_id}/fork", dependencies=deps)
    def demo_template_fork(template_id: str, body: TemplateForkBody, request: Request):
        if not request_signed_in(request):
            raise HTTPException(
                401,
                detail={"detail": "Sign in to fork a starter template into your hub.", "error": "sign_in_required"},
            )
        try:
            ledger = fork_template_into_user_hub(get_titanos(), template_id, body.hub_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except Exception as exc:
            from resileos.hub_conflict import ConflictError

            if isinstance(exc, ConflictError):
                raise _conflict_http(exc) from exc
            if isinstance(exc, ValueError):
                raise HTTPException(400, str(exc)) from exc
            raise
        if ledger.get("wrote") and save is not None:
            try:
                save()
            except Exception:
                pass
        return ledger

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
    def memory_list(
        hub_id: str = Query(default="anon"),
        prefix: str = Query(default="", max_length=200),
        q: str = Query(default="", max_length=200),
    ):
        try:
            ledger = list_user_ledger(get_titanos(), hub_id)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        needle = prefix or q
        if needle:
            ledger["triples"] = prefix_match(ledger.get("triples") or [], needle)
            ledger["query"] = needle
        return ledger

    @app.post("/api/v1/memory/resolve", dependencies=deps)
    def memory_resolve(body: ConflictResolveBody, request: Request):
        signed_in = request_signed_in(request)
        try:
            ledger = resolve_user_conflict(
                get_titanos(),
                hub_id=body.hub_id,
                action=body.action,
                subject=body.subject,
                relation=body.relation,
                left_obj=body.left_obj,
                right_obj=body.right_obj,
                signed_in=signed_in,
            )
        except ConflictError as exc:
            raise _conflict_http(exc) from exc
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

    @app.post("/api/v1/proof/share", dependencies=deps)
    def proof_share(body: ProofShareBody, request: Request):
        if not body.share:
            raise HTTPException(400, detail={"detail": "Proof receipts are created only when you share.", "error": "share_required"})
        query = (body.query or "").strip()
        if not query:
            raise HTTPException(400, "Type a message.")
        signed_in = request_signed_in(request)
        from resileos.demo_hub import wants_demo

        if body.demo or wants_demo(query) or not signed_in:
            reply = answer_demo(query)
            hub_scope = "world:demo"
            checkpoint = str(reply.get("checkpoint_hash") or get_demo_hub().fingerprint())
        else:
            titan = get_titanos()
            try:
                ledger = list_user_ledger(titan, body.hub_id)
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
            triples = ledger.get("triples") or []
            reply = {
                "status": "ACCEPTED" if triples else "ABSTAINED",
                "subject": ledger.get("subject"),
                "hub_id": ledger.get("hub_id"),
                "rows": [row.get("obj") for row in triples[:4]],
                "claims": [],
            }
            # Re-ask the live hub only through the stored ledger rows for this query.
            matched = prefix_match(triples, query, limit=8)
            if matched:
                reply["rows"] = matched
                reply["status"] = "CONFLICT" if len(matched) > 1 else "ACCEPTED"
                reply["claims"] = matched
            hub_scope = f"user:{ledger.get('hub_id')}"
            try:
                from resileos.state_routes import resolve_caller

                caller = resolve_caller(request)
                record = default_store().peek(caller["account_hash"]) or {}
                checkpoint = str(record.get("checkpoint_hash") or record.get("prev_checkpoint_hash") or genesis_checkpoint_hash())
            except Exception:
                checkpoint = genesis_checkpoint_hash()
        reply = attach_conflict_card(reply, titanos=get_titanos() if signed_in else None, hub_id=body.hub_id)
        try:
            receipt = build_receipt(
                query=query,
                hops=hops_from_reply(reply),
                checkpoint_hash=checkpoint,
                status=str(reply.get("status") or ""),
                hub_scope=hub_scope,
            )
        except ProofError as exc:
            raise _proof_http(exc) from exc
        return {"ok": True, "shared": True, "receipt": receipt}

    @app.post("/api/v1/proof/verify", dependencies=deps)
    def proof_verify(body: ProofVerifyBody):
        if (body.hash or body.lookup) and not body.receipt:
            raise HTTPException(
                400,
                detail={"detail": "Raw hash lookup is not allowed.", "error": "hash_lookup_forbidden"},
            )
        try:
            return verify_receipt(body.receipt)
        except ProofError as exc:
            raise _proof_http(exc) from exc

    @app.get("/api/v1/proof/verify", dependencies=deps)
    def proof_verify_get(hash: str | None = Query(default=None), lookup: str | None = Query(default=None)):
        raise HTTPException(
            400,
            detail={"detail": "Raw hash lookup is not allowed.", "error": "hash_lookup_forbidden"},
        )

    @app.post("/api/v1/memory/confirm", dependencies=deps)
    def memory_confirm(body: MemoryConfirmBody, request: Request):
        if str(body.hub_id or "").startswith("world:") or str(body.hub_id or "") in {"demo", "world:demo"}:
            raise HTTPException(403, "The demo sample is read-only.")
        if body.from_web:
            if not body.user_approved:
                raise HTTPException(403, "Tap Save this to keep a web page.")
            from resileos.chat.live_search import save_web_result
            from resileos.storage.rslz_gate import ApprovalRequired, BoundaryViolation, TaintViolation

            try:
                saved = save_web_result(
                    hub_id=body.hub_id or "anon",
                    url=body.url,
                    title=body.title or body.obj,
                    snippet=body.snippet,
                    query=body.query,
                    user_approved=True,
                )
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
            except (ApprovalRequired, BoundaryViolation, TaintViolation) as exc:
                raise HTTPException(403, str(exc)) from exc
            return {
                "wrote": True,
                "confirmed": True,
                "from_web": True,
                "attestation": "UNVERIFIED_EXTERNAL",
                "learned_structural": False,
                "hub_id": body.hub_id or "anon",
                **saved,
            }
        if not request_signed_in(request) and str(body.hub_id or "anon") not in {"anon", ""}:
            raise HTTPException(
                401,
                detail={"detail": "Sign in to save a proposed fact.", "error": "sign_in_required"},
            )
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
        if body.subject:
            titan.learn(subject, "stated", f"{body.subject} {relation} {obj}")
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
