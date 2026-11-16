"""Grid lock: a re-timed layer lands on the reference bars, and a hopeless one is refused. Synthetic click tracks only."""
from __future__ import annotations

import shutil

import numpy as np
import pytest

from djai.lean.generative import gridlock as gl

RATE = 44100
needs_rubberband = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def clicks(times, seconds: float, accent_every: int = 1) -> np.ndarray:
    """A burst of 5 ms noise at each time (stereo float)."""
    x = np.zeros((int(seconds * RATE), 2), np.float32)
    rng = np.random.default_rng(1)
    for t in times:
        a = int(t * RATE)
        n = min(int(0.005 * RATE), len(x) - a)
        if n > 0:
            x[a:a + n] = (rng.uniform(0.5, 1.0, (n, 1)) * np.exp(-np.arange(n) / (0.001 * RATE))[:, None]).astype(np.float32)
    return x


def click_times(x: np.ndarray) -> np.ndarray:
    env = np.abs(x).max(axis=1)
    above = np.flatnonzero(env > 0.3)
    if not len(above):
        return np.zeros(0)
    starts = above[np.r_[True, np.diff(above) > int(0.05 * RATE)]]
    return starts / RATE


def bars(bpm: float, n: int, offset: float = 0.0) -> np.ndarray:
    return offset + np.arange(n) * 4 * 60.0 / bpm


def test_plan_matches_each_downbeat_to_the_nearest_reference():
    ref = bars(120, 16)
    gen = bars(121, 16, offset=0.12)
    p = gl.plan(gen, ref)
    assert p.ok and len(p.pairs) == 16 and p.matched_share == 1.0
    assert all(abs(a - b) < 0.45 for a, b in p.pairs)
    assert 0.95 < p.min_ratio <= p.max_ratio < 1.05


def test_two_generated_beats_for_one_reference_beat_keeps_the_nearer():
    ref = np.array([0.0, 2.0, 4.0, 6.0])
    gen = np.array([0.0, 1.95, 2.1, 4.0, 6.0])
    p = gl.plan(gen, ref, tol_s=0.5)
    assert (1.95, 2.0) in p.pairs and (2.1, 2.0) not in p.pairs
    assert p.matched_share == 4 / 5


def test_a_stray_generated_beat_is_dropped_not_pinned():
    ref = bars(120, 12)
    gen = bars(120, 12).copy()
    gen[5] += 0.9                                       # a wrong beat, 0.9 s off: past the 0.5 s tolerance
    p = gl.plan(gen, ref)
    assert len(p.pairs) == 11 and gen[5] not in [a for a, _ in p.pairs]
    assert p.ok


def test_hopeless_input_is_refused_with_reasons():
    ref = bars(120, 12)
    far = bars(120, 12, offset=1.0)                     # every beat half a bar from any reference: nothing matches
    p = gl.plan(far, ref, tol_s=0.2)
    assert not p.ok and "fewer than two" in " ".join(p.reasons)
    fast = gl.plan(bars(150, 12), bars(120, 12), tol_s=5.0, max_ratio=1.05)
    assert not fast.ok and any("limit" in r for r in fast.reasons)
    assert not gl.plan([1.0], [1.0, 3.0]).ok
    with pytest.raises(ValueError):
        gl.plan([2.0, 1.0], [0.0, 2.0])
    with pytest.raises(ValueError, match="two anchor"):
        gl.lock(np.zeros((100, 2), np.float32), RATE, gl.plan([1.0], [1.0, 3.0]))


def test_lock_lands_clicks_on_the_reference_within_a_few_milliseconds():
    ref = bars(120, 12)                                 # 2.0 s bars
    gen_t = bars(121, 12, offset=0.12)                  # a hair fast and late; ratios stay within the resampling range
    x = clicks(gen_t, gen_t[-1] + 2.0)
    p = gl.plan(gen_t, ref)
    y = gl.lock(x, RATE, p)
    got = click_times(y)
    assert len(got) == 12
    err = gl.alignment_error_ms(got, ref)
    assert err["max_ms"] < 8, err
    before = gl.alignment_error_ms(gen_t, ref)
    assert before["max_ms"] > 100                       # the lock really moved something


def test_lock_with_a_late_start_and_an_early_start():
    ref = bars(120, 8, offset=1.0)
    late = bars(120, 8, offset=0.7)                     # source starts early: its head is cut
    early = bars(120, 8, offset=1.3)                    # source starts late: silence is put in front
    for gen_t in (late, early):
        y = gl.lock(clicks(gen_t, gen_t[-1] + 2.0), RATE, gl.plan(gen_t, ref))
        assert gl.alignment_error_ms(click_times(y), ref)["max_ms"] < 4


@needs_rubberband
def test_lock_through_rubber_band_for_a_bigger_stretch():
    ref = bars(120, 10)
    gen_t = bars(126, 10, offset=0.1)                   # 5 % faster: past the resampling range, so pitch-keeping stretch runs
    p = gl.plan(gen_t, ref, tol_s=1.0)
    assert p.ok and p.min_ratio < 0.98
    y = gl.lock(clicks(gen_t, gen_t[-1] + 2.0), RATE, p)
    err = gl.alignment_error_ms(click_times(y), ref)
    assert err["max_ms"] < 25, err                      # transients smear a little in the phase vocoder


def test_alignment_error_empty_and_exact():
    assert gl.alignment_error_ms([], [1.0])["max_ms"] is None
    e = gl.alignment_error_ms([1.0, 3.001], [1.0, 3.0])
    assert e["max_ms"] == pytest.approx(1.0, abs=0.01) and e["median_ms"] == pytest.approx(0.5, abs=0.01)
