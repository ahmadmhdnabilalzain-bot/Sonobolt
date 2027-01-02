"""The second timing reading for songs whose drums cannot be timed (DJAI-538, 662)."""
from __future__ import annotations

import numpy as np

from djai.lean import timing_fallback as tf

BEAT, BARS = 0.5, 64


def notes(late, seed=0, jitter=0.002):
    """Events on every eighth, ``late(bar)`` seconds after their line."""
    at = np.arange(BARS * 8) * BEAT / 2
    rng = np.random.default_rng(seed)
    return 1.0 + at + late(at // (4 * BEAT)) + 0.012 + jitter * rng.standard_normal(len(at)), np.ones(len(at))


def test_a_constant_distance_is_not_drift_and_a_step_is():
    steady = tf.windows(*notes(lambda bar: 0 * bar), 1.0, BEAT, BARS)
    assert tf.drift_ms(steady, BEAT / 4) < 1.0
    for ms in (5, 10, 15):
        stepped = tf.windows(*notes(lambda bar: np.where(bar >= 32, ms / 1000, 0.0)), 1.0, BEAT, BARS)
        assert abs(tf.drift_ms(stepped, BEAT / 4) - ms) < 1.5


def test_events_that_hold_no_place_or_too_few_are_not_known():
    rng = np.random.default_rng(1)
    loose = tf.windows(np.sort(rng.uniform(1.0, 1.0 + BARS * 4 * BEAT, 900)), np.ones(900), 1.0, BEAT, BARS)
    assert all(w.late_s is None for w in loose) and tf.drift_ms(loose, BEAT / 4) is None
    few = tf.windows(np.arange(8) * 4.0 + 1.0, np.ones(8), 1.0, BEAT, BARS)
    assert tf.drift_ms(few, BEAT / 4) is None


def test_agreement_takes_out_the_constant_distance():
    source = tf.windows(*notes(lambda bar: np.where(bar >= 32, 0.01, 0.0)), 1.0, BEAT, BARS)
    drums = {w.bar: (0.0 if w.late_s is None else w.late_s - 0.030) for w in source}
    count, worst = tf.agreement(drums, source, BEAT / 4)
    assert count == len(source) and worst < 0.5
