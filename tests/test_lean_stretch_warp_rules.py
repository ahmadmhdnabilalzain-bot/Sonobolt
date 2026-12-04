"""Stretch: the warp-map validator and the 2-frame copy-as-native rule (synthetic data, no stretcher needed)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import stretch
from djai.lean.stretch import COPY_TOL, check_warp, warp

RATE = 44100


@pytest.mark.parametrize("bounds,lens,n_src,bar", [
    ([0, 100, 100, 300], [100, 100, 100], None, 1),            # zero-length source bar
    ([0, 100, 90, 300], [100, 100, 100], None, 1),             # bounds go backwards
    ([0, 100, 200, 300], [100, 0, 100], None, 1),              # zero output length
    ([0, 100, 200, 300], [100, 100, -5], None, 2),
    ([0, 100, 200, 300], [100, 100, 100], 250, 2),             # past the source end
    ([-5, 100, 200], [100, 100], None, 0),
])
def test_check_warp_names_the_first_bad_bar(bounds, lens, n_src, bar):
    with pytest.raises(ValueError, match=rf"bar {bar}\b"):
        check_warp(bounds, lens, n_src)


def test_check_warp_rejects_length_mismatch_and_accepts_good_maps():
    with pytest.raises(ValueError):
        check_warp([0, 10, 20], [10], None)
    check_warp([0, 100, 200, 300], [100, 90, 110], 300)


def test_warp_calls_the_validator_before_touching_audio():
    x = np.zeros((1000, 2), np.float32)
    with pytest.raises(ValueError, match="bar 1"):
        warp(x, [0, 500, 400], [500, 500], RATE)


def test_bars_within_two_frames_are_copied_without_any_stretcher(monkeypatch):
    rng = np.random.default_rng(1)
    n = 4000
    src = rng.standard_normal((n * 3 + 10, 2)).astype(np.float32) * 0.1
    calls = []
    monkeypatch.setattr(stretch, "varispeed", lambda *a, **k: calls.append("soxr") or a[0])
    monkeypatch.setattr(stretch, "rubberband", lambda *a, **k: calls.append("rb") or a[0])
    for d in (-2, -1, 1, 2):
        bounds = [0, n, 2 * n, 3 * n]
        lens = [n + d, n, n - d]
        y = stretch.warp(src, bounds, lens, RATE)
        assert len(y) == sum(lens)
        # each bar is bit-identical to the source slice where the run starts (frame 0 on; drift never beyond COPY_TOL)
        assert np.array_equal(y[:n], src[:n])
    assert calls == []


def test_a_run_of_off_by_one_bars_cannot_drift_more_than_the_tolerance(monkeypatch):
    n = 1000
    src = np.random.default_rng(2).standard_normal((n * 12 + 50, 2)).astype(np.float32)
    monkeypatch.setattr(stretch, "varispeed", lambda *a, **k: (_ for _ in ()).throw(AssertionError("stretched")))
    monkeypatch.setattr(stretch, "rubberband", lambda *a, **k: (_ for _ in ()).throw(AssertionError("stretched")))
    lens = [n + 1] * 12                                # each bar 1 frame long: 12 frames of drift if joined into one copy
    bounds = [i * n for i in range(13)]
    y = stretch.warp(src, bounds, lens, RATE)
    assert len(y) == sum(lens)
    # bar 11 sits at output 11*(n+1) for source 11*n: copy runs are cut so the read-ahead stays within COPY_TOL (a joined copy: 11)
    k = 11
    seg = y[k * (n + 1) + 50:k * (n + 1) + 400]
    offs = [d for d in range(0, 13) if np.array_equal(seg, src[k * n + 50 + d:k * n + 400 + d])]
    assert offs and offs[0] <= COPY_TOL, offs


def test_three_frames_off_still_stretches(monkeypatch):
    calls = []
    real = stretch.varispeed
    monkeypatch.setattr(stretch, "varispeed", lambda *a, **k: calls.append(1) or real(*a, **k))
    n = 20000
    src = np.random.default_rng(1).standard_normal((n * 2, 2)).astype(np.float32) * 0.1
    y = stretch.warp(src, [0, n, 2 * n], [n + 3, n], RATE)
    assert len(y) == 2 * n + 3
    assert calls, "a +3 frame bar should go through the resampler"


# ---- keyframe single pass ------------------------------------------------------------------------------------
