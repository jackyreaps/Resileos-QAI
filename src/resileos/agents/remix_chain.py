"""Commons remix posts: diff + ref only, Styx-scrubbed, reconstructable."""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Mapping

from resileos.agents.moniker import Moniker, post_moniker_label, public_appearance
from resileos.agents.rslz_exporter import contains_secret_material
from resileos.agents.styx_ferry import StyxError, StyxFerryBoundary
from resileos.storage.rslz_gate import default_gate_store, write

MAX_POST_BYTES = 200
FORBIDDEN_ASSET_MARKERS = (".mp4", ".glb", "raw_asset", "credential", "hades")


class RemixError(ValueError):
    """Raised when a commons post fails closed."""


def _canonical(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _post_bytes(payload: Mapping[str, Any]) -> int:
    return len(_canonical(payload).encode("utf-8"))


def _looks_raw_asset(value: Any) -> bool:
    blob = json.dumps(value, default=str).lower()
    return any(marker in blob for marker in (".mp4", ".glb"))


class RemixChain:
    def __init__(self, ferry: StyxFerryBoundary | None = None) -> None:
        self.ferry = ferry
        self.reset()

    def reset(self) -> None:
        self._roots: dict[str, dict[str, Any]] = {}
        self._posts: dict[str, dict[str, Any]] = {}
        self._authors: dict[str, str] = {}
        self._metrics: dict[str, dict[str, int]] = {}

    def seed_root(self, asset_ref: str, payload: Mapping[str, Any], *, author_soul_id: str) -> dict[str, Any]:
        ident = str(asset_ref or "").strip()
        if not ident:
            raise RemixError("asset_ref is required")
        root = dict(payload)
        self._roots[ident] = root
        self._metrics.setdefault(str(author_soul_id), {"fork_remix_count": 0})
        return {"asset_ref": ident, "root": dict(root), "author_soul_id": author_soul_id}

    def metrics_for(self, soul_id: str) -> dict[str, int]:
        return dict(self._metrics.get(str(soul_id), {"fork_remix_count": 0}))

    def _scrub(self, payload: Any) -> Any:
        if self.ferry is not None:
            try:
                return self.ferry.strip_for_rslz_export(payload)
            except StyxError as exc:
                raise RemixError(str(exc)) from exc
        if contains_secret_material(payload):
            raise RemixError("post contains credentials")
        return payload

    def create_post(
        self,
        *,
        hub_id: str,
        moniker: Moniker,
        asset_type: str,
        asset_ref: str,
        diff: Mapping[str, Any],
        caption: str = "",
        forked_from: str | None = None,
        timestamp: float | None = None,
        original_author: str | None = None,
    ) -> dict[str, Any]:
        hub = str(hub_id or "").strip() or "anon"
        if _looks_raw_asset(diff) or _looks_raw_asset(asset_ref) or _looks_raw_asset(caption):
            raise RemixError("posts never carry raw .mp4 or .glb assets")
        appearance = public_appearance(moniker)
        body = {
            "moniker": post_moniker_label(moniker),
            "asset_type": str(asset_type or "visual"),
            "asset_ref": str(asset_ref or ""),
            "diff": dict(diff or {}),
            "caption": str(caption or ""),
            "forked_from": str(forked_from) if forked_from else None,
            "timestamp": int(time.time() if timestamp is None else timestamp),
        }
        cleaned = self._scrub(body)
        if contains_secret_material(cleaned):
            raise RemixError("post contains credentials")
        post_id = hashlib.sha3_256(_canonical(cleaned).encode("utf-8")).hexdigest()[:16]
        envelope = {"post_id": post_id, **cleaned}
        if _post_bytes(envelope) > MAX_POST_BYTES:
            raise RemixError("post JSON exceeds 200 bytes")
        prev = ""
        if forked_from:
            parent = self.get_post(hub, str(forked_from))
            if parent is None:
                raise RemixError("forked_from post is missing")
            prev = str(parent.get("lineage_hash") or "")
            root_ref = str(parent.get("root_ref") or parent.get("asset_ref") or asset_ref)
            author = str(self._authors.get(str(forked_from)) or original_author or "")
        else:
            root_ref = str(asset_ref)
            author = str(original_author or moniker.soul_id)
        lineage_hash = hashlib.sha3_256(f"{prev}|{post_id}|{_canonical(cleaned.get('diff') or {})}".encode("utf-8")).hexdigest()
        post = {
            "post_id": post_id,
            **cleaned,
            "hub_id": hub,
            "root_ref": root_ref,
            "appearance": appearance,
            "lineage_hash": lineage_hash,
            "prev_hash": prev,
        }
        write(hub, "social:post", post_id, post, "commons", user_approved=True)
        self._posts[post_id] = post
        self._authors[post_id] = author
        if forked_from and author:
            row = self._metrics.setdefault(author, {"fork_remix_count": 0})
            row["fork_remix_count"] = int(row.get("fork_remix_count") or 0) + 1
        return dict(post)

    def get_post(self, hub_id: str, post_id: str) -> dict[str, Any] | None:
        cached = self._posts.get(str(post_id))
        if cached is not None:
            return dict(cached)
        stored = default_gate_store().get(str(hub_id or "anon"), "social:post", str(post_id))
        return dict(stored) if isinstance(stored, dict) else None

    def feed(
        self,
        hub_id: str,
        *,
        asset_type: str | None = None,
        legion: str | None = None,
        share_level: str | None = None,
    ) -> list[dict[str, Any]]:
        hub = str(hub_id or "").strip() or "anon"
        facts = default_gate_store().facts(hub, "social:post")
        rows: list[dict[str, Any]] = []
        for value in facts.values():
            if not isinstance(value, dict) or not value.get("post_id"):
                continue
            if asset_type and str(value.get("asset_type") or "") != asset_type:
                continue
            appearance = value.get("appearance") if isinstance(value.get("appearance"), dict) else {}
            if legion and str(appearance.get("legion") or "") != legion:
                continue
            wanted = "anon" if share_level == "anonymous" else share_level
            if share_level and str(appearance.get("as") or "") != wanted:
                continue
            rows.append(dict(value))
            self._posts[str(value["post_id"])] = dict(value)
        rows.sort(key=lambda row: float(row.get("timestamp") or 0.0))
        return rows

    def reconstruct(self, hub_id: str, post_id: str) -> dict[str, Any]:
        chain: list[dict[str, Any]] = []
        current = self.get_post(hub_id, post_id)
        if current is None:
            raise RemixError("unknown post")
        seen: set[str] = set()
        while current is not None:
            ident = str(current.get("post_id") or "")
            if ident in seen:
                raise RemixError("lineage cycle")
            seen.add(ident)
            chain.append(current)
            parent_id = current.get("forked_from")
            current = self.get_post(hub_id, str(parent_id)) if parent_id else None
        chain.reverse()
        root_ref = str(chain[0].get("root_ref") or chain[0].get("asset_ref") or "")
        state = dict(self._roots.get(root_ref) or {})
        for post in chain:
            diff = post.get("diff") or {}
            if isinstance(diff, dict):
                state.update(diff)
        return {"root_ref": root_ref, "asset": state, "lineage": [row["post_id"] for row in chain]}


_CHAIN: RemixChain | None = None


def default_remix_chain() -> RemixChain:
    global _CHAIN
    if _CHAIN is None:
        from resileos.agents.soul_store import default_soul_store

        _CHAIN = RemixChain(ferry=default_soul_store().ferry)
    return _CHAIN


def set_remix_chain(chain: RemixChain | None) -> None:
    global _CHAIN
    _CHAIN = chain
