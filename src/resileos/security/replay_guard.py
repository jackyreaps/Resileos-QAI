"""Bounded monotonic / sliding-window replay guard.

Each identity keeps a high-water sequence, a window of recently accepted
sequences, and the matching nonces. Entries that fall behind the window
are evicted, and the number of tracked identities is capped so memory
cannot grow without bound.
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass, field


class ReplayError(ValueError):
    """Raised when a nonce or sequence is replayed or outside the window."""


@dataclass
class _IdentityWindow:
    high: int = -1
    accepted: dict[int, bytes] = field(default_factory=dict)
    nonces: set[bytes] = field(default_factory=set)


class ReplayGuard:
    """Reject replayed nonces and sequences inside a sliding window."""

    def __init__(
        self,
        *,
        window: int = 1024,
        max_identities: int = 4096,
    ) -> None:
        if window <= 0:
            raise ValueError("window must be > 0")
        if max_identities <= 0:
            raise ValueError("max_identities must be > 0")
        self.window = int(window)
        self.max_identities = int(max_identities)
        self._lock = threading.Lock()
        self._identities: OrderedDict[str, _IdentityWindow] = OrderedDict()

    def __len__(self) -> int:
        with self._lock:
            return sum(len(item.accepted) for item in self._identities.values())

    def identity_count(self) -> int:
        with self._lock:
            return len(self._identities)

    def reset(self) -> None:
        with self._lock:
            self._identities.clear()

    def check(
        self,
        nonce: bytes,
        sequence: int,
        *,
        identity: str = "",
    ) -> None:
        """Accept ``nonce``/``sequence`` or raise ``ReplayError``."""
        if not self.accept(nonce, sequence, identity=identity):
            raise ReplayError("replayed or stale nonce/sequence")

    def accept(
        self,
        nonce: bytes,
        sequence: int,
        *,
        identity: str = "",
    ) -> bool:
        """Return True and remember the pair when it is fresh."""
        raw_nonce = bytes(nonce)
        if not raw_nonce:
            return False
        seq = int(sequence)
        if seq < 0:
            return False
        slot = str(identity or "")
        with self._lock:
            state = self._identities.get(slot)
            if state is None:
                self._evict_identities_locked()
                state = _IdentityWindow()
                self._identities[slot] = state
            else:
                self._identities.move_to_end(slot)

            if raw_nonce in state.nonces or seq in state.accepted:
                return False
            if state.high >= 0 and seq <= state.high - self.window:
                return False

            state.accepted[seq] = raw_nonce
            state.nonces.add(raw_nonce)
            if seq > state.high:
                state.high = seq
            self._evict_window_locked(state)
            return True

    def _evict_window_locked(self, state: _IdentityWindow) -> None:
        floor = state.high - self.window + 1
        stale = [seq for seq in state.accepted if seq < floor]
        for seq in stale:
            nonce = state.accepted.pop(seq)
            state.nonces.discard(nonce)
        overflow = len(state.accepted) - self.window
        if overflow > 0:
            for seq in sorted(state.accepted)[:overflow]:
                nonce = state.accepted.pop(seq)
                state.nonces.discard(nonce)

    def _evict_identities_locked(self) -> None:
        while len(self._identities) >= self.max_identities:
            self._identities.popitem(last=False)


_DEFAULT_GUARD = ReplayGuard()


def default_guard() -> ReplayGuard:
    return _DEFAULT_GUARD


__all__ = [
    "ReplayError",
    "ReplayGuard",
    "default_guard",
]
