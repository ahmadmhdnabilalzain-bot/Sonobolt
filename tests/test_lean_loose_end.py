"""Where a song leaves its tempo for good, on made songs (no recordings): from there it is to play as recorded."""

from __future__ import annotations

import numpy as np
import pytest

from djai.lean import two_tempo

RATE = 8000


def hits(times, length_s):
    """A low hit at every time."""
    x = np.zeros(int(length_s * RATE), np.float32)
    n = int(0.05 * RATE)
    for k, t in enumerate(times):
        gain, hz = (1.0, 60.0) if k % 4 in (0, 2) else (0.8, 2500.0)
        at = int(round(t * RATE))
        piece = (gain * np.sin(2 * np.pi * hz * np.arange(n) / RATE) * np.hanning(n)).astype(np.float32)
        x[at : at + n] += piece[: len(x) - at]
    return x


def song(bars=48, then=None, silent_s=0.0, scattered_s=0.0):
    """``bars`` at 120 BPM, then: ``then`` = (bars, bpm) of another tempo, seconds of scattered hits that hold no pulse, seconds of nothing."""
    times = list(0.5 + 0.5 * np.arange(4 * bars))
    end = times[-1] + 0.5
    if then:
        more, bpm = then
        times += list(end + 60.0 / bpm * np.arange(4 * more))
        end = times[-1] + 60.0 / bpm
    if scattered_s:
        rng = np.random.default_rng(3)
        at = end
        while at < end + scattered_s:
            times.append(at)
            at += float(rng.uniform(0.17, 0.83))
        end += scattered_s
    return hits(times, end + silent_s + 0.5)


LEFT = 0.5 + 48 * 2.0          # the second at which the 48 bars are over


@pytest.mark.parametrize("ending", [{}, {"silent_s": 14.0}, {"then": (24, 150.0)}])
def test_a_song_that_holds_its_tempo_falls_silent_or_goes_on_at_another_has_no_loose_end(ending):
    assert two_tempo.loose_end(song(**ending), RATE) is None


@pytest.mark.parametrize("ending", [{"then": (10, 133.0)}, {"scattered_s": 20.0}])
def test_a_short_last_stretch_or_one_without_a_beat_is_a_loose_end_from_where_the_tempo_is_left(ending):
    assert two_tempo.loose_end(song(**ending), RATE) == pytest.approx(LEFT, abs=2.1)      # within a bar


def test_a_break_in_the_middle_is_no_loose_end():
    x = song()
    a, b = int(40.5 * RATE), int(48.5 * RATE)                 # four bars without drums, then the beat comes back
    x[a:b] = 0.0
    assert two_tempo.loose_end(x, RATE) is None
