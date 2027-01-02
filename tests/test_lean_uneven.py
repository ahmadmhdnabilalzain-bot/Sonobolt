"""Unevenness that we made: the recording's own drum hits in the recording and in the finished file (DJAI-662)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import uneven

RATE, BEAT, BARS = 22050, 0.5, 12
GRID = 1.0 + BEAT * np.arange(4 * BARS).reshape(BARS, 4)          # the straight beats of the finished file
BASE = GRID + 3.0                                                 # where the recording has them: three seconds later


def audio(hits):
    x = np.zeros(int((1.0 + BEAT * 4 * BARS + 6.0) * RATE), np.float32)
    t = np.arange(int(0.06 * RATE)) / RATE
    burst = (np.sin(2 * np.pi * 120 * t) * np.exp(-t * 60)).astype(np.float32)
    for at in np.ravel(hits):
        if np.isfinite(at):
            x[int(round(at * RATE)):int(round(at * RATE)) + len(burst)] += burst
    return x


def read(rec_hits, file_hits):
    places = [(bar + 9, bar, BASE[bar], GRID[bar]) for bar in range(BARS)]
    return uneven.read(audio(rec_hits), audio(rec_hits), audio(file_hits), RATE, places)


def moved(hits, bar, beats, seconds):
    out = hits.copy()
    out[bar, list(beats)] += seconds
    return out


def test_hits_left_where_they_were_are_even():
    found = read(BASE, GRID)
    assert (found["verdict"], found["off"], found["unknown"]) == ("ok", [], []) and found["worst_ms"] < 3


@pytest.mark.parametrize("beats, seconds", [((1, 2), 0.04), ((0, 1, 2, 3), 0.1), ((3,), -0.03)])
def test_hits_we_moved_are_a_fault_with_the_bar(beats, seconds):
    found = read(BASE, moved(GRID, 5, beats, seconds))
    assert found["verdict"] == "fault" and [row["bar"] for row in found["off"]] == [14], found
    assert abs(found["worst_ms"] - 1000 * abs(seconds)) < 8


def test_a_loose_player_made_straighter_or_left_as_played_is_no_fault():
    loose = np.random.default_rng(3).uniform(-0.025, 0.025, BASE.shape)
    assert read(BASE + loose, GRID)["verdict"] == "ok"
    assert read(BASE + loose, GRID + loose)["verdict"] == "ok"


def test_a_move_over_a_silent_beat_is_no_fault_and_a_bar_with_too_few_hits_is_not_known():
    rec, file = BASE.copy(), GRID.copy()
    rec[4, 2] = file[4, 2] = np.nan                         # nothing is struck there: a step handed over it is not heard
    rec[7, 1:] = file[7, 1:] = np.nan                       # one hit in the bar
    found = read(rec, file)
    assert found["verdict"] == "ok" and found["unknown"] == [{"bar": 16, "song_bar": 8, "hits": 1}], found


def test_without_a_hit_nothing_is_claimed():
    none = np.full(BASE.shape, np.nan)
    assert read(none, none)["verdict"] == "not known"


def test_a_hit_a_sixteenth_beside_a_beat_is_not_that_beat_struck():
    rec, file = BASE.copy(), GRID.copy()
    for bar, beat in ((5, 3), (6, 3)):                        # nothing on the beat, a stroke a sixteenth before it
        rec[bar, beat] -= BEAT / 4
        file[bar, beat] -= BEAT / 4
    found = read(rec, file)
    assert (found["verdict"], found["off"]) == ("ok", []), found
