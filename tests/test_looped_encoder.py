"""Tests for the looped residual encoder."""
import numpy as np

from resileos.ui.looped_encoder import looped_pass, residual_block, l2_normalize


def test_k_clamped():
    x = np.ones(8)
    assert looped_pass(x, k=0)["k"] == 1
    assert looped_pass(x, k=9)["k"] == 4


def test_deeper_changes_state():
    x = np.linspace(-1, 1, 16)
    one = looped_pass(x, k=1)["state"]
    two = looped_pass(x, k=2)["state"]
    four = looped_pass(x, k=4)["state"]
    assert not np.allclose(one, two)
    assert not np.allclose(two, four)


def test_shared_block_no_new_params():
    x = np.random.randn(32)
    a = residual_block(x)
    b = residual_block(x)
    assert np.allclose(a, b)


def test_l2_unit():
    v = l2_normalize(np.array([3.0, 4.0]))
    assert abs(np.linalg.norm(v) - 1.0) < 1e-9
