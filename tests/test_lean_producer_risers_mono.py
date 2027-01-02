"""The effect sounds in mono (DJAI-683): an "fx" has no width setting, so a sound that loses its top in mono cannot be mended
later. No third octave of any of them may lose more than 1 dB when the two sides are added."""
import numpy as np
import pytest

from djai.lean.producer import risers

RATE = 44100
BEAT = 60 / 124
LENGTHS = (2 * BEAT, 4 * BEAT, 8 * BEAT, 32 * BEAT, 64 * BEAT)      # half a bar to sixteen bars
THIRDS = [1000 * 2 ** (k / 3) for k in range(-13, 13)]              # 50 Hz to 16 kHz


def losses(y: np.ndarray) -> dict:
    """dB each third octave loses when the sides are added, for those that hold some of the sound."""
    spec = np.fft.rfft(y, axis=0)
    hz = np.fft.rfftfreq(len(y), 1 / RATE)
    sides = (np.abs(spec) ** 2).mean(axis=1)
    mono = np.abs(spec.mean(axis=1)) ** 2
    out = {}
    for f in THIRDS:
        band = (hz >= f * 2 ** (-1 / 6)) & (hz < f * 2 ** (1 / 6))
        if sides[band].sum() > 1e-5 * sides.sum():
            out[round(f)] = 10 * np.log10(sides[band].sum() / max(mono[band].sum(), 1e-30))
    return out


@pytest.mark.parametrize("key", ("A minor", "G# major"))
@pytest.mark.parametrize("kind", [k for k in risers.KINDS if k != "silence"])
def test_no_third_octave_of_an_effect_loses_more_than_a_decibel_in_mono(kind, key):
    for seed, seconds in enumerate(LENGTHS):
        found = losses(risers.make(kind, seconds, 124, RATE, key=key, seed=seed))
        worst = max(found, key=found.get)
        assert found[worst] <= 1.0, f"{kind}, {seconds:.1f} s: {found[worst]:.1f} dB at {worst} Hz"


def test_the_effects_keep_some_width():
    y = risers.make("riser", 16 * BEAT, 124, RATE, key="A minor")
    side, mid = (y[:, 0] - y[:, 1]) / 2, y.mean(axis=1)
    assert 10 * np.log10(np.sum(side ** 2) / np.sum(mid ** 2)) > -20
