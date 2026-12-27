"""tools/qa/grid_proof.py: a straight file passes, a drifting, late or half-beat-off one does not (synthetic beats)."""
import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("grid_proof", Path(__file__).parents[1] / "tools/qa/grid_proof.py")
gp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gp)
RNG = np.random.default_rng(1)
STRAIGHT = 0.01 + np.arange(400) * 60 / 105


def heard(t):
    return np.round((t + RNG.normal(0, .004, len(t))) / .02) * .02      # the tracker's 20 ms steps


def test_a_straight_grid_passes_at_any_tempo():
    for bpm in (88, 103, 105, 130):
        t = 0.01 + np.arange(400) * 60 / bpm
        m = gp.against_grid(heard(t), heard(t[::4]), bpm, 0.01)
        assert m["ok"] and m["bars_on_1"] == 1
        assert gp.best_grid(heard(t))[0] == bpm


def test_faults_are_caught():
    drift = STRAIGHT + np.linspace(0, .04, 400)
    step = STRAIGHT + np.where(np.arange(400) > 32, .03, 0)
    for bad in (drift, step, STRAIGHT + .03, STRAIGHT + 30 / 105):
        assert not gp.against_grid(heard(bad), heard(bad[::4]), 105, 0.01)["ok"]


def test_a_bar_that_starts_elsewhere_is_named():
    m = gp.against_grid(STRAIGHT, np.r_[STRAIGHT[::4], STRAIGHT[42]], 105, 0.01)
    assert m["ok"] and m["wrong_bars"] == [(11, 3)]
