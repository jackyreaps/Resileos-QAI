"""Chiron Academy: sandboxed spectral trials and signed graduation badges."""

from resileos.chiron.curriculum import TRIALS, get_trial, list_trials
from resileos.chiron.evaluator import TRIAL_STEP_MULTIPLIER, ChironTrialEngine, default_engine
from resileos.chiron.guild_curriculum import GUILD_TRACKS, get_guild_track, list_guild_tracks
from resileos.chiron.guild_engine import GUILD_STEP_MULTIPLIER, ChironGuildEngine, default_guild_engine
from resileos.chiron.schemas import ChironTrialSpec, TrialProgressRecord

__all__ = [
    "GUILD_STEP_MULTIPLIER",
    "GUILD_TRACKS",
    "TRIALS",
    "TRIAL_STEP_MULTIPLIER",
    "ChironGuildEngine",
    "ChironTrialEngine",
    "ChironTrialSpec",
    "TrialProgressRecord",
    "default_engine",
    "default_guild_engine",
    "get_guild_track",
    "get_trial",
    "list_guild_tracks",
    "list_trials",
]
