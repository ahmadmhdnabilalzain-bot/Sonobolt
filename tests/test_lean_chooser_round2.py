"""Second round on the chooser: B's bass waits, and a big-gap join lands level. The rules are in ``reason.rules``.

Synthetic: these establish the timing and the logic, nothing about how a join sounds.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from djai.lean import chooser as C
from djai.lean.mix import plan, render
from djai.lean.mix.deck import INTRO_BARS, entry_bass_of
from djai.lean.mix.seams import LANDING_MAX_DB, LANDING_RISE_LU, landing_ride
from djai.lean.reason.rules import BASS_HOLE_DB, BASS_IN_BARS, HOLD_LIFT_MAX_DB, bass_waits, decide
from test_lean_chooser import RATE, _low_db, _render, _song, facts


def _with_entry_bass(d):
    """The song's bass for 4 bars from its cue, as ``djedit`` hands it over."""
    bar = d.bar_frames[1]
    t = np.arange(d.mix.shape[0]) / RATE
    x = (np.sin(2 * np.pi * 55 * t) * 0.2).astype(np.float32)
    a0, a1 = INTRO_BARS * bar, (INTRO_BARS + 4) * bar
    return replace(d, entry_bass={"start": a0, "bass": np.stack((x, x), axis=1)[a0:a1]})


def _held(shape):
    return replace(shape, bass_in_bars=BASS_IN_BARS)


def _bass_db(x: np.ndarray) -> float:
    """The 55 Hz line alone, mono, in quadrature: the kick's burst is short, so the median over 50 ms frames reads the line."""
    t = np.arange(len(x)) / RATE
    n = len(x) // 2205
    i, q = (np.reshape((x * f(2 * np.pi * 55 * t))[:n * 2205], (n, 2205)).mean(axis=1) for f in (np.sin, np.cos))
    return float(20 * np.log10(np.median(np.hypot(i, q)) + 1e-9))


