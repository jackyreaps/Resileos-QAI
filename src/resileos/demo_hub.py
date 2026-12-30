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

    def __init__(self, facts: tuple[tuple, ...] | None = None) -> None:
        from titanos import Titanos

        titan = Titanos(_demo_config())
        seed = DEMO_FACTS if facts is None else facts
        for fact in seed:
            if len(fact) == 3:
                titan.learn(fact[0], fact[1], fact[2])
            else:
                titan.learn(
                    fact[0], fact[1], fact[2], valid_from=fact[3], valid_to=fact[4]
                )
        self._titan = titan
        self._view = TitanosReadView.from_titanos(titan)
        self._seed = tuple(seed)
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
    "TEMPLATES",
    "list_templates",
    "get_template",
    "template_public_state",
    "export_template_snapshot",
    "template_consolidation",
    "reset_template_hubs",
    "fork_template_into_user_hub",
]


# ---------------------------------------------------------------------------
# Read-only specialist .rslz starter templates. Each graph is an isolated
# DemoHub. Listing, asking, and exporting never write the live store.
# ---------------------------------------------------------------------------

TEMPLATES: tuple[dict[str, Any], ...] = (
    {
        "id": "codebase-auditor",
        "title": "Codebase & Architecture Auditor",
        "summary": "Services, module dependencies, invariants, and a dated deprecation conflict.",
        "hub_id": "world:template:codebase-auditor",
        "facts": (
            ("world:api_gateway", "depends_on", "world:auth_service"),
            ("world:auth_service", "depends_on", "world:user_store"),
            ("world:user_store", "located_in", "us-east"),
            ("world:api_gateway", "invariant", "auth_required"),
            ("world:legacy_xml", "status", "deprecated", "2000-01-01", "2099-12-31"),
            ("world:legacy_xml", "status", "required", "2000-01-01", "2099-12-31"),
        ),
        "starters": (
            {
                "id": "chain",
                "prompt": "Where is the store that the API gateway depends on, through auth?",
                "hint": "Follows gateway → auth → user store → region.",
                "start": "world:api_gateway",
                "relations": ("depends_on", "depends_on", "located_in"),
            },
            {
                "id": "conflict",
                "prompt": "What is the status of legacy XML?",
                "hint": "Shows a dated deprecation conflict.",
                "subject": "world:legacy_xml",
                "relation": "status",
            },
            {
                "id": "ask",
                "prompt": "What invariant does the API gateway keep?",
                "hint": "Reads one saved architecture fact.",
                "subject": "world:api_gateway",
                "relation": "invariant",
            },
        ),
    },
    {
        "id": "research-citation",
        "title": "Research & Citation Graph",
        "summary": "Papers, methods, replications, and a conflicting benchmark claim.",
        "hub_id": "world:template:research-citation",
        "facts": (
            ("world:paper_atlas", "cites", "world:paper_helix"),
            ("world:paper_helix", "uses_method", "world:contrastive_probe"),
            ("world:paper_atlas", "replicated_by", "world:lab_north"),
            ("world:lab_north", "located_in", "boston"),
            ("world:bench_helix", "score", "0.91", "2000-01-01", "2099-12-31"),
            ("world:bench_helix", "score", "0.74", "2000-01-01", "2099-12-31"),
        ),
        "starters": (
            {
                "id": "chain",
                "prompt": "Which method does the paper that Atlas cites use?",
                "hint": "Follows citation then method.",
                "start": "world:paper_atlas",
                "relations": ("cites", "uses_method"),
            },
            {
                "id": "conflict",
                "prompt": "What score did the Helix benchmark report?",
                "hint": "Shows two overlapping 2023 claims.",
                "subject": "world:bench_helix",
                "relation": "score",
            },
            {
                "id": "ask",
                "prompt": "Who replicated the Atlas paper?",
                "hint": "Reads one saved citation fact.",
                "subject": "world:paper_atlas",
                "relation": "replicated_by",
            },
        ),
    },
    {
        "id": "contract-timeline",
        "title": "Contract & Timeline Tracker",
        "summary": "Clauses, renewal dates, obligations, and a superseding amendment conflict.",
        "hub_id": "world:template:contract-timeline",
        "facts": (
            ("world:msa_acme", "renewal_date", "2026-03-01"),
            ("world:msa_acme", "obligates", "world:vendor_sla"),
            ("world:vendor_sla", "requires", "uptime_99_9"),
            ("world:msa_acme", "party", "world:acme"),
            ("world:msa_acme", "term", "12_months", "2000-01-01", "2099-12-31"),
            ("world:msa_acme", "term", "24_months", "2000-01-01", "2099-12-31"),
        ),
        "starters": (
            {
                "id": "chain",
                "prompt": "What does the SLA obligated by the Acme MSA require?",
                "hint": "Follows obligation then requirement.",
                "start": "world:msa_acme",
                "relations": ("obligates", "requires"),
            },
            {
                "id": "conflict",
                "prompt": "What is the term of the Acme MSA?",
                "hint": "Shows an overlapping amendment conflict.",
                "subject": "world:msa_acme",
                "relation": "term",
            },
            {
                "id": "ask",
                "prompt": "When does the Acme MSA renew?",
                "hint": "Reads one saved renewal date.",
                "subject": "world:msa_acme",
                "relation": "renewal_date",
            },
        ),
    },
    {
        "id": "world-bible",
        "title": "World-Building Bible",
        "summary": "Factions, locations, lore timelines, and a conflicting historical chronicle.",
        "hub_id": "world:template:world-bible",
        "facts": (
            ("world:house_vale", "allied_with", "world:house_orin"),
            ("world:house_vale", "seat", "world:highkeep"),
            ("world:highkeep", "located_in", "world:northreach"),
            ("world:house_orin", "seat", "world:saltmere"),
            ("world:chronicle", "founding", "1042", "2000-01-01", "2099-12-31"),
            ("world:chronicle", "founding", "1108", "2000-01-01", "2099-12-31"),
        ),
        "starters": (
            {
                "id": "chain",
                "prompt": "Where is the seat of House Vale located?",
                "hint": "Follows seat then location.",
                "start": "world:house_vale",
                "relations": ("seat", "located_in"),
            },
            {
                "id": "conflict",
                "prompt": "When was the chronicle founded?",
                "hint": "Shows two overlapping founding years.",
                "subject": "world:chronicle",
                "relation": "founding",
            },
            {
                "id": "ask",
                "prompt": "Who is House Vale allied with?",
                "hint": "Reads one saved lore fact.",
                "subject": "world:house_vale",
                "relation": "allied_with",
            },
        ),
    },
)

