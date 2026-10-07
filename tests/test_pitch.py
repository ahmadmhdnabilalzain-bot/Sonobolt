import numpy as np
from djai.pitch import pitch_candidates


def test_known_tone_and_silence():
    sr = 22050
    t = np.arange(sr * 2) / sr
    result = pitch_candidates((.2 * np.sin(2 * np.pi * 440 * t)).astype(np.float32), sr)
    assert abs(np.median([f['frequency_hz'] for f in result['frames']]) - 440) < 2
    assert not pitch_candidates(np.zeros(sr, dtype=np.float32), sr)['frames']
