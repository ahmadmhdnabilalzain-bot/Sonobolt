import numpy as np

from djai.lean import levels

RATE = 44100


def tone(db, secs=2.0, f=997.0):
    t = np.arange(int(RATE * secs)) / RATE
    x = (10 ** (db / 20) * np.sin(2 * np.pi * f * t)).astype(np.float32)
    return np.stack([x, x], axis=1)


def test_true_peak_catches_intersample_overs():
    # fs/4 sine sampled at 45 degrees: sample peak 0.707, true peak 1.0
    n = np.arange(RATE)
    x = np.sin(np.pi / 2 * n + np.pi / 4).astype(np.float32)
    pcm = np.stack([x, x], 1)
    assert abs(levels.true_peak(pcm) - 1.0) < 0.02
    assert np.abs(pcm).max() < 0.72


def test_peak_trim_targets_minus_three():
    pcm = tone(-6.0)
    assert abs(levels.peak_trim_db(pcm) - 3.0) < 0.05
    assert abs(levels.peak_trim_db(tone(-0.5)) + 2.5) < 0.05


def test_master_limit_holds_ceiling_and_leaves_quiet_audio():
    quiet = tone(-10.0)
    ref = quiet.copy()
    rep = levels.master_limit(quiet, RATE)
    assert rep["fraction_limited"] == 0 and np.allclose(quiet, ref)
    loud = tone(-3.5)
    loud[RATE // 2:RATE // 2 + 2000] *= 2.0     # +6 dB burst, like an overlap sum
    rep = levels.master_limit(loud, RATE)
    assert levels.true_peak_db(loud) <= -3.0 + 1e-3
    assert rep["max_gain_reduction_db"] > 5.0
    # away from the burst the audio is untouched
    assert np.allclose(loud[-RATE // 4:], tone(-3.5)[-RATE // 4:], atol=1e-4)


def test_chunked_long_signal():
    pcm = tone(-3.0, secs=60.0)
    pcm[40 * RATE] = 1.5
    levels.master_limit(pcm, RATE)
    assert levels.true_peak_db(pcm) <= -3.0 + 1e-3


def test_mono_collapse_blocks_the_mix():
    from djai.lean.ears.reference import BLOCKING_CODES, COLLAPSE_CORR
    assert "mono_collapse" in BLOCKING_CODES and COLLAPSE_CORR < -0.5       # the masters' worst held -0.50
