"""Where the switch cannot be timed by its hits, the build's report can still show that there is no join there (DJAI-538, 662):
the intro is the song's own bars running into the entry, the time map runs on through it, and the finish joined nothing."""
from __future__ import annotations

import pytest

from djai.lean import switch_place
from djai.lean.song_check import sheet
from djai.lean.song_check.sheet import FAULT, MISSING, OK, UNSURE, Line


def _report(**over):
    """Entry at bar 10 (from 0); bars of 2 s in the recording; the intro is song bars 2 to 9."""
    report = {"groove": {"continuous": True, "segments": [[2, 8, "lead"]]}, "entry_bar": 10, "chosen": "first",
              "trace": [{"stage": "groove_finish:first", "decision": "continuous"}], "one_tempo": _map()}
    report.update(over)
    return report


def _lines(state=MISSING):
    return [Line("the song", "switch_timing", state, "as read", "the finished file"),
            Line("the song", "grid_switch", MISSING, "not judged", "the finished MP3")]


def _told(report, lines=None):
    return {x.name: x for x in sheet._no_join(lines if lines is not None else _lines(), report)}


def test_the_song_running_into_the_entry_is_read_as_no_join():
    got = _told(_report())
    for name in ("switch_timing", "grid_switch"):
        assert got[name].state == OK and "no join: the recording itself plays through the switch" in got[name].says
        assert "build" in got[name].how
        assert "a cut the report does not record would not be seen" in got[name].says


@pytest.mark.parametrize("over", [
    {"groove": {"continuous": False, "segments": [[2, 8, "lead"]]}},
    {"groove": {"continuous": True, "segments": [[1, 8, "lead"]]}},              # ends a bar short of the entry
    {"trace": [{"stage": "groove_finish:first", "decision": "straight"}]},
    {"trace": []},
    {"one_tempo": {}},
])
def test_without_all_three_the_lines_stay_as_they_were(over):
    got = _told(_report(**over))
    assert got["switch_timing"].state == MISSING and got["grid_switch"].state == MISSING


def _map(later_from=None, by=0.0):
    """The map, the recording ``by`` seconds further from bar line ``later_from`` on."""
    return {"source_map": [[k * 2.0, 5.0 + k * 2.0 + (by if later_from is not None and k >= later_from else 0.0)] for k in range(20)], "bpm": 120.0}


def test_twenty_ms_of_the_recording_left_out_at_the_entry_is_a_fault():
    got = _told(_report(one_tempo={**_map(11, 0.020), "splices": [[20.0, 20.0]]}))
    assert got["switch_timing"].state == FAULT and "20 ms of the recording" in got["switch_timing"].says


def test_a_bar_that_only_runs_longer_is_no_join_and_the_move_is_said():
    got = _told(_report(one_tempo=_map(11, 0.012)))
    assert got["switch_timing"].state == OK and "the player moves here: a bar 12 ms off its neighbours" in got["switch_timing"].says


@pytest.mark.parametrize("over, state", [
    ({"splices": [[20.0, -3.0]]}, UNSURE),                                  # three ms played twice
    ({"half_beat_edits": [{"at_s": 21.0, "beats": 0.5}]}, FAULT),
    ({"bar_shifts": [{"applied": True, "cut_beat": 40, "extra_beats": 2}]}, FAULT),
    ({"bar_shifts": [{"applied": False, "cut_beat": None, "extra_beats": 2}]}, OK),
    ({"splices": [[4.0, 20.0]]}, OK),                                       # nowhere near the entry
])
def test_what_the_report_left_out_or_played_twice_at_the_entry_is_counted(over, state):
    assert _told(_report(one_tempo={**_map(), **over}))["switch_timing"].state == state


def test_a_map_that_runs_backwards_at_the_entry_is_a_fault():
    rows = _map()["source_map"]
    rows[11][1] = rows[10][1] - 0.008
    got = _told(_report(one_tempo={"source_map": rows, "bpm": 120.0}))
    assert got["switch_timing"].state == FAULT and "backwards" in got["switch_timing"].says


def test_a_reading_of_the_finished_file_stays():
    got = _told(_report(), _lines(state=FAULT))
    assert got["switch_timing"].state == FAULT and got["switch_timing"].says == "as read"


@pytest.mark.parametrize("found, state, said", [
    (switch_place.Read(True, 1.0, "one grid"), OK, "one grid"),
    (switch_place.Read(False, 12.0, "12 ms later"), FAULT, "12 ms later"),
    (switch_place.Read(None, None, "not known: the intro has no hits"), MISSING, "not known"),
])
def test_the_laid_beat_has_its_own_line(monkeypatch, found, state, said):
    monkeypatch.setattr(sheet, "_one_grid", lambda report, path: found)
    line = sheet._laid_beat({"beat_added": "under bars 3-4 (own)"}, "x.mp3")
    assert line.name == "laid_beat" and line.state == state and said in line.says


def test_no_laid_beat_no_line():
    assert sheet._laid_beat({}, "x.mp3") is None
