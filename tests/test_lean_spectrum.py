"""Spectrum builder, spectrogram strip and source-quality detectors, on signals generated here (no audio in Git)."""
from __future__ import annotations

import json

import numpy as np
import pytest
from scipy.signal import firwin

from djai.lean.analysis import bands, schema, source_quality, spectrum
from djai.lean.ears import bandwidth, hum

RATES = (22050, 44100, 48000)


def _sine(freq, rate, seconds, amp):
    t = np.arange(int(rate * seconds)) / rate
    return amp * np.sin(2 * np.pi * freq * t)


def _noise(rate, seconds, seed=0, sigma=0.1):
    return np.random.default_rng(seed).normal(0.0, sigma, int(rate * seconds))


# ---------------------------------------------------------------- band grid
@pytest.mark.parametrize("rate", RATES)
def test_band_grid_is_contiguous_and_every_band_has_a_bin(rate):
    g = bands.band_edges(rate, 4096, 32)
    e = g["bin_edges"]
    assert len(e) == 33 and np.all(np.diff(e) >= 1)
    assert g["edges_hz"][-1] <= rate / 2
    assert np.all(np.diff(g["edges_hz"]) > 0)


def test_band_edges_in_hz_agree_across_rates_within_one_bin():
    grids = {r: bands.band_edges(r, int(round(4096 * r / 44100)), 24, f_hi=8000.0) for r in RATES}
    ref = grids[44100]
    for r, g in grids.items():
        tol = max(g["bin_hz"], ref["bin_hz"]) * 1.01
        assert np.max(np.abs(g["edges_hz"] - ref["edges_hz"])) <= tol, r


def test_band_grid_is_linear_low_and_log_high():
    w = np.diff(bands.band_edges(44100, 8192, 32)["edges_hz"])
    assert w[-1] / w[-2] == pytest.approx(w[-2] / w[-3], rel=0.15)     # constant ratio at the top (log)
    assert w[6] / w[3] < 2.0                                          # close to constant width near the bottom


def test_band_edges_refuses_more_bands_than_bins_and_bad_ranges():
    with pytest.raises(ValueError):
        bands.band_edges(44100, 64, 200)
    with pytest.raises(ValueError):
        bands.band_edges(44100, 4096, 8, f_lo=5000, f_hi=100)


def test_bands_for_width_is_clamped_and_monotone():
    assert bands.bands_for_width(10) == 8 and bands.bands_for_width(10_000) == 96
    assert bands.bands_for_width(300) <= bands.bands_for_width(600)


def test_white_noise_is_flat_under_mean_and_tilted_under_sum():
    freqs, ms, used = spectrum.power_spectrum(_noise(44100, 20), 44100)
    g = bands.band_edges(44100, used, 32)
    mean = 10 * np.log10(bands.reduce_bands(ms, g["bin_edges"], "mean"))
    assert mean.max() - mean.min() < 1.5
    assert bands.reduce_bands(ms, g["bin_edges"], "sum")[-1] > bands.reduce_bands(ms, g["bin_edges"], "sum")[0]


def test_band_powers_add_up_to_the_signal_mean_square():
    x = _noise(44100, 10, sigma=0.05)
    freqs, ms, used = spectrum.power_spectrum(x, 44100)
    total = bands.reduce_bands(ms, bands.band_edges(44100, used, 32, f_lo=20, f_hi=21500)["bin_edges"]).sum()
    assert 10 * np.log10(total / np.mean(x ** 2)) == pytest.approx(0.0, abs=0.5)


# ---------------------------------------------------------------- calibration
@pytest.mark.parametrize("rate", RATES)
def test_a_minus_6_dbfs_sine_reads_within_half_a_db_in_its_band(rate):
    amp = 10 ** (-6.02 / 20)                      # peak 0.5 -> -6.02 dBFS
    n_fft = 4096
    g = bands.band_edges(rate, n_fft, 32)
    for idx in (4, 12, 20, 27):
        f = float(g["centres_hz"][idx])
        res = spectrum.band_spectrum(_sine(f, rate, 3, amp), rate, 32, n_fft)
        levels = np.array(res["levels_dbfs"])
        assert int(np.argmax(levels)) == idx
        assert levels[idx] == pytest.approx(-6.02, abs=0.5)


