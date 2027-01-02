"""The producer's own drums, synthesised here (DJAI-683): kicks, claps, snares, hats, rides, shakers and hand percussion,
registered as ``drum`` sounds. No recording and no preset of anybody's is used.

Names: ``kick.*``, ``clap.*``, ``snare.*``, ``hat.*``, ``ride.*``, ``shaker.*``, ``perc.*``. Kicks take ``tune`` (Hz of the
fundamental), ``length`` (seconds), ``click`` and ``drive`` (0 to 1). Everything else takes ``tune`` (semitones) and ``length``
(a factor on its usual length). Velocity 1 peaks at about -3 dBFS.

**Open and closed hats.** A new hit cuts the one still ringing only inside one part, that is one track. Two tracks (``hat.closed``
and ``hat.open``) ring over each other. For a hi-hat that closes, write ONE track with the sound ``hat.groove``: in its pattern
``X`` is the open hat and ``x``, ``o``, ``g`` are closed strokes, and each stroke shuts what rang before it.
Kicks also cut their own tail at the next kick, so a long kick never piles up.

**Repeats.** ``Event.nth`` picks one of 14 takes of a hit (pitch, decay, noise and level differ a little); a kick's tone starts at
the same phase every time. A shaker goes forward on even ``nth`` and back (softer, slower) on odd ones.

How they are built is the usual teaching of club drum design (a swept sine plus a click for a kick; several short noise bursts
and a tail for a clap, the loud burst first, on the written time; two shell tones plus noise for a snare; six square waves, filtered, for metal), read from search
summaries of public pages; the numbers are our own choice. Limits: synthetic, not recordings; nobody has heard any of them.
The Middle Eastern hand drums are stand-ins until recorded ones are there.
"""
from __future__ import annotations

import zlib
from functools import partial

import numpy as np
from scipy.signal import butter, firwin, resample_poly, sosfilt
from scipy.special import jn_zeros

from . import drum_maker
from .sound_registry import Param, Sound, register

PEAK = 10 ** (-3 / 20)
TAKES = 14                      # even, so that a shaker's two directions stay apart
CEILING = 0.45                  # no partial above this share of the sample rate
_SHARP = firwin(513, 0.235, window=("kaiser", 8.6))      # for four times the rate: flat to 0.45 of the rate, gone at half of it


def _rng(*parts) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32("|".join(map(str, parts)).encode()))


def _t(seconds: float, rate: int) -> np.ndarray:
    return np.arange(max(2, int(round(seconds * rate)))) / rate


def _env(t, tau, attack=0.0004, at=0.0):
    """Linear attack, then an exponential fall, beginning ``at`` seconds."""
    x = t - at
    return np.clip(x / attack, 0, 1) * np.exp(-np.maximum(x, 0) / tau)


def _filter(x, rate, low=None, high=None, order=2):
    """Band-pass between ``low`` and ``high`` Hz; one of them alone makes a high- or a low-pass."""
    top = rate * CEILING
    if low and high:
        kind, hz = "bandpass", [min(low, top * 0.8), min(high, top)]
    else:
        kind, hz = ("highpass", min(low, top)) if low else ("lowpass", min(high, top))
    return sosfilt(butter(order, hz, btype=kind, fs=rate, output="sos"), x, axis=0)


def _noise(rng, t, rate, low=None, high=None):
    return _filter(rng.standard_normal(len(t)), rate, low, high) * 0.4


def _stereo(mid, left=0.0, right=0.0):
    return np.stack([mid + left, mid + right], axis=1)


def _end(x, rate, seconds=0.008):
    """A raised-cosine fall to zero on the last samples, so that no hit ends in a click."""
    n = min(len(x), max(2, int(seconds * rate)))
    ramp = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, n))
    x[-n:] *= ramp if x.ndim == 1 else ramp[:, None]
    return x


def _drive(x, amount):
    """Soft clipping at four times the rate, so that its overtones do not fold back."""
    if amount <= 0:
        return x
    d = 6.0 * amount
    up = resample_poly(x, 4, 1, window=_SHARP)
    return resample_poly(np.tanh(d * up) / np.tanh(d), 1, 4, window=_SHARP)


