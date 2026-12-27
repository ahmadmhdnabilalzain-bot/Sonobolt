"""``analysis.autogain`` against signals with known loudness and peaks (synthetic only)."""
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from djai.lean.analysis import autogain

pytest.importorskip("pyloudnorm")
RATE = 44100


def sine(hz: float, peak_db: float, seconds: float = 5.0, phase: float = 0.0) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    x = 10 ** (peak_db / 20) * np.sin(2 * np.pi * hz * t + phase)
    return np.stack([x, x], axis=1).astype(np.float32)


def test_bs1770_reference_sine_stereo_and_one_channel():
    both = autogain.measure(sine(997, -23.0), RATE)
    assert both["integrated_lufs"] == pytest.approx(-23.0, abs=0.1)
    one = sine(997, 0.0)
    one[:, 1] = 0
    assert autogain.measure(one, RATE)["integrated_lufs"] == pytest.approx(-3.01, abs=0.1)
    assert both["status"] == "ok" and not both["peak_limited"]
    assert both["gain_db"] == pytest.approx(9.0, abs=0.1)
    assert both["sample_peak_dbfs"] == pytest.approx(-23.0, abs=0.05)


def test_inter_sample_peak_and_ceiling():
    # fs/4 at 45 degrees: every sample is 3 dB under the waveform's real peak
    block = autogain.measure(sine(RATE / 4, -6.0, phase=np.pi / 4), RATE)
    assert block["sample_peak_dbfs"] == pytest.approx(-9.01, abs=0.05)
    assert block["true_peak_dbtp"] == pytest.approx(-6.0, abs=0.15)


def test_gain_is_limited_by_the_true_peak_ceiling():
    x = sine(997, -30.0)
    x[1000:1003] = 0.8                                  # short spike: loudness unchanged, peak high
    block = autogain.measure(x, RATE)
    assert block["peak_limited"] and block["status"] == "ok"
    assert block["true_peak_dbtp"] + block["gain_db"] <= block["ceiling_dbtp"] + 0.006
    assert block["integrated_lufs"] + block["gain_db"] < block["target_lufs"]


def test_silent_short_and_empty():
    silent = autogain.measure(np.zeros((RATE, 2)), RATE)
    assert silent["status"] == "uncertain" and silent["gain_db"] is None
    short = autogain.measure(sine(997, -20, seconds=0.2), RATE)
    assert short["status"] == "uncertain" and short["integrated_lufs"] is None and short["true_peak_dbtp"]
    assert autogain.measure(np.zeros((0, 2)), RATE)["status"] == "failed"
    bad = sine(997, -20)
    bad[0, 0] = np.nan
    assert autogain.measure(bad, RATE)["status"] == "failed"


def test_build_from_file_without_audio_and_with_junk(tmp_path):
    assert autogain.build(SimpleNamespace(audio_path=None))["status"] == "not_run"
    good = tmp_path / "a.wav"
    sf.write(good, sine(997, -23.0), RATE, subtype="FLOAT")
    assert autogain.build(SimpleNamespace(audio_path=good))["integrated_lufs"] == pytest.approx(-23.0, abs=0.1)
    missing = autogain.build(SimpleNamespace(audio_path=tmp_path / "missing.wav"))
    assert missing["status"] == "failed" and str(tmp_path) not in missing["reason"]
