"""DSP contracts: filter responses at several rates, crossover sums, short and 8-bit inputs, no NaN or -Inf.

All signals are generated here. Where a contract fails on today's code the test says so with the measured
numbers (strict xfail, so it turns red the day the code is fixed and the marker must go).
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.signal import sosfreqz

from djai.lean import waveform
from djai.lean.analysis import source_quality, spectrum
from djai.lean.ears import bandwidth, common, hum

RATES = (22050, 44100, 48000)


def _tone(freq, rate, seconds=3.0, amp=0.5):
    return amp * np.sin(2 * np.pi * freq * np.arange(int(rate * seconds)) / rate)


def _gain_db(y, x):
    sl = slice(len(x) // 4, 3 * len(x) // 4)                         # skip filter edge effects
    return 20 * math.log10(np.sqrt(np.mean(y[sl] ** 2)) / np.sqrt(np.mean(x[sl] ** 2)))


# ---------------------------------------------------------------- filter responses at three rates
@pytest.mark.parametrize("rate", RATES)
def test_band_sos_has_its_minus_3_db_points_on_the_edges_at_every_rate(rate):
    for lo, hi in ((None, 150.0), (150.0, 2500.0), (2500.0, None)):
        sos = common.band_sos(rate, lo, hi, 4)
        for edge in (e for e in (lo, hi) if e):
            _, h = sosfreqz(sos, worN=[edge], fs=rate)
            assert 20 * np.log10(abs(h[0])) == pytest.approx(-3.01, abs=0.2), (rate, lo, hi, edge)


@pytest.mark.parametrize("rate", RATES)
def test_band_sos_stopband_is_20_db_down_one_octave_out(rate):
    low = common.band_sos(rate, None, 150.0, 4)
    high = common.band_sos(rate, 2500.0, None, 4)
    _, hl = sosfreqz(low, worN=[300.0], fs=rate)
    _, hh = sosfreqz(high, worN=[1250.0], fs=rate)
    assert 20 * np.log10(abs(hl[0])) < -20 and 20 * np.log10(abs(hh[0])) < -20


@pytest.mark.parametrize("rate", RATES)
def test_waveform_split_bands_edges_passband_and_stopband_at_every_rate(rate):
    x_edge = {150.0: ("low", "mid"), 2500.0: ("mid", "high")}
    for edge, pair in x_edge.items():
        b = waveform.split_bands(_tone(edge, rate), rate)
        for name in pair:                                               # zero-phase pair: each is -6 dB at the edge
            assert _gain_db(b[name], _tone(edge, rate)) == pytest.approx(-6.02, abs=1.0), (rate, edge, name)
    for freq, home, away in ((60.0, "low", "high"), (800.0, "mid", "low"), (9000.0, "high", "low")):
        x = _tone(freq, rate)
        b = waveform.split_bands(x, rate)
        assert _gain_db(b[home], x) == pytest.approx(0.0, abs=0.6), (rate, freq)
        assert _gain_db(b[away], x) < -40.0, (rate, freq)


def test_filters_do_not_shift_the_signal_when_zero_phase():
    rate = 44100
    x = np.random.default_rng(1).normal(0, 0.1, rate * 2)
    y = waveform.split_bands(x, rate)["mid"].astype(np.float64)
    lags = np.arange(-20, 21)
    corr = [np.dot(x[100 + 20:-100 - 20], np.roll(y, k)[100 + 20:-100 - 20]) for k in lags]
    assert lags[int(np.argmax(corr))] == 0
    z = common.band(x, rate, 150.0, 2500.0, zero_phase=True)
    corr = [np.dot(x[120:-120], np.roll(z, k)[120:-120]) for k in lags]
    assert lags[int(np.argmax(corr))] == 0


@pytest.mark.parametrize("rate", RATES)
def test_the_analysis_spectrum_reads_the_same_level_at_every_rate(rate):
    amp = 10 ** (-12 / 20)
    res = spectrum.band_spectrum(_tone(1000.0, rate, 3, amp), rate)
    assert max(res["levels_dbfs"]) == pytest.approx(-12.0, abs=0.6)


# ---------------------------------------------------------------- crossover sum
def _crossover_deviation_db(rate):
    freqs = np.geomspace(25.0, 0.4 * rate, 48)
    dev = []
    for f in freqs:
        x = _tone(f, rate, 2.0, 0.5)
        dev.append(_gain_db(sum(waveform.split_bands(x, rate).values()), x))
    return np.array(dev), freqs


@pytest.mark.parametrize("rate", RATES)
def test_the_three_band_split_sum_stays_inside_its_measured_envelope(rate):
    """Today's split: sum of the three bands is -0.20 / +0.28 dB (44.1 kHz, tones 25 Hz..0.4 fs). Pins it so it cannot get worse."""
    dev, _ = _crossover_deviation_db(rate)
    assert dev.min() > -0.30 and dev.max() < 0.40, (dev.min(), dev.max())


