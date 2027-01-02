"""Where every bar and beat of a song lies, for one tempo or more: the one place that turns bars into seconds and back (DJAI-660).

A grid is a list of ``Anchor``: from this bar line, at this second, the song runs at this tempo until the next anchor. ``TempoGrid.at(t)`` gives the anchor in force at a
time, ``time_of`` and ``bar_at`` go either way, ``parts`` cuts a file where the tempo changes, for readings that know one tempo only. Nobody computes a bar line from
one BPM on their own: that is right up to the first change and wrong for every bar after it.

``of_song`` reads the engine's ``report["tempo_after"]``: ``{"bar", "bpm", "at_s"}``, the first bar (from 1) of the second tempo and its second in the song,
with any further change in its ``"more"``.
``of_file`` gives the grid of the finished file: eight bars of intro at the first tempo, then the song from its entry bar.
``beat_data`` is what a player reads.

Bars are counted from 0 here, and from 1 in every report. 4/4. A slow slide is not described: between anchors the tempo is one number.
"""
from __future__ import annotations

from dataclasses import dataclass

BEATS = 4
FORMAT = 1
SAME_S = 0.002            # the report's second is rounded: an anchor this close to the earlier part's own bar line is on it


@dataclass(frozen=True)
class Anchor:
    bar: int              # from 0
    at_s: float
    bpm: float

    @property
    def bar_s(self) -> float:
        return 60.0 * BEATS / self.bpm


@dataclass(frozen=True)
class Part:
    """A stretch at one tempo. ``bars``: full bars in it, from ``first_bar`` (from 0) on."""

    start_s: float
    end_s: float
    anchor: Anchor
    first_bar: int
    bars: int


@dataclass(frozen=True)
class TempoGrid:
    anchors: tuple[Anchor, ...]

    def __post_init__(self):
        if not self.anchors or any(a.bpm <= 0 for a in self.anchors) or any(b.bar <= a.bar or b.at_s <= a.at_s for a, b in zip(self.anchors, self.anchors[1:])):
            raise ValueError("a tempo grid needs anchors in order, each with a tempo")

    @property
    def one(self) -> bool:
        return len(self.anchors) == 1

    def at(self, t: float) -> Anchor:
        """The grid at time ``t`` (seconds)."""
        return next((a for a in reversed(self.anchors) if t >= a.at_s - 1e-9), self.anchors[0])

    def of_bar(self, bar: float) -> Anchor:
        return next((a for a in reversed(self.anchors) if bar >= a.bar - 1e-9), self.anchors[0])

    def time_of(self, bar: float) -> float:
        a = self.of_bar(bar)
        return a.at_s + (bar - a.bar) * a.bar_s

    def bar_at(self, t: float) -> float:
        """The bar at time ``t``, from 0; its fraction is the part of the bar gone. The last bar before a change may be cut short: it then ends early."""
        a = self.at(t)
        after = next((b.bar for b in self.anchors if b.bar > a.bar), None)
        bar = a.bar + (t - a.at_s) / a.bar_s
        return bar if after is None else min(bar, float(after))

    def bars_until(self, end_s: float) -> int:
        """Full bars from bar 0 to ``end_s``."""
        a = self.at(end_s)
        return max(0, a.bar + int((end_s - a.at_s) / a.bar_s + 1e-6))

    def parts(self, end_s: float) -> list[Part]:
        """The stretches of one tempo of a file that ends at ``end_s``. The first starts at 0, whatever lies before bar 0."""
        out = []
        for k, a in enumerate(self.anchors):
            if a.at_s >= end_s:
                break
            after = self.anchors[k + 1] if k + 1 < len(self.anchors) else None
            end = min(end_s, after.at_s) if after else end_s
            bars = int((end - a.at_s) / a.bar_s + 0.02)
            out.append(Part(0.0 if k == 0 else a.at_s, end, a, a.bar, min(bars, after.bar - a.bar) if after else bars))
        return out

    def moved(self, seconds: float) -> TempoGrid:
        """The same grid on a clock that starts ``seconds`` earlier."""
        return TempoGrid(tuple(Anchor(a.bar, a.at_s + seconds, a.bpm) for a in self.anchors))

    def told(self) -> str:
        """In words, bars from 1: "110 BPM until bar 142, from there 127 BPM"."""
        first, *more = self.anchors
        return f"{first.bpm:g} BPM" + "".join(f" until bar {a.bar + 1}, from there {a.bpm:g} BPM" for a in more)

    def as_dict(self) -> dict:
        return {"format": FORMAT, "beats_per_bar": BEATS, "anchors": [{"bar": a.bar + 1, "at_s": round(a.at_s, 6), "bpm": a.bpm} for a in self.anchors]}


