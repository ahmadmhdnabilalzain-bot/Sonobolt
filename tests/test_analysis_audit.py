"""Upload silence audit on synthetic audio; plus the attack-rise check against an envelope-peak placement."""
from __future__ import annotations

import numpy as np
import pytest
from timing_synth import SR, kick, kick_train

from djai.lean.analysis import attack as A
from djai.lean.analysis import audit as AU


def _tone(sec, amp=0.1):
    t = np.arange(int(sec * SR)) / SR
    return amp * np.sin(2 * np.pi * 220 * t)


def test_zero_music_zero_music_zero_spans_found_within_100_ms():
    z = lambda s: np.zeros(int(s * SR))
    x = np.concatenate([z(4), _tone(5), z(3), _tone(5), z(2)])
    r = AU.silence_report(x, SR)
    assert r["lead_s"] == pytest.approx(4.0, abs=0.1) and r["tail_s"] == pytest.approx(2.0, abs=0.1)
    assert len(r["gaps"]) == 1 and r["gaps"][0]["start_s"] == pytest.approx(9.0, abs=0.1)
    assert r["gaps"][0]["end_s"] == pytest.approx(12.0, abs=0.1) and r["longest_gap_s"] == pytest.approx(3.0, abs=0.1)
    assert r["digital_zero_share"] == pytest.approx(9 / 19, abs=0.01)


def test_floor_convention_dither_is_silence_and_minus_50_is_not():
    rng = np.random.default_rng(0)
    dither = 10 ** (-90 / 20) * rng.normal(size=SR * 6)
    assert AU.silence_report(dither, SR)["lead_s"] == pytest.approx(6.0)
    quiet = 10 ** (-50 / 20) * np.sqrt(2) * np.sin(2 * np.pi * 300 * np.arange(SR * 6) / SR)   # RMS -50 dBFS
    r = AU.silence_report(quiet, SR)
    assert r["lead_s"] == 0.0 and r["valid_share"] == 1.0 and r["gaps"] == []


def test_short_gap_is_not_a_gap_and_all_silent_file_is_all_lead():
    x = np.concatenate([_tone(2), np.zeros(int(0.5 * SR)), _tone(2)])
    assert AU.silence_report(x, SR)["gaps"] == []
    r = AU.silence_report(np.zeros(SR * 3), SR)
    assert r["lead_s"] == 3.0 and r["tail_s"] == 0.0 and r["digital_zero_share"] == 1.0
    assert AU.silence_report(np.zeros(0), SR)["valid"] == []


def test_valid_flags_let_tempo_windows_skip_silence_and_stereo_works():
    x = np.concatenate([_tone(6), np.zeros(6 * SR), _tone(6)])
    r = AU.silence_report(np.stack([x, x], axis=1), SR)
    assert AU.window_valid(r, 0, 6) and not AU.window_valid(r, 6.5, 11.5) and AU.window_valid(r, 12, 18)
    assert not AU.window_valid(r, 100, 106)


def test_level_change_moves_the_report_exactly():
    x = np.concatenate([np.zeros(SR), _tone(3, 0.1)])
    a = AU.silence_report(x, SR)
    b = AU.silence_report(0.001 * x, SR)                       # -60 dB: the music now sits below the floor
    assert a["lead_s"] == pytest.approx(1.0, abs=0.1) and b["lead_s"] == pytest.approx(4.0)


def test_attack_rise_is_not_late_like_an_envelope_peak_fold():
    # study: folding a rectified-envelope peak was a median 10.5 ms late. The 10 % rise stays within 2.5 ms,
    # while the smoothed-envelope maximum of the same kick sits several ms after the onset.
    x, ons = kick_train(attack_ms=3.0)
    err = (A.attack_times(x, SR, ons - 0.005) - ons) * 1000
    assert np.abs(np.median(err)) < 2.5
    env = A.energy_envelope(x, SR)
    k = int(ons[3] * SR)
    peak_late = (np.argmax(env[k - 200:k + 1500]) - 200) / SR * 1000
    assert peak_late > 3.0 and abs(np.median(err)) < peak_late
