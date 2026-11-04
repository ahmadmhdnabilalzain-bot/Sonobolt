"""Tempo map and musical positions (DJAI-063).

A ``TempoMap`` holds the time of every beat (seconds, float64) of an
arrangement or a source recording, the meter, and the sample rate. Between
beats time is linear (tempo constant within a beat); before the first and
after the last known beat the nearest beat interval is extrapolated, so any
position maps to a time.

Bars are ``beats_per_bar`` beats long unless the map has explicit downbeats
(``bar_beats``, e.g. ``Grid.downbeat_index`` of a re-barred song, DJAI-064):
then bar k spans its own beats (3, 5, 6 ... at a phase shift), ``Position(k)``
is bar k's real downbeat and ``Position(k, b)`` its beat b; outside the known
downbeats bars continue at ``beats_per_bar``.

Positions are 0-based: ``Position(0)`` is the downbeat of the first bar,
``Position(3, 2)`` is beat 3 (1-based "beat 3") of the fourth bar.
``TICKS_PER_BEAT`` = 960 (as in most DAWs). Frames are ``round(seconds * rate)``
everywhere, so a position always lands on the same sample.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Union

import numpy as np

from .. import SAMPLE_RATE

TICKS_PER_BEAT = 960


@dataclass(frozen=True)
class Position:
    """Musical position: bar (0-based), beat within the bar (0-based), tick (1/960 beat).

    Fractions are allowed (``Position(7.5)`` = bar 7 + half a bar)."""
    bar: float = 0
    beat: float = 0
    tick: float = 0

    def beats(self, beats_per_bar: int) -> float:
        """Absolute beat count from bar 0's downbeat."""
        return self.bar * beats_per_bar + self.beat + self.tick / TICKS_PER_BEAT

    def __add__(self, other: "Position") -> "Position":
        return Position(self.bar + other.bar, self.beat + other.beat, self.tick + other.tick)

    def __sub__(self, other: "Position") -> "Position":
        return Position(self.bar - other.bar, self.beat - other.beat, self.tick - other.tick)

    @staticmethod
    def from_beats(b: float, beats_per_bar: int) -> "Position":
        bar = int(np.floor(b / beats_per_bar + 1e-12))
        rest = b - bar * beats_per_bar
        beat = int(np.floor(rest + 1e-12))
        return Position(bar, beat, round((rest - beat) * TICKS_PER_BEAT, 6))


def bars(x: float) -> Position:
    """``bars(7.5)`` -> Position(7.5): shorthand for fractional bar positions."""
    return Position(x)


TimeSpec = Union[Position, int, np.integer]


