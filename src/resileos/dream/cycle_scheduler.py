"""Idle and manual triggers for dream-expression consolidation."""
from __future__ import annotations

import time
from typing import Any


class DreamCycleScheduler:
    def __init__(
        self,
        consolidator: Any,
        rslz_store: Any,
        idle_threshold_min: int = 15,
        min_turns: int = 5,
    ):
        self._consolidator = consolidator
        self._store = rslz_store
        self._idle_threshold = idle_threshold_min * 60
        self._min_turns = min_turns
        self._last_turn_time: dict[str, float] = {}
        self._turns_since_last_dream: dict[str, int] = {}

    def on_user_turn(self, hub_id: str) -> None:
        self._last_turn_time[hub_id] = time.time()
        self._turns_since_last_dream[hub_id] = self._turns_since_last_dream.get(hub_id, 0) + 1

    def turns_since_last_dream(self, hub_id: str) -> int:
        return int(self._turns_since_last_dream.get(hub_id, 0))

    def check_idle_trigger(self, hub_id: str) -> bool:
        last = self._last_turn_time.get(hub_id, 0.0)
        idle_for = time.time() - last
        turns = self._turns_since_last_dream.get(hub_id, 0)
        return idle_for > self._idle_threshold and turns >= self._min_turns

    def run_if_ready(self, hub_id: str) -> Any:
        if not self.check_idle_trigger(hub_id):
            return None
        diff = self._consolidator.run_dream_cycle(hub_id)
        self._turns_since_last_dream[hub_id] = 0
        return diff

    def run_manual(self, hub_id: str) -> Any:
        self._turns_since_last_dream[hub_id] = 0
        return self._consolidator.run_dream_cycle(hub_id)
