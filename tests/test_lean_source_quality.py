"""Fake-lossless verdict, clipping detector and the record wiring of spectrum and source_quality (synthetic signals)."""
from __future__ import annotations

import json

import numpy as np
import pytest
from scipy.signal import firwin

from djai.lean import analyze
from djai.lean.analysis import record, schema, source_quality, spectrum
from djai.lean.ears import bandwidth, clipping


def _noise(rate, seconds, seed=0, sigma=0.1, channels=1):
    n = int(rate * seconds)
    return np.random.default_rng(seed).normal(0.0, sigma, n if channels == 1 else (n, channels))


def _lowpassed(rate, seconds, fc, seed=0):
    return np.convolve(_noise(rate, seconds, seed), firwin(1025, fc, fs=rate), mode="same")


# ---------------------------------------------------------------- verdict
def test_an_mp3_style_cutoff_is_a_lossy_source_or_a_fake_lossless_by_container():
    x = _lowpassed(44100, 8, 16000)
    assert bandwidth.measure(x, 44100)["verdict"] == "lossy_source"
    assert bandwidth.measure(x, 44100, container_lossless=False)["verdict"] == "lossy_source"
    r = bandwidth.measure(x, 44100, container_lossless=True)
    assert r["verdict"] == "fake_lossless" and abs(r["cutoff_hz"] - 16000) <= 600 and r["drop_db"] >= 25


def test_a_resampled_file_with_its_wall_at_the_original_nyquist_is_upsampled_not_fake():
    x = _lowpassed(96000, 6, 22050)                       # a 44.1 kHz source resampled to 96 kHz
    r = bandwidth.measure(x, 96000, container_lossless=True)
    assert abs(r["cutoff_hz"] - 22050) <= 700 and r["verdict"] == "upsampled"
    y = _lowpassed(48000, 6, 11025)                       # a 22.05 kHz source resampled to 48 kHz
    assert bandwidth.measure(y, 48000, container_lossless=True)["verdict"] == "upsampled"


def test_full_band_noise_has_no_wall_and_a_16_khz_wall_at_44_1_khz_is_never_taken_for_an_upsample():
    assert bandwidth.measure(_noise(44100, 6), 44100, True)["verdict"] == "full_band"
    assert bandwidth.verdict(16000.0, 44100, True) == "fake_lossless"
    assert bandwidth.verdict(16000.0, 96000, True) == "upsampled"


def test_opposite_phase_content_above_the_wall_is_seen_per_channel_and_cancelled_by_a_mono_mean():
    rate = 44100
    left = _lowpassed(rate, 8, 16000)
    side = np.convolve(_noise(rate, 8, seed=5), firwin(1025, [16500, 21000], pass_zero=False, fs=rate), "same")
    stereo = np.stack([left + side, left - side], axis=1)          # L = -R above 16.5 kHz: the mean has no content there
    mean_only = bandwidth.measure(stereo.mean(axis=1), rate)
    assert mean_only["cutoff_hz"] is not None and abs(mean_only["cutoff_hz"] - 16000) <= 600
    per_channel = bandwidth.measure(stereo, rate)["cutoff_hz"]
    assert per_channel is None or per_channel > 20000


def test_a_gentle_rolloff_is_no_wall():
    rate, n = 44100, 44100 * 8
    spec = np.fft.rfft(_noise(rate, 8))
    f = np.fft.rfftfreq(n, 1 / rate)
    spec = spec / np.sqrt(np.maximum(f, 20.0)) * (1.0 / (1.0 + (np.maximum(f - 8000, 0) / 8000) ** 2))   # about 12 dB/oct
    assert bandwidth.measure(np.fft.irfft(spec, n), rate)["cutoff_hz"] is None


# ---------------------------------------------------------------- clipping
def _loud(rate=44100, seconds=4):
    t = np.arange(rate * seconds) / rate
    return 1.6 * np.sin(2 * np.pi * 220 * t) + 0.4 * np.sin(2 * np.pi * 3000 * t)


def test_a_hard_clipped_signal_is_clipped_and_not_scaled():
    r = clipping.detect(np.clip(_loud(), -1, 1), 44100)
    assert r["clipped"] is True and r["scaled"] is False and r["clip_share"] > 0.01 and r["peak_dbfs"] == 0.0