def test_full_scale_sine_reads_zero_dbfs_and_silence_reads_the_floor():
    f = float(bands.band_edges(44100, 4096, 32)["centres_hz"][15])
    assert max(spectrum.band_spectrum(_sine(f, 44100, 2, 1.0), 44100)["levels_dbfs"]) == pytest.approx(0.0, abs=0.3)
    assert set(spectrum.band_spectrum(np.zeros(44100), 44100)["levels_dbfs"]) == {spectrum.DB_FLOOR}


def test_stereo_input_is_averaged_and_nan_is_ignored():
    x = _sine(1000, 44100, 1, 0.5)
    res = spectrum.band_spectrum(np.stack([x, x], axis=1), 44100)
    assert max(res["levels_dbfs"]) == pytest.approx(-6.02, abs=0.5)
    x2 = x.copy()
    x2[10] = np.nan
    assert np.all(np.isfinite(spectrum.band_spectrum(x2, 44100)["levels_dbfs"]))


# ---------------------------------------------------------------- strip
def test_strip_value_at_time_follows_a_sweep_within_one_band_and_one_frame():
    rate, seconds = 44100, 6
    t = np.arange(rate * seconds) / rate
    f0, f1 = 200.0, 8000.0
    k = (f1 / f0) ** (1 / seconds)                                     # exponential sweep
    phase = 2 * np.pi * f0 * (k ** t - 1) / np.log(k)
    strip = spectrum.build_strip(0.5 * np.sin(phase), rate)
    edges = np.array(strip["edges_hz"])
    for ti in (1.0, 2.5, 4.0, 5.0):
        f_now = f0 * k ** ti
        expected = int(np.searchsorted(edges, f_now) - 1)
        got = int(np.argmax(strip["data"][int(round(ti * strip["fps"]))]))
        assert abs(got - expected) <= 1, (ti, got, expected)


def test_strip_frame_count_dimensions_and_json_round_trip():
    strip = spectrum.build_strip(_noise(44100, 5), 44100)
    assert strip["data"].shape == (51, 32) and strip["data"].dtype == np.uint8
    doc = json.loads(json.dumps(spectrum.strip_to_json(strip)))
    assert np.array_equal(spectrum.decode_strip(doc), strip["data"])
    assert doc["schema"] == spectrum.STRIP_SCHEMA and len(doc["edges_hz"]) == 33


def test_strip_levels_decode_back_to_the_calibrated_dbfs():
    f = float(bands.band_edges(44100, 4096, 32)["centres_hz"][15])
    strip = spectrum.build_strip(_sine(f, 44100, 3, 0.5), 44100)
    mid = strip["data"][5:25, 15]
    assert spectrum.level_db(mid).mean() == pytest.approx(-6.02, abs=0.5)


def test_four_minute_strip_is_within_the_600_kb_cap_and_scales_linearly():
    rate = 8000                                                         # a low rate keeps the test fast
    x = _noise(rate, 240, sigma=0.05)
    doc = spectrum.strip_to_json(spectrum.build_strip(x, rate, 32, 10))
    size = len(json.dumps(doc, separators=(",", ":")).encode("utf-8"))
    assert size <= spectrum.CAP_BYTES_PER_4_MIN
    assert spectrum.record_block(doc)["bytes"] == size
    assert spectrum.size_cap_bytes(120) == spectrum.CAP_BYTES_PER_4_MIN // 2


def test_a_strip_over_the_cap_is_refused():
    strip = spectrum.build_strip(_noise(8000, 30, sigma=0.05), 8000, 64, 60)      # 64 bands at 60 fps
    with pytest.raises(ValueError, match="cap"):
        spectrum.strip_to_json(strip)


def test_strip_block_validates_in_a_record():
    doc = spectrum.strip_to_json(spectrum.build_strip(_noise(22050, 4), 22050))
    block = spectrum.record_block(doc)
    errors = [e for e in schema.validate({"spectrum": block}) if "spectrum" in e]
    assert errors == []
    assert [e for e in schema.validate({"spectrum": {**block, "bands": "many"}}) if "spectrum" in e]
    assert not [e for e in schema.validate({"spectrum": {"status": "not_run", "reason": "x"}}) if "spectrum" in e]