def _modes(t, rate, partials):
    """Struck body: ``(Hz, amplitude, decay seconds)`` sines, those too high for the rate left out."""
    y = np.zeros(len(t))
    for hz, amp, tau in partials:
        if hz < rate * CEILING:
            n = len(t) if tau * rate * 12 >= len(t) else int(tau * rate * 12)    # after twelve decays there is nothing left
            y[:n] += amp * np.sin(2 * np.pi * hz * t[:n]) * np.exp(-t[:n] / tau)
    return y


def _square(t, rate, hz, phase=0.0):
    """Band-limited square wave: its odd harmonics up to the ceiling."""
    angle = 2 * np.pi * hz * t + phase
    return sum(np.sin(k * angle) / k for k in range(1, int(rate * CEILING / hz) + 1, 2))


# ---- kicks -----------------------------------------------------------------------------------------------------------
# name: words, (tune, length, click, drive), (punch Hz, s), (snap Hz, s), hold s, attack s, click band, knock
KICKS = {
    "punch": ("all-round punchy club kick", (52, 0.38, 0.45, 0.30), (120, 0.028), (170, 0.005), 0.04, 0.0003, (2000, 9000), 0.0),
    "house": ("round warm house kick, four to the floor", (50, 0.42, 0.30, 0.22), (100, 0.030), (140, 0.006), 0.03, 0.0005, (1500, 7000), 0.0),
    "tech": ("tight dry tech house kick that leaves room for the bass", (50, 0.27, 0.50, 0.45), (130, 0.020), (220, 0.004), 0.03, 0.0003,
             (2500, 10000), 0.0),
    "hard": ("hard festival kick: sharp click, distorted long body", (50, 0.45, 0.85, 0.85), (170, 0.030), (300, 0.004), 0.12, 0.0002,
             (2500, 12000), 0.0),
    "slap": ("slap house kick: short, hard knock, loud top", (52, 0.30, 0.60, 0.50), (160, 0.018), (260, 0.004), 0.05, 0.0002,
             (2000, 11000), 0.15),
    "afro": ("deep soft-edged Afro house kick with a long low end", (46, 0.55, 0.15, 0.15), (75, 0.040), (80, 0.008), 0.03, 0.0012,
             (1000, 5000), 0.0),
    "amapiano": ("very soft amapiano kick that stays under the log drum", (45, 0.40, 0.08, 0.06), (60, 0.035), (40, 0.008), 0.01, 0.003,
                 (800, 4000), 0.0),
    "reggaeton": ("short reggaeton kick with a woody knock", (58, 0.24, 0.40, 0.38), (110, 0.022), (150, 0.005), 0.03, 0.0003,
                  (1800, 8000), 0.4),
}


def _kick(style, v, rate, rng, take):
    _, _, punch, snap, hold, attack, band, knock = KICKS[style]
    length, tune = v["length"], v["tune"]
    t = _t(length, rate)
    settle = np.clip(1 - t / min(0.45 * length, 0.14), 0, 1) ** 2             # the sweep is over here: from then on, exactly `tune`
    hz = tune + (punch[0] * np.exp(-t / punch[1]) + snap[0] * np.exp(-t / snap[1])) * settle
    phase = 2 * np.pi * (np.cumsum(hz) - hz) / rate                           # starts at zero, every hit alike
    hold = min(hold, 0.3 * length)
    env = np.where(t < hold, 1.0, np.exp(-np.maximum(t - hold, 0) * 4.0 / (length - hold))) * np.minimum(1.0, t / attack)
    y = _drive(np.sin(phase) * env, v["drive"])
    tick = np.sin(2 * np.pi * 3500 * t) * _env(t, 0.0008, 0.0001)
    y += v["click"] * (0.9 * _noise(rng, t, rate, *band) * _env(t, 0.0025, 0.0001) + 0.25 * tick)
    y += knock * np.sin(2 * np.pi * 3.1 * tune * t) * _env(t, 0.022, 0.001)
    return _stereo(_end(y, rate, 0.012))


