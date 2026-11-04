"""What a render carries between its steps: ``RenderState`` for the set, ``DeckPass`` for one deck."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .buffer import WavBuffer
from .deck import Deck
from .tempo import BarMap


@dataclass
class RenderState:
    decks: list[Deck]
    p: dict                    # the plan
    out_dir: Path
    rate: int
    ceiling_dbtp: float
    overlap: int
    cuts: list[bool]
    bridges: list
    tempo: np.ndarray
    grid: BarMap
    wav: Path
    buf: WavBuffer
    out: np.ndarray | None     # the render buffer; released before ``buf.finalize``
    sig_dir: Path
    sig_dtype: type
    rules: list                # per join (index 0 empty): ``key_rule``
    units: list[dict]          # per join: the outgoing song's native bar and the knob points, in global bars (DJAI-076)
    spans: list[dict] = field(default_factory=list)           # per-deck output-aligned mono span files (ears, vocal overlap)
    events: list[dict] = field(default_factory=list)
    env: list[dict] = field(default_factory=list)
    overlaps: list[tuple] = field(default_factory=list)       # (start, end, reference start) per handover, output frames
    risers: list[dict] = field(default_factory=list)          # (pcm, end frame) placed once every deck is in
    cut_rows: list[dict] = field(default_factory=list)        # per tempo cut: what each side did (report "tempo_cuts")
    bridge_rows: list[dict] = field(default_factory=list)     # per bridge: the same plus style, bars, tempo, level (report "bridges")
    handovers: list[dict] = field(default_factory=list)       # per join: handover / chorus end / body start (DJAI-076)
    lift_windows: dict = field(default_factory=dict)          # join k -> (abs start, incoming deck pcm before its cue, cue frame)
    cue_windows: list[tuple] = field(default_factory=list)    # tempo-cut decks: (cue frame, bar, beats, window, deck index)
    seam_rows: list[dict] = field(default_factory=list)       # post-handover fader rides (seam_ride)
    melody_rows: list[dict] = field(default_factory=list)     # per blend join: the melody's band dips (melody_dips)
    prev_track: tuple | None = None   # previous deck's (offset, mono) for the beat alignment
    prev_end: int | None = None       # previous deck's end, output frames
    prev_tail: tuple | None = None    # previous deck's (offset, stereo tail) for the intro ride
    ho_prev: dict | None = None       # outgoing side of the pending join
