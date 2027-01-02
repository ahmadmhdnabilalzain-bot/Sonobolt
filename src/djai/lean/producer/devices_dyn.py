"""Dynamics strips: compressor with side-chain, bus glue, dynamic EQ (a multiband compressor's band), de-esser, transient
shaper and the ducking shaper (DJAI-683).

Detectors work on blocks of 32 frames and read the block they act on, so a gain is never late. Bands are split without
phase shift and the gain moves only the band: outside the moments it works, the sound comes through bit for bit. The static
curve of the compressors is the ``daw``'s ``Compressor.gain_computer``.

The duck is drawn, not detected: it is told where the hits are. It falls in ``attack_ms`` **before** the hit, is at its
full depth on the hit, holds, and is back at 0 dB ``beats`` after the hit. Falls and returns are smooth (half a cosine), so
nothing clicks. Where two ducks overlap the deeper one counts.

Limits: textbook forms, measured on test signals for doing what is written; how they sound is not judged.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, iirpeak, sosfilt, sosfiltfilt

from ..daw.devices import Compressor as DawCompressor
from .devices_base import Choice, Data, Num, Strip, block_peaks, follow, gain, loud_db, low_band, per_frame, signal, to_db

KEY = Data(None, "the signal that is listened to (frames, 2); without it the sound listens to itself", signal)


def _key(x: np.ndarray, key: np.ndarray | None) -> np.ndarray:
    """The side-chain at the length of ``x``: cut, or silence after its end."""
    if key is None:
        return x
    out = np.zeros_like(x)
    n = min(len(x), len(key))
    out[:n] = key[:n]
    return out


def reduction(peaks: np.ndarray, threshold_db: float, ratio: float, knee_db: float, attack_ms: float,
              release_ms: float, rate: int, most_db: float = 0.0) -> np.ndarray:
    """Gain change (dB, <= 0) per block for a detector that sees ``peaks``. ``most_db``: never more than this (0: no
    limit), taken before the smoothing, so that a loud key does not hold the gain down long after it has gone."""
    wanted = DawCompressor(threshold_db, ratio, knee_db=knee_db).gain_computer(to_db(peaks))
    if most_db:
        wanted = np.maximum(wanted, -most_db)
    return -follow(-wanted, attack_ms, release_ms, rate)


class Compressor(Strip):
    kind = "compressor"
    words = "evens the level out; with a key it ducks under another part (external side-chain)"
    PARAMS = {
        "threshold_db": Num(-60, 12, -18, "dBFS, or dB from the loud level of what is listened to (see relative)"),
        "relative": Choice((True, False), True, "threshold counted from the signal's own loud level"),
        "ratio": Num(1, 40, 1, "1 is off"),
        "attack_ms": Num(0.1, 300, 10),
        "release_ms": Num(5, 2000, 120),
        "knee_db": Num(0, 24, 6),
        "makeup_db": Num(-12, 24, 0),
        "mix": Num(0, 1, 1, "under 1: parallel compression"),
        "key": KEY,
        "key_highpass": Num(0, 2000, 0, "the detector ignores what is under this, Hz"),
    }

    def apply(self, x):
        s = self.set
        makeup = float(gain(s["makeup_db"]))
        if s["mix"] == 0 or (s["ratio"] == 1 and s["makeup_db"] == 0):
            return x
        if s["ratio"] == 1:
            return x * (1 - s["mix"] + s["mix"] * makeup)
        key = _key(x, s["key"])
        if s["key_highpass"] > 0:
            key = sosfilt(butter(2, s["key_highpass"], "high", fs=self.rate, output="sos"), key, axis=0)
        peaks = block_peaks(key)
        threshold = s["threshold_db"] + (loud_db(peaks) if s["relative"] else 0.0)
        db = reduction(peaks, threshold, s["ratio"], s["knee_db"], s["attack_ms"], s["release_ms"], self.rate)
        self.report = {"threshold_dbfs": round(threshold, 2), "max_gain_reduction_db": round(float(-db.min()), 2),
                       "mean_gain_reduction_db": round(float(-db.mean()), 2)}
        g = gain(per_frame(db, len(x))) * makeup
        return x * ((1 - s["mix"]) + s["mix"] * g)[:, None]


class Glue(Compressor):
    kind = "glue"
    words = "gentle bus compressor: a group of parts moves as one"
    PARAMS = {**Compressor.PARAMS,
              "threshold_db": Num(-60, 12, -6, "dB from the loud level of the bus (see relative)"),
              "ratio": Num(1, 10, 2, "1 is off"),
              "attack_ms": Num(0.1, 300, 30, "slow enough that drum attacks pass"),
              "release_ms": Num(5, 2000, 150)}


class DynamicEQ(Strip):
    kind = "dynamic_eq"
    words = ("turns one band down only while the key is loud in that band: the voice clear of the lead, the kick clear "
             "of the bass; as low or high it is a multiband compressor's band. Take it when the words are hard to follow: on "
             "two songs whose voice already sat 11 to 13 dB over the music in 1 to 4 kHz it added 2 dB, with no pumping")
    PARAMS = {
        "shape": Choice(("bell", "low", "high", "band"), "bell",
                        "a bell around hz, everything under it, everything over it, or all of hz to top_hz alike"),
        "top_hz": Num(100, 18000, 4000, "band only: its upper edge"),
        "hz": Num(30, 16000, 2500, "the centre of a bell; where low or high splits (all of range_db from an octave past it)"),
        "q": Num(0.3, 8, 1.4, "bell only: higher is narrower"),
        "threshold_db": Num(-60, 12, -12, "dB from the loud level of the key's band (see relative)"),
        "relative": Choice((True, False), True, "threshold counted from the key band's own loud level"),
        "ratio": Num(1, 40, 3, "1 is off"),
        "range_db": Num(0, 24, 0, "the most the band goes down, dB; 0 is off"),
        "attack_ms": Num(0.1, 200, 8),
        "release_ms": Num(5, 2000, 150),
        "key": KEY,
    }

    def band(self, x: np.ndarray) -> np.ndarray:
        """The band, in phase with ``x``: at the centre of a bell it is ``x`` itself."""
        s = self.set
        if s["shape"] == "low":
            return low_band(x, s["hz"], self.rate)
        if s["shape"] == "high":
            return x - low_band(x, s["hz"], self.rate)
        if s["shape"] == "band":
            top = max(s["top_hz"], s["hz"] * 1.5)
            return low_band(x, top, self.rate, order=4) - low_band(x, s["hz"], self.rate, order=4)
        # run both ways the response is squared: 0.644 of the Q gives the same -3 dB width as the Q asked for
        b, a = iirpeak(s["hz"], s["q"] * 0.644, fs=self.rate)
        sos = np.concatenate((b, a))[None, :]
        return sosfiltfilt(sos, x, axis=0, padlen=min(len(x) - 1, 4096))

    def apply(self, x):
        s = self.set
        if s["range_db"] == 0 or s["ratio"] == 1:
            return x
        band = self.band(x)
        peaks = block_peaks(band if s["key"] is None else self.band(_key(x, s["key"])))
        threshold = s["threshold_db"] + (loud_db(peaks) if s["relative"] else 0.0)
        db = reduction(peaks, threshold, s["ratio"], 6.0, s["attack_ms"], s["release_ms"], self.rate, s["range_db"])
        self.report = {"threshold_dbfs": round(threshold, 2), "max_gain_reduction_db": round(float(-db.min()), 2),
                       "mean_gain_reduction_db": round(float(-db.mean()), 2)}
        return x + (gain(per_frame(db, len(x))) - 1)[:, None] * band


class DeEsser(Strip):
    kind = "deesser"
    words = "turns the top of a voice down only on the s and sh sounds"
    PARAMS = {
        "hz": Num(3000, 12000, 5500, "where the hiss starts: -6 dB of the work here, all of it from a fifth higher"),
        "threshold_db": Num(-36, 0, -8, "how loud the top may be next to the whole voice before it is turned down"),
        "range_db": Num(0, 18, 0, "the most it goes down, dB; 0 is off"),
        "release_ms": Num(5, 500, 60),
    }

    def apply(self, x):
        s = self.set
        if s["range_db"] == 0:
            return x
        top = x - low_band(x, s["hz"], self.rate, order=4)
        whole, hiss = block_peaks(x), block_peaks(top)
        # level next to level: the same answer on a quiet take and a hot one
        over = to_db(follow(hiss, 0.5, 15, self.rate)) - to_db(follow(whole, 0.5, 15, self.rate)) - s["threshold_db"]
        over = np.where(to_db(hiss) > loud_db(whole) - 36, np.clip(over, 0, s["range_db"]), 0.0)
        db = -follow(over, 0.7, s["release_ms"], self.rate)
        self.report = {"max_gain_reduction_db": round(float(-db.min()), 2),
                       "fraction_working": round(float(np.mean(db < -0.5)), 4)}
        return x + (gain(per_frame(db, len(x))) - 1)[:, None] * top


class Transient(Strip):
    kind = "transient"
    words = "more or less attack, more or less ring, at any level: punchier or softer drums"
    PARAMS = {
        "attack_db": Num(-12, 12, 0, "gain of the first milliseconds of a hit"),
        "sustain_db": Num(-12, 12, 0, "gain of what rings after it"),
    }
    FULL_DB = 9.0        # this far apart, the followers count as a full attack or a full tail

    def apply(self, x):
        s = self.set
        if s["attack_db"] == 0 and s["sustain_db"] == 0:
            return x
        peaks = block_peaks(x)
        floor = max(float(peaks.max()) * 1e-3, 1e-5)                # -60 dB under the loudest hit is nothing
        level = np.maximum(peaks, floor)
        fast, slow = follow(level, 0.1, 40, self.rate), follow(level, 20, 40, self.rate)
        short, long = follow(level, 0.1, 15, self.rate), follow(level, 0.1, 250, self.rate)
        attack = np.clip((to_db(fast) - to_db(slow)) / self.FULL_DB, 0, 1)
        ring = np.clip((to_db(long) - to_db(short)) / self.FULL_DB, 0, 1) * (peaks > floor)
        db = follow(s["attack_db"] * attack + s["sustain_db"] * ring, 0.7, 2.0, self.rate)
        return x * gain(per_frame(db, len(x)))[:, None]


def _times(name: str, value) -> np.ndarray:
    t = np.asarray(value, np.float64).ravel()
    if not np.isfinite(t).all():
        raise ValueError(f"{name} is a list of times in seconds")
    return np.sort(t)


RETURNS = {"smooth": lambda u: 0.5 - 0.5 * np.cos(np.pi * u), "linear": lambda u: u,
           "fast": lambda u: np.sin(0.5 * np.pi * u), "slow": lambda u: 1 - np.cos(0.5 * np.pi * u)}
# The score's words for a duck: the shape of the way back, how long before the hit the fall begins, the hold.
WORDS_OF_THE_SCORE = {"pump": ("smooth", {"attack_ms": 4.0}),                 # down at once, back in a swell: the usual one
                      "soft": ("smooth", {"attack_ms": 40.0, "hold": 0.0}),   # gentle both ways
                      "gate": ("fast", {"attack_ms": 4.0})}                   # down, held, back at once


class Duck(Strip):
    kind = "duck"
    words = "the tempo-locked ducking shaper: down under every hit, back on the beat; the pumping of dance music"
    PARAMS = {
        "hits": Data(np.empty(0), "the times of the hits in seconds (the start of each note of the track it makes way for)", _times),
        "bpm": Num(40, 220, 120, "turns beats into seconds"),
        "depth_db": Num(0, 40, 0, "how far down on the hit; 0 is off"),
        "beats": Num(0.05, 4, 0.5, "from the hit until it is back at 0 dB"),
        "hold": Num(0, 4, 0.06, "beats it stays at full depth after the hit (less than beats)"),
        "attack_ms": Num(1, 100, 4, "how long before the hit the fall begins"),
        "curve": Choice((*WORDS_OF_THE_SCORE, *RETURNS), "pump", "pump, soft and gate are the score's; the rest only shape the way back"),
        "split_hz": Num(0, 5000, 0, "only what is under this frequency goes down; 0: all of it"),
        "below": Num(0, 500, 0, "the score's name for split_hz; wins over it"),
    }

    def __init__(self, **given):
        super().__init__(**given)
        _, more = WORDS_OF_THE_SCORE.get(self.set["curve"], (None, {}))
        if self.set["curve"] == "gate":
            more = {**more, "hold": max(self.set["beats"] - 1 / 16, 0.0)}
        self.set.update({k: v for k, v in more.items() if k not in given})      # what is written out wins

    def curve_db(self, n: int) -> np.ndarray:
        """The gain in dB at every frame of a part of ``n`` frames."""
        s, rate = self.set, self.rate
        beat = 60.0 / s["bpm"]
        back = s["beats"] * beat
        hold = min(s["hold"] * beat, 0.9 * back)
        attack = s["attack_ms"] / 1000
        rise = RETURNS[WORDS_OF_THE_SCORE.get(s["curve"], (s["curve"],))[0]]
        depth = s["depth_db"]
        out = np.zeros(n)
        for hit in s["hits"]:
            at = int(round(hit * rate))
            first, last = at - int(round(attack * rate)), at + int(round(back * rate))
            lo, hi = max(first, 0), min(last, n)
            if hi <= lo:
                continue
            t = (np.arange(lo, hi) - at) / rate
            shape = np.empty(len(t))
            before, after = t < 0, t > hold
            shape[before] = -depth * (0.5 - 0.5 * np.cos(np.pi * np.clip(1 + t[before] / attack, 0, 1)))
            shape[~before & ~after] = -depth
            shape[after] = -depth * (1 - rise(np.clip((t[after] - hold) / (back - hold), 0, 1)))
            np.minimum(out[lo:hi], shape, out=out[lo:hi])
        return out

    def apply(self, x):
        s = self.set
        if s["depth_db"] == 0 or not len(s["hits"]):
            return x
        g = gain(self.curve_db(len(x)))
        if split := s["below"] or s["split_hz"]:
            return x + (g - 1)[:, None] * low_band(x, split, self.rate)
        return x * g[:, None]
