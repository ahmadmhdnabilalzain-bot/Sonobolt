"""Lyric timeline of a mix: words in song time, through the edit and the tempo stretch, to one line on screen at a time.

The map reuses ``ears.common.Timeline`` (the report's global bars and decks): a word's song time gives its source bar
(``Grid.bars``), the DJ-edit segment gives the native prepared bar, the Timeline gives output seconds. Source audio is
copied rigidly into a segment and warped bar by bar, so the map is exact at bar lines and linear between them. Half-time
decks split every native bar at its midpoint, so the map has a point every half bar. Pitch doesn't move time.

A segment can repeat source bars (the chorus copy): those words get one placement per segment. A cut splits a line into
its pieces; a piece of one word from a longer line is dropped.

Who is on screen: two lines overlapping in the mix means two decks singing, or a pickup over a tail. The vocal stem as
mixed decides, with the line already showing kept unless the other is ``SWITCH_DB`` louder; without stems the plan
decides (the outgoing song holds the screen to its handover). Limits: the stem level says a voice is there, not which
singer the listener follows, and stem bleed reads as voice.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

from ..ears.common import Timeline
from ..mix.deck import INTRO_BARS

SWITCH_DB = 3.0            # the other deck's vocal must beat the showing one by this to take the screen
AUDIBLE_BELOW_P95_DB = 25.0   # a word whose stem peak is this far under the deck's loud level is not heard ...
AUDIBLE_FLOOR_DB = -50.0      # ... nor one under this
ENV_HOP_S = 0.05

EXIT_HOLD_S = 0.75         # after its last word a line stays this long, then leaves on the next beat
MIN_ON_SCREEN_S = 1.0      # long enough to be read, unless the next line needs the screen
EXIT_MIN_S = 0.05          # the shortest fade: a line sung straight into the next nearly cuts on its onset
ON_BEAT_S = 0.07           # a word this close to a beat is on it


@dataclass(slots=True)
class Word:
    text: str = field(repr=False)     # lyric text: memory only, never written out
    start: float
    end: float
    conf: float = 1.0
    timed: bool = True                # False: time interpolated inside its line, so no emphasis of its own
    emph: float = 0.0                 # 0..1, filled from the beat grid by ``schedule``


@dataclass(slots=True)
class Line:
    words: list[Word]
    deck: int = 0
    conf: float = 1.0
    enter: float = 0.0
    leave: float = 0.0
    fade: float = 0.22

    @property
    def start(self) -> float:
        return self.words[0].start

    @property
    def end(self) -> float:
        return self.words[-1].end


@dataclass(slots=True)
class Segment:
    """One edit segment: source seconds -> mix seconds, piecewise linear. ``lo`` < ``src[0]`` is the pickup."""
    lo: float
    src: np.ndarray
    out: np.ndarray

    def to_mix(self, t: float) -> float:
        if t >= self.src[0]:
            return float(np.interp(t, self.src, self.out))
        slope = (self.out[1] - self.out[0]) / max(self.src[1] - self.src[0], 1e-9)
        return float(self.out[0] - (self.src[0] - t) * slope)


def deck_end_s(tl: Timeline, i: int) -> float:
    """Where the deck is gone: its handover or tempo cut, else the end of the mix."""
    name = tl.decks[i]["name"]
    for e in tl.report.get("events", []):
        if e.get("deck") == name and e.get("event") in ("exit_after_chorus2", "tempo_cut"):
            return float(e["output_s"])
    return tl.duration


def edit_segments(tl: Timeline, i: int, bars: np.ndarray, rate: int = 44100) -> list[Segment]:
    """The deck's source-to-mix map. A deck without a DJ-edit plan (full songs) is one rigid copy from its cue bar."""
    d = tl.decks[i]
    t = d["track"]
    plan = ((t.get("djedit") or {}).get("plan") or {}).get("segments")
    rows = [s for s in plan or [] if s.get("src_start_bar") is not None]
    if not plan:
        rows = [{"src_start_bar": int(t.get("cue_bar", 0)), "src_end_bar": len(bars) - 1, "out_start_bar": INTRO_BARS,
                 "pickup_s": float(t.get("pickup_frames") or 0) / rate}]
    # the shift is the beat alignment: the deck sits this far from its global bar line
    shift = d["enter_s"] - tl.bar_time(d["global_bar"])
    segs = []
    for s in rows:
        a = int(s["src_start_bar"])
        b = min(int(s["src_end_bar"]), len(bars) - 1)
        n = b - a
        if n < 1:
            continue
        native = np.arange(0.0, n + 0.25, 0.5)
        src = np.interp(native, np.arange(n + 1), bars[a:b + 1])
        k0 = float(s["out_start_bar"])
        out = np.array([tl.prepared_bar_time(i, k0 + k) for k in native]) + shift
        segs.append(Segment(lo=float(src[0] - float(s.get("pickup_s") or 0.0)), src=src, out=out))
    return segs


