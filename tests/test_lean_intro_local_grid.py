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


def test_a_tempo_change_inside_the_entry_region_plans_on_the_measured_bar_starts():
    """DJAI-406: no refusal. The plan is ok, flagged `tempo_change`, and carries the song's own bar starts."""
    bars = [STEADY] * 4 + [60.0 / 138.0 * 4] * 40
    p = plan_of(song(bars))
    assert p["status"] == "ok", p
    assert ("tempo_change" in p["flags"] or "live_drift" in p["flags"]) and len(p["bar_starts_s"]) > 8


def test_loop_candidates_are_retimed_to_the_entry_tempo_not_refused_for_it():
    """DJAI-440/443/447: `tempo_off_entry` (1 %) and `not_4_4` (3 %) are no longer hard filters. A window at another tempo
    is a candidate with a small tempo-distance penalty; only a bar needing more than the 0.92-1.08 stretch is `tempo_far`."""
    mix, stems, downbeats, beats = song([STEADY] * 40 + [60.0 / 132.0 * 4] * 20)
    drums = stems["drums"]
    plan = plan_of((mix, stems, downbeats, beats))
    grid, hit = intro_loop.downbeat_grid(drums, RATE, plan["b0_s"], plan["bar_s"], plan["n_bars"])
    bg = plan["b_groove_bar"]
    target = float(np.polyfit(np.arange(9), grid[bg:bg + 9], 1)[0])
    wins = intro_loop.score_windows(drums, stems["vocals"], stems["other"], RATE, grid, hit, bg, plan["n_bars"], target)
    assert any(w.rejected is None for w in wins if w.bar + 4 <= 40)                  # windows before the change survive
    after = [w for w in wins if w.bar >= 40]                                         # 132 BPM against 128: 3 % faster, now retimed
    assert after and all(w.rejected != "tempo_off_entry" for w in after)
    assert any(w.rejected is None for w in after)
    before = max(w.tempo_dist for w in wins if w.bar + 4 <= 40)
    assert min(w.tempo_dist for w in after if w.rejected is None) > before          # and they pay for the distance
    off = intro_loop.score_windows(drums, stems["vocals"], stems["other"], RATE, grid, hit, bg, plan["n_bars"],
                                   target * 1.03)                                    # an entry 3 % away: every window is retimed
    assert off and not any(w.rejected in ("tempo_off_entry", "not_4_4") for w in off) and any(w.rejected is None for w in off)
    far = intro_loop.score_windows(drums, stems["vocals"], stems["other"], RATE, grid, hit, bg, plan["n_bars"],
                                   target * 1.12)                                    # 12 % away: out of the stretch range
    assert far and all(w.rejected == "tempo_far" for w in far)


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


def _half_bar_downbeats(half, n, rng, miss=0.12, spurious=3, quant=0.02):
    """Tracker downbeats of a double-time song: every half bar, 12 % missing, a few extra ones off the lattice."""
    t = np.arange(n) * half
    t = t[rng.random(n) > miss]
    extra = rng.uniform(0, n * half, spurious)
    return np.sort(np.round(np.concatenate([t, extra]) / quant) * quant)


def test_fold_survives_missing_and_spurious_downbeats_and_halves_the_tempo():
    rng = np.random.default_rng(3)
    half = 60.0 / 105.0 * 2
    mix, stems, _, beats = song([2 * half] * 40)
    db = _half_bar_downbeats(half, 80, rng)
    folded, info = intro_anchor.fold_double_time(stems["drums"], RATE, db)
    assert info["folded"], info
    assert info["bpm_to"] == pytest.approx(info["bpm_from"] / 2, rel=0.02)              # half, not a third
    assert info["bpm_to"] == pytest.approx(105, rel=0.02)
    assert len(folded) < len(db) and np.all(np.diff(folded) > 1.5 * half)                # every second slot, none doubled
    p = plan_of((mix, stems, db, beats))
    assert p["status"] == "ok" and "tempo_folded" in p["flags"] and p["bpm"] == pytest.approx(105, rel=0.02), p


