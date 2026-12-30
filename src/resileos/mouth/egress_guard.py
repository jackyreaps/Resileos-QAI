"""Truth-preserving Mouth egress guard."""
from __future__ import annotations

from typing import Any, Callable

from resileos.dream.mouth_router import InvariantViolation, MouthRouter
from resileos.dream.schemas import AphroditeStyleRule


def render_with_aphrodite_guard(
    titanos_payload: dict[str, Any],
    active_style_rules: list[AphroditeStyleRule],
    synthesizer_fn: Callable[[str, list[AphroditeStyleRule]], str] | None = None,
) -> str:
    """Apply approved style rules, then fail closed if facts would change.

    ``MouthRouter.render`` raises ``InvariantViolation`` when a rewrite
    drops an entity, number, edge, gate, or checkpoint token. Callers
    that need a string still receive the unstyled Titanos text.
    """
    raw_text = str(titanos_payload.get("base_text") or titanos_payload.get("raw_text") or "")
    approved = [rule for rule in active_style_rules if rule.attestation == "LEARNED_STRUCTURAL"]
    payload = {
        "type": titanos_payload.get("type") or "explanation",
        "entities": list(titanos_payload.get("entities") or []),
        "numbers": list(titanos_payload.get("numbers") or []),
        "edges": list(titanos_payload.get("edges") or []),
        "raw_text": raw_text,
        "gate_status": titanos_payload.get("gate_status"),
        "checkpoint_hash": titanos_payload.get("checkpoint_hash"),
        "invariant_tokens": list(titanos_payload.get("invariant_tokens") or []),
        "domain": titanos_payload.get("domain"),
    }
    router = MouthRouter()
    if synthesizer_fn is not None:
        styled = synthesizer_fn(raw_text, approved)
        try:
            router._verify_invariant(payload, styled)
        except InvariantViolation:
            return raw_text
        return styled
    try:
        rendered = router.render(payload, approved)
    except InvariantViolation:
        return raw_text
    return str(rendered.get("display_text") or raw_text)
