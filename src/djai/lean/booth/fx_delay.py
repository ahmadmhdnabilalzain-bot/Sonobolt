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
taps   up to four echoes at written places: ``pattern`` 1 to 6 (``TAPS``), or 0 and ``tap1`` to ``tap4`` in beats
       (0: none); each later one ``fall`` dB softer; ``feedback`` sends the last one round again
beat   a plain echo whose ``time`` may move: it is taken to the nearest note length (``NOTES``) and a change is a short
       cross-fade from the old place to the new, so no pitch bends and nothing clicks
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
MORE = ("taps", "beat")     # kinds with settings of their own shape
TAPS = ((0.25, 0.5, 0.75, 1.0), (0.75, 1.5), (0.5, 0.75, 1.25, 2.0), (1 / 3, 2 / 3, 1.0, 4 / 3),
        (0.375, 0.75, 1.125, 1.5), (1.0, 2.0, 3.0, 4.0))
NOTES = np.array([0.0625, 0.125, 0.1875, 0.25, 1 / 3, 0.375, 0.5, 2 / 3, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0])
SWAP_S = 0.02               # the cross-fade of ``beat`` from one time to the next
PARAMS |= {"pattern": Param(0, len(TAPS), 1, movable=False), "fall": Param(0.0, 18.0, 3.0, movable=False),
           **{f"tap{k}": Param(0.0, 4.0, 0.0, movable=False) for k in (1, 2, 3, 4)}}
OWN = {"taps": ("pattern", "tap1", "tap2", "tap3", "tap4", "fall"), "beat": (), "dub": ("low_hz", "high_hz", "drive"), "tape": ("to_time", "drive"), "reverse": (), "pitch": ("semitones",),
       "rising": ("low_hz",)}
WORDS = {
    "dub": "leave a word or a stab behind as the song goes on, darker each time",
    "tape": "bend a tail up or down while it rings, into a break (time glides to to_time)",
    "reverse": "suck a phrase back before a drop or a change",
    "pitch": "make one hit climb or fall like a melody at the end of a phrase",
    "rising": "a build on the last bars before a drop or a new song",
    "taps": "a written rhythm of echoes on a word or a hit (pattern 1 to 6, or 0 and tap1 to tap4 in beats)",
    "beat": "an echo on the beat whose time you switch while it runs (move time with hold), without bends or clicks"}
BLOCK = 128
EDGE_S = 0.005
GRAIN_S = 0.04              # the pitch shifter's window
RISE_HZ = 2500.0            # where the high-pass of ``rising`` ends


def params(kind: str) -> dict:
    common = ("feedback", "level") if kind == "taps" else ("time", "feedback", "level")
    return {name: PARAMS[name] for name in (*common, *OWN[kind])}


def taps(pattern: float, written) -> list[float]:
    """The beats of the echoes, earliest first."""
    n = int(round(pattern))
    got = TAPS[n - 1] if n else sorted(max(float(b), 0.0625) for b in written if b > 0)
    return list(got) or [1.0]


def tail_beats(item: dict) -> float:
    """Beats after the end until the repeats are 40 dB down."""
    kind = item["kind"].split(".")[1]

    def most(name: str) -> float:
        value = item.get(name, PARAMS[name].default)
        return max(float(p[1]) for p in value) if isinstance(value, list) else float(value)

    fb = 0.95 if kind == "rising" else most("feedback")
    repeats = 1.0 if fb <= 0.01 else float(np.log(0.01) / np.log(fb)) + 1
    if kind == "taps":
        longest = max(taps(item.get("pattern", 1), [item.get(f"tap{k}", 0) for k in (1, 2, 3, 4)]))
        return longest * min(repeats, 64.0)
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
        if kind not in KINDS + MORE:
            raise ValueError(f"delay is one of {', '.join(KINDS + MORE)}")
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
        if self.kind == "taps":
            self.taps = taps(self._most("pattern"), [self._most(f"tap{k}") for k in (1, 2, 3, 4)])
            beats = max(self.taps)
        else:
            beats = max(self._most("time"), self._most("to_time") if "to_time" in self.set else 0.0)
        self.now, self.before, self.swapped = None, None, 0      # the times of ``beat``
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
        if self.kind in MORE:
            wet, again = self._taps(t, first) if self.kind == "taps" else self._beat(t, first)
            return self._keep(t, heard + fb * again, wet)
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
        return self._keep(t, heard + fb * again, wet)

    def _keep(self, t: np.ndarray, into: np.ndarray, wet: np.ndarray) -> np.ndarray:
        mask = self.size - 1
        self.ring[t & mask] = _bounded(into)
        if np.abs(self.ring[t & mask]).max() > 1e-5:
            self.loud = int(t[-1])
        return wet

    def _back(self, beats: float, t: np.ndarray, first: int) -> np.ndarray:
        """What was held ``beats`` ago, the length of a beat going evenly over the grid block."""
        d0, d1 = (beats * float(self.tempo.beat_frames_at(f)) for f in (first, first + BLOCK))
        return self._read(self.ring, t - np.maximum(d0 + (d1 - d0) * (t - first) / BLOCK, BLOCK + 1))

    def _taps(self, t: np.ndarray, first: int):
        fall = self._at("fall", first)
        echoes = [self._back(b, t, first) for b in self.taps]
        return sum(e * 10 ** (-fall * k / 20) for k, e in enumerate(echoes)), echoes[-1]

    def _beat(self, t: np.ndarray, first: int):
        swap = max(int(SWAP_S * self.rate), 1)
        want = float(NOTES[np.argmin(np.abs(np.log(NOTES / self._at("time", first))))])
        if self.now is None:
            self.now = self.before = want
            self.swapped = first - swap
        elif want != self.now and first >= self.swapped + swap:
            self.before, self.now, self.swapped = self.now, want, first
        wet = self._back(self.now, t, first)
        u = np.clip((t - self.swapped) / swap, 0, 1)[:, None]
        if u[0, 0] < 1:
            wet = wet * u + self._back(self.before, t, first) * (1 - u)
        return wet, wet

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


for _kind in KINDS + MORE:
    register(f"delay.{_kind}", _make(_kind), params(_kind), words=WORDS[_kind], tail_beats=tail_beats)