# ---------------------------------------------------------------- bandwidth
def test_a_16_khz_lowpassed_noise_has_its_cutoff_found_within_500_hz():
    rate = 44100
    x = np.convolve(_noise(rate, 8), firwin(1025, 16000, fs=rate), mode="same")
    r = bandwidth.measure(x, rate)
    assert r["lossy_likely"] is True
    assert abs(r["cutoff_hz"] - 16000) <= 500
    assert abs(r["obw99_hz"] - 16000) <= 500


def test_other_cutoffs_and_rates_are_found():
    for rate, fc in ((48000, 19000), (44100, 12000)):
        x = np.convolve(_noise(rate, 6, seed=3), firwin(1025, fc, fs=rate), mode="same")
        assert abs(bandwidth.measure(x, rate)["cutoff_hz"] - fc) <= 500


def test_full_band_white_noise_and_pink_noise_have_no_cutoff():
    rate, n = 44100, 44100 * 8
    white = _noise(rate, 8)
    spec = np.fft.rfft(white) / np.sqrt(np.maximum(np.fft.rfftfreq(n, 1 / rate), 20.0))
    pink = np.fft.irfft(spec, n)
    for x in (white, pink):
        r = bandwidth.measure(x, rate)
        assert r["cutoff_hz"] is None and r["lossy_likely"] is False


def test_bandwidth_says_so_for_short_and_silent_input_instead_of_guessing():
    short = bandwidth.measure(_noise(44100, 0.2), 44100)
    assert short["status"] == "insufficient_audio" and short["cutoff_hz"] is None and short["obw99_hz"] is None
    assert bandwidth.measure(np.zeros(44100 * 2), 44100)["status"] == "silent"


# ---------------------------------------------------------------- hum
def _hum(rate, seconds, f0, level_db=-40.0, harmonics=(1, 2, 3)):
    t = np.arange(int(rate * seconds)) / rate
    a = 10 ** (level_db / 20)
    return sum(a * np.sin(2 * np.pi * f0 * k * t + k) for k in harmonics)


def test_an_added_50_hz_hum_at_minus_40_dbfs_is_found_and_clean_noise_is_not():
    rate = 44100
    noise = _noise(rate, 8)
    found = hum.detect(noise + _hum(rate, 8, 50.0), rate)
    assert found["hum"] is True and found["mains_hz"] == 50.0
    assert found["level_dbfs"] == pytest.approx(-40.0, abs=1.5)
    assert {50, 100, 150} <= set(found["harmonics"])
    assert hum.detect(noise, rate)["hum"] is False


def test_60_hz_hum_is_told_apart_from_50_hz():
    rate = 48000
    assert hum.detect(_noise(rate, 8, seed=2) + _hum(rate, 8, 60.0), rate)["mains_hz"] == 60.0


def test_a_55_hz_bass_note_and_a_lone_50_hz_tone_are_not_flagged():
    rate = 44100
    noise = _noise(rate, 8, seed=4)
    assert hum.detect(noise + _hum(rate, 8, 55.0, -30.0, (1,)), rate)["hum"] is False
    assert hum.detect(noise + _hum(rate, 8, 50.0, -30.0, (1,)), rate)["hum"] is False


def test_a_brief_hum_is_not_sustained_over_the_track():
    rate = 44100
    x = _noise(rate, 12, seed=5)
    x[: rate * 3] += _hum(rate, 3, 50.0)
    assert hum.detect(x, rate)["hum"] is False


def test_hum_says_insufficient_audio_for_short_input():
    r = hum.detect(_noise(11025, 0.25), 11025)
    assert r["hum"] is None and r["status"] == "insufficient_audio"


def test_the_source_quality_block_validates_in_a_record():
    rate = 44100
    x = np.convolve(_noise(rate, 8), firwin(1025, 16000, fs=rate), mode="same") + _hum(rate, 8, 50.0)
    block = source_quality.build(x, rate)
    assert block["lossy_likely"] is True and block["hum"] is True and block["mains_hz"] == 50.0
    assert not [e for e in schema.validate({"source_quality": block}) if "source_quality" in e]
    json.dumps(block)
