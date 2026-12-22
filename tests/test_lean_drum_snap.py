"""The drum snap puts the grid on the START of the drum hits, not on the peak of the onset envelope (which lags it)."""
import numpy as np
import pytest

from djai.lean import analyze as A
from djai.lean import upgrade as U
from djai.lean.grid import Grid

pytest.importorskip("librosa")

RATE = 44100
PERIOD = 0.5
FIRST = 1.0


def drums(noise: float, seconds: float = 40.0) -> tuple[np.ndarray, np.ndarray]:
    """Stereo noise bursts (2 ms attack) every beat over a noise floor, and their exact start times."""
    rng = np.random.default_rng(3)
    x = noise * rng.standard_normal(int(seconds * RATE))
    t = np.arange(int(0.2 * RATE)) / RATE
    hit = rng.standard_normal(len(t)) * np.exp(-t / 0.05) * np.minimum(1.0, t / 0.002)
    starts = np.arange(FIRST, seconds - 1.0, PERIOD)
    for s in starts:
        i = int(round(s * RATE))
        x[i:i + len(hit)] += hit
    return np.stack((x, x), axis=1).astype(np.float32), starts


def grid_at(beats: np.ndarray) -> Grid:
    return Grid(beats=beats.copy(), beats_per_bar=4, bpm=60.0 / PERIOD, regular=True, bar_beat_index=0, drift_s=0.0, duration=40.0)


@pytest.mark.parametrize("noise", [0.0, 0.01, 0.05])
@pytest.mark.parametrize("early_s", [-0.020, 0.030])
def test_snap_lands_on_the_hit_start_at_any_noise_floor(noise, early_s):
    x, starts = drums(noise)
    grid, info = U.snap_offset(grid_at(starts - early_s), x, RATE)
    assert info["applied"]
    assert abs(np.median(grid.beats[:len(starts)] - starts)) < 0.003


def test_first_pass_snap_is_the_same_rule():
    x, starts = drums(0.01)
    first, a = A.snap_grid_to_drums(grid_at(starts - 0.02), x, RATE)
    second, b = U.snap_offset(grid_at(starts - 0.02), x, RATE)
    np.testing.assert_array_equal(first.beats, second.beats)
    assert a["offset_ms"] == b["offset_ms"] and "half_bar_phase" in a


def test_silent_drums_move_nothing():
    x = np.zeros((40 * RATE, 2), np.float32)
    beats = np.arange(1.0, 39.0, PERIOD)
    grid, info = U.snap_offset(grid_at(beats), x, RATE)
    assert info["applied"] is False
    np.testing.assert_array_equal(grid.beats, beats)
