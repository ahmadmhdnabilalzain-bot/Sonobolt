"""Intros v2: regression tests from the owner's REAL songs, replayed from measured numbers only (tests/fixtures/intro_real,
DJAI-037/407: no audio, nothing that can rebuild audio). Each test is one failure found on a real song; the rule it checks is
general. The numbers are Beat This beats/downbeats, the drum-stem attack at each downbeat and the drum level per bar.

What the fixtures do not hold, and how the tests stand in for it (stated so nobody reads more into them than is there):
* the drum level at each downbeat (the fold's phase pick): 1 where the downbeat has an attack, else 0;
* the drum level per bar is the fixture's own bars (measured on ITS grid), re-read at the plan's bar starts by time;
* kick-band hit counts (groove support): taken as given; the vocal-active frames (``has_dj_intro``): none."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from djai.lean import intro_anchor as A
from djai.lean.analysis.tempo_map import tempo_change_flags

FIX = Path(__file__).parent / "fixtures" / "intro_real"


def load(n: str) -> dict:
    d = json.loads((FIX / f"intro_real_{n}.json").read_text())
    d["att"] = np.array([np.nan if x is None else x for x in d["attack_downbeats_s"]], float)
    d["db"] = np.array(d["downbeats_s"], float)
    d["att_mix_low"] = (np.array([np.nan if x is None else x for x in d["attack_downbeats_mix_low_s"]], float)
                        if "attack_downbeats_mix_low_s" in d else None)
    return d


def plan(n: str, **kw) -> dict:
    d = load(n)
    db, dbb, fb = d["db"], np.array(d["drums_db_per_bar"], float), d["bar_s_first8"]
    dur = float(d.get("duration_s") or db[-1] + 2 * fb)

    def bars(b0, bar_s):
        t = b0 + np.arange(int((dur - b0) // bar_s)) * bar_s
        j = np.clip(np.floor((t - db[0]) / fb).astype(int), 0, len(dbb) - 1)
        return dbb[j], None, None

    def dj(drums_db, bg, bar_s):
        return A.has_dj_intro(drums_db, np.zeros(10 ** 5, bool), 0.05, anchor_bar=bg, bar_s=bar_s)

    return A.plan_from_measurements(
        first_audible=float(db[0]), downbeats=db, attack_all=d["att"], attack_alt_all=d["att_mix_low"], levels_all=np.where(np.isfinite(d["att"]), 1.0, 0.0),
        duration_s=dur, bars=bars, dj_info=dj, beats=np.array(d["beats_s"], float), family="pop", margin=0.5, **kw)


@pytest.mark.parametrize("n", ["02", "03", "04"])
def test_the_fixtures_are_numbers_only(n):
    d = json.loads((FIX / f"intro_real_{n}.json").read_text())
    assert set(d) <= {"song", "source", "model", "beats_s", "downbeats_s", "attack_downbeats_s", "drums_db_per_bar",
                      "bar_s_first8"}
    assert all(isinstance(x, (int, float)) for x in d["beats_s"])


def test_song_02_double_time_grid_is_folded_to_the_bar_and_the_local_window_passes():
    """Beat This put downbeats on every half bar (median 1.14 s, 210.5 BPM). The old fold kept every second entry of a list
    with gaps and extra downbeats and landed on 71.4 BPM (bars collapsed). The lattice fold gives 107 BPM."""
    d = load("02")
    assert 240 / np.median(np.diff(d["db"])) == pytest.approx(210.5, abs=0.5)
    idx, info = A.fold_lattice(d["db"], np.where(np.isfinite(d["att"]), 1.0, 0.0))
    assert info["folded"] and info["bpm_to"] == pytest.approx(info["bpm_from"] / 2, rel=0.02)
    assert info["bpm_to"] == pytest.approx(107.1, rel=0.01)
    p = plan("02")
    assert p["status"] == "ok" and "tempo_folded" in p["flags"], p
    assert p["bpm"] == pytest.approx(107.0, rel=0.01)
    assert p["grid_check"]["first_8_bars"]["ok"]
    off = plan("02", fold_tempo=False)
    assert "tempo_folded" not in off["flags"]


def test_song_03_the_event_at_the_entry_is_before_the_window_and_the_plan_is_ok():
    """The detector's event is 100 ms after the entry (163.65 -> 99.99 BPM, 39 % bar change): the free-time opening settling
    into the groove. Inside the window by the old rule (``lo <= at_s``); before it by the one-beat rule."""
    d = load("03")
    ev = tempo_change_flags(np.array(d["beats_s"], float))["events"]
    p = plan("03")
    assert p["status"] == "ok", p
    entry = p["b_groove_s"]
    assert entry == pytest.approx(9.85, abs=0.03)       # B0 moved to the attack fit (tracker 9.74, song's attack 9.898); at the 50 ms limit (DJAI-445) the fit lands 9.854, was 9.83 at 10 ms
    near = [e for e in ev if entry - 0.5 <= e["at_s"] <= entry + 0.5]                # the event is now a few ms BEFORE the entry, still within one beat of it
    assert near and abs(near[0]["at_s"] - entry) < p["bar_s"] / 4.0
    assert near[0]["before_bpm"] == pytest.approx(163.65, abs=1.0) and near[0]["after_bpm"] == pytest.approx(100.0, abs=1.0)
    assert not p["tempo_events_in_window"] and "tempo_change_before" in p["flags"] and p["reason"] is None
    assert p["grid_check"]["first_8_bars"]["ok"] and p["grid_check"]["first_8_bars"]["median_abs_ms"] < 50.0
    assert p["bpm"] == pytest.approx(100.0, abs=0.5)


def test_song_04_a_song_that_opens_on_a_drum_intro_is_planned_and_enters_at_bar_0():
    """Owner (DJAI-406): no song is skipped. ``has_dj_intro`` is a flag, never a refusal."""
    p = plan("04")
    assert p["status"] == "ok" and p["reason"] is None
    assert p["b_groove_bar"] == 0 and p["entry_s"] == pytest.approx(p["b0_s"], abs=0.01)
    assert p["has_dj_intro"]["drums_every_bar"] and "has_dj_intro" in p["flags"]
    assert p["bpm"] == pytest.approx(139.9, abs=0.5)
    assert p["grid_check"]["first_8_bars"]["ok"]