# ---- claps -----------------------------------------------------------------------------------------------------------
# name: words, seconds, bursts, gap s, tail decay s, band, air, width
CLAPS = {
    "club": ("big layered club clap: several hands, air on top, a wide room", 0.55, 4, 0.010, 0.085, (850, 3200), 0.45, 0.8),
    "house": ("classic drum-machine house clap", 0.40, 4, 0.011, 0.065, (900, 2400), 0.15, 0.4),
    "tight": ("short dry clap for tech house and busy drops", 0.22, 3, 0.007, 0.030, (1100, 4200), 0.20, 0.2),
    "afro": ("loose warm clap, hands apart, for Afro house", 0.35, 3, 0.014, 0.055, (700, 3000), 0.20, 0.6),
    "big": ("wide long festival clap", 0.80, 5, 0.009, 0.160, (900, 4000), 0.55, 1.0),
    "snap": ("finger snap", 0.20, 1, 0.0, 0.022, (1800, 3600), 0.15, 0.3),
}


def _clap(style, v, rate, rng, take):
    _, seconds, bursts, gap, tail, band, air, width = CLAPS[style]
    up = 2 ** (v["tune"] / 12)
    length, tail = seconds * v["length"], tail * v["length"]
    t = _t(length, rate)
    starts = [i * gap * rng.uniform(0.85, 1.15) for i in range(bursts)]           # the first on the written time
    low, high = band[0] * up, band[1] * up

    def layer(level, decay, attack=0.0002, at=0.0, lo=low, hi=high):
        """Noise under one envelope, brought to ``level``: the first hand stays the loudest, take after take."""
        x = _noise(rng, t, rate, lo, hi) * _env(t, decay, attack, at)
        return level * x / np.abs(x).max()

    core = layer(1.0, 0.005) + sum(layer(0.35, 0.004, at=s) for s in starts[1:])          # the other hands follow, softer
    core += layer(0.35, tail * 0.5, at=starts[-1]) + layer(0.6 * air, tail * 0.6, lo=6000 * up, hi=14000)
    sides = [layer(0.18 * width, tail * 1.6, 0.004, starts[-1]) for _ in range(2)]
    if style == "snap":
        core += 0.6 * _modes(t, rate, [(2100 * up, 1.0, 0.012), (3150 * up, 0.5, 0.007)])
    return _end(_stereo(core, *sides), rate)


# ---- snares and rims -------------------------------------------------------------------------------------------------
# name: words, role, seconds, shell Hz, shell decay, shell level, noise band, noise decay, noise level, ring [(Hz, level, decay)], width
SNARES = {
    "house": ("crisp house snare, more noise than tone", "snare", 0.40, 190, 0.060, 0.7, (1500, 10000), 0.085, 2.0, (), 0.25),
    "tight": ("short snappy snare for tech house", "snare", 0.24, 210, 0.040, 0.7, (2000, 11000), 0.048, 2.0, (), 0.15),
    "big": ("fat wide festival snare with a long tail", "snare", 0.80, 180, 0.090, 0.8, (900, 12000), 0.180, 1.8, (), 0.8),
    "soft": ("soft low snare for amapiano and breaks", "snare", 0.30, 170, 0.055, 0.8, (1200, 6500), 0.060, 1.2, (), 0.25),
    "dembow": ("short bright pitched dembow snare for reggaeton", "snare", 0.18, 235, 0.032, 0.8, (2200, 9000), 0.036, 2.0,
               ((430, 0.35, 0.022),), 0.1),
    "rimshot": ("rimshot: stick on rim and head at once, cracking", "snare", 0.20, 250, 0.030, 0.7, (2500, 10000), 0.022, 1.4,
                ((850, 0.5, 0.028), (1480, 0.35, 0.018)), 0.1),
    "rim": ("rim click (side stick): dry wooden tick for amapiano and Afro grooves", "snare", 0.12, 520, 0.012, 0.6, (3000, 9000),
            0.003, 0.5, ((1720, 0.8, 0.011), (2600, 0.3, 0.006)), 0.0),
}


