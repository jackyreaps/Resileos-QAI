"""World Forge: Styx publish/fork, sandboxed sessions, quests, and metrics."""
from __future__ import annotations

import hashlib
from dataclasses import replace
from typing import Any

from resileos.agents.schemas import LEARNED_STRUCTURAL, AgentSoulManifest, HadesSkillSequence
from resileos.agents.soul_store import SoulStore, default_soul_store
from resileos.agents.styx_ferry import StyxError, StyxFerryBoundary
from resileos.world.hub_session import HubSession
from resileos.agents.moniker import default_moniker_registry
from resileos.agents.remix_chain import RemixError, default_remix_chain
from resileos.worlds.assist import draft_from_brief
from resileos.worlds.compiler import compile_world_scene
from resileos.worlds.csg import apply_csg_op
from resileos.worlds.npc_runtime import runtime_labels, step_npc
from resileos.worlds.photo3d import import_photo_mesh, list_photo3d_backends
from resileos.worlds.presence import PresenceError, default_world_presence
from resileos.worlds.schemas import (
    VerifiableCreatorMetrics,
    WorldGameManifest,
    WorldQuestTrigger,
    world_id_for,
)
from resileos.worlds.seeds import seed_bundles
from resileos.worlds.world_store import (
    IsolationError,
    WorldCatalog,
    default_world_catalog,
)


def _triples(bundle: dict[str, Any]) -> list[tuple[str, str, str]]:
    rows = []
    for item in bundle.get("triples") or (bundle.get("manifest") or {}).get("world_triples") or []:
        if isinstance(item, dict):
            rows.append(
                (
                    str(item.get("subject") or ""),
                    str(item.get("relation") or ""),
                    str(item.get("object") or item.get("obj") or ""),
                )
            )
        else:
            values = list(item)
            while len(values) < 3:
                values.append("")
            rows.append((str(values[0]), str(values[1]), str(values[2])))
    return rows


def _conclusions_from_triples(triples: list[tuple[str, str, str]]) -> set[str]:
    found: set[str] = set()
    for subject, relation, obj in triples:
        if subject:
            found.add(subject)
        if relation:
            found.add(relation)
        if obj:
            found.add(obj)
        if subject and relation and obj:
            found.add(f"{subject}|{relation}|{obj}")
    return found


def _walk_visit(location: str, triples: list[tuple[str, str, str]]) -> list[str]:
    """Prove conclusions reachable in two hops from a visited location."""
    proven: list[str] = []
    frontier = {str(location)}
    seen = set(frontier)
    for _ in range(2):
        nxt: set[str] = set()
        for subject, _relation, obj in triples:
            if subject in frontier and obj and obj not in seen:
                proven.append(obj)
                nxt.add(obj)
                seen.add(obj)
            if obj in frontier and subject and subject not in seen:
                proven.append(subject)
                nxt.add(subject)
                seen.add(subject)
        frontier = nxt
    if location and location not in proven:
        proven.insert(0, location)
    return proven


