"""Deterministic Mouth egress. Style may rewrite surface phrasing only."""
from __future__ import annotations

import logging
import re
from typing import Any, Iterable

from resileos.dream.schemas import AphroditeStyleRule

log = logging.getLogger("resileos.dream.mouth")

_CALL_RE = re.compile(
    r"\b(?:please\s+)?call\s+(.+?)\s+(.+)$",
    re.IGNORECASE,
)
_MEAN_RE = re.compile(
    r"\b(?:no,?\s+)?i mean\s+(.+?)(?:\s+not\s+(.+))?$",
    re.IGNORECASE,
)
_ARROW_RE = re.compile(r"(.+?)\s*=>\s*(.+)")


class InvariantViolation(Exception):
    """Raised when a style rewrite drops a verified entity, number, edge, or gate."""


class MouthRouter:
    """Rewrite display text. Never mutate entities, numbers, edges, or gate status."""

    def render(self, raw_output: dict[str, Any], style_rules: list[AphroditeStyleRule]) -> dict[str, Any]:
        display = str(raw_output.get("raw_text") or raw_output.get("base_text") or "")
        for rule in style_rules:
            if rule.attestation != "LEARNED_STRUCTURAL":
                continue
            if self._context_matches(rule.trigger_context, raw_output):
                display = self._apply_rule(display, rule)
        self._verify_invariant(raw_output, display)
        preserved = {
            key: raw_output[key]
            for key in ("type", "entities", "numbers", "edges", "gate_status", "checkpoint_hash")
            if key in raw_output
        }
        return {**preserved, "display_text": display}

    def render_safe(self, raw_output: dict[str, Any], style_rules: list[AphroditeStyleRule]) -> dict[str, Any]:
        try:
            return self.render(raw_output, style_rules)
        except InvariantViolation as exc:
            log.warning("Style invariant failed: %s. Using raw output.", exc)
            raw_text = str(raw_output.get("raw_text") or raw_output.get("base_text") or "")
            preserved = {
                key: raw_output[key]
                for key in ("type", "entities", "numbers", "edges", "gate_status", "checkpoint_hash")
                if key in raw_output
            }
            return {**preserved, "display_text": raw_text}

    def extract_phrasing_clusters(
        self,
        turns: Iterable[dict[str, Any]],
        approved_facts: Iterable[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        buckets: dict[tuple[str, str, str], dict[str, Any]] = {}
        for turn in turns or ():
            if not isinstance(turn, dict):
                continue
            if turn.get("confirmed") is False:
                continue
            extracted = self._pairs_from_turn(turn)
            domain = str(turn.get("domain") or turn.get("trigger_context") or "domain:general")
            if not domain.startswith(("domain:", "intent:", "concept:")):
                domain = f"domain:{domain}"
            for pattern_type, source, preferred in extracted:
                key = (pattern_type, domain, f"{source}=>{preferred}")
                bucket = buckets.setdefault(
                    key,
                    {
                        "pattern_type": pattern_type,
                        "trigger_context": domain,
                        "source_phrase": source,
                        "preferred_expression": preferred if pattern_type != "lexicon_alias" else f"{source} => {preferred}",
                        "support_count": 0,
                    },
                )
                bucket["support_count"] += 1
        for fact in approved_facts or ():
            if not isinstance(fact, dict):
                continue
            relation = str(fact.get("relation") or "")
            obj = str(fact.get("obj") or fact.get("value") or "").strip()
            if relation not in {"prefers", "stated"} or not obj:
                continue
            key = ("phrasing_template", "intent:preference", obj)
            bucket = buckets.setdefault(
                key,
                {
                    "pattern_type": "phrasing_template",
                    "trigger_context": "intent:preference",
                    "source_phrase": "",
                    "preferred_expression": obj,
                    "support_count": 0,
                },
            )
            bucket["support_count"] += 1
        return [row for row in buckets.values() if int(row["support_count"]) >= 1]

    def _pairs_from_turn(self, turn: dict[str, Any]) -> list[tuple[str, str, str]]:
        if turn.get("pattern_type") and turn.get("preferred_expression"):
            source = str(turn.get("source_phrase") or "")
            preferred = str(turn.get("preferred_expression") or "")
            return [(str(turn["pattern_type"]), source, preferred)]
        text = str(turn.get("user_text") or turn.get("text") or turn.get("correction") or "").strip()
        if not text:
            return []
        arrow = _ARROW_RE.search(text)
        if arrow:
            return [("lexicon_alias", arrow.group(1).strip(), arrow.group(2).strip())]
        called = _CALL_RE.search(text)
        if called:
            return [("lexicon_alias", called.group(1).strip(" ."), called.group(2).strip(" ."))]
        meant = _MEAN_RE.search(text)
        if meant:
            preferred = meant.group(1).strip(" .")
            source = (meant.group(2) or turn.get("source_phrase") or "").strip(" .")
            return [("lexicon_alias", source, preferred)]
        preferred = str(turn.get("preferred_expression") or "").strip()
        source = str(turn.get("source_phrase") or "").strip()
        if preferred:
            return [("phrasing_template", source, preferred)]
        return []

    def _context_matches(self, trigger: str, output: dict[str, Any]) -> bool:
        trigger = str(trigger or "")
        if trigger.startswith("domain:"):
            return output.get("domain") == trigger.split(":", 1)[1]
        if trigger.startswith("intent:"):
            return output.get("type") == trigger.split(":", 1)[1]
        if trigger.startswith("concept:"):
            return trigger.split(":", 1)[1] in (output.get("entities") or [])
        return True

    def _apply_rule(self, text: str, rule: AphroditeStyleRule) -> str:
        if rule.pattern_type == "lexicon_alias":
            expr = rule.preferred_expression
            if " => " in expr:
                old, new = expr.split(" => ", 1)
            else:
                old, new = rule.source_phrase, expr
            if not old:
                return text
            return text.replace(old, new)
        if rule.pattern_type == "phrasing_template":
            fragment = rule.source_phrase
            if fragment and fragment in text:
                return text.replace(fragment, rule.preferred_expression)
            return text
        if rule.pattern_type == "analogy_anchor":
            return f"{text} (Think: {rule.preferred_expression})"
        # tone_weight stays deterministic: no outside model is called.
        return text

    def _verify_invariant(self, original: dict[str, Any], display: str) -> None:
        for entity in original.get("entities") or []:
            if str(entity) not in display:
                raise InvariantViolation(f"Entity '{entity}' missing from display after style rewrite")
        for num in original.get("numbers") or []:
            token = str(num)
            formatted = f"{num:.2f}" if isinstance(num, float) else token
            if token not in display and formatted not in display:
                raise InvariantViolation(f"Number {num} missing from display after style rewrite")
        for edge in original.get("edges") or []:
            if not isinstance(edge, (list, tuple)) or len(edge) < 3:
                raise InvariantViolation("Edge payload is malformed")
            src, rel, dst = edge[0], edge[1], edge[2]
            if not (str(src) in display and str(dst) in display):
                raise InvariantViolation(f"Edge ({src} --{rel}--> {dst}) broken by style rewrite")
        gate = original.get("gate_status")
        if gate in {"VERIFIED", "CONFLICT", "ABSTAINED"} and str(gate) not in display and original.get("raw_text") and str(gate) in str(original.get("raw_text")):
            raise InvariantViolation(f"Gate status {gate} missing from display after style rewrite")
        if gate == "ABSTAINED" and not str(display).strip():
            raise InvariantViolation("ABSTAINED gate produced empty display")
        checkpoint = original.get("checkpoint_hash")
        if checkpoint and str(checkpoint) in str(original.get("raw_text") or "") and str(checkpoint) not in display:
            raise InvariantViolation("checkpoint_hash missing from display after style rewrite")
        for token in original.get("invariant_tokens") or []:
            if str(token) not in display:
                raise InvariantViolation(f"Invariant token '{token}' missing from display after style rewrite")
