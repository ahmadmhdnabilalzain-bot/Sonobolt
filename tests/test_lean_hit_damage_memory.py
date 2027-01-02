"""The band reading of ``hit_damage`` on a whole song holds two long arrays, not six, and reads the same."""
import tracemalloc

import numpy as np
from scipy.signal import butter, sosfiltfilt

from djai.lean import hit_damage

RATE = 22050


def test_the_band_reading_is_the_same_and_holds_little_at_once():
    mono = np.random.default_rng(5).standard_normal(RATE * 120 + 7) * np.linspace(0.05, 0.3, RATE * 120 + 7)
    for band, size_s in (((35, 150), 0.03), ((2000, 8000), 0.01)):
        size, hop = int(size_s * RATE), RATE // hit_damage.ENV_RATE
        filtered = sosfiltfilt(butter(4, band, "bandpass", fs=RATE, output="sos"), mono)
        total = np.concatenate(([0.0], np.cumsum(np.pad(filtered, size // 2) ** 2)))
        want = np.sqrt(np.maximum(total[size:] - total[:-size], 0)[::hop] / size)
        tracemalloc.start()
        got = hit_damage._Band(mono, RATE, band, size_s)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        assert np.array_equal(got.env, want) and got.step == hop / RATE
        assert peak < 3.5 * mono.nbytes