def _snare(style, v, rate, rng, take):
    _, _, seconds, f0, shell_tau, shell, band, tau, level, ring, width = SNARES[style]
    up, long = 2 ** (v["tune"] / 12) * rng.uniform(0.992, 1.008), v["length"]
    t = _t(seconds * long, rate)
    phase = 2 * np.pi * np.cumsum(f0 * up * (1 + 0.3 * np.exp(-t / 0.008))) / rate
    body = shell * (np.sin(phase) * _env(t, shell_tau * long) + 0.5 * np.sin(1.78 * phase) * _env(t, shell_tau * long * 0.7))
    body += _modes(t, rate, [(hz * up, amp, d * long) for hz, amp, d in ring])
    snap = 0.6 * _noise(rng, t, rate, 4000, 13000) * _env(t, 0.006, 0.0001)
    wires = [level * _noise(rng, t, rate, *band) * _env(t, tau * long, 0.0006) for _ in range(3)]
    return _end(_stereo(_drive(body + snap + wires[0], 0.2), width * 0.6 * wires[1], width * 0.6 * wires[2]), rate)


# ---- hats, rides -----------------------------------------------------------------------------------------------------
METAL = (205.3, 304.4, 369.6, 522.7, 540.0, 800.0)          # the six squares usually quoted for the classic drum-machine cymbal
# name: words, seconds, decay s, band, metal level, noise level
HATS = {
    "closed": ("closed hat", 0.16, 0.022, (7000, 15000), 1.0, 0.7),
    "tight": ("very short closed hat for busy sixteenths", 0.08, 0.010, (8000, 16000), 0.8, 0.9),
    "soft": ("dark soft hat that does not cut through", 0.16, 0.026, (5000, 9500), 0.9, 0.6),
    "bright": ("bright sizzling closed hat", 0.20, 0.034, (9000, 17000), 0.4, 1.2),
    "open": ("open hat, the off-beat lift; cut by the next hit of the same track", 1.05, 0.170, (6500, 15000), 1.0, 0.8),
}


def _hat(style, v, rate, rng, take):
    _, seconds, tau, band, metal, noise = HATS[style]
    t = _t(seconds * v["length"], rate)
    up = 2 ** (v["tune"] / 12) * rng.uniform(0.99, 1.01)
    env = _env(t, tau * v["length"] * rng.uniform(0.93, 1.07), 0.0004)
    squares = sum(_square(t, rate, hz * up, rng.uniform(0, 2 * np.pi)) for hz in METAL) / 3
    body = metal * _filter(squares, rate, band[0], band[1], 4) * env
    sides = [noise * _noise(rng, t, rate, band[0], band[1]) * env for _ in range(2)]
    return _end(_stereo(body, *sides), rate, 0.006)


def _groove(v, rate, rng, take, velocity=0.0):
    return _hat("open" if velocity >= 0.9 else "closed", v, rate, rng, take)


# name: words, seconds, bell share
RIDES = {"bright": ("ride cymbal, washy and bright, for drops", 1.4, 0.25), "bell": ("ride bell, a clear ping on the off-beat", 1.1, 1.0)}


def _ride(style, v, rate, rng, take):
    _, seconds, bell = RIDES[style]
    t = _t(seconds * v["length"], rate)
    up = 2 ** (v["tune"] / 12)
    plate = _rng("ride", style)                                        # the same metal every hit
    wash = _modes(t, rate, [(hz * up, plate.uniform(0.3, 1.0), seconds * v["length"] * plate.uniform(0.2, 0.45))
                            for hz in np.geomspace(700, 9000, 22) * plate.uniform(0.94, 1.06, 22)]) / 5
    ping = _modes(t, rate, [(hz * up, amp, seconds * v["length"] * d) for hz, amp, d in
                            ((562, 0.5, 0.3), (1124, 0.8, 0.25), (1551, 0.5, 0.18), (2193, 0.35, 0.12))])
    stick = _noise(rng, t, rate, 4000, 12000) * _env(t, 0.006, 0.0001)
    sides = [_noise(rng, t, rate, 6000, 14000) * _env(t, seconds * v["length"] * 0.22, 0.004) * 0.35 for _ in range(2)]
    return _end(_stereo((1 - 0.6 * bell) * wash + bell * ping + stick * 0.6, *sides), rate, 0.05)


