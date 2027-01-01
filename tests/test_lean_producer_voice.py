"""The song's own sound in a remix (``producer.voice``), on made signals; nothing here says how it sounds."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.booth.song import DeckSong
from djai.lean.producer import voice

R = 44100
needs_rubberband = pytest.mark.skipif(not __import__("shutil").which("rubberband"), reason="the rubberband tool is not here")


def tone(seconds: float, hz: float = 220.0, level: float = 0.2) -> np.ndarray:
    """A sung note: harmonics with a short attack and release."""
    t = np.arange(int(seconds * R)) / R
    x = sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 9))
    x *= level * np.clip(t / 0.01, 0, 1) * np.clip((seconds - t) / 0.03, 0, 1)
    return np.repeat(x[:, None], 2, axis=1).astype(np.float32)


def song(bpm: float = 100.0, bars: int = 8, notes: tuple = (), words: list | None = None, folder=None) -> DeckSong:
    """A song whose voice sings at ``(bar, beat, beats, hz)``; bars and beats from 1."""
    beat = 60.0 * R / bpm
    voiced = np.zeros((int(bars * 4 * beat), 2), np.float32)
    for bar, at, beats, hz in notes:
        a = int(((bar - 1) * 4 + at - 1) * beat)
        y = tone(beats * 60.0 / bpm, hz)
        voiced[a:a + len(y)] += y[:len(voiced) - a]
    nothing = np.zeros_like(voiced)
    audio = {"mix": voiced, "instrumental": nothing, "beat_bass": nothing, "vocals": voiced, "drums": nothing, "bass": nothing, "other": nothing}
    return DeckSong("t", bpm, 0, bars, audio, folder=folder)


def onsets(x: np.ndarray, level: float = 0.04) -> list[float]:
    """Seconds where sound begins after at least 60 ms below ``level``."""
    loud = np.abs(x).max(axis=1) > level
    at = np.flatnonzero(loud)
    if not len(at):
        return []
    return [float(at[0] / R)] + [float(b / R) for a, b in zip(at[:-1], at[1:]) if b - a > 0.06 * R]


@needs_rubberband
@pytest.mark.parametrize("bpm, stretch", [(122.0, 1), (101.7, 1), (130.0, 2), (100.0, 0.5)])
def test_a_take_has_the_exact_length_and_its_notes_land_on_the_grid(bpm, stretch):
    s = song(bpm=96.0, notes=[(1, 1, 0.8, 220), (1, 3, 0.8, 247), (2, 2, 0.8, 262)])
    y = voice.take(s, "voice", 1, 3, bpm, stretch)
    assert y.shape == (int(round(2 * stretch * 4 * 60 * R / bpm)), 2) and y.dtype == np.float32
    beat = 60.0 / bpm * stretch
    got = onsets(y)
    assert len(got) == 3
    assert np.allclose(got, [0, 2 * beat, 5 * beat], atol=0.025)


def test_a_take_refuses_what_it_cannot_make():
    s = song(notes=[(1, 1, 1, 220)])
    with pytest.raises(ValueError):
        voice.take(s, "voice", 2, 1, 120)
    with pytest.raises(ValueError):
        voice.take(s, "voice", 1, 2, 120, stretch=3)
    with pytest.raises(ValueError):
        voice.take(s, "voice", 1, 2, 120, pitch=7)
    with pytest.raises(ValueError):
        voice.take(s, "lead", 1, 2, 120)
