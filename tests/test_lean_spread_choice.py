"""A nudge over the speed limit has two maps: its step spread over the beats before, or taken in one beat. The finished file's grid reading chooses."""

from __future__ import annotations

import shutil
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import bar_mend, map_retry
from djai.lean import one_tempo as ot
from test_lean_one_tempo import RATE, song, tracked


def stepped_song(struck: bool):
    """From bar 9 on the recording lies 0.4 beat later; ``struck``: drums play in bar 8, where the spread step would move them."""
    steady = 1.0 + np.arange(128) * 0.5
    played = steady + np.where(np.arange(128) >= 32, 0.2, 0.0)
    mix, stems = song(played)
    if not struck:
        quiet = slice(int((played[28] - 0.05) * RATE), int((played[32] - 0.05) * RATE))
        mix[quiet] = stems["drums"][quiet] = 0.0
    at = np.append(steady, 1e9)                                  # the correction holds to the end: one step, at bar 9
    late = np.where(np.arange(129) >= 32, 0.4, 0.0)

    def build(spread: bool):
        return ot.remake(mix.copy(), {n: x.copy() for n, x in stems.items()}, tracked(steady), tracked(steady)[::4], RATE,
                         nudges=[(at, late)], one_line=True, spread=spread)
    return build


@pytest.mark.parametrize("spread_faults, step_faults, kept", [([], [("grid_drift", 40)], "spread"), ([("grid_drift", 40)], [], "step"),
                                                              ([("grid_drift", 30)], [("grid_drift", 30)], "spread")])
def test_the_spread_map_is_kept_unless_the_step_reads_better(spread_faults, step_faults, kept, tmp_path):
    def finished(make, folder):
        found = spread_faults if make is None else step_faults
        return {"map": "spread" if make is None else make, "output": {"path": "x"},
                "checks": [{"name": n, "passed": False, "value": v, "limit": 25.0} for n, v in found]}

    assert map_retry.best(finished, [("step", "step")], tmp_path)["map"] == kept


def places(made):
    """Where the drums of a build strike, seconds after its beat 1."""
    loud = np.flatnonzero(np.abs(made.stems["drums"][:, 0]) > 0.35)
    return loud[np.diff(loud, prepend=-RATE) > 0.15 * RATE] / RATE - made.beat0 / made.rate


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="needs rubberband")
def test_where_drums_strike_the_beats_the_step_stays_in_one_beat():
    build = stepped_song(struck=True)
    made, step = build(True), build(False)
    assert "spread" not in made.report and made.report["max_speed_change_pct"] > 30.0
    assert np.array_equal(made.mix, step.mix)                       # the three kicks of bar 8 lie where the recording has them


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="needs rubberband")
def test_where_nothing_strikes_the_step_is_spread_and_the_map_can_be_made_without():
    build = stepped_song(struck=False)
    spread, step = build(True), build(False)
    assert spread.report["spread"] and spread.report["max_speed_change_pct"] < 13.0
    assert "spread" not in step.report and step.report["max_speed_change_pct"] > 30.0
    assert len(places(spread)) == len(places(step))


def fake_build(monkeypatch, remake, steady: bool = False):
    """``remake_mended`` over a made ``remake``: every reading of the audio answers that all is well. ``steady``: a straight line is built too."""
    monkeypatch.setattr(bar_mend, "remake", remake)
    monkeypatch.setattr(bar_mend, "checked", lambda song, track=None: [])
    monkeypatch.setattr(bar_mend, "summary", lambda v, n: {"off": [], "disputed": [], "not_judged": [], "verdict": "not proven", "mended_rounds": n})
    monkeypatch.setattr(bar_mend, "steadied", lambda *a: (np.zeros(2), np.zeros(1),
                        {"used": False, "steady": steady, "score": 10.0 if steady else 0.0, "bpm": 120.0, "tracked_bpm": 120.0}))
    monkeypatch.setattr(bar_mend, "_drift", lambda song: 0.0)
    monkeypatch.setattr(bar_mend.quantise, "read", lambda *a: SimpleNamespace(p95_ms=0.0, missed_bars=()))
    monkeypatch.setattr(bar_mend.pulse, "score_at", lambda *a: 2.0)
    monkeypatch.setattr(bar_mend.half_beat, "read", lambda *a: SimpleNamespace(verdict="on", leans={}))
    monkeypatch.setattr(bar_mend.beat_one, "read", lambda *a: SimpleNamespace(shift=0, margin=0.3, known=True, first_choices={}))
    monkeypatch.setattr(bar_mend, "damage", lambda *a: (0, 0))
    monkeypatch.setattr(bar_mend, "lined", lambda *a: (np.zeros(2), np.zeros(1)))
    monkeypatch.setattr(bar_mend.line_fit, "heard", lambda *a: None)
    monkeypatch.setattr(bar_mend.line_fit, "fitted", lambda *a: None)


def test_the_same_map_with_its_step_is_the_first_other_candidate(monkeypatch):
    asked = []

    def remake(*args, **kwargs):
        asked.append(kwargs.get("spread", True))
        report = {"source_s": [0.0, 0.5], "reasons": [], "confidence": "high", "max_speed_change_pct": 12.0 if asked[-1] else 44.0}
        if asked[-1]:
            report["spread"] = True
        return SimpleNamespace(bpm=120.0, rate=100, beat0=0, bars=1, stems={"drums": np.zeros((100, 2))}, report=report)

    fake_build(monkeypatch, remake)
    others: list = []
    first = bar_mend.remake_mended(None, {"drums": None}, [], [], 100, others=others)
    assert first.report["pulse"]["map"] == "followed" and asked == [True]
    assert [name for name, _ in others] == ["followed_step"]
    step = others[0][1]()
    assert asked == [True, False] and step.report["pulse"]["map"] == "followed_step"
    assert step.report["max_speed_change_pct"] == 44.0
    assert any("in one beat" in r for r in step.report["reasons"])


def test_a_map_that_lost_is_not_built_twice(monkeypatch):
    def remake(*args, **kwargs):
        report = {"source_s": [0.0, 0.5], "reasons": [], "confidence": "high", "max_speed_change_pct": 12.0, "spread": True}
        return SimpleNamespace(bpm=120.0, rate=100, beat0=0, bars=1, stems={"drums": np.zeros((100, 2))}, report=report)

    fake_build(monkeypatch, remake, steady=True)
    others: list = []
    first = bar_mend.remake_mended(None, {"drums": None}, [], [], 100, others=others)
    assert first.report["pulse"]["map"] == "line"
    assert [name for name, _ in others] == ["line_step", "followed"]
