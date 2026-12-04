"""Intros v2: the bar must land in a sane range. A tracker that puts a "downbeat" on every BEAT (4x too fast: song 50 planned at
bpm 413.8, bar 0.58 s, 675 bars) is folded by 4, not only by 2. Synthetic downbeats, numbers only."""
from __future__ import annotations

import numpy as np

from djai.lean import intro_anchor as A

DUR = 300.0


def _plan(db, levels, **kw):
    db = np.asarray(db, float)
    return A.plan_from_measurements(
        first_audible=float(db[0]), downbeats=db, attack_all=db.copy(), levels_all=levels, duration_s=DUR,
        bars=lambda b0, bs: (np.full(int((DUR - b0) // bs) + 2, -20.0), None, None),
        dj_info=lambda x, bg, bs: {"has_dj_intro": False}, family="pop", margin=0.5, **kw)


def test_a_downbeat_on_every_beat_is_folded_by_four():
    beat = 0.58                                    # 103 BPM, tracker spacing 0.58 s -> bpm 413.8 as the grid
    db = 0.2 + np.arange(int((DUR - 5) / beat)) * beat
    levels = np.where(np.arange(len(db)) % 4 == 0, 1.0, 0.2)       # the real bar 1 carries the kick
    p = _plan(db, levels)
    assert p["status"] == "ok", p
    assert "tempo_folded" in p["flags"] and p["tempo_fold"]["factor"] == 4
    assert 95 < p["bpm"] < 110 and abs(p["bar_s"] - 4 * beat) < 0.03
    assert p["n_bars"] == int((DUR - p["b0_s"]) // p["bar_s"]) and p["n_bars"] < 140


def test_a_half_bar_grid_still_folds_by_two():
    bar = 2.4
    db = 0.2 + np.arange(int((DUR - 5) / (bar / 2))) * bar / 2
    p = _plan(db, np.where(np.arange(len(db)) % 2 == 0, 1.0, 0.2))
    assert p["status"] == "ok" and p["tempo_fold"]["factor"] == 2 and abs(p["bar_s"] - bar) < 0.03


def test_a_normal_grid_is_not_folded():
    db = 0.2 + np.arange(110) * 2.4
    p = _plan(db, None)
    assert "tempo_folded" not in p["flags"] and abs(p["bar_s"] - 2.4) < 0.03


# ---- the owner's real songs 45 and 50 (numbers only, tests/fixtures/intro_real)
def test_song_50_first_bars_are_free_time_and_the_plan_lands_at_the_median_tempo():
    """Real song 50: the first 32 downbeats (30-59 s) are beat-spaced (0.54 s) with half bars in between, then a 92 s gap, then
    a steady 2.4 s grid. Main planned bpm 413.8, bar 0.58 s, 675 bars. The entry bar (0.58) is a quarter of the median (2.4)
    within 8 %: the downbeats before the grid settles are dropped, `tempo_folded`."""
    from test_lean_intro_real import plan
    p = plan("50")
    assert p["status"] == "ok", p
    assert "tempo_folded" in p["flags"] and abs(p["bar_s"] - 2.4) < 0.03 and 95 < p["bpm"] < 105
    assert p["n_bars"] == int((p["duration_s"] - p["b0_s"]) // p["bar_s"]) and p["n_bars"] < 130


def test_song_45_unrefined_b0_is_moved_to_the_attack_phase_and_the_detector_error_is_ignored():
    """Real song 45: the first downbeats (5.04 .. 18.86 s) have no drum attack (a drumless intro), the grid sits 185 ms away from
    the tracker's phase, so the render found 0 usable attacks. The plan moves B0 to the window's attack fit; the tempo events
    (29 % and 48 % bar change) inside a window that fits to 3.6 ms are the detector's error."""
    import numpy as np
    from test_lean_intro_real import load, plan
    p = plan("45")
    d = load("45")
    assert p["status"] == "ok", p
    assert "b0_from_fit" in p["flags"] and "tempo_event_ignored" in p["flags"] and "tempo_change" not in p["flags"]
    near = np.nanmin(np.abs(d["att"] - p["b_groove_s"]))
    assert near < 0.02, near                                   # the groove entry sits on a measured drum attack
