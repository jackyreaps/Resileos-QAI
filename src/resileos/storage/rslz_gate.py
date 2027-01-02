"""Titanos single top gate for every `.rslz` write.

All durable namespace mutations pass through ``write``. Direct
``_store.set(...)`` is confined to this module so AgentEye can observe
every gate outcome.
"""
from __future__ import annotations

import copy
import hashlib
import json
import threading
import time
from typing import Any, Callable

from resileos.agents.schemas import CANDIDATE_DREAM, LEARNED_STRUCTURAL, UNVERIFIED_EXTERNAL
from resileos.security.rslz_snapshot import canonical_json, genesis_checkpoint_hash

UNVERIFIED_TAGS = frozenset({UNVERIFIED_EXTERNAL, CANDIDATE_DREAM})
CORE_TAINT_NAMESPACES = ("world:", "soul:skills", "sector:")
CONFLICT_NAMESPACES = ("world:", "soul:identity")
GATE_OUTCOMES = ("OK", "DENIED", "CONFLICT", "ABSTAIN")

GateCallback = Callable[[dict[str, Any]], None]


class BoundaryViolation(PermissionError):
    """Raised when a source writes outside its allowed namespaces."""

    def __init__(self, source: str, namespace: str):
        self.source = str(source)
        self.namespace = str(namespace)
        super().__init__(f"boundary violation: {self.source} cannot write {self.namespace}")


class TaintViolation(PermissionError):
    """Raised when unverified material is written into a core namespace."""

    def __init__(self, namespace: str, key: str = ""):
        self.namespace = str(namespace)
        self.key = str(key)
        super().__init__(f"taint violation: unverified value refused for {self.namespace}:{self.key}")


class ConflictViolation(ValueError):
    """Raised when a write contradicts an existing core fact."""

    def __init__(self, key: str):
        self.key = str(key)
        super().__init__(f"conflict violation: {self.key}")


class ApprovalRequired(PermissionError):
    """Raised when a LEARNED_STRUCTURAL promotion lacks user approval."""

    def __init__(self, key: str):
        self.key = str(key)
        super().__init__(f"approval required: {self.key}")


def _hash_entry(entry: dict[str, Any]) -> str:
    return hashlib.sha3_256(canonical_json(entry).encode("utf-8")).hexdigest()


def _norm_ns(namespace: str) -> str:
    return str(namespace or "").strip()


def _ns_matches(namespace: str, prefix: str) -> bool:
    ns = _norm_ns(namespace)
    token = str(prefix or "").strip()
    if not token:
        return False
    bare = token[:-1] if token.endswith(":") else token
    return ns == token or ns == bare or ns.startswith(token) or ns.startswith(bare + ":")


def _allowed(source: str, namespace: str) -> bool:
    """Return True when ``source`` may write ``namespace``.

    ``user`` is a known source for any namespace; ``write`` still requires
    ``user_approved=True`` before a user write is admitted.
    """
    src = str(source or "").strip()
    ns = _norm_ns(namespace)
    if src == "solver":
        return _ns_matches(ns, "world:")
    if src == "dream_cycle":
        return _ns_matches(ns, "visual:") or _ns_matches(ns, "style:")
    if src == "user":
        return True
    if src == "neural_backend":
        return _ns_matches(ns, "visual:")
    if src == "hades":
        return _ns_matches(ns, "soul:skills")
    if src == "styx_ferry":
        return _ns_matches(ns, "soul:charter")
    if src == "chiron":
        return _ns_matches(ns, "trial:")
    if src == "guild":
        return _ns_matches(ns, "sector:")
    if src == "world_forge":
        return _ns_matches(ns, "world:")
    if src == "shard_dispatcher":
        return _ns_matches(ns, "compute:")
    if src == "merit_settlement":
        return _ns_matches(ns, "compute:")
    if src == "load_shedder":
        return _ns_matches(ns, "compute:")
    if src == "residual_guard":
        return _ns_matches(ns, "guard:")
    if src == "dream_tuner":
        return _ns_matches(ns, "dream:")
    if src == "improve":
        return _ns_matches(ns, "improve:")
    if src == "moniker":
        return _ns_matches(ns, "social:moniker")
    if src == "commons":
        return _ns_matches(ns, "social:post")
    if src == "consensus":
        return _ns_matches(ns, "social:consensus")
    if src == "hub_dream":
        return _ns_matches(ns, "social:hub")
    if src == "legion":
        return _ns_matches(ns, "social:legion")
    return False