_TEMPLATE_BY_ID = {row["id"]: row for row in TEMPLATES}
_TEMPLATE_HUBS: dict[str, DemoHub] = {}


def _template_spec(template_id: str) -> dict[str, Any]:
    spec = _TEMPLATE_BY_ID.get(str(template_id or "").strip())
    if spec is None:
        raise KeyError(f"unknown template: {template_id}")
    return spec


def get_template_hub(template_id: str) -> DemoHub:
    spec = _template_spec(template_id)
    hub = _TEMPLATE_HUBS.get(spec["id"])
    if hub is None:
        hub = DemoHub(spec["facts"])
        _TEMPLATE_HUBS[spec["id"]] = hub
    return hub


def reset_template_hubs() -> None:
    _TEMPLATE_HUBS.clear()


def _plain_token(value: Any) -> str:
    return str(value or "").replace("world:", "").replace("user:", "")


def template_triples(template_id: str) -> list[dict[str, Any]]:
    spec = _template_spec(template_id)
    rows = []
    for fact in spec["facts"]:
        rows.append(
            {
                "subject": fact[0],
                "relation": fact[1],
                "obj": fact[2],
                "valid_from": fact[3] if len(fact) > 3 else None,
                "valid_to": fact[4] if len(fact) > 4 else None,
                "hub_id": spec["hub_id"],
                "read_only": True,
            }
        )
    return rows


