"""What every strip of the producer's desk shares (DJAI-683): the base class, how settings are declared and checked, and the
few signal tools more than one family needs. The public face is ``devices.py``.

A strip takes a **whole part in one call**: ``process(x, 0)`` on ``(frames, 2)``, the same length out. It may look ahead
(a duck that is at its depth on the hit, filters without phase shift), so it refuses a second chunk. It is a ``daw``
``Device`` all the same: as an insert it works in a ``daw`` render whose ``chunk`` is at least the length of the song.

Settings are numbers with limits. A setting at its neutral value changes nothing, and a strip with only neutral values
returns the very array it was given.
"""
from __future__ import annotations

import json
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import butter, firwin, resample_poly, sosfiltfilt

from .. import SAMPLE_RATE
from ..daw.devices import Device

BLOCK = 32                      # frames a detector or a gain holds for (0.73 ms at 44.1 kHz)
FLOOR_DB = -120.0


@dataclass(frozen=True)
class Num:
    low: float
    high: float
    default: float
    words: str = ""

    def check(self, name: str, value) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)) or not np.isfinite(value) \
                or not self.low <= value <= self.high:
            raise ValueError(f"{name} is a number from {self.low:g} to {self.high:g}, not {value!r}")
        return float(value)

    def said(self, name: str) -> str:
        return f"{name} {self.low:g} to {self.high:g}, usually {self.default:g}" + (f": {self.words}" if self.words else "")


@dataclass(frozen=True)
class Choice:
    options: tuple
    default: str
    words: str = ""

    def check(self, name: str, value):
        if value not in self.options:
            raise ValueError(f"{name} is one of {', '.join(map(str, self.options))}, not {value!r}")
        return value

    def said(self, name: str) -> str:
        options = "/".join(json.dumps(o) for o in self.options)
        return f"{name} {options}, usually {json.dumps(self.default)}" + (f": {self.words}" if self.words else "")


@dataclass(frozen=True)
class Data:
    """A setting that is not one number: hit times, a side-chain signal, a list of bands or of devices."""
    default: object
    words: str
    checker: Callable = lambda name, value: value

    def check(self, name: str, value):
        return self.default if value is None else self.checker(name, value)

    def said(self, name: str) -> str:
        return f"{name}: {self.words}"


def signal(name: str, value) -> np.ndarray:
    """A side-chain signal: ``(frames, 2)`` or mono."""
    x = np.asarray(value, np.float64)
    if x.ndim == 1:
        x = np.stack((x, x), axis=1)
    if x.ndim != 2 or x.shape[1] != 2 or not np.isfinite(x).all():
        raise ValueError(f"{name} is a signal (frames, 2) of finite numbers")
    return x


DID = {"max_gain_reduction_db": "took up to {:g} dB off", "mean_gain_reduction_db": "{:g} dB on average",
       "threshold_dbfs": "above {:g} dBFS", "peak_in_db": "on peaks that came in at {:g} dBFS"}


class Strip(Device):
    """One device of the desk. A family sets ``kind``, ``words`` and ``PARAMS`` and writes ``apply(x) -> y`` on float64."""
    kind = ""
    words = ""
    PARAMS: dict = {}
    pieces = False          # ``apply`` takes the part as it is and works through it piece by piece, never holding a second copy

    def __init__(self, **given):
        if unknown := set(given) - set(self.PARAMS):
            raise ValueError(f"{self.kind} takes {', '.join(self.PARAMS)}; not {', '.join(sorted(unknown))}")
        self.set = {name: (p.check(f"{self.kind}: {name}", given[name]) if name in given else p.default)
                    for name, p in self.PARAMS.items()}
        self.name = self.kind
        self.tempo, self.rate = None, SAMPLE_RATE
        self.tail_s = 0.0           # seconds the device rings after its input ends: pad the input by this much
        self.report: dict = {}      # what the last call did, in measured numbers
        self.changed = False        # whether the last call touched the sound

    def bind(self, tempo=None, rate: int = SAMPLE_RATE):
        if rate != SAMPLE_RATE:
            raise ValueError(f"the producer's strips run at {SAMPLE_RATE} Hz")
        self.tempo, self.rate = tempo, rate
        return self

    def process(self, x, a: int = 0):
        if a != 0:
            raise ValueError(f"{self.kind} takes the whole part in one call (a = 0)")
        x = np.asarray(x)
        if x.ndim != 2 or x.shape[1] != 2:
            raise ValueError(f"{self.kind} takes (frames, 2), not {x.shape}")
        if not len(x):
            return x
        given = x if self.pieces or x.dtype == np.float64 else x.astype(np.float64)
        y = self.apply(given)
        self.changed = y is not given
        return x if y is given else np.asarray(y, x.dtype if x.dtype.kind == "f" else np.float64)

    def said(self) -> str:
        """One sentence on the last call: what the device did (its settings and what it measured) and what it is for."""
        if told := self.report.get("said"):
            return f"{self.kind}: {told}"
        if not self.changed:
            return f"{self.kind} changed nothing: there was nothing for it to do at these settings"
        asked = ", ".join(f"{name} {value:g}" if isinstance(value, float) else f"{name} {value}" for name, value in self.set.items()
                          if name != "key" and isinstance(value, (bool, int, float, str, list)) and value != self.PARAMS[name].default)
        did = [text.format(self.report[name]) for name, text in DID.items() if name in self.report]
        if bands := self.report.get("bands"):
            did.append("turned down " + " and ".join(f"{b['hz']:.0f} Hz" for b in bands))
        return f"{self.kind}{f' ({asked})' if asked else ''}{': ' + ', '.join(did) if did else ''}; it is for this: {self.words}"

    def apply(self, x: np.ndarray) -> np.ndarray:
        """``x`` itself when there is nothing to do; never written into."""
        raise NotImplementedError


