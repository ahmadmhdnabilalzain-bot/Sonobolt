"""Singing laid into the intro stays a fault, whatever it sounds like (DJAI-662, 665).

An exception for "a held chord the splitter shares between the vocal and the melody stem" was tried for one song and
taken out again: it cleared leaked singing with held notes. These made sounds are the ways it let a voice through; any
later exception has to keep every one of them a fault.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import groove_build, groove_loop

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
HELD_NOTE = _tone((247.0,))                                     # a note sung without any vibrato
HALF = BAR // 2

VOICES = {
    "singing": SUNG,
    "a held sung note": HELD_NOTE,
    "a sung chord held still": CHORD,
    "singing over a louder chord": (CHORD + SUNG).astype(np.float32),
    "a chord, then a short syllable": np.concatenate((CHORD[: int(1.5 * RATE)], 5.0 * SUNG[int(1.5 * RATE) : int(1.75 * RATE)], CHORD[int(1.75 * RATE) :])),
}


def _intro(monkeypatch, vocals: np.ndarray, heard: np.ndarray, down_db: float):
    """A two-bar intro whose second bar holds ``heard``, ``down_db`` under its own level, through the melody stem."""
    monkeypatch.setattr(groove_loop, "render_like", lambda x, song, groove: x)
    melody = (PAD + 10 ** (-down_db / 20) * heard).astype(np.float32)
    song = SimpleNamespace(rate=RATE, bar=float(BAR), bpm=120.0,
                           stems={"vocals": np.concatenate((0 * vocals, vocals)), "other": np.concatenate((PAD, melody))})
    groove = SimpleNamespace(window_bar=0, n_bars=2, report={}, audio=np.concatenate((PAD, melody)))
    return song, groove


@pytest.mark.parametrize("down_db", [10, 16])
@pytest.mark.parametrize("voice", VOICES)
def test_nothing_clears_what_the_alarm_hears_of_a_voice_laid_into_the_intro(monkeypatch, voice, down_db):
    song, groove = _intro(monkeypatch, VOICES[voice], VOICES[voice], down_db)
    plain = max(groove_build._vocal_residues(song, groove))
    check = groove_build.vocal_check(song, groove)
    assert check.value == round(float(plain), 1) and check.passed == (plain <= groove_build.VOCAL_LIMIT_DB), check.why


@pytest.mark.parametrize("voice", [v for v in VOICES if v != "a chord, then a short syllable"])
def test_a_voice_close_under_the_intro_is_a_fault(monkeypatch, voice):
    check = groove_build.vocal_check(*_intro(monkeypatch, VOICES[voice], VOICES[voice], 6))
    assert not check.passed and check.bar == 2, check.why


@pytest.mark.parametrize("from_s", [0.0, 1.2])
def test_content_at_the_sides_changes_nothing(monkeypatch, from_s):
    """The alarm reads both channels together (mono): anti-phase content in the vocal stem leaves the value as it is,
    over the whole bar and over its sung end only."""
    wide = np.random.default_rng(0).standard_normal(BAR).astype(np.float32) * 40.0
    side = np.stack([wide, -wide], axis=1) * (np.arange(BAR) >= int(from_s * RATE))[:, None]
    heard = np.concatenate((CHORD[: int(1.2 * RATE)], SUNG[int(1.2 * RATE) :]))
    plain = groove_build.vocal_check(*_intro(monkeypatch, heard, heard, 4.4))
    check = groove_build.vocal_check(*_intro(monkeypatch, (heard + side).astype(np.float32), heard, 4.4))
    assert not check.passed and abs(check.value - plain.value) <= 0.1, (check.value, plain.value)