def template_consolidation(template_id: str) -> dict[str, Any]:
    """Derived multi-hop links computed only from the template's real triples."""
    spec = _template_spec(template_id)
    triples = template_triples(template_id)
    by_subject: dict[str, list[dict[str, Any]]] = {}
    for row in triples:
        by_subject.setdefault(str(row["subject"]), []).append(row)
    derived: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for left in triples:
        for right in by_subject.get(str(left["obj"]), []):
            key = (str(left["subject"]), str(left["relation"]), str(right["relation"]), str(right["obj"]))
            if key in seen:
                continue
            seen.add(key)
            derived.append(
                {
                    "start": left["subject"],
                    "via": [left["relation"], right["relation"]],
                    "end": right["obj"],
                    "path": [
                        {"subject": left["subject"], "relation": left["relation"], "obj": left["obj"]},
                        {"subject": right["subject"], "relation": right["relation"], "obj": right["obj"]},
                    ],
                }
            )
    hub = get_template_hub(template_id)
    return {
        "template_id": spec["id"],
        "hub_id": spec["hub_id"],
        "read_only": True,
        "triple_count": len(triples),
        "derived_count": len(derived),
        "derived": derived,
        "fingerprint": hub.fingerprint(),
        "summary": (
            f"{len(triples)} saved facts, {len(derived)} derived multi-hop "
            f"link{'s' if len(derived) != 1 else ''} from those facts."
        ),
    }


def _template_payload(template_id: str) -> dict[str, Any]:
    spec = _template_spec(template_id)
    payload = default_payload(4)
    digest = hashlib.sha256(repr(spec["facts"]).encode("utf-8")).digest()
    payload["vector"] = [((digest[i] / 255.0) - 0.5) * 0.2 for i in range(4)]
    payload["checkpoint"] = spec["id"]
    payload["steps"] = len(spec["facts"])
    return payload


def export_template_snapshot(template_id: str) -> tuple[bytes, dict[str, Any]]:
    spec = _template_spec(template_id)
    snapshot = build_snapshot(
        _template_payload(template_id),
        account=spec["hub_id"],
        portable_public=True,
        created_at_ms=0,
    )
    return dumps_snapshot(snapshot), snapshot


def template_timeline(template_id: str) -> dict[str, Any]:
    spec = _template_spec(template_id)
    hub = get_template_hub(template_id)
    genesis = hashlib.sha256(f"{spec['hub_id']}.genesis".encode("utf-8")).hexdigest()
    rows = [
        {
            "state_step": 0,
            "checkpoint_hash": genesis,
            "prev_checkpoint_hash": genesis,
            "summary": spec["title"],
        }
    ]
    prev = genesis
    for index, fact in enumerate(spec["facts"], start=1):
        digest = hashlib.sha256(repr((prev, fact)).encode("utf-8")).hexdigest()
        rows.append(
            {
                "state_step": index,
                "checkpoint_hash": digest,
                "prev_checkpoint_hash": prev,
                "summary": " · ".join(str(part).replace("world:", "") for part in fact[:3]),
            }
        )
        prev = digest
    return {
        "hub_id": spec["hub_id"],
        "template_id": spec["id"],
        "read_only": True,
        "fingerprint": hub.fingerprint(),
        "checkpoints": rows,
        "tip": rows[-1]["checkpoint_hash"],
    }


def template_public_state(template_id: str, *, include_export: bool = False) -> dict[str, Any]:
    spec = _template_spec(template_id)
    hub = get_template_hub(template_id)
    before = hub.fingerprint()
    triples = template_triples(template_id)
    consolidation = template_consolidation(template_id)
    body, snapshot = export_template_snapshot(template_id)
    if hub.fingerprint() != before or not hub.unchanged():
        raise RuntimeError("template hub mutated during a read")
    out = {
        "id": spec["id"],
        "title": spec["title"],
        "summary": spec["summary"],
        "hub_id": spec["hub_id"],
        "read_only": True,
        "triple_count": len(triples),
        "triples": triples,
        "starters": [dict(row) for row in spec["starters"]],
        "fingerprint": hub.fingerprint(),
        "checkpoint_hash": hub.fingerprint(),
        "state_step": len(triples),
        "consolidation": consolidation,
        "snapshot_bytes": len(body),
        "snapshot_format": "rslz",
        "portable_public": bool(snapshot.get("portable_public")),
        "timeline": template_timeline(template_id)["checkpoints"],
    }
    if include_export:
        out["snapshot"] = snapshot
    return out


def list_templates() -> dict[str, Any]:
    rows = [template_public_state(spec["id"]) for spec in TEMPLATES]
    return {
        "read_only": True,
        "count": len(rows),
        "templates": rows,
    }


