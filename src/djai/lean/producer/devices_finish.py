"""The finish (DJAI-694 to DJAI-696): colour, width that survives mono, and one finishing chain per element.

**Colour** is what a "vintage" box does, built our own way from what such tools are known to do: filters in front, slow and
fast pitch drift, drive, fewer bits and a lower rate, noise and crackle that come and go **with the sound**, short dropouts,
a small room. ``amount`` is the one knob; each module has its own share of it. The level out is the level in.

**Widen** brings a part to a width: it adds as much side signal, made from the middle by all-pass filters, as is missing
(a part already that wide is left alone), and the mono sum is the input, bit for bit up to rounding.

``finish(element, bpm)`` is the chain a sound of that element brings along, in the score's notation (a ``strip``).

Limits: every number here is our judgement. Measured for doing what is written; nobody has heard any of it.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, lfilter, sosfilt

from .devices_base import Num, Strip, block_peaks, follow, gain, per_frame
from .devices_space import Reverb
from .devices_tone import EQ, Saturation

DRIFT = ((0.55, 9.0), (6.3, 3.0))       # Hz, and peak pitch cents at full wobble: slow "wow", quick "flutter"


def _wobbled(x: np.ndarray, share: float, rate: int) -> np.ndarray:
    """``x`` read at a place that sways: the pitch goes up and down by a few cents around what it was."""
    t = np.arange(len(x)) / rate
    late = np.zeros(len(x))
    for hz, cents in DRIFT:     # a delay of A sin(2 pi f t) bends the pitch by 1200/ln 2 * 2 pi f A cents at most
        late += share * cents * np.log(2) / 1200 / (2 * np.pi * hz) * np.sin(2 * np.pi * hz * t) * rate
    place = np.clip(np.arange(len(x)) - late, 0, len(x) - 1)
    i = place.astype(np.int64)
    f = (place - i)[:, None]
    p0, p1, p2, p3 = (x[np.clip(i + k, 0, len(x) - 1)] for k in (-1, 0, 1, 2))
    return p1 + 0.5 * f * (p2 - p0 + f * (2 * p0 - 5 * p1 + 4 * p2 - p3 + f * (3 * (p1 - p2) + p3 - p0)))


def _noise(n: int, rate: int) -> np.ndarray:
    """Surface noise with crackle, stereo, loudness about 1: the same every time."""
    rng = np.random.default_rng(33)
    hiss = sosfilt(butter(2, [300, 7000], "band", fs=rate, output="sos"), rng.standard_normal((n, 2)), axis=0) * 1.6
    ticks = np.zeros(n)
    count = int(n / rate * 7)
    if count:
        ticks[rng.integers(0, n, count)] = rng.uniform(3, 14, count) * rng.choice((-1, 1), count)
    ticks = lfilter([1.0], [1.0, -0.6], ticks)
    return hiss + ticks[:, None]


class Colour(Strip):
    kind = "colour"
    words = "the worn-record and old-tape colour: drift, drive, fewer bits, noise that follows the sound, dropouts, a small room"
    PARAMS = {
        "amount": Num(0, 1, 0, "the one knob; 0 is off"),
        "noise": Num(0, 1, 0.3, "surface noise and crackle, under the sound and only while it sounds"),
        "wobble": Num(0, 1, 0.5, "pitch drift: at 1 and amount 1, up to 12 cents, in tune on average"),
        "drive": Num(0, 1, 0.5, "tape drive"),
        "crush": Num(0, 1, 0, "fewer bits and a lower sample rate, mixed in"),
        "space": Num(0, 1, 0.3, "a small room"),
        "dropout": Num(0, 1, 0, "brief dips, as a worn tape has: pumping on purpose"),
        "highpass": Num(0, 2000, 0, "in front of it all"),
        "lowpass": Num(0, 20000, 0, "in front of it all; 0 is off"),
        "bpm": Num(0, 220, 0, "the song's tempo, so that the room's pre-delay sits in time; 0: 12 ms"),
    }

    def apply(self, x):
        s, rate = self.set, self.rate
        amount = s["amount"]
        if amount == 0:
            return x
        share = {k: amount * s[k] for k in ("noise", "wobble", "drive", "crush", "space", "dropout")}
        y = EQ(highpass=s["highpass"], lowpass=s["lowpass"]).apply(x)
        before = float(np.sqrt(np.mean(y ** 2)))
        if share["wobble"] > 0:
            y = _wobbled(y, share["wobble"], rate)
        if share["drive"] > 0:
            y = Saturation(drive_db=10 * share["drive"], bias=0.15).apply(y)
        top = float(np.abs(y).max())
        if share["crush"] > 0 and top > 0:
            hold = 1 + int(round(5 * share["crush"]))                   # down to a sixth of the rate
            steps = 2.0 ** (15 - 8 * share["crush"])                     # down to 8 bits
            worn = np.round(y[(np.arange(len(y)) // hold) * hold] / top * steps) / steps * top
            worn = sosfilt(butter(4, min(0.45 * rate / hold * 1.6, 0.45 * rate), "low", fs=rate, output="sos"), worn, axis=0)
            y = y + share["crush"] * (worn - y)
        if share["space"] > 0:
            room = Reverb(space="room", mix=0.28 * share["space"], predelay_ms=60000 / s["bpm"] / 16 if s["bpm"] else 12)
            y = room.apply(y)
        now = float(np.sqrt(np.mean(y ** 2)))
        if now > 0 and before > 0:
            y = y * (before / now)                                      # the knob changes the colour, not the level
        if share["noise"] > 0:
            peaks = block_peaks(x)
            level = follow(peaks, 5, 120, rate)
            y = y + _noise(len(y), rate) * per_frame(level, len(y))[:, None] * (share["noise"] * float(gain(-34)))
        if share["dropout"] > 0:
            rng = np.random.default_rng(8)
            g = np.ones(len(y))
            at = int(rng.uniform(0.6, 2.0) * rate)
            while at < len(y):
                length = int(rng.uniform(0.06, 0.14) * rate)
                dip = (1 - float(gain(-12 * share["dropout"]))) * np.hanning(length)[:max(0, len(y) - at)]
                g[at:at + len(dip)] -= dip
                at += length + int(rng.uniform(1.2, 3.2) * rate)
            y = y * g[:, None]
        return y


class Widen(Strip):
    kind = "widen"
    words = "makes a narrow part wide, in a way mono undoes exactly; a part already that wide is left as it is"
    PARAMS = {
        "side_db": Num(-60, 0, -60, "how wide: the side against the middle over above_hz; -60 is off, -6 wide, -2 very wide"),
        "above_hz": Num(100, 4000, 300, "nothing under this is widened"),
    }
    DELAYS_MS, G = (3.1, 5.3, 8.9, 13.7), 0.6          # all-pass filters: every pitch, in another place in time

    def apply(self, x):
        s, rate = self.set, self.rate
        if s["side_db"] <= -60:
            return x
        mid = (x[:, 0] + x[:, 1]) / 2
        high = butter(4, s["above_hz"], "high", fs=rate, output="sos")
        side = sosfilt(high, mid)
        there = sosfilt(high, (x[:, 0] - x[:, 1]) / 2)
        want = float(np.mean(side ** 2)) * float(gain(s["side_db"])) ** 2
        if want <= float(np.mean(there ** 2)) or not np.any(side):
            return x
        for ms in self.DELAYS_MS:
            d = int(ms * rate / 1000)
            b, a = np.zeros(d + 1), np.zeros(d + 1)
            b[0], b[-1], a[0], a[-1] = -self.G, 1.0, 1.0, -self.G
            side = lfilter(b, a, side)
        # as much of the new side as brings the whole to the width asked; it may already share something with what is there
        new, shared, old = float(np.mean(side ** 2)), float(np.mean(side * there)), float(np.mean(there ** 2))
        side = side * float((-shared + np.sqrt(shared ** 2 + new * (want - old))) / new)
        return x + np.stack((side, -side), axis=1)


# ---- what a sound brings along ------------------------------------------------------------------------------------

def _d(kind: str, **settings) -> dict:
    return {"kind": kind, **settings}


def _plate(mix: float, bpm: float, space: str = "plate") -> dict:
    return _d("reverb", space=space, mix=mix, predelay_ms=round(60000 / bpm / 16, 1), low_hz=350)


def _throw(mix: float, bpm: float, beats: float) -> dict:
    return _d("echo", bpm=bpm, beats=beats, feedback=0.3, pingpong=True, duck_db=9.0, mix=mix, low_hz=500, high_hz=5000)


ELEMENTS = ("lead", "pluck", "chords", "pad", "keys", "bass", "808", "kick", "clap", "hats", "hand_percussion",
            "oriental_lead", "voice")


def finish(element: str, bpm: float = 120) -> list[dict]:
    """The finishing chain of an element as a score's ``strip``. It replaces the role's usual chain, so it holds its
    cleaning and its shaping too."""
    if element not in ELEMENTS:
        raise ValueError(f"there is a finish for {', '.join(ELEMENTS)}; not {element!r}")
    chains = {
        "lead": [_d("eq", highpass=180, bands=[[3000, 1.5, 1.0]], high_shelf_hz=6000, high_shelf_db=3.0),
                 _d("saturation", drive_db=3.0, bias=0.1), _d("widen", side_db=-3.0, above_hz=350), _plate(0.14, bpm),
                 _throw(0.10, bpm, 0.75), _d("width", mono_below=180), _d("clip", relative=True, ceiling_db=-4.0)],
        "pluck": [_d("eq", highpass=200, high_shelf_hz=6000, high_shelf_db=3.0), _d("saturation", drive_db=2.0),
                  _d("widen", side_db=-4.0), _plate(0.12, bpm), _throw(0.14, bpm, 0.75), _d("width", mono_below=200),
                  _d("clip", relative=True, ceiling_db=-3.0)],
        "chords": [_d("eq", highpass=180, high_shelf_hz=6000, high_shelf_db=3.0), _d("chorus", mix=0.15),
                   _d("widen", side_db=-3.0), _plate(0.12, bpm, "hall"), _d("width", mono_below=200)],
        "pad": [_d("eq", highpass=150, lowpass=13000), _d("colour", amount=0.5, noise=0.0, drive=0.3, space=0.0, bpm=bpm),
                _d("chorus", mix=0.4), _d("widen", side_db=-1.0), _plate(0.2, bpm, "hall"), _d("width", mono_below=250)],
        "keys": [_d("eq", highpass=120), _d("colour", amount=0.5, noise=0.25, wobble=0.6, drive=0.5, space=0.0, bpm=bpm),
                 _d("widen", side_db=-6.0), _plate(0.12, bpm, "room"), _d("width", mono_below=150)],
        "bass": [_d("eq", highpass=35, highpass_slope=24), _d("saturation", drive_db=5.0, bias=0.15),
                 _d("compressor", ratio=3.0, threshold_db=-6.0, attack_ms=15, release_ms=100),
                 _d("clip", relative=True, ceiling_db=-2.0), _d("width", mono_below=150)],
        "808": [_d("eq", highpass=32, highpass_slope=24), _d("saturation", drive_db=8.0, bias=0.2),
                _d("clip", relative=True, ceiling_db=-3.0), _d("width", mono_below=200)],
        "kick": [_d("eq", highpass=35, highpass_slope=24), _d("transient", attack_db=2.0),
                 _d("clip", relative=True, ceiling_db=-3.5)],
        "clap": [_d("eq", highpass=150), _d("transient", attack_db=1.0), _d("clip", relative=True, ceiling_db=-5.0),
                 _d("widen", side_db=-8.0, above_hz=600), _plate(0.16, bpm)],
        "hats": [_d("eq", highpass=300, highpass_slope=24, high_shelf_hz=9000, high_shelf_db=1.5),
                 _d("clip", relative=True, ceiling_db=-5.0), _d("widen", side_db=-6.0, above_hz=1000)],
        "hand_percussion": [_d("eq", highpass=150), _d("clip", relative=True, ceiling_db=-6.0), _plate(0.12, bpm, "room"),
                            _d("width", width=1.3, mono_below=200)],
        "oriental_lead": [_d("eq", highpass=200, bands=[[2500, 1.5, 1.0]]), _d("saturation", drive_db=2.0),
                          _d("widen", side_db=-7.0, above_hz=500), _plate(0.16, bpm), _throw(0.10, bpm, 0.75),
                          _d("width", mono_below=200), _d("clip", relative=True, ceiling_db=-3.0)],
        "voice": [_d("eq", highpass=90, highpass_slope=24, bands=[[3500, 2.0, 0.8]], high_shelf_hz=10000, high_shelf_db=1.5),
                  _d("compressor", ratio=3.0, threshold_db=-10.0, attack_ms=5, release_ms=90), _d("deesser", range_db=10.0),
                  _plate(0.08, bpm)],
    }
    return chains[element]

