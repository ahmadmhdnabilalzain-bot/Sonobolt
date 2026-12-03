"""Loudness block against ffmpeg ebur128 (+-0.1 LU) and the mono-fold / polarity report. Synthetic signals only."""
import re
import shutil
import subprocess

import numpy as np
import pytest
import soundfile as sf

from djai.lean import levelreport as LR

R = 44100


def music(secs=30, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(R * secs) / R
    x = sum(np.sin(2 * np.pi * f * t + p) / 8 for f, p in zip(rng.uniform(80, 4000, 12), rng.uniform(0, 6, 12)))
    x = x * (0.4 + 0.6 * (np.sin(2 * np.pi * 0.2 * t) > 0)) + np.sin(2 * np.pi * 55 * t) * np.exp(-((t * 2) % 1) * 12) * 0.5
    y = np.stack([x, 0.8 * x + 0.05 * rng.standard_normal(len(x))], 1)
    return (y / np.abs(y).max() * 0.5).astype(np.float32)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="no ffmpeg binary")
def test_integrated_and_true_peak_match_ffmpeg_ebur128(tmp_path):
    x = music()
    f = tmp_path / "a.wav"
    sf.write(f, x, R, subtype="FLOAT")
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(f), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = r.stderr[r.stderr.rindex("Summary"):]
    ref_i = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))
    ref_tp = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))
    b = LR.loudness_block(x, R)
    assert abs(b["integrated_lufs"] - ref_i) <= 0.1
    assert abs(b["true_peak_dbtp"] - ref_tp) <= 0.3          # ffmpeg's own oversampler, rounded to 0.1 dB
    assert abs(b["suggested_gain_db"] - (-6.0 - b["true_peak_dbtp"])) < 0.01
    assert b["max_short_term_lufs"] >= b["integrated_lufs"] - 0.5 <= b["max_momentary_lufs"]


def test_mono_fold_and_polarity():
    x = music()
    ok = LR.stereo_report(x, R)
    assert ok["checked"] and ok["correlation"] > 0.9 and not ok["polarity_suspect"] and abs(ok["mono_fold_loss_lu"]) < 1.0
    flipped = x.copy()
    flipped[:, 1] *= -1
    bad = LR.stereo_report(flipped, R)
    assert bad["polarity_suspect"] and bad["correlation"] < -0.9 and bad["mono_fold_loss_lu"] < -10
    assert LR.stereo_report(x[:, 0], R)["checked"] is False
