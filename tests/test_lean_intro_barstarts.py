"""Intros v2: a plan that carries `bar_starts_s` (the grid drifts or the tempo changes) is rendered on the song's own measured
bar starts: the loop window is scored on them and each of its bars is retimed to the entry's bar length. Synthetic stems and the
owner's real songs 09 and 18 (numbers only, tests/fixtures/intro_real). Engineering checks of the placement, not listening."""
from __future__ import annotations

import numpy as np
import pytest
from test_lean_intro_local_grid import RATE, STEADY, plan_of, song

from djai.lean import intro_anchor, intro_loop, intro_render


def _kicks(times, n_s=20.0):
    x = np.zeros((int(n_s * RATE), 2), np.float32)
    t = np.arange(int(0.15 * RATE)) / RATE
    burst = (0.8 * np.exp(-t / 0.03) * np.sin(2 * np.pi * 60 * t)).astype(np.float32)
    for tt in times:
        i = int(round(tt * RATE))
        x[i:i + len(burst), 0] += burst
        x[i:i + len(burst), 1] += burst
    return x


def test_retime_puts_every_bar_on_the_entry_grid():
    edges = [0.05, 2.0, 3.95, 5.9, 7.84, 9.8, 11.7]            # bars 1.95, 1.95, 1.94, 1.96, 1.9 s; one bar of context each side
    drums = _kicks(edges)
    r = intro_loop.retime_window(drums, RATE, edges, 1.95)
    assert r["status"] == "ok" and r["period_s"] == pytest.approx(4 * 1.95, abs=1e-3)
    y = r["src"]
    for i in range(5):
        t = intro_loop.attack_near(y[:, 0], RATE, r["start_s"] + i * 1.95)
        assert t is not None and abs(t - (r["start_s"] + i * 1.95)) < 0.003, (i, t)


def test_retime_refuses_a_bar_far_from_the_entry_bar():
    edges = [0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0]
    r = intro_loop.retime_window(_kicks(edges), RATE, edges, 1.6)           # 25 % away
    assert r["status"] == "refused" and r["reason"] == "tempo_far"


def test_grid_from_plan_is_indexed_like_the_downbeat_grid():
    plan = {"b_groove_bar": 3, "bar_s": 2.0, "bar_starts_s": [10.0, 12.1, 14.0], "bar_starts_hit": [True, False, True]}
    grid, hit = intro_loop.grid_from_plan(plan)
    assert list(grid[3:]) == [10.0, 12.1, 14.0] and list(grid[:3]) == [4.0, 6.0, 8.0]
    assert list(hit) == [False, False, False, True, False, True]


def _drifting_song():
    rng = np.random.default_rng(2)       # +-7 % bars, seed 2: at the 50 ms limit (DJAI-445) +-5 % bars are one straight grid, this stays bent
    return song(list(STEADY * (1 + rng.uniform(-0.07, 0.07, 70))))


def test_a_drifting_song_gets_a_loop_window_on_its_measured_bar_starts():
    """Bars 7 % either side of the mean: every straight-grid window was rejected (`not_4_4`, `tempo_off_entry`, hard filters until DJAI-440) and the render
    had no loop window (main). On the measured grid the window is found, its bars are retimed and the intro's own grid fits."""
    mix, stems, db, beats = _drifting_song()
    p = plan_of((mix, stems, db, beats))
    assert p["status"] == "ok" and p["bar_starts_s"] and len(p["bar_starts_hit"]) == len(p["bar_starts_s"])
    r = intro_render.render_edit(mix, stems, RATE, p, level="clean", family="house", tease="drums")
    assert r.get("loop_window") is not None, r.get("reason")
    assert r["stretch"]["engine"] == "per-bar retime (measured grid)"
    assert r["qa"].checks["grid"].passed, r["qa"].checks["grid"].measured


@pytest.mark.parametrize("n", ["09", "18"])
def test_real_songs_09_and_18_plans_carry_the_measured_grid(n):
    from test_lean_intro_real import plan
    p = plan(n)
    assert p["status"] == "ok" and p["bar_starts_s"] and len(p["bar_starts_hit"]) == len(p["bar_starts_s"])
    grid, hit = intro_loop.grid_from_plan(p)
    bg = p["b_groove_bar"]
    assert len(grid) == bg + len(p["bar_starts_s"]) and np.all(np.diff(grid) > 0)
    assert abs(grid[bg] - p["b_groove_s"]) < p["bar_s"] / 2 and hit[bg:].sum() >= 4
    assert not hit[:bg].any()


def test_a_straight_grid_still_uses_the_predicted_grid():
    mix, stems, db, beats = song([STEADY] * 40)
    p = plan_of((mix, stems, db, beats))
    assert "bar_starts_s" not in p
    r = intro_render.render_edit(mix, stems, RATE, p, level="clean", family="house", tease="drums")
    assert r["status"] == "ok" and r["stretch"]["engine"] != "per-bar retime (measured grid)"


# ---- bar starts are one per bar (real 09 and 18 on c1d40a17: starts at beat spacing, and jumps of 15-50 s over missing downbeats)
def test_regularize_interpolates_gaps_and_skips_extra_downbeats():
    bar = 2.0
    real = 10.0 + bar * np.arange(12)
    db = np.sort(np.concatenate([np.delete(real, [4, 5, 6]), [11.0, 13.1, 15.0, 17.0]]))   # three bars missing, beat-spaced extras
    att = db.copy()
    starts, hit = intro_anchor.regularize_bar_starts(db, att, 10.0, bar, 40.0)
    assert np.all(np.abs(np.diff(starts) - bar) < 0.2)                 # one start per bar, no 15 s jump, no 1 s double
    assert list(np.flatnonzero(~hit[:11])) == [4, 5, 6]                  # the missing bars are interpolated, flagged no attack
    assert starts[0] == 10.0 and starts[-1] <= 40.0


# song 51 had measured bar starts before it took its attacks from the mix low band; it is straight there now (test_lean_intro_mixlow)
@pytest.mark.parametrize("n", ["09", "18"])
def test_real_song_bar_starts_are_one_per_bar(n):
    from test_lean_intro_real import plan
    p = plan(n)
    s = np.array(p["bar_starts_s"])
    d = np.diff(s)
    assert d.min() > 0.6 * p["bar_s"] and d.max() < 1.4 * np.median(d) * 1.3, (d.min(), d.max())
    assert len(s) >= 0.8 * (p["duration_s"] - s[0]) / p["bar_s"]


def test_a_measured_render_that_fails_falls_back_to_the_even_grid():
    """DJAI-406: the measured path must never turn a song that builds on the even grid into a refusal."""
    mix, stems, db, beats = song([STEADY] * 40)
    p = plan_of((mix, stems, db, beats))
    assert "bar_starts_s" not in p and intro_render.render_edit(mix, stems, RATE, p, level="clean", family="house",
                                                                 tease="drums")["status"] == "ok"
    bad = {**p, "bar_starts_s": [p["b_groove_s"] + i * p["bar_s"] for i in range(30)], "bar_starts_hit": [False] * 30}
    r = intro_render.render_edit(mix, stems, RATE, bad, level="clean", family="house", tease="drums")
    assert r["status"] == "ok" and r["fallback"] == "even_grid" and r["measured_reason"] == "no_loop_window"
