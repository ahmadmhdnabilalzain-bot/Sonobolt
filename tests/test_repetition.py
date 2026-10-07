import numpy as np
from djai.repetition import repeated_passages


def test_repeated_pattern_and_negative_controls():
    times = np.arange(33, dtype=float)
    pattern = np.eye(12)[:, np.arange(33) % 8]
    found = repeated_passages(times, pattern, np.full(33, -20))
    assert found['pairs']
    assert all(p['second_start_seconds'] >= p['first_start_seconds'] + 8 for p in found['pairs'])
    assert not repeated_passages(times, np.ones((12, 33)), np.full(33, -20))['pairs']
    assert not repeated_passages(times, pattern, np.full(33, -100))['pairs']
