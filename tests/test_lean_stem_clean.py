"""stem_clean on a synthetic loop: known instrumental, known vocal, known leak."""

from __future__ import annotations

import numpy as np
import pytest

from djai.lean import stem_clean as sc

RATE = (
    22050  # half rate keeps the file quick; nothing in the module depends on 44.1 kHz
)
BAR = RATE  # one-second bars
BARS = 12


def _stereo(x: np.ndarray) -> np.ndarray:
    return np.repeat(np.asarray(x, np.float32)[:, None], 2, axis=1)


def _db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(x**2) + 1e-12))


def _song(sung: range, leak: float = 0.3) -> tuple[np.ndarray, dict, np.ndarray]:
    """A one-bar loop repeated; a voice (different every bar) over ``sung`` bars, part of it left in ``other``."""
    rng = np.random.default_rng(1)
    t = np.arange(BAR) / RATE
    hit = rng.standard_normal(BAR) * 0.3 * np.exp(-((t % 0.25) / 0.02))
    bass = 0.2 * np.sin(2 * np.pi * 70 * t)
    chord = sum(0.05 * np.sin(2 * np.pi * f * t) for f in (330, 415, 494))
    drums, bass, other = (np.tile(x, BARS) for x in (hit, bass, chord))
    voice = np.zeros(BAR * BARS)
    for i in sung:
        f = 600 + 130 * i  # a new note every bar, as a sung line is
        voice[i * BAR : (i + 1) * BAR] = 0.2 * np.sin(
            2 * np.pi * f * t + 3 * np.sin(2 * np.pi * 5 * t)
        )
    mix = _stereo(drums + bass + other + voice)
    stems = {
        "drums": _stereo(drums),
        "bass": _stereo(bass),
        "other": _stereo(other + leak * voice),
        "vocals": _stereo((1 - leak) * voice),
    }
    return mix, stems, _stereo(drums + bass + other)


def test_silent_vocal_returns_the_raw_mix():
    mix, stems, _ = _song(range(8, 12))
    out = sc.clean_instrumental(mix, stems, RATE, BAR, 5 * BAR, BAR)
    assert out["source"] == "mix"
    assert np.array_equal(out["audio"], mix[BAR : 5 * BAR])


def test_residue_reads_a_known_leak_and_nothing_without_it():
    mix, stems, truth = _song(range(12), leak=0.3)
    a, b = 2 * BAR, 6 * BAR
    voice = stems["vocals"][a:b]
    assert sc.residue_db(truth[a:b], voice, RATE) < -25
    leaked = truth[a:b] + 0.5 * voice
    expected = _db(0.5 * voice) - _db(leaked)
    assert abs(sc.residue_db(leaked, voice, RATE) - expected) < 3


@pytest.mark.parametrize("sung", [range(4, 8), range(12)])
def test_leak_is_reduced_toward_the_truth(sung):
    """With silent repeats to copy levels from, and with every bar sung (median of differing notes)."""
    mix, stems, truth = _song(sung)
    a, b = 4 * BAR, 8 * BAR
    plain = sum(stems[k][a:b] for k in ("drums", "bass", "other"))
    out = sc.clean_instrumental(mix, stems, RATE, a, b, BAR)
    assert out["source"] == "cleaned"
    assert _db(out["audio"] - truth[a:b]) < _db(plain - truth[a:b]) - 3
    assert out["report"]["residue_db"] < out["report"]["residue_plain_db"]
    assert min(out["report"]["repeats"]) >= 3


def test_silent_part_of_a_window_is_the_mix():
    mix, stems, _ = _song(range(6, 12))
    out = sc.clean_instrumental(mix, stems, RATE, 4 * BAR, 8 * BAR, BAR)
    assert np.array_equal(out["audio"][:BAR], mix[4 * BAR : 5 * BAR])


def test_falls_back_to_the_plain_sum_when_cleaning_would_damage(monkeypatch):
    mix, stems, _ = _song(range(12))
    monkeypatch.setattr(
        sc,
        "_clean_bar",
        lambda parts, reps, q, a, b, rate: np.zeros((b - a, 2), np.float32),
    )
    out = sc.clean_instrumental(mix, stems, RATE, 4 * BAR, 8 * BAR, BAR)
    assert out["source"] == "stems"
    assert np.array_equal(
        out["audio"],
        sum(stems[k][4 * BAR : 8 * BAR] for k in ("drums", "bass", "other")),
    )


def test_repeats_are_found_at_the_bar_period():
    _, _, truth = _song(range(0))
    mono = truth.mean(axis=1)
    reps = sc.find_repeats(mono, mono, 3 * BAR, 4 * BAR, BAR, RATE)
    assert len(reps) == sc.REPEAT_MAX
    assert all(abs(r - round(r / BAR) * BAR) <= sc.ALIGN_STEP for r in reps)


def test_window_outside_the_song_is_an_error():
    mix, stems, _ = _song(range(0))
    with pytest.raises(ValueError):
        sc.clean_instrumental(mix, stems, RATE, 0, len(mix) + 1)


def test_stems_at_a_lower_level_are_brought_to_the_mix():
    mix, stems, _ = _song(range(12))
    a, b = 4 * BAR, 8 * BAR
    want = sc.clean_instrumental(mix, stems, RATE, a, b, BAR)
    quiet = {k: 0.7 * v for k, v in stems.items()}          # as separated from a turned-down copy
    got = sc.clean_instrumental(mix, quiet, RATE, a, b, BAR)
    assert got["report"]["stem_gain"] == pytest.approx(1 / 0.7, abs=1e-3)
    assert _db(got["audio"] - want["audio"]) < -60


def test_cancel_leak_takes_out_what_the_vocal_stem_explains_and_leaves_the_rest():
    rng = np.random.default_rng(3)
    voice, band = (rng.normal(0.0, 0.1, (88200, 2)).astype(np.float32) for _ in range(2))
    out = sc.cancel_leak(band + 0.6 * voice, voice)
    assert sc.residue_db(band + 0.6 * voice, voice, 44100) > -10.0 and sc.residue_db(out, voice, 44100) < -20.0
    assert np.sqrt(np.mean((out - band) ** 2)) < 0.3 * np.sqrt(np.mean(band ** 2))