# ---- shakers and tambourine ------------------------------------------------------------------------------------------
# name: words, band of the forward stroke, decay s, attack s
SHAKERS = {"soft": ("soft dark shaker, back and forth, for sixteenths", (3800, 9000), 0.032, 0.010),
           "bright": ("bright crisp shaker, back and forth", (6000, 14000), 0.028, 0.009),
           "tambourine": ("tambourine: jingles, back and forth", (5000, 13000), 0.060, 0.004)}


def _shaker(style, v, rate, rng, take):
    _, (low, high), tau, attack = SHAKERS[style]
    back = take % 2
    if back:                                                  # the way back: slower to speak, darker, a little quieter
        low, high, tau, attack = low * 0.8, high * 0.8, tau * 0.8, attack * 1.9
    up, long = 2 ** (v["tune"] / 12), v["length"]
    t = _t((attack + tau * 6) * long, rate)
    swell = np.minimum(1.0, t / 0.001) * (0.45 + 0.55 * np.sin(0.5 * np.pi * np.minimum(1.0, t / (attack * long))))
    env = swell * np.exp(-np.maximum(t - attack * long, 0) / (tau * long))
    grains = [rng.standard_normal(len(t)) * (0.35 + np.abs(_filter(rng.standard_normal(len(t)), rate, high=600)) * 5) for _ in range(2)]
    left, right = (_filter(g, rate, low * up, high * up) * env * 0.35 for g in grains)
    if style == "tambourine":
        ring = _jingles(t, rate, "tambourine", up, 0.07 * long, rng) * np.minimum(1.0, t / attack)
        left, right = left + ring, right + ring
    return _end(_stereo(0.35 * (left + right), left * 0.65, right * 0.65), rate)


def _jingles(t, rate, name, up, tau, rng):
    """Small metal discs: a fixed cluster of high partials, rattling a few times."""
    discs = _rng("jingles", name)
    ring = _modes(t, rate, [(hz * up, discs.uniform(0.3, 1.0), tau * discs.uniform(0.6, 1.3)) for hz in discs.uniform(4200, 11500, 18)]) / 7
    rattle = 1.0 + sum(rng.uniform(0.2, 0.6) * _env(t, 0.006, 0.001, at) for at in np.cumsum(rng.uniform(0.007, 0.016, 3)))
    return ring * rattle


# ---- hand drums, toms, blocks ----------------------------------------------------------------------------------------
MEMBRANE = tuple(float(z / jn_zeros(0, 1)[0]) for z in sorted(np.concatenate([jn_zeros(m, 2) for m in range(5)]))[:6])    # ideal round head
# name: words, head Hz, decay s, pitch drop, level of each overtone, slap (band, level, decay), body Hz and level, jingle level
DRUMS = {
    "conga_low": ("low conga (tumba), open tone", 140, 0.20, 0.10, (0.5, 0.25, 0.12), ((1200, 5000), 0.25, 0.006), None, 0),
    "conga_high": ("high conga (quinto), open tone", 225, 0.15, 0.10, (0.5, 0.25, 0.12), ((1500, 6000), 0.3, 0.005), None, 0),
    "conga_slap": ("conga slap, sharp and dry: accents in Afro grooves", 240, 0.05, 0.05, (0.9, 0.8, 0.6, 0.5), ((1500, 7000), 1.1, 0.014),
                   None, 0),
    "bongo": ("bongo, small and high", 390, 0.08, 0.12, (0.6, 0.35, 0.2), ((2000, 8000), 0.4, 0.004), None, 0),
    "tom_low": ("low tom", 88, 0.24, 0.35, (0.25, 0.1), ((600, 4000), 0.25, 0.008), None, 0),
    "tom_mid": ("middle tom", 128, 0.19, 0.35, (0.25, 0.1), ((800, 5000), 0.25, 0.007), None, 0),
    "tom_high": ("high tom", 184, 0.15, 0.35, (0.25, 0.1), ((1000, 6000), 0.25, 0.006), None, 0),
    "doum": ("darbuka doum: the deep centre stroke", 180, 0.07, 0.08, (0.4, 0.2), ((600, 3000), 0.25, 0.005), (88, 1.6, 0.17), 0),
    "tek": ("darbuka tek: bright ringing rim stroke", 500, 0.06, 0.0, (1.0, 0.9, 0.7, 0.5, 0.35), ((3000, 10000), 0.9, 0.007), None, 0),
    "ka": ("darbuka ka: the other hand's rim stroke, shorter and darker than tek", 540, 0.032, 0.0, (0.8, 0.6, 0.35),
           ((2500, 8000), 0.7, 0.005), None, 0),
    "jingle_doum": ("frame drum with jingles, the low head stroke, jingles barely stirred", 118, 0.13, 0.08, (0.4, 0.2), ((800, 4000), 0.2, 0.005), None, 0.12),
    "jingle_tek": ("frame drum with jingles, the rim stroke, jingles ringing", 620, 0.035, 0.0, (0.7, 0.5), ((2500, 9000), 0.6, 0.006), None, 2.4),
    "frame_doum": ("frame drum doum: soft, very deep and long", 74, 0.30, 0.06, (0.35, 0.18, 0.08), ((300, 1800), 0.25, 0.012), None, 0),
    "frame_tek": ("frame drum tek: dry edge stroke", 330, 0.045, 0.0, (0.8, 0.6, 0.4), ((1800, 7000), 0.8, 0.008), None, 0),
}


