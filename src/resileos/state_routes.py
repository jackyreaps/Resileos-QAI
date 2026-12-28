"""HTTP routes for ``.rslz`` snapshots, metered state steps, and HDRIFT."""
from __future__ import annotations

import os
from typing import Any, Callable, Mapping, Optional

import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from resileos.adapter import holographic_drift
from resileos.config.tiers import normalize_tier
from resileos.security.golden_rotation import account_hash as hash_account
from resileos.security.rslz_snapshot import (
    SnapshotError,
    SnapshotKeyError,
    build_snapshot,
    dumps_snapshot,
    import_snapshot,
    max_payload_bytes,
)
from resileos.kin.wiring import hercules_telemetry
from resileos.security.state_store import default_store
from resileos.telemetry.metering import QuotaExceeded, default_meter


def _header(request: Request, name: str) -> str:
    return str(request.headers.get(name) or "").strip()


def _auth_bypass() -> bool:
    if os.getenv("RESILEOS_AUTH_BYPASS", "0") == "1":
        return True
    try:
        import app as app_module

        return bool(getattr(app_module, "_AUTH_BYPASS", False))
    except Exception:
        return False


def resolve_caller(request: Request) -> dict[str, str]:
    """Return account id, canonical tier, and plan for the current request."""
    decision = getattr(request.state, "resileos_decision", None)
    if decision is None:
        try:
            from middleware.keyring import authenticate

            decision = authenticate(request.headers, increment=False)
            request.state.resileos_decision = decision
        except Exception:
            decision = None
    try:
        from middleware.proxy_identity import account_assertion

        assertion = account_assertion(request.headers)
    except Exception:
        assertion = None

    account = ""
    tier = "FREE"
    plan = "free"
    credit_state_steps = 0
    credit_hdrift = 0
    overage_enabled = False
    if assertion is not None:
        account = str(assertion.get("id") or "")
        if decision is not None:
            tier = str(getattr(decision, "tier", "") or "FREE")
            plan = str(getattr(decision, "plan", "") or "free")
            credit_state_steps = int(getattr(decision, "credit_state_steps", 0) or 0)
            credit_hdrift = int(getattr(decision, "credit_hdrift", 0) or 0)
            overage_enabled = bool(getattr(decision, "overage_enabled", False))
        else:
            tier = str(assertion.get("tier") or "FREE")
            plan = str(assertion.get("plan") or "free")
            credit_state_steps = int(assertion.get("credit_state_steps") or 0)
            credit_hdrift = int(assertion.get("credit_hdrift") or 0)
            overage_enabled = bool(assertion.get("overage_enabled"))
    elif decision is not None:
        kind = str(getattr(decision, "kind", "") or "")
        account = str(getattr(decision, "key_id", "") or "")
        tier = str(getattr(decision, "tier", "") or "FREE")
        plan = str(getattr(decision, "plan", "") or "free")
        if kind == "session" and account.startswith("session:"):
            account = account.split(":", 1)[1]
    elif _auth_bypass():
        raw = _header(request, "x-api-key")
        account = _header(request, "x-resileos-account") or raw or "auth-bypass"
        tier = _header(request, "x-resileos-tier") or "ENTERPRISE"
        plan = _header(request, "x-resileos-plan") or "org"
        credit_state_steps = int(_header(request, "x-resileos-credit-steps") or 0)
        credit_hdrift = int(_header(request, "x-resileos-credit-hdrift") or 0)
        overage_enabled = _header(request, "x-resileos-overage") in {"1", "true", "yes", "on"}
    else:
        raise HTTPException(status_code=401, detail="missing account identity")
    if not account:
        raise HTTPException(status_code=401, detail="missing account identity")
    account_hash = hash_account(account)
    credits_supplied = bool(
        _header(request, "x-resileos-credit-steps")
        or _header(request, "x-resileos-credit-hdrift")
        or (assertion is not None and assertion.get("entitlement_signed"))
    )
    if credits_supplied:
        default_meter().set_credits(
            account_hash,
            state_steps=credit_state_steps,
            hdrift_escalations=credit_hdrift,
        )
    return {
        "account": account,
        "account_hash": account_hash,
        "tier": normalize_tier(tier, plan),
        "plan": plan or "free",
        "credit_state_steps": credit_state_steps,
        "credit_hdrift": credit_hdrift,
        "overage_enabled": overage_enabled,
    }