def _walk_tags(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, str):
        text = value.strip()
        if text in UNVERIFIED_TAGS or text == LEARNED_STRUCTURAL:
            found.add(text)
        return found
    if isinstance(value, dict):
        for key in ("taint", "attestation", "provenance", "tag", "status"):
            item = value.get(key)
            if isinstance(item, str) and item.strip():
                found.add(item.strip())
        for item in value.values():
            found.update(_walk_tags(item))
        return found
    if isinstance(value, (list, tuple, set)):
        for item in value:
            found.update(_walk_tags(item))
    return found


def _is_unverified(value: Any) -> bool:
    return bool(_walk_tags(value) & UNVERIFIED_TAGS)


def _is_promotion(value: Any) -> bool:
    if isinstance(value, dict) and bool(value.get("promotion")):
        return True
    return LEARNED_STRUCTURAL in _walk_tags(value)


def _canonical_value(value: Any) -> str:
    try:
        return canonical_json(value)
    except (TypeError, ValueError):
        return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def _fact_signature(value: Any) -> tuple[Any, ...] | None:
    if not isinstance(value, dict):
        return None
    subject = value.get("subject")
    relation = value.get("relation")
    obj = value.get("object", value.get("obj"))
    if subject is None and relation is None and obj is None:
        return None
    return (subject, relation, obj)


def _conflicts_with_existing(existing: Any, incoming: Any) -> bool:
    if existing is None:
        return False
    if isinstance(incoming, dict) and (
        incoming.get("conflict") is True or incoming.get("conflicts_with_core_facts") is True
    ):
        return True
    if _canonical_value(existing) == _canonical_value(incoming):
        return False
    existing_sig = _fact_signature(existing)
    incoming_sig = _fact_signature(incoming)
    if existing_sig is not None and incoming_sig is not None:
        if existing_sig[0] == incoming_sig[0] and existing_sig[1] == incoming_sig[1]:
            return existing_sig[2] != incoming_sig[2]
        return True
    return True