def _drum(style, v, rate, rng, take):
    _, f0, decay, drop, overtones, (band, slap, slap_tau), low, jingles = DRUMS[style]
    up, long = 2 ** (v["tune"] / 12) * rng.uniform(0.994, 1.006), v["length"]
    decay *= long * rng.uniform(0.95, 1.05)
    t = _t(max(decay * 6, 0.35 * long if jingles else 0.0), rate)
    glide = 1 + drop * np.exp(-t / 0.02)
    phase = 2 * np.pi * np.cumsum(f0 * up * glide) / rate
    y = np.sin(phase) * _env(t, decay, 0.001)
    for i, level in enumerate(overtones, 1):
        if f0 * up * MEMBRANE[i] < rate * CEILING:
            y += level * rng.uniform(0.8, 1.2) * np.sin(MEMBRANE[i] * phase) * _env(t, decay / MEMBRANE[i] ** 1.5, 0.001)
    y += slap * _noise(rng, t, rate, *band) * _env(t, slap_tau, 0.0002)
    if low:
        y += low[1] * np.sin(2 * np.pi * low[0] * up * t) * _env(t, low[2] * long, 0.001)
    if jingles:
        y += jingles * _jingles(t, rate, "riq", up, 0.07 * long, rng)
    return _stereo(_end(y, rate, 0.015))


def _shaken_jingles(v, rate, rng, take):
    t = _t(0.35 * v["length"], rate)
    up = 2 ** (v["tune"] / 12)
    ring = [_jingles(t, rate, "riq", up, 0.06 * v["length"], rng) * np.minimum(1.0, t / 0.003) for _ in range(2)]
    return _end(_stereo(0.5 * (ring[0] + ring[1]), 0.5 * ring[0], 0.5 * ring[1]), rate)


def _woodblock(v, rate, rng, take, f0=880.0, tau=0.028):
    up = 2 ** (v["tune"] / 12) * rng.uniform(0.996, 1.004)
    t = _t(tau * 7 * v["length"], rate)
    y = _modes(t, rate, [(f0 * up, 1.0, tau * v["length"]), (f0 * up * 2.72, 0.45, tau * v["length"] * 0.5),
                         (f0 * up * 5.1, 0.15, tau * v["length"] * 0.25)])
    y += 0.4 * _noise(rng, t, rate, 2500, 8000) * _env(t, 0.002, 0.0001)
    return _stereo(_end(y, rate))


def _cowbell(v, rate, rng, take):
    up = 2 ** (v["tune"] / 12)
    t = _t(0.40 * v["length"], rate)
    y = _filter(_square(t, rate, 540 * up) + _square(t, rate, 800 * up), rate, 500, 5000)
    y *= 0.6 * _env(t, 0.012 * v["length"]) + 0.4 * _env(t, 0.09 * v["length"])
    return _stereo(_end(y, rate))


