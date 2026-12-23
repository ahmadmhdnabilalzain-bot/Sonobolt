"""What a render carries between its steps: ``RenderState`` for the set, ``DeckPass`` for one deck."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .buffer import WavBuffer
from .deck import Deck, Shape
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
    scratches: list[dict] = field(default_factory=list)       # per scratch join: placed once every deck is in
    cut_rows: list[dict] = field(default_factory=list)        # per tempo cut: what each side did (report "tempo_cuts")
    vocal_clash: list[dict] = field(default_factory=list)    # per blend: two-vocal seconds before/after the guard (vocalguard)
    handovers: list[dict] = field(default_factory=list)       # per join: handover / chorus end / body start (DJAI-076)
    lift_windows: dict = field(default_factory=dict)          # join k -> (abs start, incoming deck pcm before its cue, cue frame)
    cue_windows: list[tuple] = field(default_factory=list)    # tempo-cut decks: (cue frame, bar, beats, window, deck index)
    seam_rows: list[dict] = field(default_factory=list)       # post-handover fader rides (seam_ride)
    melody_rows: list[dict] = field(default_factory=list)     # per blend join: the melody's band dips (melody_dips)
    ride: tuple | None = None         # (envelope, report row) of the master gain ride, planned before the lift guard
    prev_track: tuple | None = None   # previous deck's (offset, mono) for the beat alignment
    prev_end: int | None = None       # previous deck's end, output frames
    prev_tail: tuple | None = None    # previous deck's (offset, stereo tail) for the intro ride
    ho_prev: dict | None = None       # outgoing side of the pending join
    master_ceiling_dbtp: float = -6.0  # the delivered file's true-peak ceiling (mastering); ``ceiling_dbtp`` is the pre-master working one
    master: bool = True               # False only in tests that check the engine's own levels before mastering
    level_lufs: float | None = None   # the finished mix at this loudness by one gain, no compressor; None: ``mastering``
    genre_family: str | None = None   # genre family that picks the PLR band (``mastering.plr_target``)


@dataclass
class DeckPass:
    """One deck on its way through the mixer. ``warp_deck`` fills the first block, ``deck_curves`` the second,
    ``mix_deck_chunks`` the third."""
    i: int
    d: Deck
    first: int                 # first prepared bar rendered
    n: int                     # bars rendered
    g0: int                    # first global bar
    cut_in: bool               # enters on a tempo cut
    cut_out: bool              # leaves on a tempo cut
    incoming: bool             # enters on a blend (beat-matched overlap)
    outgoing: bool             # leaves on a blend
    ov_in: int                 # overlap bars with the previous deck (0 at a cut)
    ov_out: int                # overlap bars with the next deck (0 at a cut)
    shape_out: Shape | None    # how it leaves (None: the last deck)
    shape_in: Shape | None     # how it enters (None: the first deck)
    src_b: list[int]           # native bar frames
    out_l: list[int]           # output length of each bar
    kr: dict | None            # the key rule as applied to this deck's intro
    io: np.ndarray | None      # the melody over the overlap, native frames
    m: np.ndarray | None       # warped mix
    v: np.ndarray | None       # warped vocals
    o0: int                    # output frame of the deck's start (moved by the beat alignment)
    length: int
    local: np.ndarray          # bar lines, frames from the deck's start
    u_in: dict | None          # join units with the previous deck
    u_out: dict | None         # join units with the next deck

    src: np.ndarray | None = None        # the native frames ``m`` was warped from (``tame_melody`` warps again)
    ride: np.ndarray | None = None       # incoming intro fader (instruments only)
    ride_lo: np.ndarray | None = None    # its bass: no boost (the knob decides)
    low_gain: np.ndarray | None = None
    rel: np.ndarray | None = None        # outgoing instrument release
    vrel: np.ndarray | None = None       # outgoing vocal release
    pickup_gate: int | None = None       # output-local frame where an incoming pickup starts
    intro_limit: tuple | None = None     # (end frame, ceiling): boosted intro peaks limited
    knob_out: tuple | None = None        # the outgoing bass knob's (start, end) frames
    trim: np.float32 = np.float32(1.0)
    mid_cut: tuple | None = None         # (start, end, depth): key rule on the outgoing mids

    y: np.ndarray | None = None          # the deck as mixed
    env_low: np.ndarray | None = None
    env_full: np.ndarray | None = None
    vv_full: np.ndarray | None = None    # mono vocal as mixed
