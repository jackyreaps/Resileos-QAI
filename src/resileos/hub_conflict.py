"""Split-conflict claims and user-hub resolution.

Competing dated facts are shown side by side. Resolution writes only a
signed-in ``user:`` hub. Shared ``world:`` hubs, including ``world:demo``,
stay read-only.
"""
from __future__ import annotations

from typing import Any, Mapping

from resileos.chat.ledger import (
    _drop_exact,
    _facts,
    _match_bounds,
    list_user_ledger,
    normalize_hub_id,
    user_subject,
)
from resileos.demo_hub import DEMO_FACTS, DEMO_WORLD, get_demo_hub

RESOLVE_ACTIONS = ("accept_left", "accept_right", "keep_both", "quarantine")
_QUARANTINE: dict[str, list[dict[str, Any]]] = {}


class ConflictError(ValueError):
    def __init__(self, message: str, *, status: int = 400, code: str = "conflict_rejected"):
        super().__init__(message)
        self.status = int(status)
        self.code = str(code)


def reset_quarantine() -> None:
    _QUARANTINE.clear()


def is_shared_hub(hub_id: str) -> bool:
    raw = str(hub_id or "").strip().lower()
    if not raw:
        return False
    if raw in {DEMO_WORLD, "world:demo", "demo"}:
        return True
    return raw.startswith("world:") or raw.startswith("org:")


def require_user_hub(hub_id: str) -> str:
    raw = str(hub_id or "").strip()
    if is_shared_hub(raw):
        raise ConflictError(
            "Shared world hubs stay read-only. Resolve conflicts in your own hub.",
            status=403,
            code="world_hub_readonly",
        )
    try:
        return normalize_hub_id(raw or "anon")
    except ValueError as exc:
        raise ConflictError(str(exc), status=400, code="bad_hub") from exc


def _plain(value: Any) -> str:
    text = str(value or "")
    return text.replace("world:", "").replace("user:", "")


def _claim(
    *,
    side: str,
    subject: str,
    relation: str,
    obj: str,
    valid_from: Any = None,
    valid_to: Any = None,
    provenance: str = "LEARNED_STRUCTURAL",
    source: str = "",
) -> dict[str, Any]:
    return {
        "side": side,
        "subject": subject,
        "relation": relation,
        "obj": obj,
        "label": _plain(obj),
        "valid_from": valid_from,
        "valid_to": valid_to,
        "dated": bool(valid_from or valid_to),
        "provenance": provenance,
        "source": source or subject,
    }


