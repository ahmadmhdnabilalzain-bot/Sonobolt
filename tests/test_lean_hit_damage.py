"""Low hits of the song that a build lost or doubled (DJAI-538, 662)."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from djai.lean import SAMPLE_RATE as R
from djai.lean import bar_mend, file_check, hit_damage
from djai.lean.groove_types import Check
from test_lean_grid_view import BARS, BEAT1, BPM, _drums

RATE = 22050


def drums(times, seconds=32):
    x = np.zeros(RATE * seconds, np.float32)
    n = int(0.06 * RATE)
    stroke = (np.sin(2 * np.pi * 60 * np.arange(n) / RATE) + 0.3 * np.sin(2 * np.pi * 3000 * np.arange(n) / RATE)) * np.exp(
        -np.arange(n) / (0.015 * RATE))
    for t in times:
        x[int(t * RATE) : int(t * RATE) + n] += stroke
    return x


def test_a_second_hit_and_a_lost_hit_are_counted_and_a_faithful_file_is_clean():
    times = 1.0 + 0.5 * np.arange(60)
    source = drums(times)
    same = np.array([0.0, 32.0])
    clean = hit_damage.read(source, source, source, RATE, same, same)
    assert clean.compared == 60 and clean.total == 0
    doubled = hit_damage.read(drums(np.sort(np.r_[times, times[10:14] + 0.07])), source, source, RATE, same, same)
    assert doubled.doubled == 4 and doubled.missing == 0
    lost = hit_damage.read(drums(np.delete(times, [20, 30])), source, source, RATE, same, same)
    assert lost.missing == 2 and lost.doubled == 0


def test_the_finished_files_own_drift_readings_past_their_limits_count():
    for shift, over in ((lambda bar: 0.0, False), (lambda bar: 30 * bar / BARS - 15, True)):
        x = _drums(shift)
        song = SimpleNamespace(mix=x, stems={"drums": x}, bpm=BPM, beat0=int(BEAT1 * R), rate=R)
        found = bar_mend.drift_over(song)
        assert (found["song_drift"] > 0 and found["grid_drift"] > 0) is over, found


def test_a_song_whose_first_bars_sit_off_the_grid_is_read_and_counted():
    for late in (0.0, 20.0):
        x = _drums(lambda bar: late if bar < 16 else 0.0)
        song = SimpleNamespace(mix=x, stems={"drums": x}, bpm=BPM, beat0=int(BEAT1 * R), rate=R)
        assert abs(bar_mend.start_offset_ms(song) - late) < 3
        assert bar_mend.drift_over(song)["grid_start"] == (0 if late == 0 else int(np.ceil(bar_mend.start_offset_ms(song) - 8)))


def test_a_reading_that_cannot_be_taken_is_not_known_and_never_wins_over_a_measured_map():
    silent = np.zeros(int(5 * R), np.float32)
    found = bar_mend.drift_over(SimpleNamespace(mix=silent, stems={"drums": silent}, bpm=BPM, beat0=0, rate=R))
    assert set(found.values()) == {None}
    def built(over):
        return SimpleNamespace(report={"bar_check": {"off": []}, "drift_over": over, "max_speed_change_pct": 0.0,
                                       "hit_damage": {"missing": 0, "weaker": 0, "doubled": 0}})

    maps = {"line": built({"grid_drift": None}), "followed": built({"grid_drift": 7})}
    assert bar_mend._fewest(maps, lambda song: bar_mend.damage(song, None, None)) == "followed"


def test_a_slip_at_the_start_is_counted_and_the_first_bars_are_eased(monkeypatch):
    slip = Check("one_tempo", False, 16.06, file_check.DRIFT_LIMIT_MS, "The beat slips 16 ms late by bar 3 (0:06).", 6.0, 3)
    monkeypatch.setattr(bar_mend, "tempo_reading", lambda song: slip)
    asked = {}

    def build(nudges):
        asked["move"] = nudges[0]
        return SimpleNamespace(report={})

    monkeypatch.setattr(bar_mend, "summary", lambda *a: {})
    line = SimpleNamespace(report={"source_s": list(0.5 * np.arange(64))}, bpm=120.0)
    assert bar_mend.eased_start(line, build, lambda song: []) is not None
    at, move = asked["move"]
    assert np.isclose(move[1], 0.03212) and move[-1] == 0 and np.abs(np.diff(move)).max() <= 0.01 + 1e-9