# ---- signal tools ------------------------------------------------------------------------------------------------

def gain(db):
    return np.power(10.0, np.asarray(db, float) / 20.0)


def to_db(x):
    return 20.0 * np.log10(np.maximum(x, 10 ** (FLOOR_DB / 20)))


def low_band(x: np.ndarray, hz: float, rate: int = SAMPLE_RATE, order: int = 2) -> np.ndarray:
    """The part of ``x`` below ``hz`` without any phase shift (Butterworth run both ways: -6 dB at ``hz``, ``12 * order``
    dB an octave). ``x - low_band(x)`` is the rest, and the two add up to ``x`` exactly. At half of ``hz`` the order-2 band
    still lacks 0.5 dB of the sound."""
    sos = butter(order, min(max(hz, 10.0), 0.45 * rate), "low", fs=rate, output="sos")
    return sosfiltfilt(sos, x, axis=0, padlen=min(len(x) - 1, 4096))


def block_peaks(x: np.ndarray, block: int = BLOCK) -> np.ndarray:
    """The largest sample of either channel in every ``block`` frames."""
    peak = np.abs(x)
    if x.ndim == 2:             # the larger of two columns is many times faster than a maximum along the short axis
        peak = np.maximum(peak[:, 0], peak[:, 1]) if x.shape[1] == 2 else peak.max(axis=1)
    pad = np.zeros(-(-len(peak) // block) * block)
    pad[:len(peak)] = peak
    return pad.reshape(-1, block).max(axis=1)


def per_frame(values: np.ndarray, n: int, block: int = BLOCK) -> np.ndarray:
    """A value per block drawn out to a value per frame, straight lines between block middles."""
    return np.interp((np.arange(n) + 0.5) / block - 0.5, np.arange(len(values)), values)


def follow(values: np.ndarray, up_ms: float, down_ms: float, rate: int = SAMPLE_RATE, block: int = BLOCK,
           start: float = 0.0) -> np.ndarray:
    """One-pole follower over block values: time constant ``up_ms`` while rising, ``down_ms`` while falling."""
    up = np.exp(-block / (max(up_ms, 1e-3) * 1e-3 * rate))
    down = np.exp(-block / (max(down_ms, 1e-3) * 1e-3 * rate))
    out, now = [0.0] * len(values), float(start)
    for k, v in enumerate(values.tolist()):
        now = v + (now - v) * (up if v > now else down)
        out[k] = now
    return np.asarray(out)


def loud_db(peaks: np.ndarray) -> float:
    """How loud a signal is where it plays: the 95th percentile of its 50 ms peaks within 50 dB of the highest, dBFS.
    Relative thresholds are measured from here, so that they mean the same on a quiet part and a hot one."""
    wide = maximum_filter1d(peaks, max(1, int(0.05 * SAMPLE_RATE / BLOCK)))
    top = float(wide.max(initial=0.0))
    if top <= 1e-6:
        return FLOOR_DB
    return float(to_db(np.percentile(wide[wide > top * 10 ** (-50 / 20)], 95)))


PIECE = 1 << 19                 # frames worked at a time by the devices that go through a part piece by piece
RING_S = 2.0                    # a filter or a room has rung far under -100 dB this long after what went into it


def sounding(x: np.ndarray) -> tuple[int, int] | None:
    """``(the first frame that holds anything, the frame after the last)``; None where the whole part is silent."""
    first = last = None
    for a in range(0, len(x), PIECE):
        at = np.flatnonzero(np.any(x[a:a + PIECE] != 0, axis=1))
        if len(at):
            first = a + int(at[0]) if first is None else first
            last = a + int(at[-1]) + 1
    return None if first is None else (first, last)


def spread(work: Callable, items) -> list:
    """``[work(i) for i in items]`` on every core (the filters of scipy and numpy let go of the interpreter lock). The
    answer is the same, in the same order."""
    with ThreadPoolExecutor(os.cpu_count() or 1) as pool:
        return list(pool.map(work, items))


def peak_db(peaks: np.ndarray) -> float:
    """The level of a signal's own peaks: the 99.9th percentile of its block peaks, dBFS, so that one stray spike does not
    move it. Clipping and saturation are counted from here (the loud level of ``loud_db`` can lie 10 dB under the hits of a
    drum part, measured on the drum parts of three songs)."""
    heard = peaks[peaks > 1e-6]
    return float(to_db(np.percentile(heard, 99.9))) if len(heard) else FLOOR_DB


def oversampled(x: np.ndarray, change: Callable[[np.ndarray], np.ndarray], times: int = 4,
                chunk: int = 1 << 13, over: float = 0.0, pad: int = 64) -> np.ndarray:
    """``change(u) - u`` worked out at ``times`` the rate and brought back down: what a curve adds to ``x``. Zero where
    the curve leaves the sound alone, so adding it to ``x`` leaves that sound untouched. ``over``: the curve does
    nothing under this level, so stretches that stay well below it are skipped."""
    taps = firwin(2 * 5 * times + 1, 1.0 / times, window=("kaiser", 6.0))
    out = np.zeros_like(x)

    def one(a: int) -> None:
        lo, hi = max(0, a - pad), min(len(x), a + chunk + pad)
        part = x[lo:hi]
        if over and float(np.abs(part).max()) < 0.7 * over:      # even between two samples it stays under
            return
        up = resample_poly(part, times, 1, axis=0, window=taps)
        delta = change(up) - up
        if np.any(delta):
            down = resample_poly(delta, 1, times, axis=0, window=taps)
            n = min(chunk, len(x) - a)
            out[a:a + n] = down[a - lo:a - lo + n]

    spread(one, range(0, len(x), chunk))
    return out