@pytest.mark.slow
def test_incoming_bass_waits_past_the_handover_and_the_kick_does_not(tmp_path):
    a, b = _song("a", 120.0, 40, exit_bar=32), _with_entry_bass(_song("b", 120.0, 32, seed=2))
    _, rep, tracks = _render(tmp_path, a, b, _held(C.short_blend(facts())))
    bar, h = a.bar_frames[1], 32 * a.bar_frames[1]
    tb = np.array(tracks[1])
    assert _bass_db(tb[h:h + 2 * bar - bar // 4]) < _bass_db(tb[h + 2 * bar:h + 4 * bar]) - 12.0      # the study's 12 dB
    # the kick plays from the handover: no hole after it
    assert _low_db(tb[h:h + 2 * bar]) > _low_db(tb[h + 2 * bar:h + 4 * bar]) - 15.0


@pytest.mark.slow
def test_the_melody_dip_keeps_the_bass_held(tmp_path, monkeypatch):
    """36 -> 37 measured no change from the hold: the melody dip warped the deck again from its untouched mix."""
    from djai.lean.mix import keyclash
    monkeypatch.setattr(keyclash, "melody_dips", lambda io, *a, **k: (np.zeros_like(io), {"max_dip_db": 1.0}))
    a, b = _song("a", 120.0, 40, exit_bar=32), _with_entry_bass(_song("b", 120.0, 32, seed=2))
    b = replace(b, intro_other=np.full((INTRO_BARS * b.bar_frames[1], 2), 0.01, np.float32))
    _, rep, tracks = _render(tmp_path, a, b, _held(C.short_blend(facts())))
    assert rep["melody_dips"][0]["applied"]
    bar, h = a.bar_frames[1], 32 * a.bar_frames[1]
    tb = np.array(tracks[1])
    assert _bass_db(tb[h:h + 2 * bar - bar // 4]) < _bass_db(tb[h + 2 * bar:h + 4 * bar]) - 12.0


@pytest.mark.slow
def test_the_melody_dip_keeps_a_big_gaps_drums_out(tmp_path, monkeypatch):
    """A deck entering by blend and leaving by a big gap: the dip's second warp used to bring its drums and bass back."""
    from djai.lean.mix import keyclash
    monkeypatch.setattr(keyclash, "melody_dips", lambda io, *a, **k: (np.zeros_like(io), {"max_dip_db": 1.0}))
    a, b, c = _song("a", 120.0, 40, exit_bar=32), _song("b", 120.0, 40, exit_bar=32, seed=2), _song("c", 140.0, 32, seed=3)
    b = replace(b, intro_other=np.full((INTRO_BARS * b.bar_frames[1], 2), 0.01, np.float32))
    shapes = [C.long_blend(facts()), C.big_gap(facts(gap_pct=14.0, gap_bpm=20.0))]
    p = plan([a, b, c], overlap=8, allow_cuts=True, rate=RATE, techniques=shapes)
    rep = render([a, b, c], p, tmp_path, rate=RATE)
    assert rep["melody_dips"][0]["applied"]
    tb = np.load(tmp_path / "deck_tracks.npy", mmap_mode="r")[1]
    bar = b.bar_frames[1]
    e = np.flatnonzero(np.abs(np.array(tb)) > 1e-6)[-1]        # where it leaves
    assert _low_db(np.array(tb[e - 2 * bar:e])) < _low_db(np.array(tb[e - 12 * bar:e - 8 * bar])) - 25.0


@pytest.mark.slow
def test_a_quick_cut_holds_its_bass_the_same_way(tmp_path):
    a, b = _song("a", 120.0, 40, exit_bar=32), _with_entry_bass(_song("b", 120.0, 32, seed=2))
    _, _, tracks = _render(tmp_path, a, b, _held(C.quick_cut(facts())))
    bar, h = a.bar_frames[1], 32 * a.bar_frames[1]
    tb = np.array(tracks[1])
    assert _bass_db(tb[h:h + 2 * bar - bar // 4]) < _bass_db(tb[h + 2 * bar:h + 4 * bar]) - 12.0


def test_no_kick_under_the_bass_means_no_wait():
    assert bass_waits(facts(b_kick_db=-3.0))
    assert not bass_waits(facts(b_kick_db=-BASS_HOLE_DB - 1))
    assert not bass_waits(facts(b_kick_db=None))


def test_the_bass_waits_where_the_owner_rule_lets_it():
    """DJAI-055 outranks the study: on 8 bars the bass is crossed by bar 7, so a long blend never holds it."""
    assert "incoming_bass_waits" not in decide(facts(b_kick_db=-3.0)).constraints        # a long blend
    assert "incoming_bass_waits" in decide(facts(b_kick_db=-3.0, hold=None)).constraints  # a short one


def test_entry_bass_stops_where_the_first_block_stops():
    bars = [i * 100 for i in range(20)]
    stems = {"bass": np.ones((5000, 2), np.float32)}
    out = entry_bass_of(stems, 800, [1000, 2000], bars)
    assert out["start"] == 800 and len(out["bass"]) == 400
    assert entry_bass_of(stems, 800, [1000, 1100], bars) is None     # the block ends first


def test_what_is_held_comes_up_by_what_it_lacks():
    gap = dict(gap_pct=17.0, gap_bpm=20.0)
    assert C.big_gap(facts(hold_gap_db=2.2, **gap)).hold_lift_db == 1.2      # a voice already near the mix barely moves
    assert C.big_gap(facts(hold_gap_db=7.6, **gap)).hold_lift_db == HOLD_LIFT_MAX_DB
    assert C.big_gap(facts(hold_gap_db=0.5, **gap)).hold_lift_db == 0.0


def test_landing_starts_near_the_fall_and_comes_back_slowly():
    rate = RATE
    t = np.arange(10 * rate) / rate
    tone = np.stack((np.sin(2 * np.pi * 300 * t),) * 2, axis=1).astype(np.float32)
    local = np.arange(0, 13) * rate
    g, row = landing_ride(tone[:3 * rate] * 0.01, tone * 0.3, local, rate)
    assert row["gain_db"] == -LANDING_MAX_DB and g[0] < 1.0 and g[-1] == 1.0
    gg, row = landing_ride(tone[:3 * rate] * 0.3, tone * 0.3, local, rate)
    assert gg is None and row["gain_db"] == 0.0
    # just over the line: a small move
    r = 10 ** ((LANDING_RISE_LU + 1.0) / 20)
    _, row = landing_ride(tone[:3 * rate] * (0.3 / r), tone * 0.3, local, rate)
    assert -1.2 < row["gain_db"] < -0.8


@pytest.mark.slow
def test_big_gap_clears_before_the_handover_and_lands_under_the_fall_limit(tmp_path):
    a, b = _song("a", 108.0, 40, exit_bar=32), _song("b", 128.0, 32, seed=2)
    shape = C.big_gap(facts(gap_pct=17.0, gap_bpm=20.0))
    p = plan([a, b], overlap=8, allow_cuts=True, rate=RATE, techniques=[shape])
    rep = render([a, b], p, tmp_path, rate=RATE)
    ta = np.load(tmp_path / "deck_tracks.npy", mmap_mode="r")[0]
    h = 32 * a.bar_frames[1]
    assert np.abs(ta[h:h + RATE]).max() == 0.0
    assert "landing" in rep["seam_ride"][0]
