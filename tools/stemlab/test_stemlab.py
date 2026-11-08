"""The arithmetic the benchmark rests on. Run: python -m pytest tools/stemlab/test_stemlab.py"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from clips import best_window          # noqa: E402
from pod import band_mix, sdr, si_sdr  # noqa: E402

rng = np.random.default_rng(0)


def test_sdr_known_values():
    ref = rng.standard_normal((44100, 2)).astype("float32")
    assert sdr(ref, ref) > 80
    assert abs(sdr(ref, ref + 0.1 * ref) - 20.0) < 0.01         # error energy 1% of the reference
    noisy = ref + 0.1 * rng.standard_normal(ref.shape).astype("float32")
    assert abs(si_sdr(ref, 3.0 * noisy) - si_sdr(ref, noisy)) < 1e-3  # scale does not count
    assert sdr(ref, 3.0 * ref) < 0                               # but it does for plain SDR


def test_band_mix_takes_each_side_and_sums_back():
    t = np.arange(44100 * 2) / 44100
    low = np.sin(2 * np.pi * 60 * t)[:, None].repeat(2, 1).astype("float32")
    high = np.sin(2 * np.pi * 2000 * t)[:, None].repeat(2, 1).astype("float32")
    both = low + high
    y = band_mix(both, np.zeros_like(both), 150)     # below 150 Hz from the first, nothing from the second
    assert sdr(low[4096:-4096], y[4096:-4096]) > 30
    y = band_mix(both, both, 150)                   # same input both sides: unchanged
    assert sdr(both[4096:-4096], y[4096:-4096]) > 60


def test_window_avoids_silent_stem():
    sr, n = 44100, 60
    st = {k: rng.standard_normal((sr * n, 2)).astype("float32") * 0.1 for k in ("vocals", "drums", "bass", "other")}
    st["vocals"][: sr * 40] = 0                     # vocals only in the last 20 s
    start, lv = best_window(st, 10, sr)
    assert start >= 40 and lv["vocals"] > -10
