"""Deterministic implementation checks, not evidence of broad genre accuracy."""

import json

import numpy as np
import pytest

from djai.features import analyze_features


SR = 22050


def _assert_finite_bounded(report, duration):
    json.dumps(report, allow_nan=False)
    for frame in report["timbre"]["frames"]:
        assert 0 <= frame["time_seconds"] <= duration + 1e-6
        assert 0 <= frame["low_band_ratio"] <= 1
        assert 0 <= frame["onset_strength"] <= 1
    for time in report["rhythm"]["beats_seconds"]:
        assert 0 <= time <= duration + 1e-6
    for candidate in report["structure"]["boundary_candidates"]:
        assert 0 <= candidate["time_seconds"] <= duration + 1e-6
        assert 0 <= candidate["strength"] <= 1


@pytest.mark.parametrize("samples", [0, 1, 100, SR * 8])
def test_silence_and_empty_do_not_invent_musical_labels(samples):
    report = analyze_features(np.zeros(samples, dtype=np.float32), SR)
    _assert_finite_bounded(report, samples / SR)
    assert report["rhythm"]["status"] == "unavailable"
    assert report["rhythm"]["bpm"] is None
    assert report["rhythm"]["beats_seconds"] == []
    assert report["structure"]["boundary_candidates"] == []
    assert report["timbre"]["chroma_mean"] == [0.0] * 12


def test_regular_pulses_have_expected_tempo_and_beat_spacing():
    duration = 16
    y = np.zeros(SR * duration, dtype=np.float32)
    click_length = int(0.015 * SR)
    click = np.hanning(click_length).astype(np.float32)
    for second in np.arange(0.5, duration - 0.2, 0.5):
        start = int(second * SR)
        y[start:start + click_length] = click
    report = analyze_features(y, SR)
    _assert_finite_bounded(report, duration)
    rhythm = report["rhythm"]
    assert rhythm["status"] == "estimated"
    assert min(abs(rhythm["bpm"] - target) for target in (60, 120, 240)) < 4
    assert rhythm["periodicity_score"] > 0.4
    spacing = np.median(np.diff(rhythm["beats_seconds"]))
    assert min(abs(spacing - target) for target in (0.25, 0.5, 1.0)) < 0.04
    assert len(rhythm["alternatives_bpm"]) >= 1


@pytest.mark.parametrize("kind", ["tone", "noise"])
def test_steady_audio_without_salient_rhythm_abstains(kind):
    time = np.arange(SR * 12) / SR
    if kind == "tone":
        y = (0.2 * np.sin(2 * np.pi * 440 * time)).astype(np.float32)
    else:
        y = np.random.default_rng(19).normal(0, 0.1, len(time)).astype(np.float32)
    report = analyze_features(y, SR)
    _assert_finite_bounded(report, 12)
    assert report["rhythm"]["status"] == "unavailable"


def test_level_and_pitch_change_produces_unlabeled_boundary_candidate():
    time = np.arange(SR * 16) / SR
    y = np.where(time < 8, 0.08 * np.sin(2 * np.pi * 110 * time),
                 0.5 * np.sin(2 * np.pi * 523.25 * time)).astype(np.float32)
    report = analyze_features(y, SR)
    _assert_finite_bounded(report, 16)
    structure = report["structure"]
    assert structure["status"] == "candidates"
    assert any(abs(point["time_seconds"] - 8) < 0.75 for point in structure["boundary_candidates"])
    early = [frame for frame in report["timbre"]["frames"] if 1 < frame["time_seconds"] < 6]
    late = [frame for frame in report["timbre"]["frames"] if 10 < frame["time_seconds"] < 14]
    assert np.mean([frame["low_band_ratio"] for frame in early]) > 0.95
    assert np.mean([frame["low_band_ratio"] for frame in late]) < 0.05
    assert np.mean([frame["rms_dbfs"] for frame in late]) - np.mean([frame["rms_dbfs"] for frame in early]) > 12
    assert "chorus" not in structure


def test_nonfinite_audio_is_rejected():
    with pytest.raises(ValueError, match="non-finite"):
        analyze_features(np.array([0.0, np.nan], dtype=np.float32), SR)


def test_absurd_amplitude_is_rejected_but_ordinary_overshoot_is_preserved():
    with pytest.raises(ValueError, match="1,000,000"):
        analyze_features(np.array([0.0, -1e7], dtype=np.float32), SR)
    time = np.arange(SR * 2) / SR
    y = (2 * np.sin(2 * np.pi * 440 * time)).astype(np.float32)
    original = y.copy()
    report = analyze_features(y, SR)
    _assert_finite_bounded(report, 2)
    np.testing.assert_array_equal(y, original)
    middle = [frame["rms_dbfs"] for frame in report["timbre"]["frames"] if 0.4 < frame["time_seconds"] < 1.6]
    assert all(2.9 < level < 3.1 for level in middle)
