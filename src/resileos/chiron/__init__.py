"""Chiron Academy: sandboxed spectral trials and signed graduation badges."""

from resileos.chiron.curriculum import TRIALS, get_trial, list_trials
from resileos.chiron.evaluator import TRIAL_STEP_MULTIPLIER, ChironTrialEngine, default_engine
from resileos.chiron.schemas import ChironTrialSpec, TrialProgressRecord

__all__ = [
    "TRIALS",
    "TRIAL_STEP_MULTIPLIER",
    "ChironTrialEngine",
    "ChironTrialSpec",
    "TrialProgressRecord",
    "default_engine",
    "get_trial",
    "list_trials",
]
