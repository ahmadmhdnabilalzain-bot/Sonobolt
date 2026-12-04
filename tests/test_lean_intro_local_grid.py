"""Intros v2: the grid gate looks at the region the intro uses (entry to entry + 8 bars and the loop window), not at the
whole song; double-time grids are folded. Synthetic songs with known bar times; no files, no audio committed.

Measured on synthetic engineering fixtures only (noise-band "vocals", sine bass): they say the rules do what the code says,
nothing about real songs."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import intro_anchor, intro_loop, intro_render
from djai.lean import intro_fixtures as F

RATE = 22050


def song(bar_s_list, *, vocal_from_bar=6, seed=0):
    """A house-like song whose bar ``i`` lasts ``bar_s_list[i]`` s. Returns (mix, stems, downbeats, beats)."""
    rng = np.random.default_rng(seed)
    bars = np.concatenate([[0.0], np.cumsum(bar_s_list)])
    beats = np.concatenate([bars[:-1, None] + np.diff(bars)[:, None] * np.arange(4) / 4.0], axis=0).ravel()
    n = int((bars[-1] + 1.0) * RATE)
    drums, bass = F._groove("house", RATE, n, beats, 124.0, rng)
    vocal = np.zeros((n, 2), np.float32)
    v0 = int(bars[vocal_from_bar] * RATE)
    vocal[v0:int(bars[-1] * RATE)] = F._speech(rng, RATE, int(bars[-1] * RATE) - v0)
    other = np.zeros_like(drums)
    mix = (drums + bass + vocal).astype(np.float32)
    peak = float(np.abs(mix).max())
    scale = 0.7 / peak
    stems = {k: (v * scale).astype(np.float32) for k, v in
             {"drums": drums, "bass": bass, "vocals": vocal, "other": other}.items()}
    downbeats = np.round(bars[:-1] / 0.02) * 0.02              # Beat This: 20 ms quantised
    return mix * scale, stems, downbeats, np.round(beats / 0.02) * 0.02


def plan_of(s, **kw):
    mix, stems, downbeats, beats = s
    return intro_anchor.plan_anchor(mix, stems["drums"], stems["vocals"], RATE, downbeats, family="house", margin=0.5,
                                    beats=beats, **kw)


STEADY = 60.0 / 124.0 * 4
DRIFTING = [STEADY] * 30 + [STEADY * (1.0 + 0.008 * i) for i in range(1, 51)]


def test_a_live_drift_song_with_a_tight_local_region_plans_and_is_flagged():
    """Bars 0-29 steady, then the bar creeps +0.6 % each bar (a drummer pushing the tempo): the whole grid bends, the region
    the intro uses does not."""
    bars = DRIFTING
    p = plan_of(song(bars))
    assert p["status"] == "ok", p
    assert p["grid_check"]["first_8_bars"]["ok"] and p["grid_check"]["whole_song"]["drift"]
    assert "whole_song_drift" in p["flags"] and "live_drift" not in p["flags"]


def test_a_song_whose_tempo_changes_after_bar_40_plans_and_flags_it():
    bars = [STEADY] * 40 + [60.0 / 132.0 * 4] * 20
    p = plan_of(song(bars))
    assert p["status"] == "ok", p
    assert "tempo_change_later" in p["flags"] and "live_drift" not in p["flags"]


def test_a_tempo_change_inside_the_entry_region_still_refuses():
    bars = [STEADY] * 4 + [60.0 / 138.0 * 4] * 40
    p = plan_of(song(bars))
    assert p["status"] == "refused" and p["reason"] in ("tempo_change", "live_drift"), p


def test_loop_candidates_are_limited_to_the_entry_tempo():
    mix, stems, downbeats, beats = song([STEADY] * 40 + [60.0 / 132.0 * 4] * 20)
    drums = stems["drums"]
    plan = plan_of((mix, stems, downbeats, beats))
    grid, hit = intro_loop.downbeat_grid(drums, RATE, plan["b0_s"], plan["bar_s"], plan["n_bars"])
    bg = plan["b_groove_bar"]
    target = float(np.polyfit(np.arange(9), grid[bg:bg + 9], 1)[0])
    wins = intro_loop.score_windows(drums, stems["vocals"], stems["other"], RATE, grid, hit, bg, plan["n_bars"], target)
    assert any(w.rejected is None for w in wins if w.bar + 4 <= 40)                  # windows before the change survive
    assert all(w.rejected is not None for w in wins if w.bar >= 40)                  # none at or after it
    off = intro_loop.score_windows(drums, stems["vocals"], stems["other"], RATE, grid, hit, bg, plan["n_bars"],
                                   target * 1.03)                                    # an entry 3 % away: no window fits
    assert off and all(w.rejected == "tempo_off_entry" for w in off)
    near = intro_loop.score_windows(drums, stems["vocals"], stems["other"], RATE, grid, hit, bg, plan["n_bars"],
                                    target * 1.005)                                  # inside the 1 % limit
    assert any(w.rejected is None for w in near)


def test_live_songs_tie_break_toward_the_entry():
    a = intro_loop.Window(1, 4, 0.0, 1.0, total=0.90)
    b = intro_loop.Window(5, 20, 0.0, 1.0, total=0.95)
    assert intro_loop.pick_loop([a, b])["window"].k == 5                         # 5 % under the best: not a tie at 3 %
    assert intro_loop.pick_loop([a, b], intro_loop.TIE_SHARE_LIVE)["window"].k == 1


@pytest.mark.parametrize("which", ["tempo_change", "live_drift"])
def test_the_edit_builds_from_a_loop_before_the_bend(which):
    if which == "tempo_change":
        bars = [STEADY] * 40 + [60.0 / 132.0 * 4] * 20
        last_ok_bar = 40
    else:
        bars = DRIFTING
        last_ok_bar = 34
    mix, stems, downbeats, beats = song(bars)
    plan = plan_of((mix, stems, downbeats, beats))
    assert plan["status"] == "ok", plan
    r = intro_render.render_edit(mix, stems, RATE, plan, level="clean", family="house", tease="drums")
    assert r["status"] == "ok", {k: r.get(k) for k in ("reason", "stretch", "flags")}
    assert r["loop_window"]["bar"] + 4 <= last_ok_bar, r["loop_window"]


def test_a_double_time_grid_is_folded_to_the_bar_and_the_option_turns_it_off():
    """Tracker downbeats on every half bar of a 105 BPM song (210 BPM); the kick is on the real bar 1 only."""
    half = 60.0 / 105.0 * 2
    mix, stems, _, beats = song([2 * half] * 30)
    n_half = 60
    db = np.round(np.arange(n_half) * half / 0.02) * 0.02
    p = plan_of((mix, stems, db, beats))
    assert "tempo_folded" in p["flags"] and p["tempo_fold"]["bpm_from"] == pytest.approx(210, abs=1)
    assert p["bpm"] == pytest.approx(105, abs=1) and p["b0_s"] == pytest.approx(0.0, abs=0.03)
    off = plan_of((mix, stems, db, beats), fold_tempo=False)
    assert "tempo_folded" not in off["flags"] and off["bpm"] == pytest.approx(210, abs=1)


def test_a_normal_tempo_is_not_folded():
    mix, stems, db, beats = song([STEADY] * 30)
    assert "tempo_folded" not in plan_of((mix, stems, db, beats))["flags"]