def place_song(lines: list[Line], segments: list[Segment], deck: int, end_s: float, counts: Counter) -> list[Line]:
    """Song-time lines to mix-time lines: one placement per segment holding their words."""
    placed = []
    for seg in segments:
        hi = float(seg.src[-1])
        for ln in lines:
            if ln.end < seg.lo or ln.start >= hi:
                continue
            inside = [w for w in ln.words if seg.lo <= w.start < hi]
            if not inside:
                continue
            if len(inside) == 1 < len(ln.words):
                counts["hidden_cut_fragment"] += 1
                continue
            out_hi = float(seg.out[-1])
            words = []
            for w in inside:
                s = seg.to_mix(w.start)
                e = min(seg.to_mix(min(w.end, hi)), out_hi)
                if s >= end_s:
                    counts["hidden_after_exit"] += 1
                    continue
                words.append(replace(w, start=s, end=max(s + 0.02, min(e, end_s))))
            if words:
                placed.append(Line(words=words, deck=deck, conf=ln.conf))
    return placed


class VocalLevels:
    """The vocal stems as mixed, 50 ms RMS in dB per deck (``deck_spans.json``, the render's scratch). Where a stem is
    missing the plan speaks: the deck leading at that moment reads 0 dB, the other -120."""

    def __init__(self, tl: Timeline, out_dir: str | Path | None = None):
        self.tl = tl
        self.env: dict[int, tuple[float, np.ndarray, float]] = {}
        spans = Path(out_dir) / "deck_spans.json" if out_dir else None
        if spans is None or not spans.is_file():
            return
        info = json.loads(spans.read_text())
        rate = int(info["rate"])
        for k, sp in enumerate(info["decks"]):
            path = Path(out_dir) / sp["vocal"]
            if path.is_file():
                self.env[k] = (float(sp["offset_frames"]) / rate, *_rms_db(path, rate))

    @property
    def measured(self) -> bool:
        return bool(self.env)

    def level(self, deck: int, t0: float, t1: float) -> float:
        """Loudest 50 ms of the deck's vocal in the window."""
        if deck not in self.env:
            return 0.0 if self._leads(deck, t0) else -120.0
        start, db, _ = self.env[deck]
        i0, i1 = int((t0 - start) / ENV_HOP_S), int((t1 - start) / ENV_HOP_S) + 1
        seg = db[max(0, i0):max(0, i1)]
        return float(seg.max()) if len(seg) else -120.0

    def _leads(self, deck: int, t: float) -> bool:
        seam_in = self.tl.seams_in(deck)
        return (seam_in is None or t >= seam_in["handover_s"]) and t < deck_end_s(self.tl, deck)

    def audible(self, deck: int, t0: float, t1: float) -> bool:
        if deck not in self.env:
            return True
        return self.level(deck, t0, t1) >= max(self.env[deck][2] - AUDIBLE_BELOW_P95_DB, AUDIBLE_FLOOR_DB)


