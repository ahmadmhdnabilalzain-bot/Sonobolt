"""The count at half or double, and the drum pattern that tells which one is felt (DJAI-660). Made-up sound."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean import song_repair as fix  # noqa: E402
from djai.lean.groove_types import Song  # noqa: E402
from djai.lean.song_check import engine, pattern  # noqa: E402
from made_songs import SONGS, make  # noqa: E402

RATE = 44100


def _song(name: str, bars: int = 32) -> Song:
    bpm = SONGS[name].bpm
    parts = {k: v[:int(bars * 240 / bpm * RATE) + 9] for k, v in make(SONGS[name]).items()}
    return Song(parts.pop("mix"), parts, bpm, 0, bars, RATE,
                {"native_bpm": bpm, "beat_one": {"shift_beats": 0, "known": True, "margin": 1.0, "first_choices": {"bass": 0}}})


@pytest.fixture(scope="module")
def hiphop():
    return _song("s02")


@pytest.fixture(scope="module")
def house():
    return _song("c09")


def _read(song: Song):
    return pattern.read(song.instrumental, RATE, song.beat0 / RATE, song.bpm)


def test_the_pattern_is_told_in_our_beats_and_twice_as_long_at_double(hiphop, house):
    here, twice = _read(hiphop), _read(fix.recount(hiphop, 2.0))
    assert here.repeats == 4 and set(here.claps) >= {2.0, 4.0} and 1.0 in here.kicks
    assert twice.repeats == 8 and 3.0 in twice.claps and not {2.0, 4.0} & set(twice.claps)       # the back beat on 3: counted twice as fast as it is felt
    assert _read(house).repeats == 2 and _read(house).kicks == (1.0, 2.0, 3.0, 4.0)


def test_no_drums_no_pattern():
    assert pattern.read(np.zeros((RATE * 60, 2), np.float32), RATE, 0.0, 120.0) is None
    assert pattern.read(np.random.default_rng(1).normal(0, 0.1, (RATE * 60, 2)), RATE, 0.0, 120.0) is None
    assert pattern.read(np.ones((RATE * 5, 2), np.float32), RATE, 0.0, 120.0) is None


def test_double_and_back_is_the_same_song(hiphop):
    twice = fix.recount(hiphop, 2.0)
    assert (twice.bpm, twice.bars, twice.beat0) == (184, 64, 0) and twice.mix is hiphop.mix and twice.report["native_bpm"] == 184
    back = fix.recount(twice, 0.5)
    assert (back.bpm, back.bars, back.beat0) == (92, 32, 0) and back.report["beat_one"]["known"]
    with pytest.raises(ValueError):
        fix.recount(hiphop, 1.5)


def test_at_half_the_right_bar_line_of_two_is_kept(hiphop):
    """Counted at double and from the wrong one of two bar lines: half finds the lines where the chords change."""
    twice = fix.recount(hiphop, 2.0)
    late = replace(twice, beat0=twice.at(1), bars=63)
    back = fix.recount(late, 0.5)
    assert back.beat0 % round(back.bar) in (0, round(back.bar)) or min(back.beat0 % back.bar, back.bar - back.beat0 % back.bar) < 2
    assert back.report["recounted"]["sure"] and back.report["recounted"]["began_on"] == "odd"


def test_where_nothing_changes_beat_one_is_not_called_known():
    x = np.tile(np.random.default_rng(3).normal(0, 0.1, (RATE * 2, 2)).astype(np.float32), (16, 1))
    song = Song(x, {"drums": x * 0, "bass": x * 0, "other": x}, 120.0, 0, 16, RATE, {"beat_one": {"shift_beats": 0, "known": True, "margin": 1.0}})
    assert fix.recount(song, 0.5).report["beat_one"]["known"] is False
    assert fix.recount(song, 2.0).report["beat_one"]["known"] is True


def test_a_shift_and_laid_bars_are_told_by_the_new_count(hiphop):
    song = replace(hiphop, report={**hiphop.report, "beat_one": {"shift_beats": 1, "known": True, "margin": 1.0}, "laid_bars": [{"bars": [10, 12]}]})
    twice, half = fix.recount(song, 2.0), fix.recount(song, 0.5)
    assert twice.report["beat_one"]["shift_beats"] == 2 and twice.report["beat_one"]["known"] and twice.report["laid_bars"][0]["bars"] == [19, 24]
    assert half.report["beat_one"]["known"] is False and half.report["laid_bars"][0]["bars"] == [5, 6]


def test_he_is_offered_it_once_and_only_where_a_tempo_is_left():
    assert engine._tempos({"bpm": 150}, []) == ["count_at_half"] and engine._tempos({"bpm": 75}, []) == ["count_at_double"]
    assert engine._tempos({"bpm": 100}, []) == ["count_at_half", "count_at_double"] and engine._tempos({"bpm": 100}, ["count_at_half"]) == []
