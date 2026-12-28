"""Read-only ``world:`` demo hub for first-time chat visitors.

The hub is a separate Titanos instance. Queries go through
``TitanosReadView`` (ask only). Nothing here calls ``learn`` on the
shared live store, writes scars, or mutates demo facts after seed.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any, Optional

from resileos.security.rslz_snapshot import build_snapshot, default_payload, dumps_snapshot
from resileos.spectral.crawlers import EtymologyProvenance
from resileos.spectral.types_and_proxy import HopStatus, TitanosReadView
from resileos.ui.mouth import render_rows

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "scripts"
for _path in (_ROOT, _SCRIPTS):
    if _path.is_dir() and str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

DEMO_WORLD = "world:demo"
DEMO_ACCOUNT = "world:demo"

# Curated, deterministic sample graph. Conflict rows carry overlapping
# validity windows so Titanos ``_explicit_temporal_conflict`` fires.
DEMO_FACTS: tuple[tuple, ...] = (
    ("world:alice", "works_at", "world:acme"),
    ("world:acme", "located_in", "seattle"),
    ("world:france", "capital", "world:paris", "2000-01-01", "2099-12-31"),
    ("world:france", "capital", "world:lyon", "2000-01-01", "2099-12-31"),
)

STARTERS: tuple[dict[str, str], ...] = (
    {
        "id": "chain",
        "prompt": "Where is the company Alice works at located?",
        "hint": "Follows two saved facts to an answer.",
    },
    {
        "id": "conflict",
        "prompt": "What is the capital of France?",
        "hint": "Shows when two saved facts disagree.",
    },
    {
        "id": "abstain",
        "prompt": "What is the boiling point of unobtainium?",
        "hint": "Says it doesn't know instead of guessing.",
    },
)

_STARTER_BY_PROMPT = {
    " ".join(row["prompt"].strip().lower().split()): row["id"] for row in STARTERS
}

_HUB: Optional["DemoHub"] = None


def _demo_config():
    from titanos import TitanosConfig

    return TitanosConfig(dim=64, m=8, n=8, r=2, n_loops=4, seed=1337)


class DemoHub:
    """Isolated seeded store plus a capability-reduced read view."""

    def __init__(self) -> None:
        from titanos import Titanos

        titan = Titanos(_demo_config())
        for fact in DEMO_FACTS:
            if len(fact) == 3:
                titan.learn(fact[0], fact[1], fact[2])
            else:
                titan.learn(
                    fact[0], fact[1], fact[2], valid_from=fact[3], valid_to=fact[4]
                )
        self._titan = titan
        self._view = TitanosReadView.from_titanos(titan)
        self._fingerprint = self.fingerprint()

    @property
    def view(self) -> TitanosReadView:
        return self._view

    def fingerprint(self) -> str:
        rows = []
        for fact in list(getattr(self._titan, "facts", []) or []):
            rows.append(tuple(str(part) if part is not None else "" for part in fact[:5]))
        blob = repr(tuple(sorted(rows))).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()

    def unchanged(self) -> bool:
        return self.fingerprint() == self._fingerprint

    def ask(self, subject: str, relation: str) -> dict[str, Any]:
        if hasattr(self._view, "learn"):
            raise RuntimeError("SECURITY INVARIANT VIOLATION: demo view exposes .learn")
        viewed = self._view.ask(subject, relation)
        rows = [str(row) for row in self._titan.ask_list(subject, relation)]
        conflict = bool(self._titan._explicit_temporal_conflict(subject, relation, False))
        if conflict:
            status = "CONFLICT"
            hop = HopStatus.CONFLICT
        elif viewed.status == HopStatus.ACCEPTED and viewed.value is not None:
            status = "ACCEPTED"
            hop = HopStatus.ACCEPTED
        elif viewed.status == HopStatus.SCAFFOLD:
            status = "CANDIDATE"
            hop = HopStatus.SCAFFOLD
        elif not rows:
            status = "ABSTAINED"
            hop = HopStatus.ABSTAINED
        else:
            status = "ACCEPTED" if len(rows) == 1 else "CONFLICT"
            hop = HopStatus.ACCEPTED if status == "ACCEPTED" else HopStatus.CONFLICT
        return {
            "status": status,
            "hop_status": hop.value,
            "value": None if status != "ACCEPTED" else (viewed.value if viewed.value is not None else rows[0]),
            "rows": rows,
            "subject": subject,
            "relation": relation,
        }

    def chain(self, start: str, relations: list[str]) -> dict[str, Any]:
        current = start
        path: list[tuple[str, str, str]] = []
        for relation in relations:
            hop = self.ask(current, relation)
            if hop["status"] != "ACCEPTED" or hop["value"] is None:
                return {
                    "status": hop["status"] if hop["status"] != "ACCEPTED" else "ABSTAINED",
                    "hop_status": hop["hop_status"],
                    "value": None,
                    "rows": list(hop["rows"]),
                    "path": path,
                    "start": start,
                    "relations": list(relations),
                }
            nxt = str(hop["value"])
            path.append((current, relation, nxt))
            current = nxt
        return {
            "status": "ACCEPTED",
            "hop_status": HopStatus.ACCEPTED.value,
            "value": current,
            "rows": [current],
            "path": path,
            "start": start,
            "relations": list(relations),
        }

    def refuse_write(self, *_args: Any, **_kwargs: Any) -> None:
        raise PermissionError("demo hub is read-only")


def get_demo_hub() -> DemoHub:
    global _HUB
    if _HUB is None:
        _HUB = DemoHub()
    return _HUB


def reset_demo_hub() -> DemoHub:
    """Rebuild the isolated store. Tests use this; production seeds once."""
    global _HUB
    _HUB = DemoHub()
    return _HUB


def starter_id(message: str) -> str | None:
    text = " ".join((message or "").strip().lower().rstrip("?.!").split())
    for prompt, kind in _STARTER_BY_PROMPT.items():
        if text == prompt.rstrip("?.!"):
            return kind
    if text.startswith(("remember", "learn")) or "remember that" in text:
        return None
    if "alice" in text and "located" in text and ("company" in text or "works" in text):
        return "chain"
    if text.startswith("what is the capital of france"):
        return "conflict"
    if "boiling point of unobtainium" in text:
        return "abstain"
    return None


def wants_demo(message: str, *, demo: bool = False) -> bool:
    return bool(demo) or starter_id(message) is not None


def _mouth(rows: list[dict[str, Any]], question: str, status: str) -> str:
    if status == "CONFLICT":
        shown = ", ".join(
            str(row.get("obj") or row.get("o") or "") for row in rows if row.get("obj") or row.get("o")
        )
        return (
            "Two saved facts disagree"
            + (f" ({shown})" if shown else "")
            + ". I won't pick one."
        )
    if status in {"ABSTAINED", "NO_ROWS"} or not rows:
        return (
            "I don't have a saved fact for that. "
            "I won't guess."
        )
    return render_rows(rows, question)


def _audit(status: str, hop_status: str) -> dict[str, Any]:
    verified = status == "ACCEPTED"
    if status == "CONFLICT":
        provenance = EtymologyProvenance.RETROFITTED_FOLK.value
        hop = HopStatus.CONFLICT.value
    elif status == "ACCEPTED":
        provenance = EtymologyProvenance.LEARNED_STRUCTURAL.value
        hop = HopStatus.ACCEPTED.value
    elif hop_status == HopStatus.SCAFFOLD.value:
        provenance = EtymologyProvenance.RETROFITTED_FOLK.value
        hop = HopStatus.SCAFFOLD.value
    else:
        provenance = ""
        hop = hop_status or HopStatus.ABSTAINED.value
    return {
        "provenance": provenance,
        "hop_status": hop,
        "verified": verified,
        "read_only": True,
        "wrote": False,
    }


def answer_demo(message: str) -> dict[str, Any]:
    """Answer one demo question. Never writes."""
    hub = get_demo_hub()
    before = hub.fingerprint()
    kind = starter_id(message) or "ask"
    question = (message or "").strip()
    if kind == "chain":
        result = hub.chain("world:alice", ["works_at", "located_in"])
        rows = [
            {"subject": s, "relation": r, "obj": o} for s, r, o in result.get("path") or []
        ]
        if result["status"] == "ACCEPTED":
            reply = (
                f"Alice works at Acme, and Acme is located in {result['value']}."
            )
        else:
            reply = _mouth(rows, question, result["status"])
        tool = "resileos_chain"
        subject = "world:alice"
        relation = "located_in"
    elif kind == "conflict":
        result = hub.ask("world:france", "capital")
        rows = [
            {"subject": "world:france", "relation": "capital", "obj": obj}
            for obj in result.get("rows") or []
        ]
        reply = _mouth(rows, question, result["status"])
        tool = "resileos_ask"
        subject = "world:france"
        relation = "capital"
    elif kind == "abstain":
        result = hub.ask("world:unobtainium", "boiling_point")
        rows = []
        result = {
            **result,
            "status": "ABSTAINED" if result["status"] != "CONFLICT" else result["status"],
            "rows": [],
            "value": None,
        }
        reply = _mouth(rows, question, "ABSTAINED")
        tool = "resileos_ask"
        subject = "world:unobtainium"
        relation = "boiling_point"
    else:
        result = hub.ask("world:alice", "works_at")
        rows = [
            {"subject": "world:alice", "relation": "works_at", "obj": obj}
            for obj in result.get("rows") or []
        ]
        reply = _mouth(rows, question, result["status"])
        tool = "resileos_ask"
        subject = "world:alice"
        relation = "works_at"

    if hub.fingerprint() != before or not hub.unchanged():
        raise RuntimeError("demo hub mutated during a read")

    status = str(result.get("status") or "ABSTAINED")
    hop = str(result.get("hop_status") or "")
    audit = _audit(status, hop)
    action = {
        "class": "TOOL_FACT",
        "action": "ask",
        "tool": tool,
        "subject": subject,
        "relation": relation,
        "relations": list(result.get("relations") or ([relation] if relation else [])),
        "obj": result.get("value"),
        "rows": list(result.get("rows") or []),
        "wrote": False,
        "inverse": False,
    }
    chip = {"CONFLICT": "conflict", "ABSTAINED": "abstained", "NO_ROWS": "no_rows"}.get(status)
    out = {
        "reply_text": reply,
        "value": reply,
        "status": status,
        "action_taken": action,
        "router_class": "TOOL_FACT",
        "hub_id": DEMO_WORLD,
        "subject": subject,
        "rows": list(result.get("rows") or []),
        "chip": chip,
        "memory_chip": False,
        "teach_affordance": status in {"ABSTAINED", "NO_ROWS"},
        "persona": "honest",
        "allow_mouth": status == "ACCEPTED",
        "source": "demo",
        "verified": status == "ACCEPTED",
        "tool_calls": [{"tool": tool}],
        "evidence": list(result.get("path") or []),
        "demo": True,
        "demo_kind": kind,
        "read_only": True,
        "audit": audit,
        "path": list(result.get("path") or []),
        "mouth": {"rendered": True, "writes_residual": False, "backend": "structured"},
        "checkpoint_hash": hub.fingerprint(),
        "relation": relation,
    }
    if status == "CONFLICT":
        from resileos.hub_conflict import attach_conflict_card

        out = attach_conflict_card(out)
    return out


def demo_payload() -> dict[str, Any]:
    """Deterministic oscillatory snapshot of the seeded demo graph."""
    payload = default_payload(4)
    digest = hashlib.sha256(repr(DEMO_FACTS).encode("utf-8")).digest()
    payload["vector"] = [((digest[i] / 255.0) - 0.5) * 0.2 for i in range(4)]
    payload["checkpoint"] = "world-demo"
    payload["steps"] = len(DEMO_FACTS)
    return payload


def export_demo_snapshot() -> tuple[bytes, dict[str, Any]]:
    snapshot = build_snapshot(
        demo_payload(),
        account=DEMO_ACCOUNT,
        portable_public=True,
        created_at_ms=0,
    )
    return dumps_snapshot(snapshot), snapshot


def demo_timeline() -> dict[str, Any]:
    """Append-only demo checkpoints. Reads never rewrite the chain."""
    hub = get_demo_hub()
    genesis = hashlib.sha256(b"world:demo.genesis").hexdigest()
    rows = [
        {
            "state_step": 0,
            "checkpoint_hash": genesis,
            "prev_checkpoint_hash": genesis,
            "summary": "demo hub ready",
        }
    ]
    prev = genesis
    for index, fact in enumerate(DEMO_FACTS, start=1):
        digest = hashlib.sha256(repr((prev, fact)).encode("utf-8")).hexdigest()
        label = " · ".join(str(part).replace("world:", "") for part in fact[:3])
        rows.append(
            {
                "state_step": index,
                "checkpoint_hash": digest,
                "prev_checkpoint_hash": prev,
                "summary": label,
            }
        )
        prev = digest
    return {
        "hub_id": DEMO_WORLD,
        "read_only": True,
        "fingerprint": hub.fingerprint(),
        "checkpoints": rows,
        "tip": rows[-1]["checkpoint_hash"],
    }


def hub_public_state() -> dict[str, Any]:
    hub = get_demo_hub()
    from resileos.hub_conflict import demo_prefix_rows

    return {
        "world": DEMO_WORLD,
        "read_only": True,
        "facts": len(DEMO_FACTS),
        "starters": [dict(row) for row in STARTERS],
        "fingerprint": hub.fingerprint(),
        "triples": demo_prefix_rows(),
        "timeline": demo_timeline()["checkpoints"],
    }


def learn_feedback(result: dict[str, Any]) -> dict[str, Any] | None:
    """Map a chat learn turn onto Packet 3 audit tags and UI pills."""
    action = result.get("action_taken") or {}
    wrote = bool(action.get("wrote"))
    klass = str(action.get("class") or result.get("router_class") or "")
    if klass not in {"HUB_LEARN", "TOOL_FACT"} and not wrote:
        if not result.get("teach_affordance") and not wrote:
            return None
    verified = bool(result.get("verified") is True and wrote)
    if wrote and verified:
        pill = "+ Learned (Verified)"
        provenance = EtymologyProvenance.LEARNED_STRUCTURAL.value
        hop = HopStatus.ACCEPTED.value
        needs = False
    elif wrote or (klass == "HUB_LEARN" and not wrote):
        pill = "Unverified · Needs Confirmation"
        provenance = EtymologyProvenance.RETROFITTED_FOLK.value
        hop = HopStatus.SCAFFOLD.value
        needs = True
    else:
        return None
    return {
        "wrote": wrote,
        "verified": verified,
        "pill": pill,
        "provenance": provenance,
        "hop_status": hop,
        "needs_confirmation": needs,
        "undo": wrote,
        "subject": action.get("subject") or result.get("subject"),
        "relation": action.get("relation"),
        "obj": action.get("obj"),
        "hub_id": result.get("hub_id"),
    }


__all__ = [
    "DEMO_ACCOUNT",
    "DEMO_FACTS",
    "DEMO_WORLD",
    "STARTERS",
    "DemoHub",
    "answer_demo",
    "demo_payload",
    "demo_timeline",
    "export_demo_snapshot",
    "get_demo_hub",
    "hub_public_state",
    "learn_feedback",
    "reset_demo_hub",
    "starter_id",
    "wants_demo",
]
