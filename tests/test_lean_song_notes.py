"""Timing by notes for a song whose drums say nothing (DJAI-660). Made-up songs, a stretch moved on purpose."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean import remade  # noqa: E402
from djai.lean.groove_types import Song  # noqa: E402
from djai.lean.song_check import dj, notes, sheet  # noqa: E402
from made_songs import SONGS, make  # noqa: E402

RATE = 44100


@pytest.fixture(scope="module")
def song():
    parts = make(SONGS["w07"])
    return {k: parts[k] for k in ("bass", "other")}, np.arange(57) * 240 / 112


def test_a_song_in_time_reads_in_time(song):
    got = notes.read(song[0], RATE, song[1])
    assert got.judged and abs(got.worst_ms) < 3 and {b.part for b in got.blocks} == {"bass", "other"}


@pytest.mark.parametrize("ms", [15, 25, 40])
def test_a_moved_stretch_is_found_where_it_is(song, ms):
    stems, lines = song
    got = notes.read(notes.moved(stems, RATE, lines[16], lines[32], ms), RATE, lines)
    assert got.worst_bar == 17 and got.worst_ms == pytest.approx(ms, abs=3) and got.both


def test_a_late_part_all_through_is_no_fault(song):
    stems, lines = song
    late = {**stems, "other": np.concatenate((np.zeros((int(0.03 * RATE), 2), np.float32), stems["other"]))}
    assert abs(notes.read(late, RATE, lines).worst_ms) < 3


def test_what_has_no_notes_is_not_judged(song):
    t = np.arange(RATE * 60) / RATE
    held = np.repeat((0.1 * np.sin(2 * np.pi * 110 * t))[:, None], 2, axis=1).astype(np.float32)
    got = notes.read({"bass": held, "other": held * 0}, RATE, np.arange(31) * 2.0)
    assert not got.judged and got.why


def _lines(judged, found):
    return sheet._timed_by_notes({"checks": [{"name": "song_drift", "judged": judged}], "notes_timing": found})


def _found(worst, both, judged=True):
    blocks = ({"part": "bass", "first_bar": 17, "starts": 90, "r": 0.7, "late_ms": worst},)
    return {"judged": judged, "blocks": blocks if judged else (), "worst_ms": worst, "worst_bar": 17, "both": both, "why": "no notes"}


def test_the_sheet_reads_notes_only_where_drums_fail_and_a_fault_needs_both_parts():
    assert _lines(True, _found(40.0, True)) == []
    states = {(ms, both): _lines(False, _found(ms, both))[0].state for ms, both in ((9.0, False), (15.0, True), (30.0, False), (-30.0, True))}
    assert states == {(9.0, False): sheet.OK, (15.0, True): sheet.UNSURE, (30.0, False): sheet.UNSURE, (-30.0, True): sheet.FAULT}
    assert _lines(False, _found(30.0, True))[0].bars == (25,)                        # bar 17 of the song part is bar 25 of the file


def test_a_song_nothing_can_time_never_counts_as_clean():
    drums = sheet.Line("quantizing", "song_drift", sheet.MISSING, "x", "x")
    for found, open_ in ((None, True), (_found(None, False, judged=False), True), (_found(5.0, False), False)):
        seen = sheet.Sheet("1", "x", 100.0, 56, (drums, *_lines(False, found)))
        assert dj.untimed(seen) is open_ and any("could time the song" in x for x in dj.against_approval(seen)) is open_
    assert not dj.untimed(sheet.Sheet("1", "x", 100.0, 56, ()))


def test_a_kept_song_can_be_tried_with_planted_moves(song, tmp_path, capsys):
    stems, _ = song
    remade.save(tmp_path / "remade", Song(sum(stems.values()), stems, 112.0, 0, 56, RATE, {}))
    assert notes.main([str(tmp_path / "remade"), "--entry-bar", "8"]) == 0
    said = capsys.readouterr().out
    assert "judged True" in said and "block from bar 17 moved 25 ms: read 2" in said
