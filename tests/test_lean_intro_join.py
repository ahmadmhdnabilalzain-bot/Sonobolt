"""``lean/intro_join.py``: the approved intro stays, the mended rest follows, and a misfit is refused."""

from __future__ import annotations

import numpy as np
import pytest

from djai.lean import intro_join

RATE, BPM = 8000, 120.0
AT = int(round((0.5 + 8 * 2.0) * RATE))      # bar 9


def files():
    rng = np.random.default_rng(0)
    old = (0.2 * rng.standard_normal((30 * RATE, 2))).astype(np.float32)
    new = old + (0.002 * rng.standard_normal(old.shape)).astype(np.float32)
    new[AT + RATE :] *= -1.0                  # what was mended
    return old, new


def test_the_intro_is_the_approved_one_sample_for_sample_and_the_rest_is_the_mended():
    old, new = files()
    out, found = intro_join.join(old, new, RATE, BPM, 0.5, 0.5)
    assert found["join_sample"] == AT and found["lag_samples"] == 0 and found["residual_db"] < -26
    assert np.array_equal(out[:AT], old[:AT])
    assert np.array_equal(out[AT + int(0.005 * RATE) :], new[AT + int(0.005 * RATE) : len(out)])


@pytest.mark.parametrize("spoil, words", [
    (lambda new: np.roll(new, 30, axis=0), "differ at the join"),        # moved in time
    (lambda new: new * 0.8, "differ at the join"),                       # another level
])
def test_files_that_do_not_fit_are_refused(spoil, words):
    old, new = files()
    with pytest.raises(ValueError, match=words):
        intro_join.join(old, spoil(new), RATE, BPM, 0.5, 0.5)


def test_a_moved_first_bar_is_said_not_joined():
    old, new = files()
    with pytest.raises(ValueError, match="bar 1 moved"):
        intro_join.join(old, new, RATE, BPM, 0.5, 0.52)
