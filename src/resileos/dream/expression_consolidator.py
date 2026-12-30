"""Hercules-style dream consolidation over a read-only Titanos view."""
from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from typing import Any, Iterable

from resileos.dream.mouth_router import MouthRouter
from resileos.dream.schemas import (
    AphroditeStyleRule,
    DreamEvolutionDiff,
    StudioVisualRecipe,
    VideoRecipe,
    VoiceRecipe,
    resolve_tier,
)


class DreamExpressionConsolidator:
    MIN_VERBAL_SUPPORT = 2
    AUTO_STAGE_CONFIDENCE = 0.70

    def __init__(self, read_view: Any, rslz_store: Any, mouth_router: MouthRouter | None = None):
        self.read_view = read_view
        self.rslz_store = rslz_store
        self.mouth_router = mouth_router or MouthRouter()

    def run_dream_cycle(self, hub_id: str) -> DreamEvolutionDiff:
        return self.run_consolidation_cycle(hub_id)

    def run_consolidation_cycle(self, hub_id: str) -> DreamEvolutionDiff:
        base_cp = self.rslz_store.current_checkpoint_hash(hub_id)
        confirmed_turns = self.read_view.get_confirmed_interactions(hub_id)
        approved_facts = self.read_view.get_approved_user_facts(hub_id)
        studio_events = self.read_view.get_studio_feedback_events(hub_id)
        video_events = getattr(self.read_view, "get_video_feedback_events", lambda _hub: [])(hub_id)
        voice_events = getattr(self.read_view, "get_voice_feedback_events", lambda _hub: [])(hub_id)

        verbal_rules = self._distill_aphrodite_rules(hub_id, base_cp, confirmed_turns, approved_facts)
        visual_recipes = self._distill_studio_recipes(hub_id, base_cp, studio_events)
        video_recipes = self._distill_video_recipes(hub_id, base_cp, video_events)
        voice_recipes = self._distill_voice_recipes(hub_id, base_cp, voice_events)

        diff_id = hashlib.sha3_256(
            f"{hub_id}:{base_cp}:{len(verbal_rules)}:{len(visual_recipes)}:{len(video_recipes)}:{len(voice_recipes)}".encode()
        ).hexdigest()[:16]
        plain_items = self._build_plain_english_items(verbal_rules, visual_recipes, video_recipes, voice_recipes)
        diff = DreamEvolutionDiff(
            diff_id=diff_id,
            hub_id=hub_id,
            base_checkpoint_hash=base_cp,
            verbal_proposals=verbal_rules,
            visual_proposals=visual_recipes,
            video_proposals=video_recipes,
            voice_proposals=voice_recipes,
            plain_english_items=plain_items,
        )
        self.rslz_store.stage_dream_diff(hub_id, diff)
        return diff

    def _distill_aphrodite_rules(
        self,
        hub_id: str,
        base_cp: str,
        confirmed_turns: Iterable[dict[str, Any]],
        approved_facts: Iterable[dict[str, Any]],
    ) -> list[AphroditeStyleRule]:
        raw_clusters = self.mouth_router.extract_phrasing_clusters(confirmed_turns, approved_facts)
        rules: list[AphroditeStyleRule] = []
        for cluster in raw_clusters:
            support = int(cluster.get("support_count", 0))
            if support < self.MIN_VERBAL_SUPPORT:
                continue
            preferred = str(cluster["preferred_expression"]).strip()
            if self.read_view.conflicts_with_core_facts(hub_id, preferred):
                continue
            confidence = round(min(0.99, 0.50 + (0.12 * support)), 3)
            if confidence < self.AUTO_STAGE_CONFIDENCE:
                continue
            rule_id = hashlib.sha3_256(
                f"{hub_id}:{cluster['pattern_type']}:{cluster['trigger_context']}".encode()
            ).hexdigest()[:16]
            rules.append(
                AphroditeStyleRule(
                    rule_id=rule_id,
                    hub_id=hub_id,
                    pattern_type=cluster["pattern_type"],
                    trigger_context=cluster["trigger_context"],
                    source_phrase=cluster.get("source_phrase", ""),
                    preferred_expression=preferred,
                    attestation="CANDIDATE_DREAM",
                    support_count=support,
                    confidence=confidence,
                    checkpoint_hash=base_cp,
                )
            )
        return rules

    def _distill_studio_recipes(
        self,
        hub_id: str,
        base_cp: str,
        studio_events: Iterable[dict[str, Any]],
    ) -> list[StudioVisualRecipe]:
        buckets: dict[tuple[str, str], dict[str, Any]] = defaultdict(lambda: {"kept": [], "discarded": [], "tier": [], "costume": []})
        for ev in studio_events:
            modality = str(ev.get("modality") or "")
            anchor = str(ev.get("character_anchor") or "")
            if not modality or not anchor:
                continue
            key = (modality, anchor)
            params = dict(ev.get("parameters") or {})
            if ev.get("signal") == "KEEP":
                buckets[key]["kept"].append(params)
            elif ev.get("signal") == "DISCARD":
                buckets[key]["discarded"].append(params)
            if ev.get("render_tier"):
                buckets[key]["tier"].append(ev.get("render_tier"))
            if "equipped_costume" in ev:
                buckets[key]["costume"].append(ev.get("equipped_costume"))

        recipes: list[StudioVisualRecipe] = []
        for (modality, anchor), data in buckets.items():
            kept_list = data["kept"]
            disc_list = data["discarded"]
            if not kept_list:
                continue
            merged_params = self._converge_parameters(kept_list, disc_list)
            total = len(kept_list) + len(disc_list)
            keep_score = round(len(kept_list) / max(1, total), 3)
            recipe_id = hashlib.sha3_256(f"{hub_id}:{modality}:{anchor}".encode()).hexdigest()[:16]
            tier_votes = Counter(str(item) for item in data["tier"] if item)
            default_tier = tier_votes.most_common(1)[0][0] if tier_votes else "2d_medallion"
            costume_votes = Counter(str(item) for item in data["costume"] if item)
            costume = costume_votes.most_common(1)[0][0] if costume_votes else None
            recipes.append(
                StudioVisualRecipe(
                    recipe_id=recipe_id,
                    hub_id=hub_id,
                    modality=modality,  # type: ignore[arg-type]
                    character_anchor=anchor,
                    parameters=merged_params,
                    keep_score=keep_score,
                    kept_count=len(kept_list),
                    discarded_count=len(disc_list),
                    attestation="CANDIDATE_DREAM",
                    checkpoint_hash=base_cp,
                    render_tier=resolve_tier(default_tier, {"render_tier": default_tier}),
                    equipped_costume=costume,
                )
            )
        return recipes

    def _converge_parameters(self, kept: list[dict[str, Any]], discarded: list[dict[str, Any]]) -> dict[str, Any]:
        """Select values with the highest positive margin (+1.0 KEEP, -0.5 DISCARD)."""
        all_keys = {k for item in kept for k in item.keys()}
        converged: dict[str, Any] = {}
        for key in sorted(all_keys):
            scores: Counter[str] = Counter()
            for item in kept:
                if key in item:
                    scores[str(item[key])] += 1.0
            for item in discarded:
                if key in item:
                    scores[str(item[key])] -= 0.5
            if not scores:
                continue
            best_val_str, best_score = scores.most_common(1)[0]
            if best_score <= 0:
                continue
            for item in reversed(kept):
                if key in item and str(item[key]) == best_val_str:
                    converged[key] = item[key]
                    break
        return converged

    def _distill_video_recipes(
        self,
        hub_id: str,
        base_cp: str,
        video_events: Iterable[dict[str, Any]],
    ) -> list[VideoRecipe]:
        kept = [ev for ev in video_events if ev.get("signal") == "KEEP"]
        discarded = [ev for ev in video_events if ev.get("signal") == "DISCARD"]
        if not kept:
            return []
        merged = self._converge_parameters(
            [dict(ev.get("parameters") or ev) for ev in kept],
            [dict(ev.get("parameters") or ev) for ev in discarded],
        )
        total = len(kept) + len(discarded)
        recipe_id = hashlib.sha3_256(f"{hub_id}:video".encode()).hexdigest()[:16]
        return [
            VideoRecipe(
                recipe_id=recipe_id,
                style=str(merged.get("style") or kept[-1].get("style") or "plain"),
                pacing=str(merged.get("pacing") or kept[-1].get("pacing") or "steady"),
                shot_count=int(merged.get("shot_count") or kept[-1].get("shot_count") or 1),
                audio_mood=str(merged.get("audio_mood") or kept[-1].get("audio_mood") or "neutral"),
                voice_register=str(merged.get("voice_register") or kept[-1].get("voice_register") or "plain"),
                transition_style=str(merged.get("transition_style") or kept[-1].get("transition_style") or "cut"),
                keep_score=round(len(kept) / max(1, total), 3),
                checkpoint_hash=base_cp,
                hub_id=hub_id,
                attestation="CANDIDATE_DREAM",
            )
        ]

    def _distill_voice_recipes(
        self,
        hub_id: str,
        base_cp: str,
        voice_events: Iterable[dict[str, Any]],
    ) -> list[VoiceRecipe]:
        kept = [ev for ev in voice_events if ev.get("signal") == "KEEP"]
        discarded = [ev for ev in voice_events if ev.get("signal") == "DISCARD"]
        if not kept:
            return []
        merged = self._converge_parameters(
            [dict(ev.get("parameters") or ev) for ev in kept],
            [dict(ev.get("parameters") or ev) for ev in discarded],
        )
        total = len(kept) + len(discarded)
        soul_id = str(merged.get("soul_id") or kept[-1].get("soul_id") or hub_id)
        recipe_id = hashlib.sha3_256(f"{hub_id}:voice:{soul_id}".encode()).hexdigest()[:16]
        prefers = merged.get("prefers_voice", kept[-1].get("prefers_voice", True))
        return [
            VoiceRecipe(
                recipe_id=recipe_id,
                soul_id=soul_id,
                stt_engine=str(merged.get("stt_engine") or kept[-1].get("stt_engine") or "local"),
                tts_voice=str(merged.get("tts_voice") or kept[-1].get("tts_voice") or "plain"),
                tts_rate=float(merged.get("tts_rate") or kept[-1].get("tts_rate") or 1.0),
                prefers_voice=bool(prefers),
                avg_response_len=float(merged.get("avg_response_len") or kept[-1].get("avg_response_len") or 0.0),
                keep_score=round(len(kept) / max(1, total), 3),
                checkpoint_hash=base_cp,
                hub_id=hub_id,
                attestation="CANDIDATE_DREAM",
            )
        ]

    def _build_plain_english_items(
        self,
        verbal: list[AphroditeStyleRule],
        visual: list[StudioVisualRecipe],
        video: list[VideoRecipe],
        voice: list[VoiceRecipe],
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for rule in verbal:
            items.append(
                {
                    "item_id": rule.rule_id,
                    "category": "verbal",
                    "title": "Learned Your Phrasing",
                    "description": (
                        f'Uses "{rule.preferred_expression}" for {rule.trigger_context.split(":")[-1]} '
                        f"({rule.support_count} confirmed turns)."
                    ),
                    "confidence": rule.confidence,
                    "attestation": rule.attestation,
                    "support_count": rule.support_count,
                }
            )
        for recipe in visual:
            summary_keys = ", ".join(f"{k}: {val}" for k, val in list(recipe.parameters.items())[:2])
            items.append(
                {
                    "item_id": recipe.recipe_id,
                    "category": "visual",
                    "title": f"Refined {recipe.modality.replace('_', ' ').title()}",
                    "description": f"Locked {summary_keys} ({recipe.kept_count} kept renders).",
                    "confidence": recipe.keep_score,
                    "attestation": recipe.attestation,
                    "kept_count": recipe.kept_count,
                    "render_tier": recipe.render_tier,
                }
            )
        for recipe in video:
            items.append(
                {
                    "item_id": recipe.recipe_id,
                    "category": "video",
                    "title": "Refined Clip Style",
                    "description": f"Locked {recipe.style} pacing {recipe.pacing} ({recipe.shot_count} shots).",
                    "confidence": recipe.keep_score,
                    "attestation": recipe.attestation,
                }
            )
        for recipe in voice:
            items.append(
                {
                    "item_id": recipe.recipe_id,
                    "category": "voice",
                    "title": "Refined Voice Style",
                    "description": f"Locked voice {recipe.tts_voice} at rate {recipe.tts_rate}.",
                    "confidence": recipe.keep_score,
                    "attestation": recipe.attestation,
                }
            )
        return items
