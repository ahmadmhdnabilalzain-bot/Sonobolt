"""The delay family on one deck: dub, tape, reverse, pitch echo and rising echo (DJAI-576).

Each is a ``lean.daw`` insert: from frame ``start`` to ``stop`` the deck is heard by the effect, which adds its repeats to
the dry sound; what it already holds rings on after ``stop``. Before ``start`` the sound is untouched. A repeat comes
``time`` beats after what it repeats, at the tempo the mix has there.

====== ============================================================================================================
kind   what it does, and its own settings (``time``, ``feedback`` and ``level`` in dB go for all)
====== ============================================================================================================
dub    every repeat darker and dirtier than the one before: ``low_hz`` and ``high_hz`` (kept band), ``drive`` 0 to 1
tape   the delay time glides from ``time`` to ``to_time`` over the span, so the pitch of the repeats bends with it
reverse  every slice of ``time`` comes back backwards, right after it
pitch  every repeat ``semitones`` further up (or down) than the one before
rising every repeat thinner and louder, the feedback and a high-pass climbing to the end of the span (a build)
====== ============================================================================================================

Limits: textbook forms, measured on test sounds for doing what is written; how they sound is not judged. The pitch of
``pitch`` comes from a two-tap delay line, which wavers on long low notes.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from ..daw.automation import Lane
from ..daw.devices import Device
from .fx_registry import Fx, Param, register

KINDS = ("dub", "tape", "reverse", "pitch", "rising")
PARAMS = {
    "time": Param(0.0625, 4.0, 0.75), "feedback": Param(0.0, 0.95, 0.55), "level": Param(-30.0, 6.0, -4.0),
    "low_hz": Param(40.0, 2000.0, 300.0, hz=True), "high_hz": Param(500.0, 16000.0, 3000.0, hz=True),
    "drive": Param(0.0, 1.0, 0.4), "to_time": Param(0.0625, 4.0, 1.5), "semitones": Param(-12.0, 12.0, 3.0)}
OWN = {"dub": ("low_hz", "high_hz", "drive"), "tape": ("to_time", "drive"), "reverse": (), "pitch": ("semitones",),
       "rising": ("low_hz",)}
WORDS = {
    "dub": "leave a word or a stab behind as the song goes on, darker each time",
    "tape": "bend a tail up or down while it rings, into a break (time glides to to_time)",
    "reverse": "suck a phrase back before a drop or a change",
    "pitch": "make one hit climb or fall like a melody at the end of a phrase",
    "rising": "a build on the last bars before a drop or a new song"}
BLOCK = 128
EDGE_S = 0.005
GRAIN_S = 0.04              # the pitch shifter's window
RISE_HZ = 2500.0            # where the high-pass of ``rising`` ends


def params(kind: str) -> dict:
    return {name: PARAMS[name] for name in ("time", "feedback", "level", *OWN[kind])}


def tail_beats(item: dict) -> float:
    """Beats after the end until the repeats are 40 dB down."""
    kind = item["kind"].split(".")[1]

    def most(name: str) -> float:
        value = item.get(name, PARAMS[name].default)
        return max(float(p[1]) for p in value) if isinstance(value, list) else float(value)

    fb = 0.95 if kind == "rising" else most("feedback")
    repeats = 1.0 if fb <= 0.01 else float(np.log(0.01) / np.log(fb)) + 1
    return max(most("time"), most("to_time") if kind == "tape" else 0.0) * min(repeats, 64.0)


def _bounded(x: np.ndarray) -> np.ndarray:
    """Unchanged up to full scale, bent over above it and never past twice: repeats cannot run away."""
    over = np.abs(x) > 1
    if over.any():
        x = np.where(over, np.sign(x) * (1 + np.tanh(np.abs(x) - 1)), x)
    return x


class Delay(Device):
    name = "fx_delay"

    def __init__(self, kind: str, start: int, stop: int, **given):
        if kind not in KINDS:
            raise ValueError(f"delay is one of {', '.join(KINDS)}")
        self.kind, self.start, self.stop = kind, int(start), int(stop)
        if self.stop <= self.start:
            raise ValueError("an effect ends after it starts")
        self.set = {}
        for name, p in params(kind).items():
            value = given.pop(name, p.default)
            self.set[name] = value if isinstance(value, Lane) else Lane.const(float(value), name)
        if given:
            raise ValueError(f"{kind} takes {', '.join(params(kind))}, not {', '.join(sorted(given))}")

    def reset(self):
        beats = max(self._most("time"), self._most("to_time") if "to_time" in self.set else 0.0)
        longest = beats * float(np.max(self.tempo.beat_frames_at(np.arange(self.start, self.stop + 1, self.rate)))) * 1.1
        longest *= 2 if self.kind == "reverse" else 1          # it reads the slice before, from that slice's end
        self.size = 1 << int(np.ceil(np.log2(longest + 4 * BLOCK + 2 * GRAIN_S * self.rate)))
        self.ring = np.zeros((self.size, 2))        # what will be repeated
        self.back = np.zeros((self.size, 2))        # what came out of it, for the pitch shifter
        self.zi, self.designed = None, None
        self.loud = 0               # the last frame that held anything to hear

    def _most(self, name: str) -> float:
        lane = self.set[name]
        return max((v for _, v, _ in lane.points), default=lane.default)

    def _at(self, name: str, frame):
        """A setting at a frame, or at consecutive frames."""
        if np.ndim(frame) == 0:
            return self.set[name].value_at(int(frame))
        return self.set[name].values(int(frame[0]), int(frame[-1]) + 1)

    def _delay(self, frame: int) -> float:
        """Delay in frames at ``frame``; the tape glides from ``beats`` to ``to_beats`` over the span."""
        beats = self._at("time", frame)
        if self.kind == "tape":
            u = min(max((frame - self.start) / (self.stop - self.start), 0.0), 1.0)
            beats *= (self._at("to_time", frame) / beats) ** u
        return beats * float(self.tempo.beat_frames_at(frame))

    def _read(self, ring: np.ndarray, at: np.ndarray) -> np.ndarray:
        i = np.floor(at).astype(np.int64)
        part = (at - i)[:, None]
        mask = self.size - 1
        return ring[i & mask] * (1 - part) + ring[(i + 1) & mask] * part

    def _filtered(self, x: np.ndarray, low: float | None, high: float | None) -> np.ndarray:
        if (low, high) != self.designed:         # a filter is made only when a knob has moved
            sections = []
            if low:
                sections.append(butter(2, low, "high", fs=self.rate, output="sos"))
            if high:
                sections.append(butter(2, min(high, 0.45 * self.rate), "low", fs=self.rate, output="sos"))
            self.sos, self.designed = np.vstack(sections), (low, high)
        if self.zi is None or len(self.zi) != len(self.sos):
            self.zi = np.zeros((len(self.sos), 2, 2))
        y, self.zi = sosfilt(self.sos, x, axis=0, zi=self.zi)
        return y

    def _dirty(self, x: np.ndarray) -> np.ndarray:
        drive = 1 + 6 * self._at("drive", self._first)
        return np.tanh(drive * x) / drive

    def _block(self, x: np.ndarray, t: np.ndarray) -> np.ndarray:
        """The wet sound of frames ``t`` (all on one side of ``start``, at most one block)."""
        first = int(t[0]) // BLOCK * BLOCK         # settings are those of the grid block, however the chunks fall
        self._first = first
        mask, fb = self.size - 1, self._at("feedback", first)
        # the deck comes into the effect and leaves it over a few milliseconds: no click
        edge = max(int(EDGE_S * self.rate), 1)
        heard = x * np.clip(np.minimum(t - self.start + 0.5, self.stop - t - 0.5) / edge, 0, 1)[:, None]
        if self.kind == "reverse":
            d = int(round(self._delay(self.start)))
            k = (t - self.start) // d
            inside = t - self.start - k * d
            source = self.start + (k - 1) * d + (d - 1 - inside)        # the slice before, from its end
            edge = max(int(EDGE_S * self.rate), 1)
            fade = np.clip(np.minimum(inside + 0.5, d - inside - 0.5) / edge, 0, 1)
            wet = np.where((k >= 1)[:, None], self.ring[source & mask], 0.0) * fade[:, None]
            self.ring[t & mask] = _bounded(heard + fb * wet)      # a repeat of a repeat runs forwards again, quieter
            if np.abs(self.ring[t & mask]).max() > 1e-5:
                self.loud = int(t[-1])
            return wet
        d0, d1 = self._delay(first), self._delay(first + BLOCK)
        delay = d0 + (d1 - d0) * (t - first) / BLOCK
        wet = self._read(self.ring, t - np.maximum(delay, BLOCK + 1))
        again = wet
        if self.kind == "dub":
            again = self._dirty(self._filtered(wet, self._at("low_hz", first), self._at("high_hz", first)))
            wet = again
        elif self.kind == "tape":
            again = self._dirty(self._filtered(wet, 60.0, 7000.0))
        elif self.kind == "pitch":
            self.back[t & mask] = wet
            ratio, grain = 2.0 ** (self._at("semitones", first) / 12), GRAIN_S * self.rate
            phase = np.mod((t - self.start) * (1 - ratio), grain)
            taps = [(phase + k * grain / 2) % grain for k in (0, 1)]
            wet = sum(self._read(self.back, t - tap - 1) * (np.sin(np.pi * tap / grain) ** 2)[:, None] for tap in taps)
            again = wet
        elif self.kind == "rising":
            u = min(max((first - self.start) / (self.stop - self.start), 0.0), 1.0)
            low = self._at("low_hz", first)
            low = low * (RISE_HZ / low) ** u if low < RISE_HZ else low
            wet = again = self._filtered(wet, low, None)
            fb = fb + (0.95 - fb) * u
        self.ring[t & mask] = _bounded(heard + fb * again)
        if np.abs(self.ring[t & mask]).max() > 1e-5:
            self.loud = int(t[-1])
        return wet

    def process(self, x, a):
        out = np.array(x, np.float64)
        end = a + len(x)
        at = max(a, self.start)
        while at < end and at - max(self.loud, self.stop) < 2 * self.size:       # the repeats have died away
            stop = min(end, (at // BLOCK + 1) * BLOCK)          # blocks lie on a fixed grid: any chunking gives the same
            t = np.arange(at, stop)
            gain = 10 ** (self._at("level", t) / 20)
            out[at - a:stop - a] += gain[:, None] * self._block(x[at - a:stop - a], t)
            at = stop
        return out

    def tail_silent(self):
        return float(np.abs(self.ring).max()) < 3e-5          # about -90 dB


def _make(kind: str):
    def make(fx: Fx) -> Delay:
        return Delay(kind, fx.start, fx.stop, **{name: fx.lane(name) for name in params(kind)})

    return make


for _kind in KINDS:
    register(f"delay.{_kind}", _make(_kind), params(_kind), words=WORDS[_kind], tail_beats=tail_beats)
