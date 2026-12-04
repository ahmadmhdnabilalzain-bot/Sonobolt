"""Intros v2: the bar grid never runs past the audio. Real song 05 (owner's, 193.72 s): the plan said n_bars 119 at 2.000478 s
a bar from b0 0.1 s, a grid that ends near 238 s, 22 bars past the end of the audio; the render then had an empty loop
window. Numbers only, no audio."""
from __future__ import annotations

import numpy as np
import pytest
from test_lean_intro_local_grid import RATE, STEADY, song

from djai.lean import intro_anchor as A

DURATION, BAR, B0 = 193.72, 2.000478, 0.1


def _measured_plan(n_measured_bars: int):
    """Song 05's numbers through the pure planner; the bar callback reports ``n_measured_bars`` bars (more than fit)."""
    db = B0 + np.arange(int((DURATION - B0) // BAR)) * BAR
    att = db.copy()
    att[0] = np.nan                                                     # the flag b0_unrefined of the real run
    levels = np.full(n_measured_bars, -20.0)

    def bars(b0, bar_s):
        return levels, None, None

    return A.plan_from_measurements(
        first_audible=0.1, downbeats=db, attack_all=att, duration_s=DURATION, bars=bars,
        dj_info=lambda x, bg, bs: {"has_dj_intro": False}, family="pop", margin=0.5)


def test_song_05_n_bars_is_what_fits_in_the_audio():
    p = _measured_plan(119)                                             # a callback that measured past the end
    assert p["status"] == "ok", p
    fit = int((DURATION - p["b0_s"]) // p["bar_s"])
    assert p["n_bars"] == fit == 96
    assert p["b_groove_s"] + 8 * p["bar_s"] <= DURATION
    assert p["duration_s"] == pytest.approx(DURATION)


def test_the_groove_search_does_not_see_bars_past_the_end():
    p = _measured_plan(119)
    assert p["n_bars"] < 119


def test_a_stem_longer_than_the_song_does_not_add_bars():
    """The stem is what overran: the duration is the shorter of the mix and the drum stem."""
    mix, stems, db, beats = song([STEADY] * 30)
    drums = stems["drums"]
    long_drums = np.concatenate([drums, np.zeros((20 * RATE, 2), np.float32)])        # 20 s of extra stem
    p = A.plan_anchor(mix, long_drums, stems["vocals"], RATE, db, family="pop", margin=0.5)
    assert p["status"] == "ok", p
    assert p["duration_s"] == pytest.approx(len(mix) / RATE, abs=0.01)
    assert p["n_bars"] == int((len(mix) / RATE - p["b0_s"]) // p["bar_s"])
    short = A.plan_anchor(np.concatenate([mix, np.zeros((20 * RATE, 2), np.float32)]), drums, stems["vocals"], RATE, db,
                          family="pop", margin=0.5)                                   # the other way round
    assert short["duration_s"] == pytest.approx(len(drums) / RATE, abs=0.01)


def test_a_song_shorter_than_its_entry_has_no_bars_not_a_negative_count():
    db = B0 + np.arange(6) * BAR
    p = A.plan_from_measurements(first_audible=0.1, downbeats=db, attack_all=db, duration_s=0.05, bars=lambda b0, bs: ([], None, None),
                                 dj_info=lambda x, bg, bs: {"has_dj_intro": False})
    assert p["n_bars"] == 0 and p["status"] == "refused" and p["reason"] == "no_groove"


def test_song_05_bar_count_comes_from_the_final_bar_not_the_first_estimate():
    """Real song 05's measured lists (fixture, numbers only): the first 25 raw downbeats hold beat-spaced spurious ones (median
    1.62 s) while the entry's fitted bar is 2.0 s. The bar count and the per-bar arrays must use the final bar. On main
    ``n_bars`` was 119 (counted at 1.62 s, bar_s replaced afterwards) and the groove sat at 24.4 s."""
    from test_lean_intro_real import plan
    p = plan("05")
    assert p["status"] == "ok", p
    assert p["bar_s"] == pytest.approx(2.0, abs=0.01)
    assert p["n_bars"] == int((p["duration_s"] - p["b0_s"]) // p["bar_s"])        # 97 here, 119 on main
    assert p["n_bars"] * p["bar_s"] + p["b0_s"] <= p["duration_s"]