def _rms_db(path: Path, rate: int) -> tuple[np.ndarray, float]:
    """50 ms RMS dB and its 95th percentile (over the voiced part), reading the memory map in blocks."""
    x = np.load(path, mmap_mode="r")
    win = int(ENV_HOP_S * rate)
    out = np.empty(len(x) // win, np.float32)
    for a in range(0, len(out), 4096):
        block = np.asarray(x[a * win:(a + 4096) * win], np.float32)
        m = len(block) // win
        out[a:a + m] = 10 * np.log10(np.mean(block[:m * win].reshape(m, win) ** 2, axis=1) + 1e-12)
    voiced = out[out > -90]
    return out, float(np.percentile(voiced, 95)) if len(voiced) else -90.0


def gate_audible(lines: list[Line], levels: VocalLevels, counts: Counter) -> list[Line]:
    """Words the mix has faded or cut are not sung, whatever the transcript says."""
    kept = []
    for ln in lines:
        words = [w for w in ln.words if levels.audible(ln.deck, w.start, max(w.end, w.start + 0.1))]
        counts["hidden_inaudible"] += len(ln.words) - len(words)
        if words:
            ln.words = words
            kept.append(ln)
    return kept


def resolve_overlaps(lines: list[Line], levels: VocalLevels, counts: Counter) -> list[Line]:
    """One line at a time. See the module doc for who keeps the screen."""
    out: list[Line] = []
    for ln in sorted(lines, key=lambda x: x.start):
        if out and ln.start < out[-1].end:
            prev = out[-1]
            lo, hi = ln.start, min(prev.end, ln.end)
            takes = prev.deck == ln.deck or levels.level(ln.deck, lo, hi) >= levels.level(prev.deck, lo, hi) + SWITCH_DB
            if takes:
                keep = [w for w in prev.words if w.start < lo]
                counts["hidden_overlap"] += len(prev.words) - len(keep)
                if keep:
                    keep[-1].end = min(keep[-1].end, lo)
                    prev.words = keep
                else:
                    out.pop()
            else:
                keep = [w for w in ln.words if w.start >= prev.end]
                counts["hidden_overlap"] += len(ln.words) - len(keep)
                if not keep:
                    continue
                ln.words = keep
        out.append(ln)
    return out


def beat_times(tl: Timeline) -> tuple[np.ndarray, np.ndarray]:
    """Mix seconds of every beat and every downbeat, from the report's bars."""
    bounds = tl.bounds
    per_bar = list(tl.report.get("beats_per_global_bar") or [])
    beats = []
    for g in range(len(bounds) - 1):
        n = int(per_bar[g]) if g < len(per_bar) else tl.bpb
        beats.append(bounds[g] + np.arange(n) * (bounds[g + 1] - bounds[g]) / n)
    return (np.concatenate(beats) if beats else np.zeros(0)), bounds[:-1]


def _near(grid: np.ndarray, t: float) -> float:
    """Seconds to the nearest grid point."""
    if not len(grid):
        return float("inf")
    i = int(np.searchsorted(grid, t))
    return float(min(abs(grid[j] - t) for j in (i - 1, i) if 0 <= j < len(grid)))


def schedule(lines: list[Line], beats: np.ndarray, downbeats: np.ndarray, duration: float, exit_s: float = 0.22) -> list[Line]:
    """Each line enters on its first sung onset, not on the bar grid: the voice sets the moment. A line finishes leaving
    by the next line's onset, so two lines never share the screen, fading faster when the singer leaves it no time.
    Exits land on a beat when there is room. Each word's emphasis comes from how near it falls to a beat. Lines arrive
    sorted and free of overlaps."""
    beat_s = float(np.median(np.diff(beats))) if len(beats) > 1 else 0.5
    for ln in lines:
        ln.enter = ln.start
        for w in ln.words:
            held = min(1.0, max(0.0, (w.end - w.start) / beat_s - 0.5))
            on = 1.0 if _near(downbeats, w.start) <= ON_BEAT_S else 0.6 if _near(beats, w.start) <= ON_BEAT_S else 0.25
            w.emph = on * (0.75 + 0.25 * held) if w.timed else 0.0
    for k, ln in enumerate(lines):
        next_enter = lines[k + 1].enter if k + 1 < len(lines) else duration + exit_s
        wanted = max(ln.end + EXIT_HOLD_S, ln.enter + MIN_ON_SCREEN_S)
        after = beats[beats >= wanted]
        if len(after) and after[0] - wanted < beat_s:
            wanted = float(after[0])
        ln.fade = float(np.clip(next_enter - ln.end, EXIT_MIN_S, exit_s))
        ln.leave = min(wanted, next_enter - ln.fade)
    return lines