def test_a_hard_clip_turned_down_3_db_is_scaled_clipping():
    r = clipping.detect(np.clip(_loud(), -1, 1) * 10 ** (-3 / 20), 44100)
    assert r["scaled"] is True and r["clipped"] is False and r["peak_dbfs"] == pytest.approx(-3.0, abs=0.01)


def test_unclipped_signals_are_not_flagged_whatever_their_level():
    t = np.arange(44100 * 4) / 44100
    quiet = 0.9 * np.sin(2 * np.pi * 220 * t) + 0.05 * np.sin(2 * np.pi * 3000 * t)
    for x in (quiet, 0.99 * np.sin(2 * np.pi * 50 * t), np.full(44100 * 2, 0.25), _noise(44100, 3, sigma=0.05)):
        r = clipping.detect(x, 44100)
        assert r["clipped"] is False and r["scaled"] is False


def test_clipping_in_one_channel_is_found_and_short_or_silent_input_is_not_judged():
    stereo = np.stack([np.clip(_loud(), -1, 1), 0.3 * _loud()], axis=1)
    assert clipping.detect(stereo, 44100)["clipped"] is True
    assert clipping.detect(np.zeros(5000), 44100)["status"] == "silent"
    short = clipping.detect(np.ones(100), 44100)
    assert short["status"] == "insufficient_audio" and short["clipped"] is None


# ---------------------------------------------------------------- block and record wiring
def test_the_source_quality_block_carries_the_verdict_and_clipping_and_validates():
    rate = 44100
    block = source_quality.compute(_lowpassed(rate, 8, 16000), rate, container_lossless=True)
    assert block["bandwidth_verdict"] == "fake_lossless" and block["clipped"] is False
    assert not [e for e in schema.validate({"source_quality": block}) if "source_quality" in e]
    clipped = source_quality.compute(np.clip(_loud(), -1, 1), rate)
    assert clipped["clipped"] is True and clipped["bandwidth_verdict"] == "full_band"
    json.dumps(block)


def _track(tmp_path, analysis_extra, strip=True):
    d = tmp_path / "t1"
    d.mkdir()
    (d / "analysis.json").write_text(json.dumps({"source": {"sha256": "ab" * 32, "sample_rate": 44100,
                                                            "duration_s": 6.0}, **analysis_extra}))
    if strip:
        doc = spectrum.strip_to_json(spectrum.build_strip(_noise(22050, 6), 22050))
        (d / spectrum.SIDECAR).write_text(json.dumps(doc))
    return d


def test_the_assembler_puts_both_blocks_in_a_valid_record(tmp_path):
    sq = source_quality.compute(_lowpassed(44100, 6, 16000), 44100, True)
    rec = record.assemble(_track(tmp_path, {"source_quality": sq}))
    assert rec["source_quality"]["bandwidth_verdict"] == "fake_lossless"
    assert rec["spectrum"]["file"] == "spectrum.json" and rec["spectrum"]["bands"] == 32 and rec["spectrum"]["frames"] == 61
    assert schema.validate(rec) == []


def test_without_the_stored_data_the_record_has_neither_block_and_no_extra_flags(tmp_path):
    rec = record.assemble(_track(tmp_path, {}, strip=False))
    assert "spectrum" not in rec and "source_quality" not in rec
    assert not [f for f in rec["qa"]["flags"] if f.startswith(("spectrum", "source_quality"))]


def test_a_broken_sidecar_is_a_failed_block_not_a_crash(tmp_path):
    d = _track(tmp_path, {}, strip=False)
    (d / spectrum.SIDECAR).write_text("{not json")
    assert record.assemble(d)["spectrum"]["status"] == "failed"
    (d / spectrum.SIDECAR).write_text(json.dumps({"schema": "other/1"}))
    assert record.assemble(d)["spectrum"]["status"] == "failed"


def test_analyze_writes_the_sidecar_and_the_flags_from_the_decoded_input(tmp_path):
    x = np.stack([_lowpassed(44100, 5, 16000)] * 2, axis=1).astype(np.float32)
    assert analyze._source_quality(x, 44100, tmp_path / "a.wav")["bandwidth_verdict"] == "fake_lossless"
    assert analyze._source_quality(x, 44100, tmp_path / "a.mp3")["bandwidth_verdict"] == "lossy_source"
    analyze._write_spectrum(x, 44100, tmp_path)
    doc = json.loads((tmp_path / spectrum.SIDECAR).read_text())
    assert doc["schema"] == spectrum.STRIP_SCHEMA and doc["frames"] == 51
