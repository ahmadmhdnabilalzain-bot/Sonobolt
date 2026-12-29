"""When ``booth.kicks`` says a kick starts, on kicks whose times are known."""
import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

from djai.lean.booth import kicks

R = 44100
TIMES = 0.5 + 0.5 * np.arange(16)
KINDS = {"click": (0.001, 60.0, 0.06), "soft": (0.012, 55.0, 0.15), "long": (0.003, 48.0, 0.35), "slow": (0.008, 42.0, 0.25)}


def loop(kind, *, bass=0.15, lowpass=0, noise=0.01, seed=1):
    attack, f0, decay = KINDS[kind]
    t = np.arange(int(0.4 * R)) / R
    hit = np.sin(2 * np.pi * f0 * t) * np.exp(-t / decay) * np.minimum(t / attack, 1)
    start = int(np.argmax(np.abs(hit) > 0.03 * np.abs(hit).max()))
    x = np.random.default_rng(seed).normal(0, noise, int((TIMES[-1] + 1) * R))
    note = np.sin(2 * np.pi * 55 * t) * np.minimum(t / 0.01, 1) * np.exp(-t / 0.2)
    for at in TIMES:
        a, b = int(at * R), int((at + 0.27) * R)
        x[a:a + len(hit)] += 0.8 * hit
        x[b:b + len(note)] += bass * note[:len(x) - b]
    if lowpass:
        x = sosfiltfilt(butter(4, lowpass, "low", fs=R, output="sos"), x)
    return x, TIMES + start / R


def errors(x, truth):
    found = kicks.times(x, R) / R
    return np.array([1000 * (f - truth[np.argmin(np.abs(truth - f))]) for f in found if np.min(np.abs(truth - f)) < 0.07])


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("lowpass", [0, 2000])
def test_a_kick_is_dated_where_it_starts(kind, lowpass):
    e = errors(*loop(kind, lowpass=lowpass))
    assert len(e) == len(TIMES)
    assert abs(np.median(e)) <= 5 and np.percentile(np.abs(e), 90) <= 10


def test_two_kinds_of_kick_at_the_same_times_read_as_together():
    """A join needs the gap: kicks that start together must not read apart because one is slower or longer."""
    medians = [np.median(errors(*loop(kind, seed=i))) for i, kind in enumerate(KINDS)]
    assert max(medians) - min(medians) <= kicks.SURE_MS


def test_a_tail_still_ringing_does_not_drag_the_time_back():
    e = errors(*loop("click", bass=0.6, seed=4))
    assert np.percentile(np.abs(e), 90) <= 10


def test_the_reading_says_how_sure_it_is():
    assert f"not surer than {kicks.SURE_MS:.0f} ms" in kicks.summary([1.0, 2.0, 0.0, 1.0], ("a", "b"))