class TitanosKvStore:
    """In-memory hub KV plus a SHA3-256 checkpoint chain per hub."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._facts: dict[tuple[str, str, str], Any] = {}
        self._chains: dict[str, list[dict[str, Any]]] = {}

    def reset(self) -> None:
        with self._lock:
            self._facts.clear()
            self._chains.clear()

    def _ensure_chain(self, hub_id: str) -> list[dict[str, Any]]:
        key = str(hub_id or "").strip() or "anon"
        if key not in self._chains:
            genesis = genesis_checkpoint_hash()
            self._chains[key] = [
                {
                    "action": "genesis",
                    "hash": genesis,
                    "prev_hash": "",
                    "timestamp": 0.0,
                }
            ]
        return self._chains[key]

    def get(self, hub_id: str, namespace: str, key: str, default: Any = None) -> Any:
        with self._lock:
            return copy.deepcopy(self._facts.get((str(hub_id), _norm_ns(namespace), str(key)), default))

    def set(self, hub_id: str, namespace: str, key: str, value: Any) -> None:
        with self._lock:
            self._facts[(str(hub_id), _norm_ns(namespace), str(key))] = copy.deepcopy(value)

    def drop_hub(self, hub_id: str) -> None:
        """Remove every fact and checkpoint for one hub. Used to wipe trial sandboxes."""
        key = str(hub_id or "").strip()
        if not key:
            return
        with self._lock:
            stale = [item for item in self._facts if item[0] == key]
            for item in stale:
                del self._facts[item]
            self._chains.pop(key, None)

    def facts(self, hub_id: str, namespace: str | None = None) -> dict[str, Any]:
        with self._lock:
            out: dict[str, Any] = {}
            for (hid, ns, key), value in self._facts.items():
                if hid != str(hub_id):
                    continue
                if namespace is not None and not _ns_matches(ns, namespace) and ns != _norm_ns(namespace):
                    continue
                out[f"{ns}:{key}" if not str(key).startswith(ns) else str(key)] = copy.deepcopy(value)
            return out

    def current_checkpoint_hash(self, hub_id: str) -> str:
        with self._lock:
            return str(self._ensure_chain(hub_id)[-1]["hash"])

    def chain(self, hub_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._ensure_chain(hub_id))

    def append_checkpoint(self, hub_id: str, entry: dict[str, Any]) -> str:
        with self._lock:
            chain = self._ensure_chain(hub_id)
            payload = dict(entry)
            payload["prev_hash"] = str(chain[-1]["hash"])
            payload["timestamp"] = time.time()
            payload["hash"] = _hash_entry({k: v for k, v in payload.items() if k != "hash"})
            chain.append(payload)
            return str(payload["hash"])


_store: TitanosKvStore = TitanosKvStore()
_GATE_EVENTS: list[dict[str, Any]] = []
_GATE_CALLBACKS: list[GateCallback] = []
_EVENT_LOCK = threading.RLock()


def default_gate_store() -> TitanosKvStore:
    return _store


def set_gate_store(store: TitanosKvStore | None) -> None:
    global _store
    _store = store if store is not None else TitanosKvStore()


def subscribe_gate(callback: GateCallback) -> Callable[[], None]:
    with _EVENT_LOCK:
        _GATE_CALLBACKS.append(callback)

    def _unsubscribe() -> None:
        with _EVENT_LOCK:
            if callback in _GATE_CALLBACKS:
                _GATE_CALLBACKS.remove(callback)

    return _unsubscribe


def gate_events() -> list[dict[str, Any]]:
    with _EVENT_LOCK:
        return copy.deepcopy(_GATE_EVENTS)


def reset_gate_events() -> None:
    with _EVENT_LOCK:
        _GATE_EVENTS.clear()


def emit_gate_event(event: dict[str, Any]) -> dict[str, Any]:
    row = dict(event)
    outcome = str(row.get("outcome") or row.get("status") or "")
    if outcome not in GATE_OUTCOMES:
        row["outcome"] = "DENIED"
    with _EVENT_LOCK:
        _GATE_EVENTS.append(copy.deepcopy(row))
        callbacks = list(_GATE_CALLBACKS)
    for callback in callbacks:
        callback(copy.deepcopy(row))
    return row


def _store_get(store: Any, hub_id: str, namespace: str, key: str) -> Any:
    if store is None:
        return None
    if hasattr(store, "get"):
        try:
            return store.get(hub_id, namespace, key)
        except TypeError:
            try:
                return store.get(f"{namespace}:{key}")
            except Exception:
                return None
    if isinstance(store, dict):
        return store.get((hub_id, namespace, key), store.get(f"{namespace}:{key}"))
    return None


def _persist(store: Any, hub_id: str, namespace: str, key: str, value: Any) -> None:
    target = store if store is not None else _store
    if target is _store:
        _store.set(hub_id, namespace, key, value)
        return
    if hasattr(target, "set"):
        try:
            target.set(hub_id, namespace, key, value)
            return
        except TypeError:
            target.set(f"{namespace}:{key}", value)
            return
    if isinstance(target, dict):
        target[f"{namespace}:{key}"] = copy.deepcopy(value)
        return
    raise TypeError("gate store must provide set(...)")


def _append_checkpoint(store: Any, hub_id: str, entry: dict[str, Any]) -> str:
    target = store if store is not None else _store
    if hasattr(target, "append_checkpoint"):
        return str(target.append_checkpoint(hub_id, entry))
    if target is _store:
        return _store.append_checkpoint(hub_id, entry)
    return _store.append_checkpoint(hub_id, entry)


def write(
    hub_id: str,
    namespace: str,
    key: str,
    value: Any,
    source: str,
    user_approved: bool = False,
    *,
    store: Any = None,
) -> dict[str, Any]:
    """Single `.rslz` write door. Steps run in locked order."""
    hub = str(hub_id or "").strip() or "anon"
    ns = _norm_ns(namespace)
    ident = str(key)
    src = str(source or "").strip()
    active = store if store is not None else _store

    def _deny(outcome: str, reason: str, exc: Exception) -> None:
        emit_gate_event(
            {
                "outcome": outcome,
                "status": outcome,
                "reason": reason,
                "hub_id": hub,
                "namespace": ns,
                "key": ident,
                "source": src,
                "type": "conflict" if outcome in {"CONFLICT", "ABSTAIN"} else "gate",
            }
        )
        raise exc

    # 1. Boundary check
    if src == "user" and not user_approved:
        _deny("DENIED", "boundary", BoundaryViolation(src, ns))
    if not _allowed(src, ns):
        _deny("DENIED", "boundary", BoundaryViolation(src, ns))
    if src == "chiron" and not hub.startswith("trial:"):
        _deny("DENIED", "boundary", BoundaryViolation(src, hub))
    if src == "guild" and not hub.startswith("sector:"):
        _deny("DENIED", "boundary", BoundaryViolation(src, hub))
    if (_ns_matches(ns, "sector:") or hub.startswith("sector:")) and (
        src != "guild" or not hub.startswith("sector:") or not _ns_matches(ns, "sector:")
    ):
        _deny("DENIED", "boundary", BoundaryViolation(src or "sector", ns if _ns_matches(ns, "sector:") else hub))
    if hub.startswith("user:") or hub.startswith("org:"):
        if src == "chiron" or src == "guild" or _ns_matches(ns, "trial:") or _ns_matches(ns, "sector:"):
            _deny("DENIED", "boundary", BoundaryViolation(src or "trial", hub))

    # 2. Taint check
    if _is_unverified(value) and any(_ns_matches(ns, prefix) for prefix in CORE_TAINT_NAMESPACES):
        _deny("DENIED", "taint", TaintViolation(ns, ident))

    # 3. Conflict check
    if any(_ns_matches(ns, prefix) for prefix in CONFLICT_NAMESPACES):
        existing = _store_get(active, hub, ns, ident)
        if _conflicts_with_existing(existing, value):
            _deny("CONFLICT", "conflict", ConflictViolation(ident))
        if isinstance(value, dict):
            subject = value.get("subject")
            relation = value.get("relation")
            if subject is not None and relation is not None and hasattr(active, "facts"):
                for other_key, other in active.facts(hub, ns).items():
                    if str(other_key).endswith(ident) or str(other_key) == ident:
                        continue
                    other_sig = _fact_signature(other)
                    incoming_sig = _fact_signature(value)
                    if (
                        other_sig is not None
                        and incoming_sig is not None
                        and other_sig[0] == incoming_sig[0]
                        and other_sig[1] == incoming_sig[1]
                        and other_sig[2] != incoming_sig[2]
                    ):
                        _deny("CONFLICT", "conflict", ConflictViolation(ident))

    # 4. User approval gate
    if _is_promotion(value) and not user_approved:
        _deny("DENIED", "approval", ApprovalRequired(ident))

    # 5. Write + checkpoint
    _persist(active, hub, ns, ident, value)
    checkpoint = _append_checkpoint(
        active,
        hub,
        {
            "action": "gate_write",
            "hub_id": hub,
            "namespace": ns,
            "key": ident,
            "source": src,
            "value_hash": hashlib.sha3_256(_canonical_value(value).encode("utf-8")).hexdigest(),
        },
    )
    event = emit_gate_event(
        {
            "outcome": "OK",
            "status": "OK",
            "hub_id": hub,
            "namespace": ns,
            "key": ident,
            "source": src,
            "checkpoint_hash": checkpoint,
            "type": "gate",
        }
    )
    return {
        "status": "OK",
        "hub_id": hub,
        "namespace": ns,
        "key": ident,
        "checkpoint_hash": checkpoint,
        "event": event,
    }


def reset_trial_sandbox(hub_id: str, *, store: Any = None) -> None:
    """Wipe one ``trial:`` sandbox hub. Production ``user:`` / ``org:`` hubs are refused."""
    hub = str(hub_id or "").strip()
    if not hub.startswith("trial:"):
        raise BoundaryViolation("chiron", hub or "anon")
    if hub.startswith("user:") or hub.startswith("org:"):
        raise BoundaryViolation("chiron", hub)
    target = store if store is not None else _store
    if hasattr(target, "drop_hub"):
        target.drop_hub(hub)
        return
    raise TypeError("gate store must provide drop_hub(...)")


class RslzGate:
    """Store-backed gate with a local event log for AgentEye subscribers."""

    def __init__(
        self,
        store: Any = None,
        on_event: GateCallback | None = None,
    ) -> None:
        self.store = store if store is not None else TitanosKvStore()
        self.on_event = on_event
        self.events: list[dict[str, Any]] = []
        subscribe_gate(self._record)

    def _record(self, event: dict[str, Any]) -> None:
        self.events.append(copy.deepcopy(event))
        if self.on_event is not None:
            self.on_event(copy.deepcopy(event))

    def write(
        self,
        hub_id: str,
        namespace: str,
        key: str,
        value: Any,
        source: str,
        user_approved: bool = False,
    ) -> dict[str, Any]:
        before = len(gate_events())
        try:
            result = write(
                hub_id,
                namespace,
                key,
                value,
                source,
                user_approved,
                store=self.store,
            )
        except (BoundaryViolation, TaintViolation, ConflictViolation, ApprovalRequired):
            for event in gate_events()[before:]:
                if event not in self.events:
                    self.events.append(copy.deepcopy(event))
                    if self.on_event is not None:
                        self.on_event(copy.deepcopy(event))
            raise
        for event in gate_events()[before:]:
            if event not in self.events:
                self.events.append(copy.deepcopy(event))
        return result

    def chain(self, hub_id: str) -> list[dict[str, Any]]:
        if hasattr(self.store, "chain"):
            return list(self.store.chain(hub_id))
        return _store.chain(hub_id)
