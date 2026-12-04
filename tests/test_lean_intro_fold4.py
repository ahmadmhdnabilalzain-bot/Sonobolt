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
