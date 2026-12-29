"""Shared shapes of the groove intro engine (``docs/products/INTROS-V3.md``). No audio work here.

Every module after ``one_tempo`` works on a ``Song``: audio already remade to ONE exact tempo, so a bar's position is
arithmetic (``Song.at``) and never a tracked estimate. A song that jumps to a second tempo has two such stretches: ``Song.grid``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import SAMPLE_RATE, tempo_grid

BEATS = 4  # beats per bar: the engine makes 4/4 files only
STEMS = ("drums", "bass", "vocals", "other")
PLAN_AFTER_BARS = 4  # song kept behind the intro in ``Edit.plan``: one phrase to read its level and place from


@dataclass
class Song:
    """A song at one exact tempo. ``mix`` and every stem are float32 ``(frames, 2)`` of equal length."""

    mix: np.ndarray
    stems: dict[str, np.ndarray]  # keys: STEMS
    bpm: float  # a whole number unless the caller forced another tempo
    beat0: int  # frame of the first full bar's beat 1
    bars: int  # full bars from beat0
    rate: int = SAMPLE_RATE
    report: dict = field(default_factory=dict)  # what was done to get here, JSON-able
    words: list[dict] = field(default_factory=list, repr=False)  # heard words {word, start, end} (s); memory only, never in ``report``

    @property
    def bar(self) -> float:
        """Frames per bar at the song's first tempo. Not rounded: round positions, never the period."""
        return BEATS * 60.0 * self.rate / self.bpm

    def at(self, bar: float) -> int:
        """Frame of a bar line; fractions are beats (``at(3.25)`` is bar 3, beat 2). Right after a tempo change too."""
        if not self.report.get("tempo_after"):
            return int(round(self.beat0 + bar * self.bar))
        return int(round(self.grid.time_of(bar) * self.rate))

    @property
    def grid(self) -> tempo_grid.TempoGrid:
        return tempo_grid.of_song(self.bpm, self.beat0 / self.rate, self.report)

    def source_at(self, t: float) -> float | None:
        """The second of the untouched recording that plays at second ``t`` of the song, by the clock of the build itself; None when it kept none."""
        clock = self.report.get("source_map") or []
        if len(clock) < 2:
            return None
        (a, b), (c, d) = (clock[0], clock[1]) if t < clock[0][0] else (clock[-2], clock[-1])
        if t < clock[0][0] or t > clock[-1][0]:                       # outside the counted bars: on at the pace of the nearest one
            return float(b + (t - a) * (d - b) / (c - a))
        return float(np.interp(t, [x for x, _ in clock], [y for _, y in clock]))

    @property
    def instrumental(self) -> np.ndarray:
        return self.stems["drums"] + self.stems["bass"] + self.stems["other"]


@dataclass
class Groove:
    """The intro before the last-bar treatment: exactly ``round(n_bars * song.bar)`` frames, beat 1 at frame 0."""

    audio: np.ndarray
    n_bars: int
    entry_bar: int  # song bar that plays right after the intro
    source: str  # "mix" | "stems" | "stems+beat" | "beat"
    window_bar: int | None  # first song bar of the looped window
    window_bars: int
    layers: dict[str, np.ndarray] = field(
        default_factory=dict
    )  # same length as audio; they add up to it
    report: dict = field(default_factory=dict)


@dataclass
class Edit:
    """A finished file: intro, then the song from ``entry``."""

    audio: np.ndarray
    bpm: float
    beat0: int  # frame of the intro's beat 1
    entry: int  # frame where the song starts
    intro_bars: int
    rate: int = SAMPLE_RATE
    report: dict = field(default_factory=dict)
    plan: np.ndarray | None = field(default=None, repr=False)  # mono: the intro as finishing laid it (its repairs and
    # last bar in it) and the song after it, before any level, shelf, limiter or codec: what the file is compared with
    line: int | None = None  # the frame of the untouched song that plays at ``entry``; from there both run on together
    grid: tempo_grid.TempoGrid | None = None  # where the bars of the file lie; None: one tempo from ``beat0`` on

    @property
    def one_tempo_until_s(self) -> float | None:
        """Where the file goes over to a second tempo, None when it does not."""
        return None if self.grid is None or self.grid.one else self.grid.anchors[1].at_s

    @property
    def source_at_s(self) -> tuple[float, float] | None:
        """``(seconds of the file, seconds of the untouched song)`` that play together from the entry on, if known."""
        return None if self.line is None else (self.entry / self.rate, self.line / self.rate)


@dataclass
class Check:
    """One measured fact about a file. ``why`` is a plain sentence a DJ understands, with the number and the place."""

    name: str
    passed: bool
    value: float | None
    limit: float | None
    why: str
    at_s: float | None = None
    bar: int | None = None  # 1-based, counted from the intro's beat 1
    judged: bool = True  # False: too little evidence, so ``passed`` says nothing
    advisory: bool = False  # reported as a note, never counted against the file (DJAI-435)
