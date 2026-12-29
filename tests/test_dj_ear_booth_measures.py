"""The free measures of booth mixes, on synthetic sound."""
import numpy as np
import pytest

pytest.importorskip("scipy")
from tools.dj_ear import booth_measures as m  # noqa: E402

RATE = m.RATE


def _sung(seconds=3.0):
    t = np.arange(int(seconds * RATE)) / RATE
    hz = 220 * 2 ** (np.floor(t * 4) % 5 / 12)
    phase = 2 * np.pi * np.cumsum(hz) / RATE
    return sum(np.sin(k * phase) / k for k in range(1, 9))


def test_voice_matches_itself_and_not_a_monotone():
    voice = _sung()
    flat = sum(np.sin(2 * np.pi * 172 * k * np.arange(len(voice)) / RATE) / k for k in range(1, 9))
    frames = m.voiced_frames(voice, voice, m.loudest(voice))
    same, other = m.voice_match(voice, voice, frames), m.voice_match(flat, voice, frames)
    assert same > 0.99 and other < 0.6
    assert m.voice_match(voice, voice, np.zeros_like(frames)) is None


def _bar():
    n = RATE // 2
    t = np.arange(n) / RATE
    return np.concatenate([np.sin(2 * np.pi * hz * t) * np.exp(-6 * t) for hz in (110, 330, 990, 2970)])


def test_beat_order_is_seen_when_beats_differ():
    bar = _bar()
    n = len(bar) // 4
    mixed = np.concatenate([bar[k * n:(k + 1) * n] for k in (2, 0, 3, 1)])
    written = m.beats_of(bar)
    assert m.beat_margin(m.likeness(written, written)) < -0.2
    assert m.beat_margin(m.likeness(m.beats_of(mixed), written)) > 0.2
    assert m.order_shows(written)


def test_alike_beats_show_no_order():
    beat = _bar()[:RATE // 2]
    assert not m.order_shows(m.beats_of(np.tile(beat, 4)))


def test_threshold_is_between_the_facing_edges():
    assert m.threshold([0.0, 0.1, 0.2], [0.8, 0.9, 1.0]) == pytest.approx(0.5, abs=0.02)
