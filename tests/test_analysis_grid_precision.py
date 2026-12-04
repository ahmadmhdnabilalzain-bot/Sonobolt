"""Study openprolink checks on the grid and the stored tempo map: rounded-BPM drift over 1000 beats, and a tempo
map whose beat position is continuous across each change and round-trips time -> beat -> time within 1 microsecond.
Synthetic beats with known truth."""
from __future__ import annotations

import numpy as np

from djai.lean.analysis import tempo_map as T
from test_analysis_beat_grid import _clicks, _decide

N_BEATS = 1000


def _truth(bpm, n=N_BEATS, t0=0.5):
    return t0 + np.arange(n) * 60.0 / bpm


def test_a_bpm_rounded_to_two_decimals_drifts_past_one_millisecond():
    """Report, not a defect: why the grid stores three decimals. 128.0049 BPM rebuilt from 128.00 drifts about 9 ms
    over 1000 beats (arithmetic: 468 s x 0.0049 / 128 = 18 ms from the first beat, about half that after the
    best constant offset)."""
    true = 128.0049
    t = _truth(true)
    rebuilt = t[0] + np.arange(N_BEATS) * 60.0 / round(true, 2)
    drift = rebuilt - t
    drift -= drift.mean()                                       # the best constant offset, as the stability table does
    assert np.abs(drift).max() * 1000 > 5.0


def test_our_locked_grid_accumulates_at_most_the_three_decimal_rounding_error():
    """Finding, not a pass: the static lock stores the BPM to 3 decimals and builds the grid from that stored
    value, so it does accumulate the rounding. From the first beat the error grows linearly to at most
    ``0.0005 / bpm * duration`` (1.8 ms over 1000 beats at 128 BPM) plus noise; measured 1.46 ms at 128.0004.
    So "under 1 ms over 1000 beats" holds only when the stored tempo is within 0.00027 BPM of the fitted one
    (four decimals would guarantee it); the study's 1 ms is not met in the worst case. We assert the bound
    that does hold, and that two decimals would be far worse (previous test)."""
    worst = 0.0
    for true in (128.0004, 128.0049, 127.9966, 127.5, 121.0003):
        dur = N_BEATS * 60 / true + 1.0
        g, dec = _decide(_clicks(lambda k: true, dur=dur, jitter_ms=1.0, seed=1), dur=dur)
        assert dec["mode"] == "static", true
        n = min(len(g.beats), N_BEATS)
        err = np.abs(g.beats[:n] - (g.beats[0] + np.arange(n) * 60.0 / true)) * 1000
        bound = (n - 1) * (60 / true) * (0.0005 / true) * 1000 + 0.3          # rounding drift + fit noise, ms
        assert err.max() < bound, (true, err.max(), bound)
        assert g.bpm == round(g.bpm, 3)
        worst = max(worst, float(err.max()))
    assert worst < 2.0, worst


def _beat_of_time(rec: np.ndarray, t):
    return np.interp(t, rec, np.arange(len(rec)))


def _time_of_beat(rec: np.ndarray, b):
    return np.interp(b, np.arange(len(rec)), rec)


def _piecewise_beats():
    """120 -> 132 BPM step at beat 64 and a ramp 132 -> 100 after it."""
    t = [0.5]
    for k in range(255):
        bpm = 120.0 if k < 63 else (132.0 if k < 100 else 132.0 - 32.0 * (k - 100) / 155)
        t.append(t[-1] + 60.0 / bpm)
    return np.array(t)


def test_tempo_map_beat_position_is_continuous_across_each_change():
    beats = _piecewise_beats()
    pieces = T.segments(beats, eps_ms=2.0)
    assert len(pieces) >= 3
    rec = T.reconstruct_rounded(pieces)
    assert np.all(np.diff(rec) > 0)                                           # no overlap or backward step at a junction
    grid = np.arange(rec[0], rec[-1], 0.001)
    b = _beat_of_time(rec, grid)
    steps = np.diff(b)
    per_ms = 0.001 / np.diff(rec).min()
    assert steps.min() >= 0 and steps.max() <= per_ms + 1e-9                  # never jumps: at most the fastest local rate
    for p, q in zip(pieces, pieces[1:]):                                      # the junction interval is one ordinary beat
        gap = q["start_s"] - (p["start_s"] + (p["n_beats"] - 1) * p["period_s"])
        assert 0.7 * min(p["period_s"], q["period_s"]) < gap < 1.3 * max(p["period_s"], q["period_s"])


def test_tempo_map_time_beat_time_round_trip_within_a_microsecond():
    beats = _piecewise_beats()
    rec = T.reconstruct_rounded(T.segments(beats, eps_ms=2.0))
    t = np.linspace(rec[0], rec[-1], 5000)
    assert np.abs(_time_of_beat(rec, _beat_of_time(rec, t)) - t).max() < 1e-6
    b = np.linspace(0, len(rec) - 1, 5000)
    assert np.abs(_beat_of_time(rec, _time_of_beat(rec, b)) - b).max() < 1e-6
