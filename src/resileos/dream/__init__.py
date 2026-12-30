"""Dream expression consolidation.

Verbal ``style:``, visual ``visual:``, video ``video:``, and voice
``voice:`` recipes stay in isolated namespaces. Consolidation reads
Titanos through a read-only view and never writes core facts or scars.
"""

from resileos.dream.expression_consolidator import DreamExpressionConsolidator
from resileos.dream.schemas import (
    AphroditeStyleRule,
    DreamEvolutionDiff,
    StudioVisualRecipe,
    VideoRecipe,
    VoiceRecipe,
    resolve_tier,
)

__all__ = [
    "AphroditeStyleRule",
    "DreamEvolutionDiff",
    "DreamExpressionConsolidator",
    "StudioVisualRecipe",
    "VideoRecipe",
    "VoiceRecipe",
    "resolve_tier",
]
