"""Repair strips (DJAI-683, DJAI-713): the gate (expander) and the resonance tamer.

**Gate.** Below its threshold a part is turned down, by ``ratio`` for every dB it lies under, at most ``range_db``. It looks
ahead: it is open before a note's first sample, holds after the last and closes over ``release_ms``.

**Resonance.** ``resonances(x)`` names the bands of a part that ring: peaks of its long-term spectrum that stand
``threshold_db`` over the octave around them and do so in half of the loud moments or more. The tamer lowers each named band
**only while it rings**, by as much as it stands over the threshold there, at most ``depth_db``.

Limits: a part that holds one note for most of its length has that note named as ringing: use it on drums, voices, buses and
mixes, not on a drone. Measured on made faults; how it sounds is not judged.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d, median_filter
from scipy.signal import iirpeak, sosfiltfilt

from .. import SAMPLE_RATE
from .devices_base import BLOCK, Choice, Data, Num, Strip, block_peaks, follow, gain, loud_db, per_frame, signal, to_db

FFT, HOP = 8192, 2048
NEIGHBOURS = 0.5            # octaves each side a ringing band is compared with


class Gate(Strip):
    kind = "gate"
    words = "turns a part down while it is quiet: noise, bleed and ring between the notes (a gate or an expander)"
    PARAMS = {
        "threshold_db": Num(-80, 0, -30, "dB from the part's own loud level (see relative)"),
        "relative": Choice((True, False), True, "threshold counted from the part's own loud level, not from full scale"),
        "ratio": Num(1, 40, 1, "1 is off; 2 to 4 is a gentle expander, 40 a gate"),
        "range_db": Num(0, 80, 40, "the most it turns down"),
        "attack_ms": Num(0.1, 100, 1, "how fast it opens, before the note"),
        "hold_ms": Num(0, 1000, 40, "how long it stays open after the sound has gone under"),
        "release_ms": Num(5, 2000, 120, "how fast it closes"),
        "key": Data(None, "the signal that is listened to (frames, 2); without it the part listens to itself", signal),
    }

    def apply(self, x):
        s, rate = self.set, self.rate
        if s["ratio"] == 1 or s["range_db"] == 0:
            return x
        key = x
        if s["key"] is not None:
            key = np.zeros_like(x)
            n = min(len(x), len(s["key"]))
            key[:n] = s["key"][:n]
        peaks = block_peaks(key)
        threshold = s["threshold_db"] + (loud_db(peaks) if s["relative"] else 0.0)
        level = to_db(peaks)
        # open ahead of a note by the attack's time, and for the hold after it
        before = int(np.ceil(8 * s["attack_ms"] / 1000 * rate / BLOCK))       # open to within 0.02 dB on the first sample
        after = int(np.ceil(s["hold_ms"] / 1000 * rate / BLOCK))
        size = before + after + 1
        level = maximum_filter1d(level, size, origin=(after - before) // 2 if size > 1 else 0, mode="nearest")
        wanted = np.maximum(np.minimum(level - threshold, 0.0) * (s["ratio"] - 1), -s["range_db"])
        db = follow(wanted, s["attack_ms"], s["release_ms"], rate, start=float(wanted[0]))
        self.report = {"threshold_dbfs": round(float(threshold), 2), "max_gain_reduction_db": round(float(-db.min()), 2),
                       "fraction_shut": round(float(np.mean(db < -3)), 4)}
        return x * gain(per_frame(db, len(x)))[:, None]


# ---- resonances ---------------------------------------------------------------------------------------------------

def _spectra(x: np.ndarray) -> np.ndarray:
    """Power of the mono sum, one row every ``HOP`` frames (the first window starts at frame 0)."""
    m = x.mean(axis=1)
    if len(m) < FFT:
        m = np.pad(m, (0, FFT - len(m)))
    window = np.hanning(FFT)
    starts = range(0, len(m) - FFT + 1, HOP)
    return np.stack([np.abs(np.fft.rfft(m[a:a + FFT] * window)) ** 2 for a in starts])


def _around(k: int, rate: int) -> tuple[int, int]:
    """The bins of the octave around bin ``k``."""
    return max(int(k * 2 ** -NEIGHBOURS), 1), min(int(np.ceil(k * 2 ** NEIGHBOURS)) + 1, FFT // 2 + 1)


def resonances(x: np.ndarray, threshold_db: float = 12.0, count: int = 4, low_hz: float = 150.0,
               high_hz: float = 10000.0, rate: int = SAMPLE_RATE) -> list[dict]:
    """The ringing bands of ``x``: ``[{"hz", "over_db", "q", "share"}]``, the strongest first. ``over_db``: how far the band
    stands over the median of the octave around it in the long-term spectrum; ``share``: in how much of the loud time."""
    frames = _spectra(np.asarray(x, np.float64))
    total = frames.sum(axis=1)
    if total.max() <= 1e-12:
        return []
    loud = frames[total > total.max() * 1e-3]
    mean = loud.mean(axis=0)
    db = 10 * np.log10(mean + 1e-20)
    per_bin = rate / FFT
    lo, hi = max(int(low_hz / per_bin), 2), min(int(high_hz / per_bin), FFT // 2 - 2)
    found = []
    for k in range(lo, hi):
        if not (db[k] >= db[k - 1] and db[k] > db[k + 1]):
            continue
        a, b = _around(k, rate)
        floor = float(np.median(db[a:b]))
        over = float(db[k] - floor)
        if over < threshold_db:
            continue
        around = np.median(loud[:, a:b], axis=1)
        share = float(np.mean(10 * np.log10(loud[:, k] / (around + 1e-20) + 1e-20) >= threshold_db / 2))
        if share < 0.5:
            continue
        left, right = k, k
        while left > a and db[left] > db[k] - 3:
            left -= 1
        while right < b - 1 and db[right] > db[k] - 3:
            right += 1
        # the peak's true place between the bins
        y0, y1, y2 = db[k - 1], db[k], db[k + 1]
        hz = (k + 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2 - 1e-12)) * per_bin
        q = float(np.clip(hz / max((right - left - 1) * per_bin, per_bin), 2.0, 30.0))
        found.append({"hz": round(float(hz), 1), "over_db": round(over, 1), "q": round(q, 1), "share": round(share, 2), "bin": k})
    picked: list[dict] = []
    for band in sorted(found, key=lambda r: -r["over_db"]):
        if all(abs(np.log2(band["hz"] / other["hz"])) > 1 / 6 for other in picked):
            picked.append(band)
        if len(picked) == count:
            break
    return picked


class Resonance(Strip):
    kind = "resonance"
    words = ("finds the bands that ring (a boxy room, a whistling hat) and turns each down only while it rings; off by default: "
             "on a part with held notes it picks the notes themselves, so use it only on a recording with a ring you hear, and "
             "read what it names first")
    PARAMS = {
        "depth_db": Num(0, 24, 0, "the most a ringing band goes down; 0 is off"),
        "threshold_db": Num(6, 30, 12, "how far a band must stand over the octave around it"),
        "count": Num(1, 8, 4, "the most bands"),
        "low_hz": Num(40, 2000, 150),
        "high_hz": Num(1000, 18000, 10000),
    }

    def apply(self, x):
        s, rate = self.set, self.rate
        if s["depth_db"] == 0:
            return x
        bands = resonances(x, s["threshold_db"], int(s["count"]), s["low_hz"], s["high_hz"], rate)
        self.report = {"bands": [{k: v for k, v in b.items() if k != "bin"} for b in bands]}
        if not bands:
            return x
        frames = _spectra(x)
        centres = np.arange(len(frames)) * HOP + FFT / 2
        t = np.arange(len(x))
        y = x.copy()
        for band, told in zip(bands, self.report["bands"]):
            k = band["bin"]
            a, b = _around(k, rate)
            around = np.median(frames[:, a:b], axis=1)
            over = 10 * np.log10(frames[:, max(k - 1, 0):k + 2].max(axis=1) / (around + 1e-20) + 1e-20)
            quiet = frames[:, a:b].sum(axis=1) < frames.sum(axis=1).max() * 1e-6
            cut = np.where(quiet, 0.0, np.clip(over - s["threshold_db"], 0.0, s["depth_db"]))
            cut = maximum_filter1d(median_filter(cut, 3, mode="nearest"), 3, mode="nearest")
            told["max_cut_db"] = round(float(cut.max()), 1)
            if not cut.any():
                continue
            # the band as a filter without phase shift, as wide as the ringing (twice over, so 0.644 of the Q)
            num, den = iirpeak(band["hz"], max(band["q"], 2.0) * 0.644, fs=rate)
            part = sosfiltfilt(np.concatenate((num, den))[None, :], x, axis=0, padlen=min(len(x) - 1, 4096))
            g = gain(-np.interp(t, centres, cut))
            y += (g - 1)[:, None] * part
        return y