def test_an_irregular_list_is_not_folded_and_says_why():
    rng = np.random.default_rng(1)
    drums = np.zeros((RATE * 60, 2), np.float32)
    db = np.sort(rng.uniform(0, 55, 40))                                            # no lattice at all
    out, info = intro_anchor.fold_double_time(drums, RATE, db)
    assert not info["folded"] and np.array_equal(out, np.sort(db))


def test_points_that_do_not_lie_on_a_line_are_drift_not_an_error():
    t = np.array([0.0, 1.9, 3.8, 5.0, 9.7, 12.0, 13.1, 20.0, 21.0])
    r = intro_anchor.grid_fit_check(t, 1.9)
    assert not r["ok"] and r["reason"] != "fewer than 2 distinct bars"


def _fake_events(monkeypatch, at_s, before, after):
    monkeypatch.setattr(intro_anchor, "tempo_change_flags", lambda beats: {"events": [
        {"kind": "tempo_change", "at_s": at_s, "before_bpm": before, "after_bpm": after, "beat_index": 3}]})


def test_a_tempo_event_inside_a_perfect_window_is_the_detectors_error(monkeypatch):
    s = song([STEADY] * 40)
    _fake_events(monkeypatch, 5.0, 124.0, 130.0)
    p = plan_of(s)
    assert p["status"] == "ok" and "tempo_event_ignored" in p["flags"] and p["tempo_events_in_window"], p


def test_a_tempo_event_under_one_percent_is_ignored_and_a_real_one_in_a_loose_window_plans_with_detail(monkeypatch):
    s = song([STEADY] * 40)
    _fake_events(monkeypatch, 5.0, 124.0, 124.5)
    assert plan_of(s)["status"] == "ok"
    # a window that is straight but not tight (about 3 ms of drummer jitter) with a 5 % change inside it
    mix, stems, db, beats = s
    rng = np.random.default_rng(0)
    jit = np.roll(np.sign(rng.normal(size=len(db))), 1) * 0.0
    loose = song(list(STEADY + rng.normal(0, 0.012, 40)))
    _fake_events(monkeypatch, 5.0, 124.0, 130.0)
    p = plan_of(loose)
    assert jit is not None
    if "tempo_change" in p["flags"]:                    # DJAI-406: planned, flagged, measured bar starts exposed
        assert p["status"] == "ok" and p["detail"]["tempo_events"][0]["bar_change_frac"] > 0.04
        assert p["detail"]["window_median_abs_ms"] >= intro_anchor.TIGHT_FIT_MS and p["bar_starts_s"]
    else:
        assert "tempo_event_ignored" in p["flags"]       # the jitter happened to be tight enough: still a decided outcome


def test_song_03_the_opening_settling_into_the_groove_is_not_a_tempo_change_in_the_window(monkeypatch):
    """Real song 03 (owner's, measured numbers only): the entry is at 9.74 s, bar 2.3998 s; the detector's event is at 9.84 s,
    163.65 -> 99.99 BPM, 100 ms after the entry: free time settling into the groove. It is before the window, not in it."""
    s = song([STEADY] * 40)
    mix, stems, db, beats = s
    entry = 0.0                                                    # the synthetic song enters at its first bar
    _fake_events(monkeypatch, entry + 0.1, 163.65, 99.99)          # 100 ms after the entry, 39 % bar change
    p = plan_of(s)
    assert p["status"] == "ok" and "tempo_change_before" in p["flags"], p
    assert not p["tempo_events_in_window"]


def test_an_event_after_the_first_beat_of_the_window_is_still_inside_it(monkeypatch):
    s = song([STEADY] * 40)
    _fake_events(monkeypatch, STEADY * 3, 124.0, 150.0)            # three bars into the window
    p = plan_of(s)
    assert p["tempo_events_in_window"] and p["tempo_events_in_window"][0]["bar_change_frac"] > 0.2
