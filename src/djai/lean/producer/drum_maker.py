"""Layered drums (DJAI-683): a kick and a clap or snare built from a made body, a made attack and a recording from our packs,
put in step and shaped as one sound; and the small differences that keep a recorded hat from being the same hit twice.

The habits are the usual ones of drum design (a swept sine for the sub, a short burst for the punch, noise for the click,
a recording for the life of it; layers moved and flipped so that their low ends add). The numbers are our own. Nothing here
says a drum sounds good: nobody has heard any of it.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, fftconvolve, firwin, hilbert, resample_poly, sosfilt, sosfiltfilt

PEAK = 10 ** (-1.5 / 20)
STRIKE_DB = -3.0                # a hit strikes where its level first comes this near its loudest
_SHARP = firwin(513, 0.235, window=("kaiser", 8.6))      # for four times the rate: flat to 0.45 of the rate


def _mono(x: np.ndarray) -> np.ndarray:
    return x if x.ndim == 1 else x.mean(axis=1)


def envelope(x: np.ndarray, rate: int) -> np.ndarray:
    """The level over time, free of the ripple of each cycle (the analytic envelope, smoothed over 1 ms)."""
    channels = x[:, None] if x.ndim == 1 else x
    n = len(channels)
    power = sum(np.abs(hilbert(channels[:, c], N=n + rate // 10)[:n]) ** 2 for c in range(channels.shape[1]))
    return np.sqrt(np.maximum(uniform_filter1d(power / channels.shape[1], max(1, rate // 1000), mode="constant"), 0))


def strike(x: np.ndarray, rate: int) -> float:
    """Seconds from the first sample to where the hit is heard to strike."""
    e = envelope(x, rate)
    return float(np.argmax(e >= e.max() * 10 ** (STRIKE_DB / 20))) / rate


def onto_beat(x: np.ndarray, rate: int, ahead: float = 0.0015) -> np.ndarray:
    """The recording from just before it strikes: early hands, pre-strokes and lead-ins go, the rest stays."""
    start = max(0, int((strike(x, rate) - ahead) * rate))
    out = np.array(x[start:], dtype=np.float64)
    n = min(len(out), max(2, int(0.0007 * rate)))
    ramp = np.linspace(0.0, 1.0, n)
    out[:n] *= ramp if out.ndim == 1 else ramp[:, None]
    return out


def _band(x, rate, low=None, high=None, order=2):
    kind, hz = ("bandpass", [low, high]) if low and high else ("highpass", low) if low else ("lowpass", high)
    return sosfilt(butter(order, hz, kind, fs=rate, output="sos"), x, axis=0)


def _bell(x: np.ndarray, rate: int, hz: float, gain_db: float, q: float) -> np.ndarray:
    """A peaking filter (the usual biquad of the audio EQ cookbook), minimum phase."""
    a, w = 10 ** (gain_db / 40), 2 * np.pi * hz / rate
    alpha = np.sin(w) / (2 * q)
    b = np.array([1 + alpha * a, -2 * np.cos(w), 1 - alpha * a])
    den = np.array([1 + alpha / a, -2 * np.cos(w), 1 - alpha / a])
    return sosfilt([[*(b / den[0]), *(den / den[0])]], x, axis=0)


def align(layer: np.ndarray, ref: np.ndarray, rate: int, shift: float = 0.004, low: float = 40, high: float = 250) -> np.ndarray:
    """``layer`` (mono) moved by up to ``shift`` seconds, and turned over if need be, so that it adds to ``ref`` between
    ``low`` and ``high`` Hz over the first 60 ms."""
    n, most = int(0.06 * rate), int(shift * rate)
    sos = butter(2, [low, high], "bandpass", fs=rate, output="sos")

    def head(x):
        padded = np.zeros(max(len(x), n + most) + rate // 10)
        padded[: len(x)] = x
        return sosfiltfilt(sos, padded)

    a, b = head(layer), head(ref)[:n]
    lags = np.arange(-most, most + 1)
    scores = np.array([np.dot(np.concatenate((np.zeros(max(0, -k)), a[max(0, k): n + k])), b) for k in lags])
    best = int(np.argmax(np.abs(scores)))
    k, sign = int(lags[best]), 1.0 if scores[best] >= 0 else -1.0
    moved = layer[k:] if k >= 0 else np.concatenate((np.zeros(-k), layer))
    return sign * np.array(moved, dtype=np.float64)


def saturate(x: np.ndarray, amount: float) -> np.ndarray:
    """Soft clipping at four times the rate; the peak of the whole stays where it was."""
    peak = float(np.abs(x).max())
    if amount <= 0 or peak <= 0:
        return x
    d = 5.0 * amount
    up = resample_poly(x / peak, 4, 1, window=_SHARP, axis=0)
    out = resample_poly(np.tanh(d * up), 1, 4, window=_SHARP, axis=0)
    return out * (peak / max(float(np.abs(out).max()), 1e-9))


def _finish(x: np.ndarray, rate: int, seconds: float = 0.01) -> np.ndarray:
    x = x * (PEAK / max(float(np.abs(x).max()), 1e-9))
    n = min(len(x), int(seconds * rate))
    ramp = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, n))
    x[-n:] *= ramp if x.ndim == 1 else ramp[:, None]
    return x


def kick(values: dict, rate: int, rng: np.random.Generator, recorded: np.ndarray | None) -> np.ndarray:
    """One kick, mono. ``tune`` (Hz of the body), ``length`` (seconds), ``punch``, ``click``, ``drive`` (0 to 1);
    ``dip_db`` (0 to 9) takes from 150 to 500 Hz; ``harmonics`` (0 to 1) adds the note's second and third; ``sustain`` (0 to 1) holds the body level before it falls; ``late_ms`` and ``flip`` move and turn the whole hit, to
    line it up with a bass. ``recorded``: a recorded kick or bass drum, of which what lies over 110 Hz is laid in step with the body."""
    tune, length, punch, click = values["tune"], values["length"], values["punch"], values["click"]
    t = np.arange(int(max(length * 2.2, 0.05) * rate)) / rate            # to 45 dB under: nothing audible is cut
    attack = np.minimum(1.0, t / 0.0008)
    hz = tune * (1 + 1.6 * np.exp(-t / 0.011) + 1.5 * np.exp(-t / 0.0035))
    # two falls, as in a measured remix kick: a quick one of some 10 dB, then the ring, 20 dB down near half the length
    env = attack * (0.7 * np.exp(-t / 0.015) + 0.3 * np.exp(-t / (0.48 * length)))
    env *= np.exp(-np.maximum(t - 0.5 * length, 0) / (0.12 * length))           # and shut, so the next beat is clear
    if sustain := values.get("sustain", 0.0):                                  # towards a body held level, then let go
        held = attack * np.exp(-np.maximum(t - 0.45 * length, 0) / (0.09 * length))
        env = (1 - sustain) * env + sustain * held
    d = 5.0 * values["drive"]
    dense = (lambda wave: np.tanh(d * wave) / np.tanh(d)) if d > 0 else (lambda wave: wave)    # before the envelope: the fall stays
    body = dense(np.sin(2 * np.pi * np.cumsum(hz) / rate)) * env
    thud = 100 + 130 * np.exp(-t / 0.007)
    body = body + 0.7 * punch * dense(np.sin(2 * np.pi * np.cumsum(thud) / rate)) * attack * np.exp(-t / 0.022)
    if harmonics := values.get("harmonics", 0.0):          # the note's second and third, where a released kick has its body
        phase = 2 * np.pi * np.cumsum(hz) / rate
        body = body + harmonics * (0.4 * np.sin(2 * phase) + 0.25 * np.sin(3 * phase)) * env
    x = body
    if recorded is not None:
        layer = _band(onto_beat(_mono(recorded), rate, 0.002), rate, low=110)
        if below := values.get("knock_below", 0.0):
            layer = _band(layer, rate, high=below, order=4)
        layer = align(layer, body, rate, low=60, high=400)[: len(x)]
        layer *= 0.3 * np.abs(body).max() / max(float(np.abs(layer).max()), 1e-9)
        x = x.copy()
        x[: len(layer)] += layer * np.exp(-t[: len(layer)] / (0.48 * length))
    x = saturate(x, 0.2 * values["drive"])
    if dip := values.get("dip_db", 0.0):     # the low middle (150 to 500 Hz), where a kick crowds the tune; weight and click stay
        x = _bell(x, rate, 260.0, -dip, 0.8)
    if click > 0:
        x = x + _click(x, t, click, rate, rng)
    x = _finish(x, rate)
    if late := values.get("late_ms", 0.0):
        x = np.concatenate((np.zeros(int(round(late * rate / 1000))), x))
    return -x if values.get("flip", 0.0) >= 0.5 else x


def _click(x: np.ndarray, t: np.ndarray, amount: float, rate: int, rng: np.random.Generator) -> np.ndarray:
    """The beater: noise at 2 to 7 kHz and a knock under it. Its share of the whole hit between 2 and 6 kHz is set, not
    its level: -38 dB at ``amount`` 0, -16 dB at 1, whatever the body does."""
    # spread over some 12 ms: the same energy in 3 ms stood as a spike far over what a released kick has
    top = _band(rng.standard_normal(len(t)), rate, 2000, 7000) * np.exp(-t / 0.012) * np.minimum(1.0, t / 0.0015)
    knock = _band(rng.standard_normal(len(t)), rate, 600, 1800) * np.exp(-t / 0.016) * np.minimum(1.0, t / 0.0015)
    click = top + 2.4 * knock
    hz = np.fft.rfftfreq(len(t), 1 / rate)
    band = (hz >= 2000) & (hz < 6000)
    held = float(np.sum(np.abs(np.fft.rfft(click))[band] ** 2))
    whole = float(np.sum(np.abs(np.fft.rfft(x)) ** 2))
    return click * np.sqrt(whole * 10 ** ((-38 + 22 * amount) / 10) / max(held, 1e-12))


def _room(x: np.ndarray, rate: int, level: float, rng: np.random.Generator) -> np.ndarray:
    """A short small room, its own on each side, 7 ms after the hit so that it moves no strike."""
    if level <= 0:
        return x
    t = np.arange(int(0.16 * rate)) / rate
    mono = _mono(x)
    out = np.concatenate((x, np.zeros((len(t) + int(0.007 * rate), 2))))
    for side in range(2):
        ir = _band(rng.standard_normal(len(t)), rate, 400, 7000) * np.exp(-t / 0.035)
        ir *= level * 0.35 / max(float(np.sqrt(np.sum(ir ** 2))), 1e-9)
        wet = fftconvolve(mono, ir)
        at = int(0.007 * rate)
        out[at:at + len(wet), side] += wet[: len(out) - at]
    return out


def clap(values: dict, rate: int, rng: np.random.Generator, recorded: Sequence[np.ndarray]) -> np.ndarray:
    """One clap, ``(frames, 2)``: a made burst that strikes on the beat, two softer ones after it, a tail, and recordings
    laid on the strike. ``tune`` (semitones), ``length`` (a factor), ``snap``, ``width``, ``room``, ``drive`` (0 to 1);
    ``body`` (0 to 1) adds the shell tone of a snare; ``air`` (0 to 1) lifts the top and takes from 2 to 4 kHz."""
    up, long = 2 ** (values["tune"] / 12), values["length"]
    t = np.arange(int(0.35 * long * rate)) / rate
    env = np.exp(-t / 0.004) * np.minimum(1.0, t / 0.0004)
    for at, level in ((0.009, 0.55), (0.018, 0.45)):
        env += level * np.where(t >= at, np.exp(-np.maximum(t - at, 0) / 0.004), 0)
    env += 0.28 * np.where(t >= 0.018, np.exp(-np.maximum(t - 0.018, 0) / (0.06 * long)), 0)
    mid = rng.standard_normal(len(t))
    sides = rng.standard_normal((len(t), 2))
    x = (mid[:, None] + values["width"] * sides) / np.sqrt(1 + values["width"] ** 2)
    x = _band(x, rate, 850 * up, min(6500 * up, 0.45 * rate)) * env[:, None]
    snap = _band(rng.standard_normal(len(t)), rate, 3500, 11000) * np.exp(-t / 0.0022) * np.minimum(1.0, t / 0.0002)
    x += values["snap"] * snap[:, None]
    if body := values.get("body", 0.0):
        hz = 188 * up * (1 + 0.5 * np.exp(-t / 0.008))
        tone = np.sin(2 * np.pi * np.cumsum(hz) / rate) * np.exp(-t / (0.035 * long)) * np.minimum(1.0, t / 0.0006)
        x += body * 0.6 * float(np.abs(x).max()) * tone[:, None]
    peak = float(np.abs(x).max())
    for rec in recorded:
        layer = onto_beat(rec, rate)
        layer = np.repeat(layer[:, None], 2, axis=1) if layer.ndim == 1 else layer
        layer = layer[: len(x)] * (0.8 * peak / max(float(np.abs(layer).max()), 1e-9))
        x[: len(layer)] += layer
    x = _room(saturate(x, values["drive"]), rate, values["room"], rng)
    if air := values.get("air", 0.0):            # up with the top, down with the hard upper middle
        x = (x + _band(x, rate, low=7000, order=1) * (10 ** (7 * air / 20) - 1)
             - _band(x, rate, 2300, 5600, order=2) * (1 - 10 ** (-10 * air / 20)))
    return _finish(x, rate)


def vary(recorded: np.ndarray, values: dict, rate: int, rng: np.random.Generator) -> np.ndarray:
    """A recorded hat, ride or shaker stroke, each time a little its own: pitch within 12 cents, level within 0.7 dB,
    the top within 1.5 dB. ``tune`` (semitones), ``decay`` (0 to 1: how much of its ring is left)."""
    import soxr      # deferred: only resampling needs it

    ratio = 2 ** ((values.get("tune", 0.0) + rng.uniform(-0.12, 0.12)) / 12)
    x = soxr.resample(np.asarray(recorded, np.float64), rate * ratio, rate)
    top = _band(x, rate, low=7000, order=1)
    x = (x + top * (10 ** (rng.uniform(-1.5, 1.5) / 20) - 1)) * 10 ** (rng.uniform(-0.7, 0.7) / 20)
    if air := values.get("air", 0.0):
        x = x + _band(x, rate, low=6000, order=2) * (10 ** (7 * air / 20) - 1)
    decay = values.get("decay", 1.0)
    if decay < 1:
        keep = max(int(len(x) * decay), min(len(x), rate // 50))
        x = x[:keep].copy()
        fall = max(2, int(keep * 0.5))
        x[-fall:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, fall)))[:, None] if x.ndim == 2 else (
            0.5 + 0.5 * np.cos(np.linspace(0, np.pi, fall)))
    return x


def widen(one: np.ndarray, other: np.ndarray, width: float, rate: int) -> np.ndarray:
    """``(frames, 2)``: the two channels share everything under 4 kHz; above it the right one takes ``width`` of another
    take's top, so the sides differ as two players' would."""
    mid = _mono(one)
    out = np.stack((mid, mid), axis=1)
    if width <= 0:
        return out
    low_of = lambda x: sosfiltfilt(butter(2, 4000, "lowpass", fs=rate, output="sos"), x)
    alt = np.zeros(len(mid))
    alt[: min(len(mid), len(other))] = _mono(other)[: len(mid)]
    top, other_top = mid - low_of(mid), alt - low_of(alt)
    size = np.sqrt(np.sum(top ** 2) / max(float(np.sum(other_top ** 2)), 1e-12))
    out[:, 1] = mid + width * (other_top * size - top)
    return out
