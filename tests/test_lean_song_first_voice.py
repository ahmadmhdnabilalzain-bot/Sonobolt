"""The sheet holds what the word reading says of a song's beginning against the voice itself (DJAI-660). Planted: a first listen that misses the first verse."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.song_check import sheet

RATE, BAR = 44100, 2.0                             # 120 BPM; the file: 8 bars of intro, the song from bar 9


def _voice(*spans, bars=40):
    """Seconds of a voice sung in phrases of a bar and a half with half a bar of rest; ``spans`` in bars from 1."""
    x = np.zeros((int(bars * BAR * RATE), 2), np.float32)
    noise = 0.1 * np.random.default_rng(2).standard_normal(x.shape).astype(np.float32)
    for a, b in spans:
        i, j = int((a - 1) * BAR * RATE), int((b - 1) * BAR * RATE)
        x[i:j] = noise[i:j]
    return x


SUNG = [(8.7, 10.4), (11, 12.5), (13, 14.5), (15, 16.5), (17, 18.5), (19, 20.5), (21, 24.5)]


def _deck(*spans):
    return SimpleNamespace(vocals=_voice(*spans), bpm=120.0, info={}, bar_frames=[int(k * BAR * RATE) for k in range(41)])


def _report(**more):
    return {"one_tempo": {"native_bpm": 120.0, "gap_words": {"stretches": [[1, 2]], "words": 13}}, "entry_source_s": 30.0, "origin": {}, **more}


def _lines(first=16.6):
    return [sheet.Line("intro", "lyric_before_entry", sheet.OK, "no line of the song is cut: the first matched lyric line starts at bar 16.6", "by the build", first, 9),
            sheet.Line("words and sections", "intro_1", sheet.OK, "intro 1 from bar 9 to 16, sure: high", "x"),
            sheet.Line("words and sections", "verse_1", sheet.OK, "verse 1 from bar 17 to 24, sure: high", "x")]


def test_a_missed_first_verse_is_told_as_voice_and_not_as_no_singing(monkeypatch):
    theirs = _voice(*[(a + 7, b + 7) for a, b in SUNG], bars=50)                          # the recording: the entry (bar 9) at 30 s, which is its bar 16
    monkeypatch.setattr(sheet.audio_io, "load", lambda _: theirs)
    line, intro, verse = sheet._voice_against_words(_lines(), _report(origin={"vocals": "v.wav"}), _deck(*SUNG))
    assert line.state == sheet.OK and line.value == pytest.approx(8.7, abs=0.05) and "from bar 8.7 on, 1.2 beats before the entry" in line.says
    assert "voice here, words not matched" in line.says and "13 words" in line.says and "a later line or a repeat" in line.says and "nothing sung is cut" in line.says
    assert intro.state == sheet.UNSURE and "a voice sings there" in intro.says and verse == _lines()[2]


EARLY = (14.2, 17.4)                                                                        # sung from 1.5 bars before the place the deck's voice starts


@pytest.mark.parametrize("in_the_file, state", [(1.0, sheet.OK), (0.0, sheet.FAULT)])
def test_a_line_is_cut_only_when_the_finished_file_does_not_have_it(monkeypatch, in_the_file, state):
    """The deck's voice is silent before the entry even where the intro sings the pickup: the file itself is asked."""
    theirs = _voice(EARLY, *[(a + 7, b + 7) for a, b in SUNG[1:]], bars=50)
    monkeypatch.setattr(sheet.audio_io, "load", lambda _: theirs)
    file = np.zeros(int(40 * BAR * RATE), np.float32)
    song = theirs.mean(axis=1)[int(7 * BAR * RATE):][:len(file)]                                   # bar 9 of the file is bar 16 of the recording
    file[:len(song)] = 0.9 * song
    file[:int(7.7 * BAR * RATE)] *= in_the_file
    file += 0.02 * np.random.default_rng(3).standard_normal(len(file)).astype(np.float32)
    report = {**_report(origin={"vocals": "v.wav"}), "beat1_s": 0.0}
    line = sheet._voice_against_words(_lines(), report, _deck(*SUNG), file)[0]
    assert line.state == state and ("it is in the finished file there too" in line.says) is (state == sheet.OK) and ("is cut:" in line.says) is (state == sheet.FAULT)
    assert sheet._voice_against_words(_lines(), report, _deck(*SUNG), None)[0].state == sheet.UNSURE            # not known is not a fault


def test_without_the_recording_it_stays_open():
    line = sheet._voice_against_words(_lines(), _report(), _deck(*SUNG))[0]
    assert line.state == sheet.UNSURE and "voice here" in line.says


def test_a_song_that_begins_where_the_words_say_is_left_as_it_is():
    late = [s for s in SUNG if s[0] > 16.5]
    assert sheet._voice_against_words(_lines(), _report(), _deck(*late)) == _lines()
    whisper = _deck(*late)
    whisper.vocals[: int(14 * BAR * RATE)] += 0.03 * _voice((9, 15))[: int(14 * BAR * RATE)]       # what the separator lets through is no singing
    assert sheet._voice_against_words(_lines(), _report(), whisper) == _lines()
    assert sheet._voice_against_words(_lines(), _report(), None) == _lines()
