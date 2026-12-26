"""Golden Spiral rotation helpers used by packets and future .rslz snapshots."""
from __future__ import annotations

import math

import pytest

from resileos.security.golden_rotation import (
    PHI,
    account_hash,
    golden_angle,
    golden_fraction,
    golden_spiral_index,
    golden_spiral_point,
    key_id,
    prev_checkpoint_hash,
    rotate_key,
)


def test_phi_is_the_golden_ratio():
    assert PHI == pytest.approx((1.0 + math.sqrt(5.0)) / 2.0)


def test_key_id_account_hash_and_checkpoint_hash_are_stable_and_distinct():
    assert key_id("alpha") == key_id("alpha")
    assert key_id("alpha") != key_id("beta")
    assert key_id("alpha", epoch=0) != key_id("alpha", epoch=1)
    assert account_hash("acct-1") == account_hash(b"acct-1")
    assert account_hash("acct-1") != account_hash("acct-2")
    assert prev_checkpoint_hash(b"ckpt") == prev_checkpoint_hash("ckpt")
    assert prev_checkpoint_hash(b"ckpt") != prev_checkpoint_hash(b"ckpt-2")
    assert len(key_id("alpha")) == 64
    assert len(account_hash("acct-1")) == 64
    assert len(prev_checkpoint_hash(b"ckpt")) == 64
    assert key_id("same") != account_hash("same")
    assert account_hash("same") != prev_checkpoint_hash("same")


def test_golden_spiral_sequence_is_deterministic_and_spreads():
    fractions = [golden_fraction(step) for step in range(16)]
    assert fractions == [golden_fraction(step) for step in range(16)]
    assert len(set(round(value, 12) for value in fractions)) == 16
    assert golden_angle(1) == pytest.approx(2.0 * math.pi * golden_fraction(1))
    indexes = [golden_spiral_index(step, 32) for step in range(32)]
    assert all(0 <= index < 32 for index in indexes)
    assert len(set(indexes[:8])) > 1
    x, y = golden_spiral_point(7)
    assert math.isfinite(x) and math.isfinite(y)
    assert golden_spiral_point(7) == golden_spiral_point(7)


def test_rotate_key_is_deterministic_and_changes_with_epoch_and_context():
    root = b"root-secret-material"
    kid = key_id(root)
    acct = account_hash("acct-9")
    prev = prev_checkpoint_hash(b"genesis")
    first = rotate_key(root, step=0, key_id=kid, account_hash=acct, prev_checkpoint_hash=prev)
    again = rotate_key(root, step=0, key_id=kid, account_hash=acct, prev_checkpoint_hash=prev)
    nxt = rotate_key(root, step=1, key_id=kid, account_hash=acct, prev_checkpoint_hash=prev)
    other_acct = rotate_key(
        root,
        step=0,
        key_id=kid,
        account_hash=account_hash("acct-other"),
        prev_checkpoint_hash=prev,
    )
    assert first == again
    assert first != nxt
    assert first != other_acct
    assert len(first) == 32
    assert rotate_key(root, step=3, key_id=kid, length=16) != first[:16]


def test_rotate_key_rejects_bad_inputs():
    with pytest.raises(ValueError):
        rotate_key(b"", step=0, key_id="x")
    with pytest.raises(ValueError):
        rotate_key(b"root", step=-1, key_id="x")
    with pytest.raises(ValueError):
        golden_fraction(-1)
    with pytest.raises(ValueError):
        golden_spiral_index(1, 0)
