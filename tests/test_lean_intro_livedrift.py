"""Intros v2 (DJAI-406: a refusal is a defect): a song whose 8-bar entry window is not one straight grid (live playing,
`live_drift`) still gets an intro. Steady in a short local window -> plan normally; drifting even there -> plan on the
song's own measured bar starts (`bar_starts_s`). Synthetic downbeats, numbers only. Engineering fixtures: they say the
rule does what the code says, not that real songs 09/18/20 sound right."""
from __future__ import annotations

import numpy as np

from djai.lean import intro_anchor as A

DUR = 200.0


def _plan(bar_list, *, b0=0.1):
    db = b0 + np.concatenate([[0.0], np.cumsum(bar_list)])
    db = db[db < DUR - 3]
    n_levels = len(db) + 5
    return A.plan_from_measurements(
        first_audible=0.1, downbeats=db, attack_all=db.copy(), duration_s=DUR,
        bars=lambda b0_, bs: (np.full(n_levels, -20.0), None, None),
        dj_info=lambda x, bg, bs: {"has_dj_intro": False}, family="pop", margin=0.5, fold_tempo=False), db


def test_steady_in_the_short_local_window_plans_and_flags_info_only():
    """Three steady bars at 2.0 s, then bars that alternate 1.7 s / 2.3 s (median 2.0): the 8-bar window is not a line, the
    entry is. On main: refused, live_drift."""
    bars = [2.0] * 3 + [1.7, 2.3] * 40
    p, _ = _plan(bars)
    assert p["status"] == "ok", p
    assert "live_drift_local_ok" in p["flags"] and "live_drift" not in p["flags"]
    assert not p["grid_check"]["first_8_bars"]["ok"] and p["grid_check"]["local_window"]["ok"]
    assert "bar_starts_s" not in p


def test_drifting_even_locally_plans_on_the_measured_bar_starts():
    """Every bar a different length (+-10 %): no window is a line. The plan is still ok and carries the measured starts.
    On main: refused, live_drift."""
    rng = np.random.default_rng(1)       # seed 3 gave a lucky straight 3-bar stretch at the 50 ms limit (DJAI-445); seed 1 has none
    bars = list(2.0 * (1.0 + rng.uniform(-0.10, 0.10, 90)))
    p, db = _plan(bars)
    assert p["status"] == "ok", p
    assert "live_drift" in p["flags"] and "live_drift_local_ok" not in p["flags"]
    starts = np.array(p["bar_starts_s"])
    assert len(starts) > 8 and np.all(np.diff(starts) > 0)
    assert starts[0] == db[db >= p["b_groove_s"] - p["bar_s"] / 2][0] or abs(starts[0] - p["b_groove_s"]) < 0.5 * p["bar_s"]
    assert starts[-1] <= DUR
    assert p["entry_s"] == p["b_groove_s"] and p["loop"] is True


def test_a_steady_song_has_neither_flag():
    p, _ = _plan([2.0] * 90)
    assert p["status"] == "ok" and "live_drift" not in p["flags"] and "live_drift_local_ok" not in p["flags"]


# ---- the owner's real songs 09, 18, 20 (numbers only, tests/fixtures/intro_real). Each was refused `live_drift` on main.
def _real(n):
    from test_lean_intro_real import plan
    return plan(n)


def test_song_09_tempo_change_in_the_window_plans_on_measured_bar_starts():
    """137.5 -> 120.6 BPM at 73 s, inside the window (12 % bar change): main refused. Planned and flagged now."""
    p = _real("09")
    assert p["status"] == "ok", p
    assert "tempo_change" in p["flags"] and "live_drift" in p["flags"]
    s = np.array(p["bar_starts_s"])
    assert len(s) > 100 and np.all(np.diff(s) > 0) and s[-1] <= p["duration_s"]
    assert abs(s[0] - p["b_groove_s"]) < p["bar_s"]


def test_song_18_live_drift_plans_on_measured_bar_starts():
    p = _real("18")
    assert p["status"] == "ok", p
    assert "live_drift" in p["flags"]
    s = np.array(p["bar_starts_s"])
    assert len(s) > 20 and np.all(np.diff(s) > 0) and s[-1] <= p["duration_s"]


def test_song_20_entry_bar_is_the_median_consistent_bar_not_the_half_bar():
    """Extra tracker downbeats on the half bars near the opening (3.52, 4.52, 5.02, 6.04 ...) made the entry bar 1.0 s (240 BPM);
    the whole-song median is 2.02 s. The plan takes the median-consistent bar and flags `tempo_folded`. On main: bar_s 1.0."""
    from test_lean_intro_real import load
    d = load("20")
    med = float(np.median(np.diff(d["db"])))
    assert med == np.float64(med) and abs(med - 2.02) < 0.01
    p = _real("20")
    assert p["status"] == "ok", p
    assert abs(p["bar_s"] - 2.02) < 0.03 and 110 < p["bpm"] < 125
    assert "tempo_folded" in p["flags"] and p["tempo_fold"]["reason"] == "entry_bar_vs_song_median"
    assert p["b0_s"] < p["duration_s"] and p["n_bars"] == int((p["duration_s"] - p["b0_s"]) // p["bar_s"])


def test_an_entry_bar_that_is_not_half_or_double_the_median_is_left_alone():
    p, _ = _plan([2.0] * 90)
    assert "tempo_folded" not in p["flags"]
