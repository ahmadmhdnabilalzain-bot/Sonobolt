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


def test_what_is_left_without_the_held_partials_is_the_singing():
    level = lambda x: 10 * np.log10(np.mean(np.square(x)) + 1e-12)
    for mix, most in ((CHORD, -15.0), (SUNG, 0.0)):
        rest = stem_clean.unheld_part(mix, RATE, groove_build.HELD_MAX_CENTS)
        assert rest.shape == mix.shape and level(rest[RATE // 2 : -RATE // 2]) - level(mix[RATE // 2 : -RATE // 2]) <= most
    assert level(stem_clean.unheld_part(SUNG, RATE, 4.5)) - level(SUNG) > -3.0


@pytest.mark.parametrize("floor", [0.003, 0.01])
def test_faint_peaks_beside_a_note_do_not_break_its_track(floor):
    """Noise puts small peaks beside every note: a strong note keeps its own track all the same."""
    noise = np.random.default_rng(1).standard_normal((BAR, 2)).astype(np.float32) * floor
    rest = stem_clean.unheld_part(CHORD + noise, RATE, groove_build.HELD_MAX_CENTS)
    middle = slice(RATE // 2, -RATE // 2)
    clean = stem_clean.unheld_part(CHORD, RATE, groove_build.HELD_MAX_CENTS)
    assert np.mean(np.square(rest[middle])) < np.mean(np.square(noise[middle])) + np.mean(np.square(clean[middle])) + 1e-4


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
    monkeypatch.setattr(stem_clean, "unheld_part", lambda *a: pytest.fail("read without an alarm"))
    assert groove_build.vocal_check(song, groove).passed


def _stays_a_fault(monkeypatch, voc: np.ndarray, heard: np.ndarray) -> None:
    """The bar holds ``voc`` in its vocal stem and ``heard`` of it (through the melody stem) in the intro."""
    song, groove = _case(monkeypatch, [PAD, PAD + 0.6 * heard], [0 * voc, voc], [PAD, PAD + 0.6 * heard])
    assert groove_build._vocal_residues(song, groove)[1] > groove_build.VOCAL_LIMIT_DB
    check = groove_build.vocal_check(song, groove)
    assert not check.passed and check.bar == 2, check.why


def test_singing_over_a_louder_held_chord_stays_a_fault(monkeypatch):
    both = (CHORD + SUNG).astype(np.float32)
    _stays_a_fault(monkeypatch, both, both)


def test_a_short_sung_syllable_after_a_chord_stays_a_fault(monkeypatch):
    voc = CHORD.copy()
    a, b = int(1.5 * RATE), int(1.75 * RATE)
    voc[a:b] = 5.0 * SUNG[a:b]
    alone, last = np.zeros_like(voc), slice(BAR - int(1.2 * RATE), BAR)
    alone[a:b] = voc[a:b]                                   # loud enough to raise the alarm by itself
    assert groove_loop.voice_left((PAD + 0.6 * voc)[last], alone[last], RATE) > groove_build.VOCAL_LIMIT_DB
    _stays_a_fault(monkeypatch, voc, voc)


def test_wide_content_cannot_hide_the_singing_the_alarm_hears(monkeypatch):
    """The alarm reads both channels together (mono). Content at the sides must not make the guard skip what it heard."""
    half = int(1.2 * RATE)                      # the chord, then singing with content at the sides
    wide = np.random.default_rng(0).standard_normal(BAR).astype(np.float32) * 40.0
    side = np.stack([wide, -wide], axis=1) * (np.arange(BAR) >= half)[:, None]
    heard = np.concatenate((CHORD[:half], SUNG[half:]))
    voc, last = (heard + side).astype(np.float32), slice(BAR - int(1.2 * RATE), BAR)
    mixed = (PAD + 0.6 * heard)[last]
    assert stem_clean.residue_db(mixed, voc[last], RATE) <= groove_build.VOCAL_LIMIT_DB < groove_loop.voice_left(mixed, voc[last], RATE)
    monkeypatch.setattr(groove_loop, "SPLIT_STEM_DB", -100.0)      # the melody stem holds it all: only the guard is tried
    song, groove = _case(monkeypatch, [PAD, PAD + 0.6 * heard], [0 * voc, voc], [PAD, PAD + 0.6 * heard])
    assert not groove_build.vocal_check(song, groove).passed