class WorldForgeEngine:
    def __init__(
        self,
        rslz_store: WorldCatalog | None = None,
        styx_ferry: StyxFerryBoundary | None = None,
        metering_ledger: Any = None,
        soul_store: SoulStore | None = None,
    ) -> None:
        self.rslz_store = rslz_store if rslz_store is not None else default_world_catalog()
        souls = soul_store if soul_store is not None else default_soul_store()
        self.soul_store = souls
        self.styx_ferry = styx_ferry if styx_ferry is not None else souls.ferry
        self.metering_ledger = metering_ledger
        self._hubs: dict[str, HubSession] = {}
        self._session_rev: dict[str, int] = {}
        self._scenes: dict[str, dict[str, Any]] = {}
        self._scene_rev: dict[str, int] = {}
        self._likes: dict[str, set[str]] = {}
        self._coop: dict[str, dict[str, Any]] = {}
        self._seeded = False

    def reset(self) -> None:
        self.rslz_store.reset()
        self._hubs.clear()
        self._session_rev.clear()
        self._scenes.clear()
        self._scene_rev.clear()
        self._likes.clear()
        self._coop.clear()
        default_world_presence().reset()
        self._seeded = False

    def ensure_seeds(self) -> None:
        if self._seeded and self.rslz_store.list_public_worlds():
            return
        for bundle in seed_bundles():
            world_id = str((bundle.get("manifest") or {}).get("world_id") or "")
            if world_id and self.rslz_store.get_public_world(world_id) is None:
                clean = self.styx_ferry.strip_for_rslz_export(bundle)
                self.rslz_store.save_public_world(world_id, clean)
        self._seeded = True

    def compile_preview(self, bundle: dict[str, Any]) -> dict[str, Any]:
        manifest = WorldGameManifest.from_dict(bundle.get("manifest") or bundle)
        return compile_world_scene(
            world_id=manifest.world_id or "draft",
            triples=_triples(bundle) or manifest.world_triples,
            title=manifest.title,
            genre=manifest.genre,
        )

    def live_scene(self, world_id: str, bundle: dict[str, Any] | None = None) -> dict[str, Any]:
        cached = self._scenes.get(world_id)
        if cached is not None:
            return cached
        persisted = self.rslz_store.latest_scene(world_id)
        if persisted is not None:
            self._scenes[world_id] = persisted
            self._scene_rev[world_id] = int(persisted.get("revision") or 0)
            return persisted
        source = bundle if bundle is not None else (self.rslz_store.get_public_world(world_id) or {})
        compiled = self.compile_preview(source) if source else {}
        if compiled:
            self._scenes[world_id] = compiled
        return compiled

    def _store_scene(self, world_id: str, scene: dict[str, Any]) -> dict[str, Any]:
        revision = int(self._scene_rev.get(world_id) or 0) + 1
        self._scene_rev[world_id] = revision
        stored = self.rslz_store.save_scene(world_id, scene, revision)
        self._scenes[world_id] = stored
        return stored

    def publish_world(self, raw_world_bundle: dict[str, Any]) -> dict[str, Any]:
        """Scrub runtime secrets across River Styx before public listing."""
        clean_bundle = self.styx_ferry.strip_for_rslz_export(raw_world_bundle)
        manifest = WorldGameManifest.from_dict(clean_bundle.get("manifest") or {})
        if not manifest.world_id:
            slug = manifest.slug or manifest.title or "world"
            initial_cp = manifest.checkpoint_hash or "genesis"
            world_id = world_id_for(manifest.creator_id or "anon", slug, initial_cp)
            manifest = replace(manifest, world_id=world_id)
        if not manifest.title:
            raise ValueError("world title is required")
        preview = compile_world_scene(
            world_id=manifest.world_id,
            triples=manifest.world_triples or _triples(clean_bundle),
            title=manifest.title,
            genre=manifest.genre,
        )
        manifest = replace(
            manifest,
            checkpoint_hash=manifest.checkpoint_hash
            or str(preview.get("meta", {}).get("scene_graph_hash") or ""),
        )
        bundle = manifest.to_rslz_bundle()
        bundle["preview"] = {
            "residual_hash": preview["meta"]["residual_hash"],
            "scene_graph_hash": preview["meta"]["scene_graph_hash"],
            "render_hash": preview["meta"]["render_hash"],
            "render_status": preview["meta"]["render_status"],
        }
        self.rslz_store.save_public_world(manifest.world_id, bundle)
        self.rslz_store.save_user_world(manifest.creator_id or "anon", manifest.world_id, bundle)
        return {"status": "PUBLISHED", "world_id": manifest.world_id, "bundle": bundle, "preview": preview}

    def fork_world_for_user(
        self,
        source_world_id: str,
        new_owner_id: str,
        new_owner_handle: str,
        custom_title: str | None = None,
    ) -> dict[str, Any]:
        """Isolated, attribution-linked remix of a public world shard."""
        self.ensure_seeds()
        source = self.rslz_store.get_public_world(source_world_id)
        if not source:
            raise KeyError(f"World '{source_world_id}' not found.")

        scrubbed = self.styx_ferry.strip_for_rslz_export(source)
        src_manifest = dict(scrubbed.get("manifest") or {})
        new_world_id = hashlib.sha3_256(
            f"{new_owner_id}:{source_world_id}:{self.rslz_store.next_nonce()}".encode()
        ).hexdigest()[:16]

        forked_manifest = {
            **src_manifest,
            "world_id": new_world_id,
            "creator_id": new_owner_id,
            "creator_handle": new_owner_handle,
            "title": custom_title or f"{src_manifest.get('title') or 'World'} (Remix)",
            "forked_from_world_id": source_world_id,
            "checkpoint_hash": "",
        }
        forked_bundle = {
            "namespace": f"world:game:{new_world_id}",
            "manifest": forked_manifest,
            "triples": list(scrubbed.get("triples") or src_manifest.get("world_triples") or []),
        }
        clean = self.styx_ferry.strip_for_rslz_export(forked_bundle)
        self.rslz_store.save_user_world(new_owner_id, new_world_id, clean)
        self.rslz_store.record_fork_event(source_world_id=source_world_id, forked_world_id=new_world_id)
        return clean

    def enter_world_session(
        self,
        player_id: str,
        soul: AgentSoulManifest | dict[str, Any] | str,
        world_id: str,
    ) -> dict[str, Any]:
        """Mount a shared world hub and keep the player's private hub isolated."""
        self.ensure_seeds()
        world_bundle = self.rslz_store.get_public_world(world_id)
        if not world_bundle:
            owned = None
            if isinstance(soul, AgentSoulManifest):
                owned = self.rslz_store.get_user_world(player_id, world_id)
            if not owned:
                raise KeyError(f"World '{world_id}' not found.")
            world_bundle = owned

        if isinstance(soul, str):
            soul_manifest = self.soul_store.get(soul)
        elif isinstance(soul, dict):
            soul_manifest = AgentSoulManifest.from_dict(soul)
        else:
            soul_manifest = soul

        session_id = hashlib.sha3_256(
            f"session:{player_id}:{soul_manifest.soul_id}:{world_id}".encode()
        ).hexdigest()[:16]

        self.rslz_store.mount_world_session(
            session_id=session_id,
            world_id=world_id,
            soul_id=soul_manifest.soul_id,
            player_id=player_id,
            isolate_private_user_hub=True,
            block_vault_hydration=True,
        )
        preview = self.live_scene(world_id, world_bundle)
        hub = self._hubs.get(f"world:{world_id}") or HubSession(hub_id=f"world:{world_id}", tier="SPECIALIST")
        hub.enter(soul_manifest.soul_id)
        self._hubs[session_id] = hub
        self._hubs[f"world:{world_id}"] = hub
        self._session_rev[session_id] = 0
        creator_id = str((world_bundle.get("manifest") or {}).get("creator_id") or "")
        existing = default_world_presence().get_actor(world_id, soul_manifest.soul_id)
        existing_owner = any(
            actor.get("role") == "owner" for actor in default_world_presence().list_actors(world_id)
        )
        if existing and str(existing.get("role") or "") in {"owner", "builder", "visitor", "npc"}:
            role = str(existing.get("role"))
        else:
            role = (
                "owner"
                if (not existing_owner) or soul_manifest.soul_id == creator_id or player_id == creator_id
                else "visitor"
            )
        default_world_presence().join(
            world_id=world_id,
            soul_id=soul_manifest.soul_id,
            role=role,
            alias="visitor",
            soul_ref=soul_manifest.character_anchor,
        )
        return {
            "session_id": session_id,
            "world_id": world_id,
            "soul_id": soul_manifest.soul_id,
            "soul_name": soul_manifest.name,
            "world_title": (world_bundle.get("manifest") or {}).get("title"),
            "active_quests": (world_bundle.get("manifest") or {}).get("quest_triggers") or [],
            "isolation_mode": "STYX_SANDBOXED_WORLD",
            "isolate_private_user_hub": True,
            "block_vault_hydration": True,
            "preview": preview,
            "triples": _triples(world_bundle),
            "proven": [],
            "visited": [],
            "hub_checkpoint": hub.hub_checkpoint_hash(),
        }

    def session_state(self, session_id: str) -> dict[str, Any]:
        meta = self.rslz_store.latest_session(session_id)
        if not meta:
            raise KeyError(session_id)
        world_id = str(meta.get("world_id") or "")
        bundle = self.rslz_store.get_public_world(world_id) or {}
        preview = self.live_scene(world_id, bundle) if bundle or world_id in self._scenes else {}
        soul_name = ""
        try:
            soul_name = self.soul_store.get(str(meta.get("soul_id") or "")).name
        except KeyError:
            soul_name = str(meta.get("soul_id") or "")
        return {
            **meta,
            "soul_name": soul_name,
            "world_title": (bundle.get("manifest") or {}).get("title"),
            "active_quests": (bundle.get("manifest") or {}).get("quest_triggers") or [],
            "preview": preview,
            "triples": _triples(bundle),
        }

    def visit_location(self, session_id: str, location: str) -> dict[str, Any]:
        meta = self.rslz_store.latest_session(session_id)
        if not meta:
            raise KeyError(session_id)
        world_id = str(meta.get("world_id") or "")
        soul_id = str(meta.get("soul_id") or "")
        bundle = self.rslz_store.get_public_world(world_id)
        if not bundle:
            bundle = self.rslz_store.get_user_world(str(meta.get("player_id") or ""), world_id) or {}
        triples = _triples(bundle)
        known = _conclusions_from_triples(triples)
        loc = str(location or "").strip()
        slug = loc.split(":")[-1]
        matched = loc if loc in known else slug
        if matched not in known and loc not in known:
            cp = self.rslz_store.current_checkpoint_hash(soul_id)
            self.rslz_store.record_chain_step(
                world_id=world_id,
                soul_id=soul_id,
                session_id=session_id,
                conclusion=loc,
                attestation="ABSTAINED",
                checkpoint_hash=cp,
            )
            return {
                "status": "ABSTAINED",
                "reason": "unknown_location",
                "proven": list(meta.get("proven") or []),
                "visited": list(meta.get("visited") or []),
            }

        newly = _walk_visit(matched if matched in known else loc, triples)
        proven = list(dict.fromkeys([*(meta.get("proven") or []), *newly]))
        visited = list(dict.fromkeys([*(meta.get("visited") or []), matched]))
        revision = int(self._session_rev.get(session_id) or 0) + 1
        self._session_rev[session_id] = revision
        updated = dict(meta)
        updated["proven"] = proven
        updated["visited"] = visited
        updated["revision"] = revision
        self.rslz_store.save_session(session_id, updated, revision)
        cp = self.rslz_store.current_checkpoint_hash(soul_id)
        for conclusion in newly:
            self.rslz_store.record_chain_step(
                world_id=world_id,
                soul_id=soul_id,
                session_id=session_id,
                conclusion=conclusion,
                attestation=LEARNED_STRUCTURAL,
                checkpoint_hash=cp,
            )
        return {
            "status": "LEARNED_STRUCTURAL",
            "location": matched,
            "newly_proven": newly,
            "proven": proven,
            "visited": visited,
            "checkpoint_hash": cp,
        }

    def prove_conclusion(self, session_id: str, conclusion: str) -> dict[str, Any]:
        meta = self.rslz_store.latest_session(session_id)
        if not meta:
            raise KeyError(session_id)
        world_id = str(meta.get("world_id") or "")
        soul_id = str(meta.get("soul_id") or "")
        bundle = self.rslz_store.get_public_world(world_id) or {}
        known = _conclusions_from_triples(_triples(bundle))
        target = str(conclusion or "").strip()
        cp = self.rslz_store.current_checkpoint_hash(soul_id)
        if target not in known:
            self.rslz_store.record_chain_step(
                world_id=world_id,
                soul_id=soul_id,
                session_id=session_id,
                conclusion=target,
                attestation="CONFLICT",
                checkpoint_hash=cp,
            )
            return {"status": "CONFLICT", "conclusion": target, "proven": list(meta.get("proven") or [])}
        proven = list(dict.fromkeys([*(meta.get("proven") or []), target]))
        revision = int(self._session_rev.get(session_id) or 0) + 1
        self._session_rev[session_id] = revision
        updated = dict(meta)
        updated["proven"] = proven
        updated["revision"] = revision
        self.rslz_store.save_session(session_id, updated, revision)
        self.rslz_store.record_chain_step(
            world_id=world_id,
            soul_id=soul_id,
            session_id=session_id,
            conclusion=target,
            attestation=LEARNED_STRUCTURAL,
            checkpoint_hash=cp,
        )
        return {"status": "LEARNED_STRUCTURAL", "conclusion": target, "proven": proven, "checkpoint_hash": cp}

    def check_and_award_quest_clear(
        self,
        session_id: str,
        soul: AgentSoulManifest | dict[str, Any] | str,
        world_id: str,
        trigger_id: str,
    ) -> dict[str, Any]:
        """Verify /chain quest derivations and mint a Hades trophy."""
        world_bundle = self.rslz_store.get_public_world(world_id)
        if not world_bundle:
            raise KeyError(f"World '{world_id}' not found.")
        triggers = {
            str(item.get("trigger_id")): item
            for item in ((world_bundle.get("manifest") or {}).get("quest_triggers") or [])
        }
        if trigger_id not in triggers:
            raise KeyError(f"Quest trigger '{trigger_id}' not found in world '{world_id}'.")

        trigger = triggers[trigger_id]
        proven_conclusions = self.rslz_store.get_session_proven_chains(session_id)
        required = [str(item) for item in (trigger.get("required_derivations") or [])]
        missing = [item for item in required if item not in set(proven_conclusions)]
        if missing:
            return {"status": "INCOMPLETE", "missing_derivations": missing}

        if isinstance(soul, str):
            soul_manifest = self.soul_store.get(soul)
        elif isinstance(soul, dict):
            soul_manifest = AgentSoulManifest.from_dict(soul)
        else:
            soul_manifest = soul

        try:
            cp_hash = self.soul_store.current_checkpoint(soul_manifest.soul_id)
        except KeyError:
            cp_hash = self.rslz_store.current_checkpoint_hash(soul_manifest.soul_id)

        trophy_skill = HadesSkillSequence(
            skill_id=str(trigger.get("reward_trophy_id") or f"trophy:{trigger_id}"),
            intent_signature=f"world:{world_id}:{trigger_id}",
            verified_steps=(world_id, trigger_id, "proven"),
            success_count=1,
            last_verified_checkpoint=cp_hash,
            attestation=LEARNED_STRUCTURAL,
        )
        try:
            self.soul_store.append_soul_skill(soul_manifest.soul_id, trophy_skill)
        except KeyError:
            self.rslz_store.append_soul_skill(soul_manifest.soul_id, trophy_skill)
        self.rslz_store.record_verified_world_clear(
            world_id=world_id,
            soul_id=soul_manifest.soul_id,
            trigger_id=trigger_id,
            checkpoint_hash=cp_hash,
        )
        return {
            "status": "QUEST_CLEARED",
            "trophy_skill": trophy_skill.to_dict(),
            "checkpoint_hash": cp_hash,
        }

    def compute_creator_metrics(self, target_id: str, target_type: str) -> VerifiableCreatorMetrics:
        telemetry = self.rslz_store.get_verifiable_telemetry(target_id, target_type)
        clears = int(telemetry.get("verified_quest_clears", 0))
        visitors = int(telemetry.get("active_visiting_souls", 0))
        forks = int(telemetry.get("fork_remix_count", 0))
        valid_steps = int(telemetry.get("learned_structural_steps", 0))
        dead_ends = int(telemetry.get("conflict_or_abstain_deadends", 0))

        integrity = round(valid_steps / max(1, valid_steps + dead_ends), 3)
        rank_score = round(((clears * 3.0) + (forks * 4.0) + (visitors * 1.5)) * max(0.25, integrity), 2)

        kind: Any = target_type if target_type in {"world_shard", "soul_stack"} else "world_shard"
        return VerifiableCreatorMetrics(
            target_id=target_id,
            target_type=kind,
            verified_quest_clears=clears,
            active_visiting_souls=visitors,
            fork_remix_count=forks,
            structural_integrity_score=integrity,
            popularity_rank_score=rank_score,
        )

    def directory(
        self,
        *,
        query: str = "",
        genre: str = "",
        sort: str = "rank",
    ) -> dict[str, Any]:
        self.ensure_seeds()
        needle = str(query or "").strip().lower()
        genre_filter = str(genre or "").strip()
        cards = []
        for bundle in self.rslz_store.list_public_worlds():
            manifest = WorldGameManifest.from_dict(bundle.get("manifest") or {})
            if genre_filter and manifest.genre != genre_filter:
                continue
            hay = " ".join(
                [
                    manifest.title,
                    manifest.summary,
                    manifest.creator_handle,
                    manifest.genre,
                    " ".join(manifest.recommended_soul_skills),
                ]
            ).lower()
            if needle and needle not in hay:
                continue
            metrics = self.compute_creator_metrics(manifest.world_id, "world_shard")
            preview = bundle.get("preview") or {}
            if not preview:
                compiled = self.live_scene(manifest.world_id, bundle)
                preview = compiled.get("meta") or {}
            cards.append(
                {
                    "world_id": manifest.world_id,
                    "title": manifest.title,
                    "summary": manifest.summary,
                    "genre": manifest.genre,
                    "cover_recipe_id": manifest.cover_recipe_id,
                    "creator_id": manifest.creator_id,
                    "creator_handle": manifest.creator_handle,
                    "forked_from_world_id": manifest.forked_from_world_id,
                    "quest_count": len(manifest.quest_triggers),
                    "metrics": metrics.to_dict(),
                    "likes": len(self._likes.get(manifest.world_id) or []),
                    "preview": preview,
                    "share_path": f"/worlds/play?id={manifest.world_id}",
                }
            )
        if sort == "integrity":
            cards.sort(key=lambda row: float(row["metrics"]["structural_integrity_score"]), reverse=True)
        elif sort == "clears":
            cards.sort(key=lambda row: int(row["metrics"]["verified_quest_clears"]), reverse=True)
        elif sort == "remixes":
            cards.sort(key=lambda row: int(row["metrics"]["fork_remix_count"]), reverse=True)
        else:
            cards.sort(key=lambda row: float(row["metrics"]["popularity_rank_score"]), reverse=True)
        return {"worlds": cards, "count": len(cards), "query": query, "genre": genre_filter, "sort": sort}

    def world_detail(self, world_id: str) -> dict[str, Any]:
        self.ensure_seeds()
        bundle = self.rslz_store.get_public_world(world_id)
        if not bundle:
            raise KeyError(world_id)
        preview = self.live_scene(world_id, bundle)
        metrics = self.compute_creator_metrics(world_id, "world_shard")
        return {
            "bundle": bundle,
            "preview": preview,
            "metrics": metrics.to_dict(),
            "share_path": f"/worlds/play?id={world_id}",
        }

    def assist_draft(self, brief: str, **kwargs: Any) -> dict[str, Any]:
        return draft_from_brief(brief, **kwargs)

    def save_draft(self, owner_id: str, draft_id: str, revision: int, payload: dict[str, Any]) -> dict[str, Any]:
        clean = self.styx_ferry.strip_for_rslz_export(payload)
        return self.rslz_store.save_draft(owner_id, draft_id, revision, clean)

    def read_private_user_hub(self, session_id: str, player_id: str) -> dict[str, Any]:
        return self.rslz_store.read_private_user_hub(session_id, player_id)

    def hydrate_player_vault(self, session_id: str, player_id: str) -> dict[str, Any]:
        return self.rslz_store.hydrate_player_vault(session_id, player_id)

    def list_mine(self, owner_id: str) -> list[dict[str, Any]]:
        return self.rslz_store.list_user_worlds(owner_id)

    def presence_snapshot(self, world_id: str, viewer_soul_id: str) -> dict[str, Any]:
        return default_world_presence().snapshot(world_id, viewer_soul_id)

    def heartbeat_presence(self, world_id: str, soul_id: str, cursor: dict[str, Any] | None, note: str = "") -> dict[str, Any]:
        point = {"x": float((cursor or {}).get("x") or 0.0), "y": float((cursor or {}).get("y") or 0.0)}
        return default_world_presence().heartbeat(world_id=world_id, soul_id=soul_id, cursor=point, note=note)

    def set_world_role(self, world_id: str, soul_id: str, role: str, actor_soul_id: str) -> dict[str, Any]:
        return default_world_presence().set_role(world_id, soul_id, role, actor_soul_id=actor_soul_id)

    def update_sharing(
        self,
        world_id: str,
        soul_id: str,
        *,
        share_individual: str,
        share_group: str,
        alias: str = "visitor",
    ) -> dict[str, Any]:
        return default_world_presence().set_sharing(
            world_id,
            soul_id,
            share_individual=share_individual,
            share_group=share_group,
            alias=alias,
        )

    def apply_scene_op(self, world_id: str, soul_id: str, op: dict[str, Any]) -> dict[str, Any]:
        if not default_world_presence().can_edit(world_id, soul_id):
            raise PresenceError("this role or sharing setting cannot edit the world")
        bundle = self.rslz_store.get_public_world(world_id)
        if not bundle and world_id not in self._scenes:
            raise KeyError(world_id)
        scene = self.live_scene(world_id, bundle)
        updated = apply_csg_op(scene, op)
        stored = self._store_scene(world_id, updated)
        default_world_presence().record_activity(world_id, soul_id, "csg", str(op.get("op") or "edit"))
        return stored

    def photo_backends(self) -> list[dict[str, Any]]:
        return list_photo3d_backends()

    def import_photo(
        self,
        world_id: str,
        soul_id: str,
        image_bytes: bytes,
        *,
        backend_name: str = "cpu_placeholder",
        hint: str = "",
    ) -> dict[str, Any]:
        if not default_world_presence().can_edit(world_id, soul_id):
            raise PresenceError("this role or sharing setting cannot import meshes")
        result = import_photo_mesh(
            world_id=world_id,
            image_bytes=image_bytes,
            backend_name=backend_name,
            hint=hint,
        )
        scene = self.live_scene(world_id)
        if scene:
            live = dict(scene)
            live_nodes = dict(live.get("nodes") or {})
            live_nodes[result["node"]["node_id"]] = result["node"]
            live["nodes"] = live_nodes
            stored = self._store_scene(world_id, live)
            result["preview"] = stored
        default_world_presence().record_activity(world_id, soul_id, "import", result["backend"]["label"])
        return result

    def move_npc(self, world_id: str, npc_id: str, goal_node: str) -> dict[str, Any]:
        bundle = self.rslz_store.get_public_world(world_id)
        if not bundle and world_id not in self._scenes:
            raise KeyError(world_id)
        scene = self.live_scene(world_id, bundle)
        return step_npc(scene, npc_id=npc_id, goal_node=goal_node)

    def like_world(self, world_id: str, soul_id: str) -> dict[str, Any]:
        self.ensure_seeds()
        if self.rslz_store.get_public_world(world_id) is None:
            raise KeyError(world_id)
        liked = self._likes.setdefault(world_id, set())
        liked.add(soul_id)
        self.rslz_store.record_chain_step(
            world_id=world_id,
            soul_id=soul_id,
            session_id=f"like:{soul_id}",
            conclusion="like",
            attestation="LEARNED_STRUCTURAL",
            checkpoint_hash=self.rslz_store.current_checkpoint_hash(soul_id),
        )
        return {"world_id": world_id, "likes": len(liked), "liked": True}

    def showcase_world(self, world_id: str, soul_id: str, hub_id: str = "studio") -> dict[str, Any]:
        bundle = self.rslz_store.get_public_world(world_id)
        if not bundle:
            raise KeyError(world_id)
        registry = default_moniker_registry()
        moniker = registry.get(hub_id, soul_id) or registry.get(world_id, soul_id)
        if moniker is None:
            moniker = registry.upsert(
                hub_id=hub_id,
                soul_id=soul_id,
                alias="creator",
                display_alias="creator",
                soul_ref=f"anchor:{soul_id}",
                legion="world",
            )
        if moniker.share_group == "private":
            raise PresenceError("private sharing keeps this world off Commons")
        title = str((bundle.get("manifest") or {}).get("title") or "world")[:24]
        for row in self.list_showcases(hub_id):
            if str(row.get("asset_ref") or "") == world_id:
                return row
        try:
            post = default_remix_chain().create_post(
                hub_id=hub_id,
                moniker=moniker,
                asset_type="world",
                asset_ref=world_id,
                diff={"kind": "showcase"},
                caption=title,
            )
        except RemixError as exc:
            raise ValueError(str(exc)) from exc
        return post

    def list_showcases(self, hub_id: str = "studio") -> list[dict[str, Any]]:
        latest: dict[str, dict[str, Any]] = {}
        for row in default_remix_chain().feed(hub_id, asset_type="world"):
            key = str(row.get("asset_ref") or row.get("post_id") or "")
            if key:
                latest[key] = row
        return list(latest.values())

    def start_coop_quest(self, world_id: str, trigger_id: str, party: list[str]) -> dict[str, Any]:
        members = [str(item) for item in party if str(item).strip()]
        if len(members) < 2:
            raise ValueError("co-op quests need at least two party members")
        key = f"{world_id}:{trigger_id}"
        self._coop[key] = {"world_id": world_id, "trigger_id": trigger_id, "party": members, "contributed": {}}
        return dict(self._coop[key])

    def contribute_coop(self, world_id: str, trigger_id: str, soul_id: str, conclusions: list[str]) -> dict[str, Any]:
        key = f"{world_id}:{trigger_id}"
        quest = self._coop.get(key)
        if quest is None:
            raise KeyError(key)
        if soul_id not in quest["party"]:
            raise PresenceError("soul is not in this co-op party")
        quest["contributed"][soul_id] = [str(item) for item in conclusions]
        proven = sorted({item for rows in quest["contributed"].values() for item in rows})
        return {**quest, "party_proven": proven, "ready": len(quest["contributed"]) == len(quest["party"])}

    def coop_state(self, world_id: str, trigger_id: str) -> dict[str, Any]:
        quest = self._coop.get(f"{world_id}:{trigger_id}")
        if quest is None:
            raise KeyError(f"{world_id}:{trigger_id}")
        return dict(quest)

    def runtime_status(self) -> dict[str, str]:
        return runtime_labels()


_ENGINE: WorldForgeEngine | None = None


def default_world_engine() -> WorldForgeEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = WorldForgeEngine()
    return _ENGINE


def set_world_engine(engine: WorldForgeEngine | None) -> None:
    global _ENGINE
    _ENGINE = engine


# Re-export isolation errors for routes/tests.
__all__ = [
    "IsolationError",
    "StyxError",
    "WorldForgeEngine",
    "WorldQuestTrigger",
    "default_world_engine",
    "set_world_engine",
]
