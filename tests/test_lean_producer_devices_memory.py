"""The moving filter and the reverb go through a long part piece by piece (DJAI-683): the same samples as worked out whole,
within -100 dB, and little more memory than the part itself."""
import tracemalloc

import numpy as np
import pytest
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, oaconvolve, sosfilt

from djai.lean.booth.fx_reverb import impulse
from djai.lean.producer import devices as d
from djai.lean.producer import devices_base, devices_moves, devices_space

RATE = 44100
SAME = 1e-5                 # -100 dB under full scale


def long_part(seconds=100, seed=0):
    """A track as a renderer hands it over: float32, silent at both ends, a gap inside."""
    n = int(seconds * RATE)
    x = np.zeros((n, 2), np.float32)
    noise = np.random.default_rng(seed).standard_normal((n, 2)).astype(np.float32) * 0.1
    x[n // 10:n // 2] = noise[n // 10:n // 2]
    x[n * 6 // 10:n * 9 // 10] = noise[n * 6 // 10:n * 9 // 10]
    return x


def drawn(n):
    """A sweep up, a jump back open, a still corner, a sweep up again."""
    at = lambda share: int(share * n)
    hz = np.full(n, 20.0)
    hz[at(.15):at(.3)] = np.geomspace(20, 900, at(.3) - at(.15))
    hz[at(.4):at(.6)] = 300.0
    hz[at(.7):at(.85)] = np.geomspace(20, 5000, at(.85) - at(.7))
    hz[at(.85):] = 5000.0
    return hz


def whole_filter(x, curve, what):
    """The moving filter worked out on the whole part at once, as it was before it went piece by piece."""
    x = x.astype(np.float64)
    out_hz, in_hz = devices_moves.OPEN_HZ[what]
    glide = int(0.010 * RATE)
    hz = np.exp2(uniform_filter1d(np.log2(np.maximum(curve, 10.0)), glide, mode="nearest"))
    wet = np.clip((hz - out_hz) / (in_hz - out_hz), 0.0, 1.0)
    length = int(devices_moves.EASE_S * RATE)
    weights = np.hanning(length + 2)[1:-1]
    ahead = oaconvolve(np.concatenate((wet, np.full(length - 1, wet[-1]))), weights[::-1] / weights.sum(), mode="valid")
    ahead[ahead < 1e-9] = 0.0
    late = glide // 2 + 1
    wet = np.minimum(wet, np.concatenate((ahead[late:], np.full(late, ahead[-1]))))
    kind = "high" if what == "highpass" else "low"
    place = np.log2(np.maximum(hz, 10.0) / 10.0) * 6
    y = np.zeros_like(x)
    for k in range(int(place.min()), int(np.ceil(place.max())) + 1):
        weight = np.maximum(0.0, 1.0 - np.abs(place - k))
        heard = np.flatnonzero(weight)
        if len(heard):
            a, b = max(0, int(heard[0]) - int(0.25 * RATE)), int(heard[-1]) + 1
            sos = butter(4, float(np.clip(10.0 * 2 ** (k / 6), 10.0, 0.45 * RATE)), kind, fs=RATE, output="sos")
            y[a:b] += weight[a:b, None] * sosfilt(sos, x[a:b], axis=0)
    return (x + wet[:, None] * (y - x)).astype(np.float32)


@pytest.mark.parametrize("piece", [1 << 15, devices_base.PIECE])
def test_a_moving_filter_in_pieces_gives_the_same_samples(monkeypatch, piece):
    monkeypatch.setattr(devices_moves, "PIECE", piece)
    x = long_part(40)
    for what, curve in (("highpass", drawn(len(x))), ("lowpass", 20000.0 / np.maximum(drawn(len(x)) / 20, 1.0))):
        got = d.strip("move", what=what, curve=curve).process(x, 0)
        assert got.dtype == np.float32 and np.abs(got - whole_filter(x, curve, what)).max() < SAME


@pytest.mark.parametrize("piece", [1 << 12, devices_base.PIECE])
def test_a_room_in_pieces_gives_the_same_samples(monkeypatch, piece):
    monkeypatch.setattr(devices_space, "PIECE", piece)
    x = long_part(40)
    room = impulse("hall", 2.4, RATE)
    pre = int(round(24 * RATE / 1000))
    send = sosfilt(butter(2, [250, 9000], "band", fs=RATE, output="sos"), x.astype(np.float64), axis=0)
    wet = np.zeros_like(send)
    wet[pre:] = oaconvolve(send[:len(x) - pre], room, mode="full", axes=0)[:len(x) - pre]
    for mix in (1.0, 0.3):
        want = (x.astype(np.float64) + mix * (wet - x)).astype(np.float32)
        got = d.strip("reverb", space="hall", mix=mix).process(x, 0)
        assert got.dtype == np.float32 and np.abs(got - want).max() < SAME


def extra_bytes(device, x):
    tracemalloc.start()
    try:
        device.process(x, 0)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def test_a_long_part_costs_little_more_than_itself():
    x = long_part(240)                                            # 85 MB as float32
    curve = drawn(len(x))
    for device in (d.strip("move", what="highpass", curve=curve), d.strip("reverb", space="hall", mix=0.3),
                   d.strip("move", what="level", curve=np.linspace(-20, 0, len(x))),
                   d.strip("move", what="width", curve=np.linspace(0, 2, len(x)))):
        used = extra_bytes(device, x)
        assert used < x.nbytes + 250e6, f"{device.kind} {device.set['what'] if 'what' in device.set else ''}: {used / 1e6:.0f} MB"