# ---- the part: takes, levels, choking --------------------------------------------------------------------------------
def _part(events, rate, values, *, name, voice, choke=False, by_velocity=False):
    """The whole part of one drum: every hit a take of ``voice``, brought to the peak, scaled by its velocity."""
    events = sorted(events, key=lambda e: e.start)
    takes, placed, frames, start, after = {}, [], 0, None, None
    for e in reversed(events):                                              # from the end: `after` is where the next hit falls
        at = max(0, int(round(e.start * rate)))
        if e.velocity <= 0:
            continue
        if at != start:
            start, after = at, start
        take = e.nth % TAKES
        key = (take, e.velocity >= 0.9) if by_velocity else take
        if key not in takes:
            rng = _rng(name, take)
            hit = voice(values, rate, rng, take, velocity=e.velocity) if by_velocity else voice(values, rate, rng, take)
            level = PEAK * (1.0 if take < 2 else 10 ** (-0.5 * rng.random() / 20))
            if name.startswith("shaker") and take % 2:                      # the way back is the quieter stroke
                level *= 0.7
            if name.startswith(("hat.", "ride.")) or name in ("shaker.bright", "shaker.tambourine"):
                hit = drum_maker.mono_safe(hit, rate)            # their two noises side by side cancelled in mono
            if name.startswith(("clap", "snare")):
                hit = drum_maker.tame(hit, rate)                 # no tips far over the hit
            if name.startswith("clap"):                          # a clap is set by loudness, every other drum by its peak
                takes[key] = drum_maker.set_loud(hit, rate) * (level / PEAK)
            else:
                takes[key] = hit * (level / max(float(np.abs(hit).max()), 1e-9))
        hit = takes[key] * min(float(e.velocity), 1.0) ** 1.5
        if choke and after is not None and after - at < len(hit):
            hit = _end(hit[:after - at + max(2, int(0.005 * rate))].copy(), rate, 0.005)
        placed.append((at, hit))
        frames = max(frames, at + len(hit))
    out = np.zeros((frames, 2))
    for at, hit in placed:
        out[at:at + len(hit)] += hit
    return out.astype(np.float32)


def _semitones_and_length() -> dict:
    return {"tune": Param(-12, 12, 0, "semitones"), "length": Param(0.3, 2.5, 1, "times its usual length")}


def _add(name, role, words, voice, params=None, **how):
    register(Sound(name, "drum", role, words, partial(_part, name=name, voice=voice, **how), "own synth",
                   params=params or _semitones_and_length()))


for _style, (_words, _usual, *_) in KICKS.items():
    _add(f"kick.{_style}", "kick", _words, partial(_kick, _style), choke=True, params={
        "tune": Param(30, 90, _usual[0], "Hz of the fundamental: the key's root or fifth"),
        "length": Param(0.12, 1.5, _usual[1], "seconds"),
        "click": Param(0, 1, _usual[2], "the beater's tick"),
        "drive": Param(0, 1, _usual[3], "distortion")})
for _style, (_words, *_) in CLAPS.items():
    _add(f"clap.{_style}", "snare", _words, partial(_clap, _style))
for _style, (_words, _role, *_) in SNARES.items():
    _add(f"snare.{_style}", _role, _words, partial(_snare, _style))
for _style, (_words, *_) in HATS.items():
    _add(f"hat.{_style}", "hats", _words, partial(_hat, _style), choke=True)
_add("hat.groove", "hats", "closed and open hat on one track: X is open, x o g closed, each stroke shuts the one before", _groove,
     choke=True, by_velocity=True)
for _style, (_words, *_) in RIDES.items():
    _add(f"ride.{_style}", "hats", _words, partial(_ride, _style))
for _style, (_words, *_) in SHAKERS.items():
    _add(f"shaker.{_style}", "percussion" if _style == "tambourine" else "hats", _words, partial(_shaker, _style))
for _style, (_words, *_) in DRUMS.items():
    _add(f"perc.{_style}", "percussion", _words, partial(_drum, _style))
_add("perc.jingles", "percussion", "frame-drum jingles alone, shaken", _shaken_jingles)
_add("perc.woodblock", "percussion", "woodblock", _woodblock)
_add("perc.clave", "percussion", "clave: a very short high wooden click", partial(_woodblock, f0=2450.0, tau=0.016))
_add("perc.cowbell", "percussion", "cowbell", _cowbell)