def from_dict(said: dict) -> TempoGrid:
    return TempoGrid(tuple(Anchor(int(a["bar"]) - 1, float(a["at_s"]), float(a["bpm"])) for a in said["anchors"]))


def changes(report: dict | None) -> list[dict]:
    """Every change of tempo a build's report names, ``{"bar", "bpm", "at_s"}``, in order."""
    after = (report or {}).get("tempo_after")
    return [{k: v for k, v in after.items() if k != "more"}, *(after.get("more") or [])] if after else []


def as_after(found: list[dict]) -> dict:
    """``changes`` as a report keeps them (``report["tempo_after"]``); ``found`` holds at least one."""
    return {**found[0], **({"more": found[1:]} if len(found) > 1 else {})}


def natives(report: dict, grid: TempoGrid) -> list[float]:
    """The recording's own tempo in each stretch of ``grid``, as the parts were built; the grid's where a report does not say."""
    parts = [report.get("second_part") or {}, *(report.get("more_parts") or [])]
    later = (float((parts[k] if k < len(parts) else parts[0]).get("native_bpm") or a.bpm) for k, a in enumerate(grid.anchors[1:]))
    return [float(report.get("native_bpm") or grid.anchors[0].bpm), *later]


def of_song(bpm: float, beat0_s: float, report: dict | None) -> TempoGrid:
    out = [Anchor(0, float(beat0_s), float(bpm))]
    for change in changes(report):
        bar, at, had = int(change["bar"]) - 1, float(change["at_s"]), out[-1]
        own = had.at_s + (bar - had.bar) * had.bar_s
        out.append(Anchor(bar, own if abs(at - own) <= SAME_S else at, float(change["bpm"])))
    return TempoGrid(tuple(out))


def of_file(song: TempoGrid, entry_bar: int, beat1_s: float, intro_bars: int) -> TempoGrid:
    """The finished file: beat 1 of its intro at ``beat1_s``, the song from ``entry_bar`` (from 0) right after ``intro_bars`` at the song's first tempo.
    A song entered after its change has only its later tempo in the file, and an intro at the first."""
    first = song.anchors[0]
    entry_s = beat1_s + intro_bars * first.bar_s
    out = [Anchor(0, float(beat1_s), first.bpm)]
    for a in song.anchors[1:]:
        if a.bar > entry_bar:
            out.append(Anchor(a.bar - entry_bar + intro_bars, entry_s + a.at_s - song.time_of(entry_bar), a.bpm))
        else:
            out = [out[0], Anchor(intro_bars, entry_s, a.bpm)]
    return TempoGrid(tuple(out))


def of_report(report: dict) -> TempoGrid:
    """The grid of the file a build's report describes; the build wrote it, an older report is read by its one tempo."""
    if report.get("tempo_grid"):
        return from_dict(report["tempo_grid"])
    return TempoGrid((Anchor(0, float(report["beat1_s"]), float(report["bpm"])),))


def source_at(clock: list | None, t: float) -> float | None:
    """The second of the recording that plays at second ``t`` of the song. ``clock``: the engine's ``source_map``, ``[song second, recording second]`` a bar. None without one."""
    if not clock or len(clock) < 2:
        return None
    after = min(max(next((k for k, (s, _) in enumerate(clock) if s > t), len(clock) - 1), 1), len(clock) - 1)
    (a, b), (c, d) = clock[after - 1], clock[after]                       # outside the counted bars: on at the pace of the nearest one
    return float(b + (t - a) * (d - b) / (c - a))


def beat_data(grid: TempoGrid, name: str, seconds: float) -> dict:
    """What a player reads beside the file: the anchors, and how long the file is. Seconds count from the first sample of the sound, the encoder's start delay cut off."""
    return {**grid.as_dict(), "file": name, "seconds": round(seconds, 3), "clock": "from the first sample, with the MP3 encoder's delay cut off"}