def _store_credits(caller: Mapping[str, Any]) -> dict[str, int]:
    credits = default_meter().credits(caller["account_hash"])
    return {
        "credit_state_steps": int(credits.get("state_steps") or 0),
        "credit_hdrift": int(credits.get("hdrift_escalations") or 0),
    }


def _error_response(exc: SnapshotError) -> JSONResponse:
    return JSONResponse(
        {"detail": str(exc), "error": exc.code},
        status_code=exc.status,
    )


def _quota_response(exc: QuotaExceeded) -> JSONResponse:
    return JSONResponse(
        {
            "detail": str(exc),
            "error": "quota_exhausted",
            "meter": exc.meter,
            "receipt": exc.receipt,
        },
        status_code=429,
    )


STATE_PREFIXES = ("/v1/state", "/api/v1/state")


def register_state_routes(
    app: FastAPI,
    auth_dep: Optional[Callable[..., Any]] = None,
) -> None:
    deps = [Depends(auth_dep)] if auth_dep is not None else []

    def export_state(request: Request, portable_public: bool = False):
        caller = resolve_caller(request)
        store = default_store()
        record = store.get(
            caller["account_hash"],
            tier=caller["tier"],
            plan=caller["plan"],
            **_store_credits(caller),
        )
        try:
            snapshot = build_snapshot(
                record["payload"],
                account=caller["account"],
                prev_checkpoint=record.get("prev_checkpoint_hash"),
                portable_public=bool(portable_public),
            )
        except SnapshotKeyError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except SnapshotError as exc:
            return _error_response(exc)
        body = dumps_snapshot(snapshot)
        return Response(
            content=body,
            media_type="application/json",
            headers={
                "Content-Disposition": 'attachment; filename="state.rslz"',
                "X-Resileos-Snapshot-Format": "rslz",
            },
        )

    async def import_state(request: Request):
        caller = resolve_caller(request)
        raw = await request.body()
        cap = max_payload_bytes()
        if len(raw) > cap:
            return JSONResponse(
                {
                    "detail": f"snapshot exceeds the {cap}-byte size cap",
                    "error": "oversize",
                },
                status_code=413,
            )
        try:
            imported = import_snapshot(raw, account=caller["account"])
        except SnapshotKeyError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except SnapshotError as exc:
            return _error_response(exc)
        record = default_store().put_payload(
            caller["account_hash"],
            imported["payload"],
            tier=caller["tier"],
            plan=caller["plan"],
            checkpoint_hash=imported["prev_checkpoint_hash"],
            **_store_credits(caller),
        )
        receipt = default_meter().snapshot(
            caller["account_hash"],
            tier=caller["tier"],
            plan=caller["plan"],
        )
        return {
            "status": "imported",
            "format": "rslz",
            "account_hash": caller["account_hash"],
            "portable_public": imported["portable_public"],
            "payload": record["payload"],
            "receipt": receipt,
        }

    def state_step(request: Request):
        caller = resolve_caller(request)
        try:
            receipt = default_meter().consume(
                caller["account_hash"],
                "state_steps",
                1,
                tier=caller["tier"],
                plan=caller["plan"],
                overage_enabled=caller.get("overage_enabled") or None,
            )
        except QuotaExceeded as exc:
            return _quota_response(exc)
        store = default_store()
        record = store.get(
            caller["account_hash"],
            tier=caller["tier"],
            plan=caller["plan"],
            **_store_credits(caller),
        )
        payload = dict(record["payload"])
        vector = np.asarray(payload["vector"], dtype=np.float64)
        vector = vector + 0.01
        payload["vector"] = [float(x) for x in vector.tolist()]
        payload["steps"] = int(payload.get("steps") or 0) + 1
        payload["checkpoint"] = f"step-{payload['steps']}"
        store.put_payload(
            caller["account_hash"],
            payload,
            tier=caller["tier"],
            plan=caller["plan"],
            **_store_credits(caller),
        )
        return {"status": "stepped", "payload": payload, "receipt": receipt}

    def hdrift_escalate(request: Request):
        caller = resolve_caller(request)
        try:
            receipt = default_meter().consume(
                caller["account_hash"],
                "hdrift_escalations",
                1,
                tier=caller["tier"],
                plan=caller["plan"],
            )
        except QuotaExceeded as exc:
            return _quota_response(exc)
        store = default_store()
        record = store.get(
            caller["account_hash"],
            tier=caller["tier"],
            plan=caller["plan"],
            **_store_credits(caller),
        )
        payload = dict(record["payload"])
        vector = np.asarray(payload["vector"], dtype=np.float64)
        mu = np.ones_like(vector)
        nu = np.full_like(vector, 0.5)
        drifted, ratio = holographic_drift(vector, mu, nu, 0.0, 0)
        payload["vector"] = [float(x) for x in (vector + 0.001 * drifted).tolist()]
        payload["hdrift_escalations"] = int(payload.get("hdrift_escalations") or 0) + 1
        payload["checkpoint"] = f"hdrift-{payload['hdrift_escalations']}"
        store.put_payload(
            caller["account_hash"],
            payload,
            tier=caller["tier"],
            plan=caller["plan"],
            **_store_credits(caller),
        )
        return {
            "status": "escalated",
            "drift_ratio": float(ratio),
            "payload": payload,
            "receipt": receipt,
        }

    def state_telemetry(request: Request):
        caller = resolve_caller(request)
        default_store().evict_expired()
        snapshot = default_meter().snapshot(
            caller["account_hash"],
            tier=caller["tier"],
            plan=caller["plan"],
        )
        snapshot["hercules"] = hercules_telemetry()
        return snapshot

    def state_logout(request: Request):
        caller = resolve_caller(request)
        evicted = default_store().logout(
            caller["account_hash"],
            tier=caller["tier"],
            plan=caller["plan"],
        )
        return {
            "status": "logged_out",
            "evicted": bool(evicted),
            "tier": caller["tier"],
            "account_hash": caller["account_hash"],
            "buffer_present": default_store().contains(caller["account_hash"]),
        }

    async def seed_state(request: Request):
        """Replace the in-memory buffer. Used by the UI and tests."""
        caller = resolve_caller(request)
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail="seed body must be JSON") from exc
        payload = body.get("payload") if isinstance(body, dict) and "payload" in body else body
        try:
            record = default_store().put_payload(
                caller["account_hash"],
                payload,
                tier=caller["tier"],
                plan=caller["plan"],
                **_store_credits(caller),
            )
        except SnapshotError as exc:
            return _error_response(exc)
        return {"status": "seeded", "payload": record["payload"]}

    def state_timeline(request: Request):
        caller = resolve_caller(request)
        store = default_store()
        store.get(
            caller["account_hash"],
            tier=caller["tier"],
            plan=caller["plan"],
            **_store_credits(caller),
        )
        log = store.timeline(caller["account_hash"])
        record = store.peek(caller["account_hash"]) or {}
        return {
            "hub_id": caller["account_hash"],
            "read_only": False,
            "checkpoints": log,
            "tip": record.get("checkpoint_hash") or record.get("prev_checkpoint_hash"),
            "chain_intact": _chain_intact(log),
        }

    async def state_fork(request: Request):
        caller = resolve_caller(request)
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail="fork body must be JSON") from exc
        checkpoint = str((body or {}).get("checkpoint_hash") or "").strip().lower()
        action = str((body or {}).get("action") or "export").strip().lower()
        if action not in {"export", "branch"}:
            raise HTTPException(status_code=400, detail="action must be export or branch")
        store = default_store()
        store.get(
            caller["account_hash"],
            tier=caller["tier"],
            plan=caller["plan"],
            **_store_credits(caller),
        )
        before = store.timeline(caller["account_hash"])
        payload = store.payload_at(caller["account_hash"], checkpoint)
        if payload is None:
            raise HTTPException(status_code=404, detail="unknown checkpoint")
        if action == "export":
            try:
                snapshot = build_snapshot(
                    payload,
                    account=caller["account"],
                    prev_checkpoint=checkpoint,
                )
            except SnapshotKeyError as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            except SnapshotError as exc:
                return _error_response(exc)
            after = store.timeline(caller["account_hash"])
            if after != before:
                raise HTTPException(status_code=500, detail="checkpoint chain mutated")
            return Response(
                content=dumps_snapshot(snapshot),
                media_type="application/json",
                headers={
                    "Content-Disposition": 'attachment; filename="fork.rslz"',
                    "X-Resileos-Snapshot-Format": "rslz",
                    "X-Resileos-Checkpoint-Hash": checkpoint,
                },
            )
        # Fork-on-write: restore the historical payload as a new tip.
        # The append-only log keeps every earlier hash.
        record = store.put_payload(
            caller["account_hash"],
            payload,
            tier=caller["tier"],
            plan=caller["plan"],
            **_store_credits(caller),
        )
        after = store.timeline(caller["account_hash"])
        if after[: len(before)] != before:
            raise HTTPException(status_code=500, detail="checkpoint chain truncated")
        return {
            "status": "forked",
            "action": "branch",
            "from_checkpoint_hash": checkpoint,
            "checkpoint_hash": record.get("checkpoint_hash"),
            "prev_checkpoint_hash": record.get("prev_checkpoint_hash"),
            "payload": record["payload"],
            "checkpoints": after,
            "chain_intact": _chain_intact(after),
        }

    for prefix in STATE_PREFIXES:
        app.add_api_route(f"{prefix}/export", export_state, methods=["GET"], dependencies=deps)
        app.add_api_route(f"{prefix}/import", import_state, methods=["POST"], dependencies=deps)
        app.add_api_route(f"{prefix}/step", state_step, methods=["POST"], dependencies=deps)
        app.add_api_route(f"{prefix}/hdrift", hdrift_escalate, methods=["POST"], dependencies=deps)
        app.add_api_route(f"{prefix}/telemetry", state_telemetry, methods=["GET"], dependencies=deps)
        app.add_api_route(f"{prefix}/logout", state_logout, methods=["POST"], dependencies=deps)
        app.add_api_route(f"{prefix}/seed", seed_state, methods=["POST"], dependencies=deps)
        app.add_api_route(f"{prefix}/timeline", state_timeline, methods=["GET"], dependencies=deps)
        app.add_api_route(f"{prefix}/fork", state_fork, methods=["POST"], dependencies=deps)


def _chain_intact(log: list) -> bool:
    rows = list(log or [])
    hashes = [str(row.get("checkpoint_hash") or "") for row in rows]
    if len(hashes) != len(set(hashes)):
        # Fork-on-write may restore an earlier payload, so a hash can repeat
        # as a new tip. Earlier entries must still be present in order.
        pass
    for index in range(1, len(rows)):
        prev = str(rows[index].get("prev_checkpoint_hash") or "")
        earlier = set(hashes[:index])
        earlier.update(str(row.get("prev_checkpoint_hash") or "") for row in rows[:index])
        if prev and prev not in earlier:
            return False
    return True


__all__ = ["STATE_PREFIXES", "register_state_routes", "resolve_caller"]
