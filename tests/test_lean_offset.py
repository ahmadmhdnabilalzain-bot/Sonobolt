"""The warning that line starts sit off the voice, on made-up voice (DJAI-569)."""
import numpy as np

from djai.lean.structure import offset

RATE = 16000
STARTS = [2.0, 5.3, 9.1, 12.0, 16.4, 21.0, 23.9, 29.5, 33.0, 38.8, 42.1, 47.7, 51.2, 57.0]


def voice(starts):
    x = np.zeros(65 * RATE, np.float32)
    for t in starts:
        x[int(t * RATE):int((t + 1.2) * RATE)] = 0.3
    return x


def test_starts_on_the_voice_raise_nothing():
    assert offset.moved_by(voice(STARTS), RATE, STARTS) is None


def test_starts_moved_together_are_found_with_their_sign():
    assert abs(offset.moved_by(voice(STARTS), RATE, [t - 1.4 for t in STARTS]) - 1.4) < 0.2
    assert abs(offset.moved_by(voice(STARTS), RATE, [t + 1.0 for t in STARTS]) + 1.0) < 0.2


def test_few_lines_or_silence_say_nothing():
    assert offset.moved_by(voice(STARTS), RATE, [t - 1.4 for t in STARTS[:5]]) is None
    assert offset.moved_by(np.zeros(10 * RATE, np.float32), RATE, STARTS) is None
