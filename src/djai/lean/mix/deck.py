"""The deck: one prepared song, and how its bars read (bar lines, tempo, beats)."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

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
    # the outgoing bars' drums and bass on this timeline (see ``Shape.stems_out_bars``):
    # {"start": frame, "drums": pcm, "bass": pcm}; None = not available (big-gap joins refuse)
    exit_stems: dict | None = None
    # the bass of the bars after the cue on this timeline, {"start": frame, "bass": pcm} (see ``Shape.bass_in_bars``)
    entry_bass: dict | None = None
    # one clean word of this song for a scratch into it (see ``Shape.scratch``): {"start": frame of its attack in "voice",
    # "voice": pcm}; None = the song has none
    scratch_word: dict | None = None


INTRO_BARS = 8   # every prepared deck starts with an 8-bar intro; its cue is native bar 8
CUT_INTRO_BARS = 4        # tempo cut: the incoming song drops in on native intro bar 4 (its last 4-bar phrase)
CUT_SWEEP_BARS = 2        # tempo cut: the outgoing high-pass sweep spans its last 2 native bars
EXIT_STEM_BARS = 8        # how far back from its exit a deck keeps its drums and bass on the timeline
ENTRY_BASS_BARS = 4       # how far past its cue a deck keeps its bass on the timeline


@dataclass(frozen=True)
class Shape:
    """What the mixer does at one join. The defaults are the old fixed shapes: the 8-bar blend, and
    (``overlap`` 0) the tempo cut with its sweep, echo and riser. ``chooser`` picks the rest."""
    technique: str = "fixed_blend"
    family: str = "long_blend"          # the set may not have over 60 % of one family
    overlap: int | None = None          # bars the incoming intro runs under the outgoing song; None: ``plan``'s
    intro_bars: int = CUT_INTRO_BARS    # nothing overlaps: native intro bars before the incoming song's line
    sweep_bars: int = CUT_SWEEP_BARS    # nothing overlaps: outgoing high-pass sweep, native bars
    low_pass_bars: int = 0              # a blend: the outgoing song's low-pass knob closes over this many native bars
    roll: bool = False                  # the outgoing song's last two native bars are a loop roll (``effects.loop_roll``)
    word: bool = False                  # the outgoing song's word (``info["words"]``) loops to the handover (``effects.word_loop``)
    scratch: str | None = None          # the incoming song's word is scratched over the last native bar (``scratch.TECHNIQUES``)
    echo: bool = True                   # echo-out on the outgoing song's last native bar
    effect: bool = True                 # the join's riser or fill (``transition_fx``)
    riser: str = ""                     # the effect is a riser of this kind (``transition_fx.SWEEPS``); "": the set's picker
    riser_db: float = 0.0               # that effect this much louder or quieter
    fade_beats: float | None = None     # outgoing fade before the handover; None: its whole last native bar
    low_out_bars: int = 0               # outgoing low end gone this many native bars before the handover; 0: DJAI-055's knob
    bass_late: bool = False             # incoming low end held down until the handover
    bass_gradual: bool = False          # the low ends trade places over the whole overlap, in place of the knobs' bars 5-6
    bed_harmony_out: bool = False       # measured clash: the incoming intro plays drums and percussion only under the outgoing song
    stems_out_bars: tuple[int, int] | None = None   # outgoing drums + bass fall between these native bars before the end
    hold: str | None = None             # big gap, what stays over the last bars: "vocal", "melody" or None (all falls)
    semitones: int = 0                  # the incoming deck was pitched this far (``chooser.pitched``)
    hold_lift_db: float = 0.0           # big gap: what is held comes up this much as the drums and bass leave
    bass_in_bars: int = 0               # incoming bass stem held down for this many native bars past the handover, its kick playing

    @property
    def no_overlap(self) -> bool:
        return self.overlap == 0


FIXED_BLEND = Shape()
# nothing of one song under the other (DJAI-658): the song that leaves fades over its last bar, the next one comes in.
# For a song with no measured beat or no separated parts
FADE = Shape(technique="fade", family="quick_cut", overlap=0, sweep_bars=0, echo=False, effect=False)
# the owner's regular transition (DJAI-501): 8 bars, the bass changes hands gradually across all of them (owner, 27 Dec),
# a low-pass and a small echo on the song that leaves, a riser into the next one's first line
REGULAR = Shape(technique="regular", overlap=8, low_pass_bars=2, fade_beats=1.0, bass_gradual=True, riser="uplifter")
# the regular transition with a loop roll in place of the low-pass and the echo; the roll itself ends on the one
ROLL = Shape(technique="roll", overlap=8, roll=True, echo=False, fade_beats=0.125, low_out_bars=2)
# the same with one sung word held in a loop of one beat until the next song lands
WORD_LOOP = replace(ROLL, technique="word_loop", roll=False, word=True)
# the regular transition with the next song's own first word scratched over the last bar in place of the echo and the riser.
# Off in customer mixes until the owner has chosen the sound (DJAI-438)
SCRATCH = replace(REGULAR, technique="scratch", scratch="chirp", echo=False, effect=False, fade_beats=4.0)
TEMPO_CUT = Shape(technique="tempo_cut", family="quick_cut", overlap=0)


def exit_stems_of(d_len: int, stems: dict, out_start: int, src_start: int, bars: list[int], exit_bar: int) -> dict | None:
    """Drums and bass on the deck's timeline for the bars before its exit, read straight from the source stems (the last
    block of an edit is a plain copy of the source). None when the window starts before that block."""
    if exit_bar is None or exit_bar >= len(bars) or "drums" not in stems or "bass" not in stems:
        return None
    a = max(int(bars[max(0, exit_bar - EXIT_STEM_BARS)]), out_start)
    b = min(int(bars[min(exit_bar + 1, len(bars) - 1)]), d_len)
    sa, sb = src_start + a - out_start, src_start + b - out_start
    if b - a < 2 or sb > len(stems["drums"]):
        return None
    return {"start": a, "drums": np.array(stems["drums"][sa:sb], np.float32), "bass": np.array(stems["bass"][sa:sb], np.float32)}


def entry_bass_of(stems: dict, out_start: int, src: list[int], bars: list[int]) -> dict | None:
    """The bass from the cue to ``ENTRY_BASS_BARS`` past it, read straight from the source stem (the edit's first block is
    a plain copy of the source). None when that block ends before those bars do."""
    if "bass" not in stems or INTRO_BARS + ENTRY_BASS_BARS >= len(bars):
        return None
    sb = src[0] + int(bars[INTRO_BARS + ENTRY_BASS_BARS]) - out_start
    if sb > min(src[1], len(stems["bass"])):
        return None
    return {"start": int(out_start), "bass": np.array(stems["bass"][src[0]:sb], np.float32)}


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
