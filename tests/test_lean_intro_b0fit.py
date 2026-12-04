"""Intros v2: B0 moves to the window's attack fit only by a small share of a bar. A larger move is a phase jump (the tracker's
early downbeats are free time, the attacks fit another grid): the tracker's phase stays and `b0_fit_rejected` says so. Song 07
(real numbers, tests/fixtures/intro_real) built before B0 moved 0.64 s and every loop window was then rejected."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import intro_anchor as A

DUR = 200.0
BAR = 2.0


def _plan(offset_s: float):
    """True grid 20 + 2k (attacks from there); a drumless opening whose tracker downbeats sit ``offset_s`` off that grid."""
    true = 20.0 + BAR * np.arange(80)
    early = (20.0 - BAR * np.arange(8, 0, -1)) + offset_s
    db = np.concatenate([early, true])
    att = np.concatenate([np.full(len(early), np.nan), true])

    def bars(b0, bs):
        t = b0 + np.arange(int((DUR - b0) // bs)) * bs
        return np.where(t < 19.0, -70.0, -20.0), None, None

    return A.plan_from_measurements(first_audible=float(db[0]), downbeats=db, attack_all=att, duration_s=DUR, bars=bars,
                                    dj_info=lambda x, bg, bs: {"has_dj_intro": False}, family="pop", margin=0.5), db


def test_a_small_move_to_the_attack_fit_is_taken():
    p, db = _plan(0.15)                                          # 0.075 bar
    assert p["status"] == "ok", p
    assert "b0_from_fit" in p["flags"] and "b0_fit_rejected" not in p["flags"]
    assert p["b0_s"] == pytest.approx(db[0] - 0.15, abs=0.02)


def test_a_phase_jump_is_refused_and_the_tracker_phase_stays():
    p, db = _plan(0.6)                                           # 0.3 bar
    assert p["status"] == "ok", p
    assert "b0_fit_rejected" in p["flags"] and "b0_from_fit" not in p["flags"]
    assert p["b0_s"] == pytest.approx(db[0])                     # unmoved


def test_song_07_keeps_the_trackers_b0():
    """Real song 07: the fit would move B0 from 13.92 to 13.30 s (0.34 bar of 1.84 s); the entry then moved 1.26 s and every loop
    window was rejected `tempo_off_entry` on the audio. On main: b0 13.30, `b0_from_fit`."""
    from test_lean_intro_real import plan
    p = plan("07")
    assert p["status"] == "ok", p
    assert p["b0_s"] == pytest.approx(13.92) and "b0_fit_rejected" in p["flags"] and "b0_from_fit" not in p["flags"]


def test_song_45_still_moves_b0_to_its_attack_phase():
    from test_lean_intro_real import plan
    p = plan("45")
    assert "b0_from_fit" in p["flags"] and "b0_fit_rejected" not in p["flags"] and p["b0_s"] == pytest.approx(5.224, abs=0.01)
