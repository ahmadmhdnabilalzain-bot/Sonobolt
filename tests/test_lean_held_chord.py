"""A held chord the splitter shares between the vocal and the melody stem is not a voice left in the intro (DJAI-665)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import groove_build, groove_loop, stem_clean

RATE = 22050
BAR = 2 * RATE
T = np.arange(BAR) / RATE


def _tone(notes, vibrato_cents: float = 0.0) -> np.ndarray:
    """Notes with three harmonics each, both channels; ``vibrato_cents`` moves the pitch six times a second."""
    wobble = 2 ** (vibrato_cents / 1200 * np.sin(2 * np.pi * 6.0 * T))
    out = sum(np.sin(2 * np.pi * np.cumsum(f * h * wobble) / RATE) / h for f in notes for h in (1, 2, 3))
    swell = 1.0 + 0.5 * np.sin(2 * np.pi * 1.3 * T)             # a level that moves: a stem is never perfectly still
    return np.stack([out * swell * 0.1] * 2, axis=1).astype(np.float32)


CHORD = _tone((311.0, 466.0, 623.0))
PAD = _tone((208.0, 262.0))
SUNG = _tone((247.0,), vibrato_cents=60.0)


def _case(monkeypatch, audio: list, vocals: list, other: list):
    """A song and a groove of these bars; the intro is the bars as they stand."""
    monkeypatch.setattr(groove_loop, "render_like", lambda x, song, groove: x)
    song = SimpleNamespace(rate=RATE, bar=float(BAR), bpm=120.0,
                           stems={"vocals": np.concatenate(vocals), "other": np.concatenate(other)})
    groove = SimpleNamespace(window_bar=0, n_bars=len(audio), report={}, audio=np.concatenate(audio))
    return song, groove


def test_pitch_movement_tells_a_held_chord_from_singing():
    assert stem_clean.pitch_movement_cents(CHORD[: int(1.2 * RATE)], RATE) < 3.0
    assert stem_clean.pitch_movement_cents(SUNG[: int(1.2 * RATE)], RATE) > 8.0


def test_a_held_chord_shared_with_the_melody_is_not_a_voice(monkeypatch):
    song, groove = _case(monkeypatch, [PAD, PAD + 0.6 * CHORD], [0 * CHORD, CHORD], [PAD, PAD + 0.6 * CHORD])
    assert groove_build._vocal_residues(song, groove)[1] > groove_build.VOCAL_LIMIT_DB      # the plain reading alarms
    check = groove_build.vocal_check(song, groove)
    assert check.passed and "held chord" in check.why and "bar 2" in check.why


@pytest.mark.parametrize("vocal, melody", [
    (SUNG, PAD + 0.6 * SUNG),      # a voice that leaked into the melody: it moves
    (CHORD, PAD),                  # held, but the melody stem does not hold it: nothing says it is an instrument
])
def test_anything_else_stays_a_fault(monkeypatch, vocal, melody):
    song, groove = _case(monkeypatch, [PAD, PAD + 0.6 * vocal], [0 * vocal, vocal], [PAD, melody])
    check = groove_build.vocal_check(song, groove)
    assert not check.passed and check.bar == 2


def test_a_bar_that_also_holds_singing_stays_a_fault(monkeypatch):
    half = BAR // 2
    voc = np.concatenate((CHORD[:half], SUNG[half:]))
    song, groove = _case(monkeypatch, [PAD, PAD + 0.6 * voc], [0 * voc, voc], [PAD, PAD + 0.6 * voc])
    assert not groove_build.vocal_check(song, groove).passed


def test_an_intro_without_the_alarm_is_not_looked_at(monkeypatch):
    song, groove = _case(monkeypatch, [PAD, PAD], [0 * CHORD, 0 * CHORD], [PAD, PAD])
    monkeypatch.setattr(stem_clean, "pitch_movement_cents", lambda *a: pytest.fail("read without an alarm"))
    assert groove_build.vocal_check(song, groove).passed
