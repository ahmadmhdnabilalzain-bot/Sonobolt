"""Where the switch cannot be timed by its hits, the build's report can still show that there is no join there (DJAI-538, 662):
the intro is the song's own bars running into the entry, the time map runs on through it, and the finish joined nothing."""
from __future__ import annotations

import pytest

from djai.lean import switch_place
from djai.lean.song_check import sheet
from djai.lean.song_check.sheet import FAULT, MISSING, OK, Line


def _report(**over):
    """Entry at bar 10 (from 0); bars of 2 s in the recording; the intro is song bars 2 to 9."""
    rows = [[k * 2.0, 5.0 + k * 2.0] for k in range(20)]
    report = {"groove": {"continuous": True, "segments": [[2, 8, "lead"]]}, "entry_bar": 10, "chosen": "first",
              "trace": [{"stage": "groove_finish:first", "decision": "continuous"}], "one_tempo": {"source_map": rows}}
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


def test_a_map_that_jumps_twenty_ms_at_the_entry_is_a_fault():
    rows = [[k * 2.0, 5.0 + k * 2.0 + (0.020 if k > 10 else 0.0)] for k in range(20)]
    got = _told(_report(one_tempo={"source_map": rows}))
    assert got["switch_timing"].state == FAULT and "jumps 20 ms" in got["switch_timing"].says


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
