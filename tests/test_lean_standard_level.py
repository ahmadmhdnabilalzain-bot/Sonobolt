"""Standard delivery level: meter conformance (EBU Tech 3341 cases 1-5), true peak, and to_standard."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import limiter, loudness, standard_level as sl

SR = 48000
CEIL = -1.3          # CEILING_DBTP - CODEC_MARGIN_DB
KEYS = {"before_lufs", "after_lufs", "gain_db", "max_limiter_reduction_db", "fraction_limited",
        "true_peak_dbtp", "shortfall_lu", "capped", "reason"}


def amp(db: float) -> float:
    return 10.0 ** (db / 20.0)


def stereo(mono: np.ndarray) -> np.ndarray:
    return np.stack([mono, mono], axis=1).astype(np.float32)


def sine(parts, rate: int = SR, freq: float = 1000.0) -> np.ndarray:
    """Stereo in-phase sine; parts = [(peak dBFS, seconds), ...], phase continuous."""
    env = np.concatenate([np.full(int(round(s * rate)), amp(d)) for d, s in parts])
    return stereo(env * np.sin(2 * np.pi * freq * np.arange(len(env)) / rate))


def burst_envelope(n: int, bed_db: float, peak_db: float) -> np.ndarray:
    """Steady bed level with a 5 ms raised-cosine swell up to peak_db once a second."""
    env = np.full(n, amp(bed_db))
    w = int(0.005 * SR)
    bump = np.hanning(w + 1)
    for centre in range(SR // 2 + 12, n - w, SR):     # +12: on a crest of the 1 kHz sine
        lo = centre - w // 2
        env[lo:lo + w + 1] += (amp(peak_db) - amp(bed_db)) * bump
    return env


def peaky(bed_db: float, peak_db: float, seconds: float = 6.0) -> np.ndarray:
    n = int(seconds * SR)
    return stereo(burst_envelope(n, bed_db, peak_db) * np.sin(2 * np.pi * 1000 * np.arange(n) / SR))


def run(x: np.ndarray):
    before = x.copy()
    out, rep = sl.to_standard(x, SR)
    assert np.array_equal(x, before), "input array was modified"
    assert KEYS <= set(rep)
    assert out.shape == x.shape
    assert out.dtype == np.float32
    return out, rep


def assert_one_gain(x, out, rep):
    """out is x times a single constant, the one the report states (to its 2-decimal rounding)."""
    gain = float(np.vdot(x.astype(np.float64), out) / np.vdot(x.astype(np.float64), x))
    np.testing.assert_allclose(out, x * gain, atol=1e-6)
    assert 20 * np.log10(gain) == pytest.approx(rep["gain_db"], abs=0.006)


def assert_on_target(out, rep):
    assert rep["after_lufs"] == pytest.approx(-14.0, abs=0.1)
    assert loudness._lufs(out, SR) == pytest.approx(-14.0, abs=0.1)
    assert rep["shortfall_lu"] == 0.0
    assert not rep["capped"]


def assert_ceiling(out, rep):
    tp = limiter.true_peak_db(out)
    assert tp <= CEIL + 0.05
    assert rep["true_peak_dbtp"] == pytest.approx(tp, abs=0.05)


def test_constants():
    assert (sl.TARGET_LUFS, sl.TOLERANCE_LU, sl.MAX_LIMIT_DB, sl.CEILING_DBTP, sl.CODEC_MARGIN_DB) == (
        -14.0, 0.5, 3.0, -1.0, 0.3)


# ---------------------------------------------------------------- meters

@pytest.mark.parametrize("rate", [44100, 48000])
@pytest.mark.parametrize("parts, expected", [
    ([(-23, 20)], -23.0),
    ([(-33, 20)], -33.0),
    ([(-36, 10), (-23, 60), (-36, 10)], -23.0),
    ([(-72, 10), (-36, 10), (-23, 60), (-36, 10), (-72, 10)], -23.0),
    ([(-26, 20), (-20, 20.1), (-26, 20)], -23.0),
], ids=["case1", "case2", "case3", "case4", "case5"])
def test_ebu_3341_integrated(parts, expected, rate):
    measured = loudness._lufs(sine(parts, rate), rate)
    assert measured == pytest.approx(expected, abs=0.1), f"measured {measured:.3f} LUFS"


@pytest.mark.parametrize("rate", [44100, 48000])
def test_true_peak_between_samples(rate):
    n, fade = rate // 2, rate // 20
    env = np.full(n, amp(-6.0))
    ramp = 0.5 - 0.5 * np.cos(np.pi * np.arange(fade) / fade)
    env[:fade] *= ramp
    env[-fade:] *= ramp[::-1]
    x = stereo(env * np.sin(2 * np.pi * np.arange(n) / 4 + np.pi / 4))
    assert 20 * np.log10(np.abs(x).max()) == pytest.approx(-9.0, abs=0.05)   # samples miss the crest
    tp = limiter.true_peak_db(x)
    assert -6.4 <= tp <= -5.8, f"measured {tp:.3f} dBTP"


# ---------------------------------------------------------------- to_standard

@pytest.mark.parametrize("level", [-24.0, -6.0], ids=["quiet_raised", "loud_lowered"])
def test_static_gain_only(level):
    x = sine([(level, 4)])
    out, rep = run(x)
    assert_on_target(out, rep)
    assert rep["before_lufs"] == pytest.approx(level, abs=0.1)
    assert rep["gain_db"] == pytest.approx(-14.0 - level, abs=0.15)
    assert rep["fraction_limited"] == 0
    assert rep["max_limiter_reduction_db"] == 0
    assert_one_gain(x, out, rep)
    assert_ceiling(out, rep)


def test_level_difference_between_parts_is_kept():
    x = sine([(-30, 4), (-18, 6)])
    out, rep = run(x)
    assert rep["fraction_limited"] == 0
    assert_on_target(out, rep)
    assert_one_gain(x, out, rep)
    cut = 4 * SR
    diff_in = loudness.rms_db(x[cut:]) - loudness.rms_db(x[:cut])
    diff_out = loudness.rms_db(out[cut:]) - loudness.rms_db(out[:cut])
    assert diff_out == pytest.approx(diff_in, abs=0.01)


def test_stereo_balance_kept_without_limiting():
    x = sine([(-22, 4)])
    x[:, 1] *= 0.5
    out, rep = run(x)
    assert rep["fraction_limited"] == 0
    np.testing.assert_allclose(out[:, 1], 0.5 * out[:, 0], atol=1e-5)


def test_peaky_file_is_limited_and_on_target():
    x = peaky(-20.0, -5.3)
    out, rep = run(x)
    assert rep["fraction_limited"] > 0
    assert 0 < rep["max_limiter_reduction_db"] <= 3.05
    assert rep["fraction_limited"] < 0.5
    assert_on_target(out, rep)
    assert_ceiling(out, rep)


def test_very_peaky_file_is_capped():
    x = peaky(-26.0, -1.0)
    out, rep = run(x)
    assert rep["fraction_limited"] > 0
    assert 2.8 <= rep["max_limiter_reduction_db"] <= 3.05
    assert rep["capped"] is True
    assert rep["reason"]
    assert rep["after_lufs"] < -14.5
    assert rep["after_lufs"] == pytest.approx(loudness._lufs(out, SR), abs=0.05)
    assert rep["shortfall_lu"] == pytest.approx(-14.0 - rep["after_lufs"], abs=0.05)
    assert_ceiling(out, rep)


def test_a_single_hit_may_be_limited_deeper_to_reach_the_target():
    """One hit in a minute that needs 4.5 dB: more than MAX_LIMIT_DB, far under RARE_SHARE of the file."""
    x = sine([(-20.0, 60.0)])
    n = int(0.005 * SR)
    x[30 * SR : 30 * SR + n] *= (amp(-8.0 + 20.0 + 3.0 - 20.0) / amp(-20.0)) * np.hanning(n)[:, None].astype(np.float32) + 1
    quiet = sl._level(x, SR, loudness._lufs(x, SR), limiter.peak_envelope(x), sl.MAX_LIMIT_DB, np.zeros(len(x), bool))[1]
    out, rep = run(x)
    assert quiet["capped"] and not rep["capped"]
    assert sl.MAX_LIMIT_DB < rep["max_limiter_reduction_db"] <= sl.RARE_LIMIT_DB + 0.05
    assert_on_target(out, rep)
    assert_ceiling(out, rep)


@pytest.mark.parametrize("bed, peak", [(-20.0, -5.3), (-26.0, -1.0)], ids=["on_target", "capped"])
def test_limiter_is_stereo_linked_and_smooth(bed, peak):
    # Quadrature channels at different levels: the vector norm is never zero, so
    # the gain can be read at every sample, and each channel can be checked alone.
    n = 6 * SR
    env = burst_envelope(n, bed, peak)
    ph = 2 * np.pi * 1000 * np.arange(n) / SR
    x = np.stack([env * np.sin(ph), 0.5 * env * np.cos(ph)], axis=1).astype(np.float32)
    out, rep = run(x)
    assert rep["fraction_limited"] > 0
    assert_ceiling(out, rep)

    ref = x.astype(np.float64) * amp(rep["gain_db"])
    gain = np.linalg.norm(out, axis=1) / np.linalg.norm(ref, axis=1)
    # one gain for both channels
    np.testing.assert_allclose(out, ref * gain[:, None], atol=2e-4)
    assert gain.max() <= 1.0 + 1e-3
    assert -20 * np.log10(gain.min()) == pytest.approx(rep["max_limiter_reduction_db"], abs=0.1)
    # no hard clipping: the gain ramps, it does not follow the waveform
    step = np.abs(np.diff(gain)).max()
    assert step < 0.02, f"largest per-sample gain step {step:.4f}"


def test_silence_untouched():
    x = np.zeros((3 * SR, 2), np.float32)
    out, rep = run(x)
    assert np.array_equal(out, x)
    assert rep["after_lufs"] is None
    assert rep["gain_db"] == 0
    assert rep["fraction_limited"] == 0
    assert rep["reason"]


def test_too_short_untouched():
    x = sine([(-24, 0.3)])
    out, rep = run(x)
    assert np.array_equal(out, x)
    assert rep["before_lufs"] is None
    assert rep["after_lufs"] is None
    assert rep["gain_db"] == 0
    assert rep["reason"]


def test_low_hits_are_not_flattened_to_reach_the_target():
    n = SR * 20
    t = np.arange(n) / SR
    bed = amp(-24.0) * np.sin(2 * np.pi * 1000 * t)
    kick = np.zeros(n)
    for start in range(SR // 2, n - SR, SR):              # a low hit each second, far over the bed
        m = np.arange(int(0.12 * SR))
        kick[start:start + len(m)] = amp(-2.0) * np.sin(2 * np.pi * 60 * m / SR) * np.exp(-m / (0.04 * SR))
    plain, usual = sl.to_standard(stereo(bed + kick), SR)
    assert usual["max_limiter_reduction_db"] > sl.HIT_LIMIT_DB      # asked for nothing, the hits are not held
    out, report = sl.to_standard(stereo(bed + kick), SR, hit_cap=True)
    assert report["max_limiter_reduction_db"] <= sl.HIT_LIMIT_DB + 0.01
    assert report["capped"] and "low drum hits" in report["reason"]
    assert report["after_lufs"] < sl.TARGET_LUFS - sl.SETTLED_LU