class TempoMap:
    """Beat times -> seconds/frames, sample-accurate.

    ``beat_times``: seconds of consecutive beats; ``downbeat_index``: index of
    the beat that is bar 0's downbeat (earlier beats are a pickup, negative
    positions); ``bar_beats``: optional index (into ``beat_times``) of every
    bar's downbeat, for bars of varying beat counts (bar 0 = ``bar_beats[0]``)."""

    def __init__(self, beat_times: Iterable[float], beats_per_bar: int = 4,
                 rate: int = SAMPLE_RATE, downbeat_index: int = 0,
                 bar_beats: Iterable[int] | None = None):
        t = np.asarray(list(beat_times), dtype=np.float64)
        if t.size < 2:
            raise ValueError("a tempo map needs at least two beats")
        if np.any(np.diff(t) <= 0):
            raise ValueError("beat times must increase strictly")
        self.t = t
        self.bpb = int(beats_per_bar)
        self.rate = int(rate)
        self.b0 = int(downbeat_index)
        self.bar_b = None                     # bar k's downbeat as a beat number (bar 0 = 0)
        if bar_beats is not None:
            bb = np.asarray(list(bar_beats), dtype=np.int64)
            if bb.size and (np.any(np.diff(bb) <= 0) or bb[0] < 0 or bb[-1] >= len(t)):
                raise ValueError("bar_beats must increase strictly and index beat_times")
            if bb.size >= 2 and np.any(np.diff(bb) != self.bpb):
                self.b0 = int(bb[0])
                self.bar_b = (bb - self.b0).astype(float)
            elif bb.size:
                self.b0 = int(bb[0])

    @property
    def regular(self) -> bool:
        """True when every bar has ``beats_per_bar`` beats."""
        return self.bar_b is None

    def bar_to_beat(self, bar):
        """Bar number (float; fractions = share of that bar's own length) -> beat number."""
        x = np.asarray(bar, float)
        if self.bar_b is None:
            out = x * self.bpb
            return float(out) if np.ndim(out) == 0 else out
        k = np.floor(x + 1e-12)
        f = x - k
        out = self._bar_start(k) + f * (self._bar_start(k + 1) - self._bar_start(k))
        return float(out) if np.ndim(out) == 0 else out

    def _bar_start(self, k):
        bb = self.bar_b
        k = np.asarray(k, float)
        last = len(bb) - 1
        ki = np.clip(k, 0, last).astype(np.int64)
        out = bb[ki] + (k - ki) * self.bpb        # beyond the known downbeats: regular bars
        return out

    def bar_beat_count(self, bar: int) -> int:
        """Beats in bar ``bar``."""
        if self.bar_b is None:
            return self.bpb
        return int(round(float(self._bar_start(bar + 1) - self._bar_start(bar))))

    def position_beats(self, pos: "Position") -> float:
        """Absolute beat number of a position."""
        if self.bar_b is None:
            return pos.beats(self.bpb)
        return self.bar_to_beat(pos.bar) + pos.beat + pos.tick / TICKS_PER_BEAT

    # ---- constructors ----------------------------------------------------
    @classmethod
    def constant(cls, bpm: float, n_bars: int = 512, beats_per_bar: int = 4,
                 rate: int = SAMPLE_RATE, offset_s: float = 0.0) -> "TempoMap":
        n = n_bars * beats_per_bar + 1
        return cls(offset_s + np.arange(n) * 60.0 / bpm, beats_per_bar, rate)

    @classmethod
    def from_bar_bpms(cls, bpms: Iterable[float], beats_per_bar: int = 4,
                      rate: int = SAMPLE_RATE, offset_s: float = 0.0) -> "TempoMap":
        """One tempo per bar (constant inside the bar): DJ tempo ramps per bar."""
        beat_s = np.repeat(60.0 / np.asarray(list(bpms), float), beats_per_bar)
        return cls(offset_s + np.concatenate(([0.0], np.cumsum(beat_s))), beats_per_bar, rate)

    @classmethod
    def from_bars(cls, bar_times: Iterable[float], beats_per_bar: int = 4,
                  rate: int = SAMPLE_RATE, bar_beat_counts: Iterable[int] | None = None) -> "TempoMap":
        """Bar downbeats only; beats are equal subdivisions of each bar
        (``bar_beat_counts[k]`` beats in bar k when given, else ``beats_per_bar``)."""
        b = np.asarray(list(bar_times), float)
        counts = [beats_per_bar] * (len(b) - 1) if bar_beat_counts is None else [int(c) for c in bar_beat_counts]
        if len(counts) != len(b) - 1:
            raise ValueError("bar_beat_counts needs one count per bar (len(bar_times) - 1)")
        beats, downs = [], []
        for k, c in enumerate(counts):
            downs.append(len(beats))
            beats += list(b[k] + (b[k + 1] - b[k]) * np.arange(c) / c)
        downs.append(len(beats))
        beats.append(b[-1])
        return cls(beats, beats_per_bar, rate, bar_beats=downs if bar_beat_counts is not None else None)

    @classmethod
    def from_grid(cls, grid: dict, rate: int = SAMPLE_RATE) -> "TempoMap":
        """From ``analysis.json['grid']`` (or ``Grid.to_json()``); a re-barred grid's
        ``downbeat_index`` gives the bars their own beat counts."""
        return cls(grid["beats"], int(grid.get("beats_per_bar", 4)), rate,
                   int(grid.get("bar_beat_index", 0)), bar_beats=grid.get("downbeat_index") or None)

    # ---- conversions -----------------------------------------------------
    def _beat_index(self, b):
        """Absolute beat number (bar 0 downbeat = 0) -> fractional index into ``t``."""
        return np.asarray(b, float) + self.b0

    def beat_to_seconds(self, b):
        """Absolute beat (float, may be negative/beyond the map) -> seconds."""
        x = self._beat_index(b)
        n = len(self.t)
        i = np.clip(np.floor(x).astype(np.int64), 0, n - 2)
        frac = x - i
        out = self.t[i] + (self.t[i + 1] - self.t[i]) * frac
        return float(out) if np.ndim(out) == 0 else out

    def seconds_to_beat(self, s):
        s = np.asarray(s, float)
        n = len(self.t)
        i = np.clip(np.searchsorted(self.t, s, side="right") - 1, 0, n - 2)
        out = i + (s - self.t[i]) / (self.t[i + 1] - self.t[i]) - self.b0
        return float(out) if np.ndim(out) == 0 else out

    def seconds(self, pos: TimeSpec) -> float:
        if isinstance(pos, Position):
            return self.beat_to_seconds(self.position_beats(pos))
        return int(pos) / self.rate

    def frame(self, pos: TimeSpec) -> int:
        """Sample index of a position (ints are taken as frames already)."""
        if isinstance(pos, (int, np.integer)):
            return int(pos)
        if not isinstance(pos, Position):
            raise TypeError(f"expected Position or frame int, got {type(pos).__name__}")
        return int(np.rint(self.seconds(pos) * self.rate))

    def bar_frame(self, bar: float) -> int:
        return self.frame(Position(bar))

    def bar_frames(self, first: int, last: int) -> np.ndarray:
        """Frames of bar starts ``first..last`` inclusive (``last+1-first`` values)."""
        b = np.asarray(self.bar_to_beat(np.arange(first, last + 1, dtype=float)))
        return np.rint(np.asarray(self.beat_to_seconds(b)) * self.rate).astype(np.int64)

    def position(self, frame: int) -> Position:
        b = self.seconds_to_beat(frame / self.rate)
        if self.bar_b is None:
            return Position.from_beats(b, self.bpb)
        bb = self.bar_b
        if b < bb[0]:
            k = int(np.floor((b - bb[0]) / self.bpb + 1e-12))
        elif b >= bb[-1]:
            k = len(bb) - 1 + int(np.floor((b - bb[-1]) / self.bpb + 1e-12))
        else:
            k = int(np.searchsorted(bb, b + 1e-9, side="right") - 1)
        rest = b - float(self._bar_start(k))
        beat = int(np.floor(rest + 1e-12))
        return Position(k, beat, round((rest - beat) * TICKS_PER_BEAT, 6))

    def beat_at_frame(self, frame) -> float:
        return self.seconds_to_beat(np.asarray(frame, float) / self.rate)

    def beat_frames_at(self, frame) -> float:
        """Length of the beat containing ``frame``, in frames (float)."""
        b = np.floor(np.asarray(self.beat_at_frame(frame)))
        dt = np.asarray(self.beat_to_seconds(b + 1)) - np.asarray(self.beat_to_seconds(b))
        out = dt * self.rate
        return float(out) if np.ndim(out) == 0 else out

    def bpm_at(self, pos: TimeSpec) -> float:
        f = self.frame(pos)
        return 60.0 * self.rate / self.beat_frames_at(f)

    def length_frames(self, start: TimeSpec, end: TimeSpec) -> int:
        return self.frame(end) - self.frame(start)

    def beats_to_frames(self, start: TimeSpec, beats: float) -> int:
        """Frames spanned by ``beats`` beats starting at ``start``."""
        s = self.seconds(start)
        b = self.seconds_to_beat(s) + beats
        return int(np.rint(self.beat_to_seconds(b) * self.rate)) - int(np.rint(s * self.rate))

    @property
    def n_bars(self) -> int:
        """Complete bars in the map."""
        if self.bar_b is None:
            return (len(self.t) - 1 - self.b0) // self.bpb
        top = len(self.t) - 1 - self.b0           # known bars, then regular bars after the last downbeat
        return int(np.sum(self.bar_b[1:] <= top) + max(0.0, top - self.bar_b[-1]) // self.bpb)
