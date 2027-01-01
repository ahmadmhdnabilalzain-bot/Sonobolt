"""Stray notes (``producer.voice_tune``), on made signals: only what is clearly out moves."""
from __future__ import annotations

import shutil

import numpy as np
import pytest
from test_lean_producer_voice import R, song, tone

from djai.lean.producer import voice, voice_tune

needs_rubberband = pytest.mark.skipif(not shutil.which("rubberband"), reason="the rubberband tool is not here")
C_MAJOR = {"kind": "major or minor", "tuning_cents": 0, "notes": []}
SCALE = [261.63, 293.66, 329.63, 349.23, 392.0, 440.0, 493.88]


def singing(*odd, mode=C_MAJOR):
    """A song in C major: 28 held notes of the scale, then the ``odd`` ones (Hz), one to a half bar at 120."""
    notes = [(1 + k // 2, 1 + 2 * (k % 2), 1.6, hz) for k, hz in enumerate([*(SCALE * 4), *odd])]
    s = song(bpm=120, bars=20, notes=notes)
    s.__dict__["mode"] = mode
    object.__setattr__(s, "record_key", "8B")
    return s


def flat(hz: float, cents: float) -> float:
    return hz * 2 ** (-cents / 1200)


def test_a_sour_held_note_is_found_and_only_that():
    found = voice_tune.strays(singing(flat(293.66, 48), 311.13, flat(440, 20)))        # sour D, clean E flat, a lazy A
    assert len(found) == 1 and abs(found[0]["cents"] - 48) < 8 and abs(found[0]["from"] - 15.0) < 0.1


@pytest.mark.parametrize("mode", [{"kind": "quarter-tone mode", "notes": [], "tuning_cents": 0}, {"kind": "not sure"}, {"kind": "hijaz"}])
def test_a_maqam_or_an_unsure_song_is_left_alone(mode):
    assert voice_tune.strays(singing(flat(293.66, 48), mode=mode)) == []


def test_a_habit_and_an_ornament_are_left_alone():
    sour = flat(329.63, 50)
    assert voice_tune.strays(singing(sour, sour, sour)) == []
    s = singing()
    x = s.audio["vocals"]
    y = tone(0.15, flat(293.66, 48))                                        # too short to be a note
    x[-R:-R + len(y)] += y
    assert voice_tune.strays(s) == []


@needs_rubberband
def test_take_moves_the_stray_note_onto_the_scale_when_asked():
    s = singing(flat(293.66, 48))
    plain = voice.take(s, "voice", 15, 16, 120)
    tuned = voice.take(s, "voice", 15, 16, 120, tune=True)
    assert abs(voice.note_of(plain[R // 10:R // 2]) - 61.52) < 0.08 and abs(voice.note_of(tuned[R // 10:R // 2]) - 62.0) < 0.08
    assert np.array_equal(voice.take(s, "voice", 1, 3, 120), voice.take(s, "voice", 1, 3, 120, tune=True))
