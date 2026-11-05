"""The deck: one prepared song, and how its bars read (bar lines, tempo, beats)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .. import SAMPLE_RATE

@dataclass
class Deck:
    name: str
    mix: np.ndarray            # prepared PCM (intro + body [+ outro])
    vocals: np.ndarray         # vocal-only PCM on the same timeline
    bar_frames: list[int]      # prepared bar starts
    bpm: float
    beats_per_bar: int
    exit_bar: int | None = None      # prepared bar where the deck hands over / ends
    trim_db: float = 0.0             # channel gain trim (loudness matching), uniform per deck
    info: dict = field(default_factory=dict)
    intro_other: np.ndarray | None = None   # OTHER (harmonic) part of the intro bed, frames from 0
    # half/double time (``tempo_frames``): bar k's tempo is ``bpm * bar_scale[k]`` (2 = a
    # slow song's half bar played as one bar of the fast song); ``bar_map[j]`` = bar index
    # of native prepared bar j. None = native bars throughout.
    bar_scale: list[int] | None = None
    bar_map: list[int] | None = None
    # entry / exit tempo (native BPM) for songs whose tempo changes: the tempo at the
    # incoming cue and over the outgoing overlap; None = measured from the bars
    # (``entry_exit_bpm``)
    bpm_in: float | None = None
    bpm_out: float | None = None


INTRO_BARS = 8   # every prepared deck starts with an 8-bar intro; its cue is native bar 8
CUT_INTRO_BARS = 4        # tempo cut: the incoming song drops in on native intro bar 4 (its last 4-bar phrase)
CUT_SWEEP_BARS = 2        # tempo cut: the outgoing high-pass sweep spans its last 2 native bars


def bar_scale(d: "Deck", k: int) -> int:
    if not d.bar_scale:
        return 1
    return int(d.bar_scale[min(max(k, 0), len(d.bar_scale) - 1)])


def bar_bpm(d: "Deck", k: int) -> float:
    """Tempo at which bar ``k`` of ``d`` is a ``beats_per_bar`` bar: the native BPM,
    doubled on bars that are a slow song's half bars (half/double-time blend)."""
    return d.bpm * bar_scale(d, k)


def vbar(d: "Deck", k: int) -> int:
    """Bar index of native prepared bar ``k`` (differs only on half/double-time decks)."""
    if not d.bar_map:
        return int(k)
    return int(d.bar_map[min(max(int(k), 0), len(d.bar_map) - 1)])


def cue_bar(d: "Deck") -> int:
    """Bar index where the deck's song proper starts (end of its 8-bar intro)."""
    return vbar(d, INTRO_BARS)


def first_section_bars(d: "Deck") -> int:
    """Native bars of the incoming deck's first section after its cue: up to its next
    DJ-edit join (the chorus copy's end), else 8."""
    segs = ((d.info.get("djedit") or {}).get("plan") or {}).get("segments") or []
    nxt = [int(sg["out_start_bar"]) for sg in segs if int(sg.get("out_start_bar", 0)) > INTRO_BARS]
    return int(np.clip(min(nxt) - INTRO_BARS, 4, 16)) if nxt else 8


def bar_beats(d: "Deck", k: int, rate: int = SAMPLE_RATE) -> int:
    """Beats in prepared bar ``k`` of deck ``d``, from its length at the deck's tempo:
    re-barred songs (phase shifts) have 3/5/6-beat bars, which must be warped as
    that many beats, not as ``beats_per_bar``. Half/double-time half bars count
    beats of the fast frame (``bar_bpm``)."""
    if k + 1 >= len(d.bar_frames) or d.bpm <= 0:
        return d.beats_per_bar
    beat = rate * 60.0 / bar_bpm(d, k)
    nb = int(round((d.bar_frames[k + 1] - d.bar_frames[k]) / beat))
    return int(np.clip(nb, 1, 2 * d.beats_per_bar))
