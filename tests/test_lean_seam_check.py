"""The join of a new phase against the song's own bar lines (DJAI-660)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import seam_check

RATE, BAR = 22050, 2.0
N = int(BAR * RATE)


def _song(bars: int = 24) -> dict[str, np.ndarray]:
    """A click on every beat, a bass note a bar that ends before the line, a melody of two notes a bar."""
    t, parts = np.arange(bars * N) / RATE, {k: np.zeros(bars * N) for k in ("drums", "bass", "other", "vocals")}
    hit = np.random.default_rng(1).standard_normal(900) * np.exp(-np.arange(900) / 150)
    for beat in range(4 * bars):
        parts["drums"][beat * N // 4:][:900] += 0.6 * hit
    for bar in range(bars):
        a, b = bar * N, bar * N + int(0.9 * N)
        fade = np.minimum(1, np.minimum(np.arange(b - a), np.arange(b - a)[::-1]) / 400)
        parts["bass"][a:b] = 0.3 * np.sin(2 * np.pi * (55, 62)[bar % 2] * t[a:b]) * fade
        parts["other"][a:b] = 0.1 * np.sin(2 * np.pi * (440, 523)[bar % 2] * t[a:b]) * fade
    return parts


def _read(a: dict, b: dict, k: int = 12, at_b: int | None = None) -> seam_check.Seam:
    line, at_b = k * N, k * N if at_b is None else at_b
    made = {name: np.concatenate((x[:line], b[name][at_b:])) for name, x in a.items()}
    lines = list(range(0, len(made["drums"]), N))
    return seam_check.read(sum(made.values()), made, RATE, lines, k, (a, line), (b, at_b))


def test_a_join_where_nothing_sounds_is_whole():
    song = _song()
    found = _read(song, song, at_b=14 * N)
    assert found.faults == () and found.open == () and abs(found.beat_ms) < 3


@pytest.mark.parametrize("part, hz", [("vocals", 300.0), ("bass", 82.0)])
def test_a_held_sound_cut_there_is_named(part, hz):
    song, other = _song(), _song()
    a, b = 12 * N - RATE // 2, 12 * N + RATE // 2
    song[part][a:b] = 0.3 * np.sin(2 * np.pi * hz * np.arange(b - a) / RATE)
    found = _read(song, other)
    assert any(seam_check.NAMES[part] in f and "cut off" in f for f in found.faults)
    assert any("middle of a sound" in f for f in _read(other, song).faults)
    assert not [f for f in _read(song, song).faults if "cut" in f or "middle" in f]           # it rings on: nothing is cut


def test_a_beat_that_steps_and_a_level_that_jumps_are_named():
    song = _song()
    late = {k: np.roll(x, int(0.04 * RATE)) for k, x in song.items()}
    assert any("the beat steps by +40 ms" in f for f in _read(song, late).faults)
    bed = 0.05 * np.sin(2 * np.pi * 200 * np.arange(len(song["other"])) / RATE)
    song["other"] = song["other"] + bed
    assert not [f for f in _read(song, song).faults if "level" in f]
    assert any("level jumps" in f for f in _read(song, {k: 8 * x for k, x in song.items()}).faults)


def test_what_cannot_be_read_is_said():
    song = _song(6)
    song["drums"][:] = 0
    assert len(_read(song, song, k=3).open) == 2