@pytest.mark.xfail(strict=True, reason="waveform.split_bands sums to -0.197 / +0.275 dB at 44.1 kHz (worst near 127 Hz and "
                   "2.0 kHz), not unity: the band-pass is not power-complementary to its neighbours. Not changed here: "
                   "the waveform PR (#341) is not merged, and the fix (mid = x - low - high) moves the mid band's look.")
def test_the_three_band_split_sums_to_unity_within_0_05_db():
    dev, _ = _crossover_deviation_db(44100)
    assert np.abs(dev).max() < 0.05


def test_the_mix_overlap_split_reconstructs_the_input_exactly():
    overlap = pytest.importorskip("djai.lean.mix.overlap")
    x = np.random.default_rng(2).normal(0, 0.1, (44100, 2)).astype(np.float32)
    low, high = overlap.split_bands(x, 44100)
    assert np.max(np.abs((low + high) - x)) < 1e-5


# ---------------------------------------------------------------- short, 8-bit, silent, 1-sample, DC
def _eight_bit(x):
    return np.round(np.clip(x, -1, 1) * 127.0) / 128.0


FIXTURES = {
    "tone_2713_8bit_11k": _eight_bit(_tone(440.0, 11025, 2713 / 11025, 0.8)),
    "noise_2713_8bit_11k": _eight_bit(np.random.default_rng(3).normal(0, 0.3, 2713)),
    "silence": np.zeros(44100 * 3),
    "one_sample": np.array([0.5]),
    "dc": np.full(44100 * 3, 0.25),
    "dc_short": np.full(300, 0.25),
}


def _rate_of(name):
    return 11025 if name.endswith("11k") else 44100


def _all_finite(obj, path="") -> list[str]:
    bad = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            bad += _all_finite(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            bad += _all_finite(v, f"{path}[{i}]")
    elif isinstance(obj, np.ndarray):
        if obj.dtype.kind in "fc" and not np.all(np.isfinite(obj)):
            bad.append(path)
    elif isinstance(obj, float) and not math.isfinite(obj):
        bad.append(path)
    return bad


@pytest.mark.parametrize("name", FIXTURES)
def test_the_new_analysers_never_raise_and_never_output_nan_or_inf(name):
    x, rate = FIXTURES[name], _rate_of(name)
    outputs = {
        "band_spectrum": spectrum.band_spectrum(x, rate),
        "strip": spectrum.build_strip(x, rate),
        "bandwidth": bandwidth.measure(x, rate),
        "hum": hum.detect(x, rate),
        "source_quality": source_quality.build(x, rate),
        "power_spectrum": spectrum.power_spectrum(x, rate)[1],
    }
    assert _all_finite(outputs) == []
    for key in ("bandwidth", "hum"):
        r = outputs[key]
        if r["status"] != "ok":                                          # not judged: fields are null, not invented
            assert r.get("cutoff_hz") is None and r.get("hum") is None


def test_short_input_fields_that_cannot_be_estimated_are_null_not_invented():
    x = FIXTURES["tone_2713_8bit_11k"]
    assert bandwidth.measure(x, 11025)["obw99_hz"] is None
    assert hum.detect(x, 11025)["hum"] is None
    assert spectrum.band_spectrum(FIXTURES["one_sample"], 44100)["status"] == "insufficient_audio"
    assert spectrum.build_strip(FIXTURES["one_sample"], 44100)["status"] == "insufficient_audio"


def test_the_8_bit_tone_is_still_measured_at_the_right_level_and_band():
    x = FIXTURES["tone_2713_8bit_11k"]
    res = spectrum.band_spectrum(x, 11025, n_bands=16, n_fft=1024)
    assert res["status"] == "ok"
    edges = np.array(res["edges_hz"])
    assert int(np.argmax(res["levels_dbfs"])) == int(np.searchsorted(edges, 440.0) - 1)
    assert max(res["levels_dbfs"]) == pytest.approx(20 * math.log10(0.8), abs=1.0)


def test_silence_and_dc_do_not_look_like_hum_or_a_lossy_cutoff():
    for name in ("silence", "dc"):
        assert hum.detect(FIXTURES[name], 44100)["hum"] is False
        assert bandwidth.measure(FIXTURES[name], 44100)["lossy_likely"] in (None, False)


@pytest.mark.parametrize("name", ["tone_2713_8bit_11k", "noise_2713_8bit_11k", "silence", "dc", "dc_short"])
def test_waveform_columns_are_finite_on_short_8_bit_silent_and_dc_input(name):
    wf = waveform.compute_waveform(FIXTURES[name], _rate_of(name))
    for lvl in wf.levels.values():
        assert all(np.all(np.isfinite(v)) for v in (*lvl.rms.values(), *lvl.peak.values()))


@pytest.mark.xfail(strict=True, raises=ValueError, reason="waveform.compute_waveform raises ValueError ('input vector x must be "
                   "greater than padlen') for inputs of 1..~15 samples: sosfiltfilt needs padlen samples. Not changed here "
                   "(waveform.py is left alone until the waveform PR #341 merges).")
def test_waveform_does_not_raise_on_a_one_sample_input():
    waveform.compute_waveform(FIXTURES["one_sample"], 44100)
