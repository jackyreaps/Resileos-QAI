"""Bounded sliding-window replay rejection and eviction."""
from __future__ import annotations

import pytest

from resileos.security.replay_guard import ReplayError, ReplayGuard


def test_fresh_sequences_are_accepted_and_replays_are_rejected():
    guard = ReplayGuard(window=8, max_identities=4)
    assert guard.accept(b"n1", 1, identity="k") is True
    assert guard.accept(b"n2", 2, identity="k") is True
    assert guard.accept(b"n1", 3, identity="k") is False
    assert guard.accept(b"n3", 2, identity="k") is False
    with pytest.raises(ReplayError):
        guard.check(b"n1", 1, identity="k")
    guard.check(b"n4", 4, identity="k")
    assert guard.accept(b"other", 1, identity="other") is True


def test_window_evicts_old_sequences_without_unbounded_growth():
    guard = ReplayGuard(window=4, max_identities=2)
    for seq in range(1, 5):
        assert guard.accept(f"n{seq}".encode(), seq, identity="acct") is True
    assert len(guard) == 4
    assert guard.accept(b"n5", 5, identity="acct") is True
    assert len(guard) <= 4
    # Sequence 1 is now behind the window, so it is stale even with a new nonce.
    assert guard.accept(b"fresh-old", 1, identity="acct") is False
    # A sequence still inside the window stays rejected as a replay.
    assert guard.accept(b"n5-again", 5, identity="acct") is False
    # After eviction, the old nonce is no longer retained.
    assert guard.accept(b"n1", 6, identity="acct") is True
    assert len(guard) <= 4


def test_identity_cap_evicts_oldest_slot():
    guard = ReplayGuard(window=8, max_identities=2)
    assert guard.accept(b"a", 1, identity="one") is True
    assert guard.accept(b"b", 1, identity="two") is True
    assert guard.identity_count() == 2
    assert guard.accept(b"c", 1, identity="three") is True
    assert guard.identity_count() == 2
    # The oldest identity was dropped, so its first nonce can be reused.
    assert guard.accept(b"a", 1, identity="one") is True
    assert guard.identity_count() == 2
    assert len(guard) <= 4


def test_rejects_empty_nonce_and_negative_sequence():
    guard = ReplayGuard(window=4)
    assert guard.accept(b"", 1) is False
    assert guard.accept(b"n", -1) is False
