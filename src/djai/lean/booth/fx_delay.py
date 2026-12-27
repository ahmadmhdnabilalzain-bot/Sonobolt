"""The delay family on one deck: dub, tape, reverse, pitch echo and rising echo (DJAI-576).

Each is a ``lean.daw`` insert: from frame ``start`` to ``stop`` the deck is heard by the effect, which adds its repeats to
the dry sound; what it already holds rings on after ``stop``. Before ``start`` the sound is untouched. A repeat comes
``beats`` after what it repeats, at the tempo the mix has there.

====== ============================================================================================================
kind   what it does, and its settings (``feedback`` 0 to 0.95 and ``level`` in dB go for all)
====== ============================================================================================================
dub    every repeat darker and dirtier than the one before: ``low_hz`` and ``high_hz`` (kept band), ``drive`` 0 to 1
tape   the delay time glides from ``beats`` to ``to_beats`` over the span, so the pitch of the repeats bends with it
reverse  every slice of ``beats`` comes back backwards, right after it
pitch  every repeat ``semitones`` further up (or down) than the one before
rising every repeat thinner and louder, the feedback and a high-pass climbing to the end of the span (a build)
====== ============================================================================================================

Limits: textbook forms, measured on test sounds for doing what is written; how they sound is not judged. The pitch of
``pitch`` comes from a two-tap delay line, which wavers on long low notes.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from ..daw.devices import Device

KINDS = ("dub", "tape", "reverse", "pitch", "rising")
SETTINGS = {       # name -> (lowest, highest, when left out); ``beats`` is the delay time
    "beats": (0.0625, 4.0, 0.75), "feedback": (0.0, 0.95, 0.55), "level": (-30.0, 6.0, -4.0),
    "low_hz": (40.0, 2000.0, 300.0), "high_hz": (500.0, 16000.0, 3000.0), "drive": (0.0, 1.0, 0.4),
    "to_beats": (0.0625, 4.0, 1.5), "semitones": (-12.0, 12.0, 3.0)}
OF_KIND = {"dub": ("low_hz", "high_hz", "drive"), "tape": ("to_beats", "drive"), "reverse": (), "pitch": ("semitones",),
           "rising": ("low_hz",)}
BLOCK = 128
EDGE_S = 0.005
GRAIN_S = 0.04              # the pitch shifter's window
RISE_HZ = 2500.0            # where the high-pass of ``rising`` ends


USE = {
    "dub": "to leave a word or a stab behind as the song goes on, darker each time",
    "tape": "to bend a tail up or down while it rings, into a break",
    "reverse": "to suck a phrase back before a drop or a change",
    "pitch": "to make one hit climb or fall like a melody at the end of a phrase",
    "rising": "as a build on the last bars before a drop or a new song"}


def names(kind: str) -> tuple[str, ...]:
    return ("beats", "feedback", "level", *OF_KIND[kind])


def tail_beats(kind: str, given: dict) -> float:
    """Beats after the end until the repeats are 40 dB down, at the most of what is written."""
    def most(name: str) -> float:
        value = given.get(name, SETTINGS[name][2])
        return max(v for _, v in value) if isinstance(value, list) else value

    fb = 0.95 if kind == "rising" else most("feedback")
    repeats = 1.0 if fb <= 0.01 else float(np.log(0.01) / np.log(fb)) + 1
    return max(most("beats"), most("to_beats") if kind == "tape" else 0.0) * min(repeats, 64.0)


def build(kind: str, start: int, stop: int, given: dict) -> "Delay":
    return Delay(kind, start, stop, **given)


def settings(kind: str, given: dict) -> dict:
    """Every setting of ``kind``: a number, or ``[[frame, value], ...]`` when it moves; raises ``ValueError`` in words for
    what cannot be played."""
    if kind not in KINDS:
        raise ValueError(f"delay is one of {', '.join(KINDS)}")
    if unknown := set(given) - set(names(kind)):
        raise ValueError(f"{kind} takes {', '.join(names(kind))}, not {', '.join(sorted(unknown))}")

    def number(v, low, high) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and low <= v <= high

    out = {}
    for name in names(kind):
        low, high, default = SETTINGS[name]
        value = given.get(name, default)
        if isinstance(value, list):
            if not value or any(len(p) != 2 or not number(p[1], low, high) for p in value) or \
                    any(a[0] > b[0] for a, b in zip(value, value[1:])):
                raise ValueError(f"{kind}: {name} as a move is [[where, value], ...] in order, values from {low:g} to {high:g}")
            out[name] = [(float(f), float(v)) for f, v in value]
        elif number(value, low, high):
            out[name] = float(value)
        else:
            raise ValueError(f"{kind}: {name} is from {low:g} to {high:g}")
    return out


def _bounded(x: np.ndarray) -> np.ndarray:
    """Unchanged up to full scale, bent over above it and never past twice: repeats cannot run away."""
    over = np.abs(x) > 1
    if over.any():
        x = np.where(over, np.sign(x) * (1 + np.tanh(np.abs(x) - 1)), x)
    return x


class Delay(Device):
    name = "fx_delay"

    def __init__(self, kind: str, start: int, stop: int, **given):
        self.kind, self.start, self.stop = kind, int(start), int(stop)
        self.set = settings(kind, given)
        if self.stop <= self.start:
            raise ValueError("an effect ends after it starts")

    def reset(self):
        beats = max(self._most("beats"), self._most("to_beats"))
        longest = beats * float(np.max(self.tempo.beat_frames_at(np.arange(self.start, self.stop + 1, self.rate)))) * 1.1
        longest *= 2 if self.kind == "reverse" else 1          # it reads the slice before, from that slice's end
        self.size = 1 << int(np.ceil(np.log2(longest + 4 * BLOCK + 2 * GRAIN_S * self.rate)))
        self.ring = np.zeros((self.size, 2))        # what will be repeated
        self.back = np.zeros((self.size, 2))        # what came out of it, for the pitch shifter
        self.zi = None

    def _most(self, name: str) -> float:
        value = self.set.get(name, 0.0)
        return max(v for _, v in value) if isinstance(value, list) else value

    def _at(self, name: str, frame):
        """A setting at a frame (or frames): held before and after a move, a straight line between its points."""
        value = self.set[name]
        if not isinstance(value, list):
            return value
        out = np.interp(frame, *zip(*value))
        return float(out) if np.ndim(frame) == 0 else out

    def _delay(self, frame: int) -> float:
        """Delay in frames at ``frame``; the tape glides from ``beats`` to ``to_beats`` over the span."""
        beats = self._at("beats", frame)
        if self.kind == "tape":
            u = min(max((frame - self.start) / (self.stop - self.start), 0.0), 1.0)
            beats *= (self._at("to_beats", frame) / beats) ** u
        return beats * float(self.tempo.beat_frames_at(frame))

    def _read(self, ring: np.ndarray, at: np.ndarray) -> np.ndarray:
        i = np.floor(at).astype(np.int64)
        part = (at - i)[:, None]
        mask = self.size - 1
        return ring[i & mask] * (1 - part) + ring[(i + 1) & mask] * part

    def _filtered(self, x: np.ndarray, low: float | None, high: float | None) -> np.ndarray:
        sections = []
        if low:
            sections.append(butter(2, low, "high", fs=self.rate, output="sos"))
        if high:
            sections.append(butter(2, min(high, 0.45 * self.rate), "low", fs=self.rate, output="sos"))
        sos = np.vstack(sections)
        if self.zi is None or len(self.zi) != len(sos):
            self.zi = np.zeros((len(sos), 2, 2))
        y, self.zi = sosfilt(sos, x, axis=0, zi=self.zi)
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
        return wet

    def process(self, x, a):
        out = np.array(x, np.float64)
        end = a + len(x)
        at = max(a, self.start)
        while at < end:
            stop = min(end, (at // BLOCK + 1) * BLOCK)          # blocks lie on a fixed grid: any chunking gives the same
            t = np.arange(at, stop)
            gain = 10 ** (np.broadcast_to(self._at("level", t), t.shape) / 20)
            out[at - a:stop - a] += gain[:, None] * self._block(x[at - a:stop - a], t)
            at = stop
        return out

    def tail_silent(self):
        return float(np.abs(self.ring).max()) < 1e-9