def get_template(template_id: str) -> dict[str, Any]:
    return template_public_state(template_id, include_export=True)


def answer_template(template_id: str, message: str) -> dict[str, Any]:
    """Answer one starter or ask against a template. Never writes."""
    spec = _template_spec(template_id)
    hub = get_template_hub(template_id)
    before = hub.fingerprint()
    text = " ".join((message or "").strip().lower().rstrip("?.!").split())
    chosen = None
    for row in spec["starters"]:
        prompt = " ".join(str(row["prompt"]).strip().lower().rstrip("?.!").split())
        if text == prompt:
            chosen = row
            break
    if chosen is None:
        chosen = spec["starters"][0]
    if chosen.get("id") == "chain":
        result = hub.chain(str(chosen["start"]), list(chosen["relations"]))
        rows = [{"subject": s, "relation": r, "obj": o} for s, r, o in result.get("path") or []]
        if result["status"] == "ACCEPTED":
            reply = " → ".join(
                [_plain_token(result.get("start"))]
                + [_plain_token(step[2]) for step in (result.get("path") or [])]
            )
        else:
            reply = _mouth(rows, message, result["status"])
        tool = "resileos_chain"
        subject = str(chosen["start"])
        relation = str((chosen.get("relations") or ["related"])[-1])
    else:
        subject = str(chosen.get("subject") or spec["facts"][0][0])
        relation = str(chosen.get("relation") or spec["facts"][0][1])
        result = hub.ask(subject, relation)
        rows = [
            {"subject": subject, "relation": relation, "obj": obj}
            for obj in result.get("rows") or []
        ]
        reply = _mouth(rows, message, result["status"])
        tool = "resileos_ask"
    if hub.fingerprint() != before or not hub.unchanged():
        raise RuntimeError("template hub mutated during a read")
    status = str(result.get("status") or "ABSTAINED")
    hop = str(result.get("hop_status") or "")
    audit = _audit(status, hop)
    out = {
        "reply_text": reply,
        "value": reply,
        "status": status,
        "action_taken": {
            "class": "TOOL_FACT",
            "action": "ask",
            "tool": tool,
            "subject": subject,
            "relation": relation,
            "obj": result.get("value"),
            "rows": list(result.get("rows") or []),
            "wrote": False,
        },
        "hub_id": spec["hub_id"],
        "template_id": spec["id"],
        "subject": subject,
        "relation": relation,
        "rows": list(result.get("rows") or []),
        "demo": True,
        "read_only": True,
        "audit": audit,
        "path": list(result.get("path") or []),
        "checkpoint_hash": hub.fingerprint(),
        "verified": status == "ACCEPTED",
        "source": "template",
    }
    if status == "CONFLICT":
        from resileos.hub_conflict import attach_conflict_card

        out = attach_conflict_card(out)
        out["resolve_allowed"] = False
    return out


def fork_template_into_user_hub(titanos: Any, template_id: str, hub_id: str) -> dict[str, Any]:
    """Copy template triples into a signed-in user hub. Templates stay unchanged."""
    from resileos.chat.ledger import list_user_ledger, user_subject
    from resileos.hub_conflict import require_user_hub

    hub = require_user_hub(hub_id)
    spec = _template_spec(template_id)
    template = get_template_hub(template_id)
    before = template.fingerprint()
    owner = user_subject(hub)
    wrote = 0
    for fact in spec["facts"]:
        relation = str(fact[1])
        obj = str(fact[2])
        kwargs = {}
        if len(fact) > 3:
            kwargs["valid_from"] = fact[3]
            kwargs["valid_to"] = fact[4]
        titanos.learn(owner, relation, obj, **kwargs)
        wrote += 1
        titanos.learn(owner, "stated", f"{_plain_token(fact[0])} {relation} {_plain_token(obj)}")
        wrote += 1
    if template.fingerprint() != before or not template.unchanged():
        raise RuntimeError("template hub mutated during fork")
    ledger = list_user_ledger(titanos, hub)
    ledger["wrote"] = True
    ledger["forked"] = wrote
    ledger["template_id"] = spec["id"]
    ledger["source_hub"] = spec["hub_id"]
    ledger["read_only_source"] = True
    return ledger


def get_template_hub_checked(template_id: str) -> DemoHub:
    return get_template_hub(template_id)