def claims_from_facts(
    facts: list,
    subject: str,
    relation: str,
    *,
    source: str = "",
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for fact in facts:
        if len(fact) < 3:
            continue
        if str(fact[0]) != subject or str(fact[1]) != relation:
            continue
        obj = str(fact[2])
        key = (subject, relation, obj)
        if key in seen:
            continue
        seen.add(key)
        valid_from = fact[3] if len(fact) > 3 else None
        valid_to = fact[4] if len(fact) > 4 else None
        rows.append(
            _claim(
                side="left" if not rows else "right" if len(rows) == 1 else f"claim-{len(rows) + 1}",
                subject=subject,
                relation=relation,
                obj=obj,
                valid_from=valid_from,
                valid_to=valid_to,
                source=source or subject,
            )
        )
    return rows


def demo_conflict_claims(subject: str = "world:france", relation: str = "capital") -> list[dict[str, Any]]:
    hub = get_demo_hub()
    facts = list(getattr(hub._titan, "facts", []) or [])
    claims = claims_from_facts(facts, subject, relation, source=DEMO_WORLD)
    if len(claims) >= 2:
        return claims[:2]
    fallback = []
    for fact in DEMO_FACTS:
        if len(fact) >= 3 and fact[0] == subject and fact[1] == relation:
            fallback.append(fact)
    return claims_from_facts(fallback, subject, relation, source=DEMO_WORLD)[:2]


def user_conflict_claims(titanos: Any, hub_id: str, subject: str, relation: str) -> list[dict[str, Any]]:
    wanted = user_subject(hub_id)
    if subject and subject != wanted and not str(subject).startswith("user:"):
        subject = wanted
    facts = list(_facts(titanos))
    return claims_from_facts(facts, subject or wanted, relation, source=wanted)


def attach_conflict_card(reply: dict[str, Any], *, titanos: Any = None, hub_id: str = "anon") -> dict[str, Any]:
    """Add side-by-side claims when a reply is CONFLICT. Never writes."""
    status = str(reply.get("status") or "").upper()
    if status != "CONFLICT":
        return reply
    subject = str(reply.get("subject") or (reply.get("action_taken") or {}).get("subject") or "")
    relation = str(
        reply.get("relation")
        or (reply.get("action_taken") or {}).get("relation")
        or ""
    )
    hub = str(reply.get("hub_id") or hub_id or "")
    claims: list[dict[str, Any]] = []
    template_id = str(reply.get("template_id") or "")
    if template_id:
        from resileos.demo_hub import get_template_hub

        facts = list(getattr(get_template_hub(template_id)._titan, "facts", []) or [])
        claims = claims_from_facts(facts, subject, relation, source=hub or template_id)
        reply["conflict_scope"] = "world"
        reply["resolve_allowed"] = False
    elif reply.get("demo") or hub == DEMO_WORLD or is_shared_hub(hub):
        claims = demo_conflict_claims(subject or "world:france", relation or "capital")
        reply["conflict_scope"] = "world"
        reply["resolve_allowed"] = False
    elif titanos is not None and relation:
        try:
            claims = user_conflict_claims(titanos, hub_id, subject, relation)
        except Exception:
            claims = []
        reply["conflict_scope"] = "user"
        reply["resolve_allowed"] = True
    if not claims:
        rows = list(reply.get("rows") or [])
        claims = [
            _claim(
                side="left" if index == 0 else "right",
                subject=subject,
                relation=relation,
                obj=str(row.get("obj") if isinstance(row, dict) else row),
                source=hub or subject,
            )
            for index, row in enumerate(rows[:2])
        ]
    reply["claims"] = claims
    reply["conflict"] = {
        "status": "CONFLICT",
        "subject": subject,
        "relation": relation,
        "hub_id": hub or hub_id,
        "claims": claims,
        "read_only": not bool(reply.get("resolve_allowed")),
    }
    assist = reply.get("assist")
    if isinstance(assist, dict):
        assist["claims"] = claims
        assist["conflict"] = reply["conflict"]
        assist["status"] = "CONFLICT"
    return reply


def _split_window(left: Mapping[str, Any], right: Mapping[str, Any]) -> tuple[tuple[str | None, str | None], tuple[str | None, str | None]]:
    start = str(left.get("valid_from") or right.get("valid_from") or "2000-01-01")
    end = str(left.get("valid_to") or right.get("valid_to") or "2099-12-31")
    mid = "2050-01-01"
    left_end = "2049-12-31"
    if start >= mid:
        mid = start
        left_end = start
    return (start, left_end), (mid, end)


def resolve_user_conflict(
    titanos: Any,
    *,
    hub_id: str,
    action: str,
    subject: str,
    relation: str,
    left_obj: str,
    right_obj: str,
    signed_in: bool,
) -> dict[str, Any]:
    if not signed_in:
        raise ConflictError("Sign in to resolve conflicts in your hub.", status=401, code="sign_in_required")
    hub = require_user_hub(hub_id)
    verb = str(action or "").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "accept_left": "accept_left",
        "left": "accept_left",
        "accept_right": "accept_right",
        "right": "accept_right",
        "keep_both": "keep_both",
        "keep_both_date_scoped": "keep_both",
        "quarantine": "quarantine",
    }
    verb = aliases.get(verb, verb)
    if verb not in RESOLVE_ACTIONS:
        raise ConflictError("Unknown resolution.", status=400, code="bad_action")
    owner = user_subject(hub)
    if subject and not str(subject).startswith("user:"):
        raise ConflictError(
            "Shared world hubs stay read-only. Resolve conflicts in your own hub.",
            status=403,
            code="world_hub_readonly",
        )
    if subject and str(subject) != owner:
        raise ConflictError("Resolution stays inside the signed-in hub.", status=403, code="hub_mismatch")
    relation = str(relation or "").strip()
    left_obj = str(left_obj or "").strip()
    right_obj = str(right_obj or "").strip()
    if not relation or not left_obj or not right_obj:
        raise ConflictError("Both competing claims are required.", status=400, code="missing_claims")

    facts = _facts(titanos)
    left_from, left_to = _match_bounds(facts, owner, relation, left_obj)
    right_from, right_to = _match_bounds(facts, owner, relation, right_obj)
    left = {"obj": left_obj, "valid_from": left_from, "valid_to": left_to}
    right = {"obj": right_obj, "valid_from": right_from, "valid_to": right_to}

    if verb == "accept_left":
        _drop_exact(titanos, owner, relation, right_obj)
    elif verb == "accept_right":
        _drop_exact(titanos, owner, relation, left_obj)
    elif verb == "quarantine":
        _drop_exact(titanos, owner, relation, left_obj)
        _drop_exact(titanos, owner, relation, right_obj)
        bucket = _QUARANTINE.setdefault(owner, [])
        bucket.append({"relation": relation, "obj": left_obj, "valid_from": left_from, "valid_to": left_to})
        bucket.append({"relation": relation, "obj": right_obj, "valid_from": right_from, "valid_to": right_to})
    else:
        (lf, lt), (rf, rt) = _split_window(left, right)
        _drop_exact(titanos, owner, relation, left_obj)
        _drop_exact(titanos, owner, relation, right_obj)
        titanos.learn(owner, relation, left_obj, valid_from=lf, valid_to=lt)
        titanos.learn(owner, relation, right_obj, valid_from=rf, valid_to=rt)

    ledger = list_user_ledger(titanos, hub)
    stored = []
    for fact in list(_facts(titanos)):
        if len(fact) >= 3 and fact[0] == owner:
            stored.append(
                {
                    "subject": fact[0],
                    "relation": fact[1],
                    "obj": fact[2],
                    "valid_from": fact[3] if len(fact) > 3 else None,
                    "valid_to": fact[4] if len(fact) > 4 else None,
                }
            )
    ledger["stored"] = stored
    ledger["wrote"] = True
    ledger["action"] = verb
    ledger["hub_id"] = hub
    ledger["subject"] = owner
    ledger["quarantine"] = list(_QUARANTINE.get(owner) or [])
    return ledger


def prefix_match(rows: list[Mapping[str, Any]], query: str, *, limit: int = 12) -> list[dict[str, Any]]:
    needle = " ".join(str(query or "").strip().lower().split())
    out: list[dict[str, Any]] = []
    for row in rows:
        blob = " ".join(
            str(row.get(key) or "")
            for key in ("subject", "relation", "obj", "label")
        ).lower()
        plain = blob.replace("world:", "").replace("user:", "")
        if not needle or needle in blob or needle in plain or any(
            part.startswith(needle) for part in plain.replace("·", " ").split()
        ):
            out.append(dict(row))
        if len(out) >= limit:
            break
    return out


def demo_prefix_rows() -> list[dict[str, Any]]:
    hub = get_demo_hub()
    rows = []
    for fact in list(getattr(hub._titan, "facts", []) or []):
        if len(fact) < 3:
            continue
        rows.append(
            {
                "subject": str(fact[0]),
                "relation": str(fact[1]),
                "obj": str(fact[2]),
                "valid_from": fact[3] if len(fact) > 3 else None,
                "valid_to": fact[4] if len(fact) > 4 else None,
                "hub_id": DEMO_WORLD,
                "read_only": True,
            }
        )
    return rows
