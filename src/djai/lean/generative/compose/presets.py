"""Style presets: tempo, swing, drum / bass / chord rhythms, default harmony and mix balance, written by us.

Everything here is general music knowledge put into small tables, not a copy of any loop, pack or other project's data.
A pattern is a string of 16 characters (one bar of sixteenths): ``.`` nothing, ``x`` full hit, ``o`` medium, ``g`` ghost.
Bass patterns also use ``5`` (the chord's fifth) and ``8`` (the octave). Each drum voice may list several variants; the
composer rotates through them by phrase and energy, so a bar is not simply repeated.

Maqsum is written dum-tak-.-tak-dum-.-tak-. over eight eighth notes, baladi dum-dum-.-tak-dum-.-tak-. ; the 4/4 pop
backbeat, four-on-the-floor house, boom-bap and the amapiano 3-3-2 log-drum figure are standard textbook rhythms.

Limits: nothing here has been listened to against real records of the genre; the presets are a plausible skeleton, not a
claim of authenticity. Tempo ranges are rules of thumb.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# A progression is a list of bars; a bar is a list of (semitones above the tonic, chord quality).
Prog = list[list[tuple[int, str]]]


@dataclass(frozen=True)
class Preset:
    name: str
    bpm: float
    bpm_range: tuple[float, float]
    swing: float                                  # delay of the off 16ths in fractions of a step
    mode: str
    progressions: dict[str, list[Prog]]           # mode -> candidate 4-bar loops
    drums: dict[str, list[str]]                   # voice -> pattern variants
    drum_min_energy: dict[str, float]
    fill_voices: tuple[str, ...]                  # what a phrase-end fill is built from
    bass_voice: str
    bass: list[str]
    chord_voice: str
    chord_rhythm: list[str]                       # 'x' = a chord onset, held to the next onset
    arp_voice: str | None
    arp_step: int                                 # arpeggio rate in steps
    lead_voice: str
    lead_scale: str
    sidechain: float                              # how far the kick ducks bass/chords/arp (0 none)
    gains_db: dict[str, float] = field(default_factory=dict)   # stem balance before the master
    riser: str = "up_white_bp_classic"
    phrase_bars: int = 4
    layer_energy: dict[str, float] = field(default_factory=dict)  # track -> energy where it comes in


def _m(*bars: tuple[tuple[int, str], ...]) -> Prog:
    return [list(b) for b in bars]


_MIN_LOOPS = [_m(((0, "m"),), ((8, ""),), ((3, ""),), ((10, ""),)),            # i VI III VII
              _m(((0, "m"),), ((10, ""),), ((8, ""),), ((10, ""),)),            # i VII VI VII
              _m(((0, "m"),), ((0, "m"),), ((5, "m"),), ((7, ""),))]            # i i iv V
_MIN7_LOOPS = [_m(((0, "m7"),), ((5, "m7"),), ((10, "7"),), ((3, "maj7"),)),   # i7 iv7 VII7 IIImaj7
               _m(((0, "m7"),), ((8, "maj7"),), ((3, "maj7"),), ((10, "7"),))]
_MAJ_LOOPS = [_m(((0, ""),), ((7, ""),), ((9, "m"),), ((5, ""),)),             # I V vi IV
              _m(((9, "m"),), ((5, ""),), ((0, ""),), ((7, ""),)),              # vi IV I V
              _m(((0, ""),), ((9, "m"),), ((5, ""),), ((7, ""),))]               # I vi IV V
_MAJ7_LOOPS = [_m(((0, "maj7"),), ((9, "m7"),), ((2, "m7"),), ((7, "7"),)),     # Imaj7 vi7 ii7 V7
               _m(((5, "maj7"),), ((4, "m7"),), ((9, "m7"),), ((2, "m7"),))]
_ARAB_LOOPS = [_m(((0, ""),), ((1, ""),), ((0, ""),), ((1, ""),)),             # i - bII, hijaz colour (tonic major third)
               _m(((0, ""),), ((1, ""),), ((10, "m"),), ((0, ""),))]


def _loops(minor, major):
    return {"minor": minor, "major": major, "dorian": minor, "phrygian_dominant": _ARAB_LOOPS}


PRESETS: dict[str, Preset] = {}


def _add(p: Preset) -> None:
    PRESETS[p.name] = p


_add(Preset(
    "house", 124.0, (118.0, 128.0), 0.0, "minor", _loops(_MIN7_LOOPS, _MAJ7_LOOPS),
    drums={"kick": ["x...x...x...x...", "x...x...x...x..."],
           "clap": ["....x.......x...", "....x.......x..g"],
           "ohat": ["..x...x...x...x.", "..x...x...x...x."],
           "hat": ["g.g.g.g.g.g.g.g.", "g.o.g.o.g.o.g.og", "gog.gog.gog.gog."],
           "shaker": ["gggggggggggggggg", "g.gggg.ggg.ggggg"],
           "rim": [".........o.....o", "...........o...."]},
    drum_min_energy={"kick": 0.0, "clap": 0.4, "ohat": 0.35, "hat": 0.3, "shaker": 0.55, "rim": 0.65},
    fill_voices=("snare", "hat", "clap"), bass_voice="sub",
    bass=["x..x..x...x..x..", "..x...x..x.x..x.", "x.....x.x.....x.", "x..x..8...x..5.."],
    chord_voice="stab", chord_rhythm=["x.....x.x.......", "..x...x...x...x.", "x..x..x.x..x....", "x.x...x.....x..."],
    arp_voice="pluck", arp_step=2, lead_voice="lead", lead_scale="minor_pent", sidechain=0.55,
    gains_db={"drums": 0, "bass": -2, "chords": -8, "arp": -12, "lead": -9, "fx": -10},
    layer_energy={"bass": 0.35, "chords": 0.3, "arp": 0.62, "lead": 0.72}))

_add(Preset(
    "tech_house", 128.0, (124.0, 132.0), 0.0, "minor", _loops(_MIN_LOOPS, _MAJ_LOOPS),
    drums={"kick": ["x...x...x...x..."],
           "clap": ["....x.......x...", "....x.......x.x."],
           "ohat": ["..x...x...x...x.", "..x...x...x..xx."],
           "hat": ["g.og.g.og.g.og.g", "gogg.ggogg.ggogg"],
           "shaker": ["gggoggg.gggoggg."],
           "rim": ["...o..o....o..o.", ".o....o...o...o."],
           "perc_hi": ["..g..o....g..g..", "......o...o....."],
           "perc_lo": ["...x......g...x.", "..........x....."]},
    drum_min_energy={"kick": 0.0, "clap": 0.4, "ohat": 0.35, "hat": 0.3, "shaker": 0.5, "rim": 0.5, "perc_hi": 0.55,
                     "perc_lo": 0.6},
    fill_voices=("snare", "perc_hi", "clap"), bass_voice="sub",
    bass=["..x..x..x..x..x.", ".xx..x..xx..x..x", "..x.8.x...x.5.x.", "..x..x.x.x..x..."],
    chord_voice="stab", chord_rhythm=["..x...x...x...x.", "x..x..x..x......", "..x.....x..x...."],
    arp_voice="pluck", arp_step=1, lead_voice="lead", lead_scale="minor_pent", sidechain=0.6,
    gains_db={"drums": 0, "bass": -2, "chords": -9, "arp": -13, "lead": -10, "fx": -10},
    layer_energy={"bass": 0.3, "chords": 0.4, "arp": 0.7, "lead": 0.8}))

_add(Preset(
    "boom_bap", 90.0, (82.0, 98.0), 0.28, "minor", _loops(_MIN7_LOOPS, _MAJ7_LOOPS),
    drums={"kick": ["x.......x.x.....", "x.....x...x.....", "x..x....x.x..x..", "x.......x.x.o..."],
           "snare": ["....x.......x...", "....x......gx...", "....x..g....x..g"],
           "hat": ["x.o.x.o.x.o.x.o.", "x.o.x.o.x.o.x.xo", "o.o.x.o.o.o.x.o."],
           "ohat": ["..............o.", "......o........."],
           "rim": [".......g.......g"]},
    drum_min_energy={"kick": 0.0, "snare": 0.0, "hat": 0.25, "ohat": 0.5, "rim": 0.7},
    fill_voices=("snare", "tom_hi", "tom_lo"), bass_voice="sub808",
    bass=["x.......x.x.....", "x.....x...x.....", "x..x....x.....5.", "x.......x...8..."],
    chord_voice="ep", chord_rhythm=["x.......x.......", "x..x....x.....x.", "x.....x.x.......", "x.......x..x...."],
    arp_voice=None, arp_step=2, lead_voice="ep", lead_scale="minor_pent", sidechain=0.0,
    gains_db={"drums": 0, "bass": -1, "chords": -8, "arp": -12, "lead": -8, "fx": -12},
    riser="up_dark_bp", layer_energy={"bass": 0.2, "chords": 0.15, "lead": 0.6}))

_add(Preset(
    "pop_dance", 120.0, (110.0, 128.0), 0.0, "major", _loops(_MIN_LOOPS, _MAJ_LOOPS),
    drums={"kick": ["x...x...x...x...", "x...x...x...x.x."],
           "snare": ["....x.......x...", "....x.......x..x"],
           "clap": ["....x.......x..."],
           "hat": ["..x...x...x...x.", "..x...x...x.x.x."],
           "ohat": ["..x...x...x...x."],
           "shaker": ["x.x.x.x.x.x.x.x.", "xgxgxgxgxgxgxgxg"]},
    drum_min_energy={"kick": 0.0, "snare": 0.3, "clap": 0.45, "hat": 0.2, "ohat": 0.55, "shaker": 0.5},
    fill_voices=("snare", "tom_hi", "tom_lo"), bass_voice="sub",
    bass=["x.x.x.x.x.x.x.x.", "x.x.x.x.x.x.x.8.", "x.....x.x.x...5.", "x..x..x.x.x.x..."],
    chord_voice="pad", chord_rhythm=["x...............", "x.......x.......", "x.....x.x.....x."],
    arp_voice="pluck", arp_step=2, lead_voice="lead", lead_scale="major_pent", sidechain=0.45,
    gains_db={"drums": 0, "bass": -3, "chords": -8, "arp": -11, "lead": -7, "fx": -10},
    layer_energy={"bass": 0.3, "chords": 0.2, "arp": 0.5, "lead": 0.55}))

_add(Preset(
    "amapiano", 112.0, (108.0, 116.0), 0.2, "minor", _loops(_MIN7_LOOPS, _MAJ7_LOOPS),
    drums={"kick": ["x.......x.......", "x.....x.x.......", "x.......x.....x."],
           "clap": [".......x.......x", "....o......x...x"],
           "shaker": ["gogogogogogogogo", "g.gogg.ogg.ogogg"],
           "hat": ["..o...o...o...o.", "..o...o...o..oo."],
           "perc_hi": ["...g..g.....g...", "......o.......g."],
           "rim": ["............o..."]},
    drum_min_energy={"kick": 0.0, "clap": 0.35, "shaker": 0.2, "hat": 0.45, "perc_hi": 0.5, "rim": 0.6},
    fill_voices=("perc_hi", "perc_lo", "clap"), bass_voice="log",
    bass=["x..x..x.x..x..x.", "x..x..x.x..x.x..", "x..x....x..x..5.", "x.....x.x..x..x."],
    chord_voice="piano", chord_rhythm=["x..x..x.x..x..x.", "x.....x...x.....", "x..x....x.....x.", "..x..x..x..x.x.."],
    arp_voice=None, arp_step=2, lead_voice="ep", lead_scale="minor_pent", sidechain=0.0,
    gains_db={"drums": 0, "bass": -2, "chords": -9, "arp": -12, "lead": -9, "fx": -11},
    riser="up_pink_bp_warm", layer_energy={"bass": 0.25, "chords": 0.2, "lead": 0.65}))

_add(Preset(
    "afro_house", 122.0, (118.0, 126.0), 0.12, "minor", _loops(_MIN7_LOOPS, _MAJ7_LOOPS),
    drums={"kick": ["x...x...x...x..."],
           "clap": [".......x.......x", "....x......x...."],
           "shaker": ["g.gggg.gg.gggg.g", "gggg.ggggg.ggggg"],
           "hat": ["..o...o...o...o.", "..o..og...o..og."],
           "perc_hi": ["...o..o.....o...", "......o...g..o.."],
           "perc_lo": ["..x.......x...x.", "...x..g......x.."],
           "tom_lo": ["...........g...x"]},
    drum_min_energy={"kick": 0.0, "clap": 0.4, "shaker": 0.2, "hat": 0.35, "perc_hi": 0.4, "perc_lo": 0.5, "tom_lo": 0.7},
    fill_voices=("perc_lo", "perc_hi", "tom_lo"), bass_voice="sub",
    bass=["x..x..x...x..x..", "..x..x..x..x.5..", "x.....x..x..8..."],
    chord_voice="pad", chord_rhythm=["x.......x.......", "x..x....x..x....", "x.....x.........",],
    arp_voice="pluck", arp_step=2, lead_voice="ep", lead_scale="minor_pent", sidechain=0.45,
    gains_db={"drums": 0, "bass": -2, "chords": -9, "arp": -12, "lead": -9, "fx": -10},
    riser="up_pink_bp_warm", layer_energy={"bass": 0.3, "chords": 0.3, "arp": 0.65, "lead": 0.7}))

_add(Preset(
    "arabic_pop", 100.0, (92.0, 108.0), 0.0, "phrygian_dominant", _loops(_MIN_LOOPS, _MAJ_LOOPS),
    drums={"dum": ["x.......x.......", "x.......x.....o.", "x.......x...g..."],      # maqsum: dum . . . dum
           "tak": ["..x...x.....x...", "..x...x.....x..g", "..x...x...g.x..."],     # tak at eighths 1, 3, 6
           "ka": ["g.g.g.g.g.g.g.g.", "gog.g.gog.g.gog."],
           "kick": ["x.......x.......", "x.......x.....x."]},
    drum_min_energy={"dum": 0.0, "tak": 0.0, "ka": 0.35, "kick": 0.6},
    fill_voices=("tak", "dum", "ka"), bass_voice="sub",
    bass=["x.......x.......", "x.....x.x.......", "x.......x.....5.", "x..x....x...8..."],
    chord_voice="pad", chord_rhythm=["x.......x.......", "x...............", "x..x....x.x....."],
    arp_voice="pluck", arp_step=2, lead_voice="lead", lead_scale="hijaz", sidechain=0.25,
    gains_db={"drums": 0, "bass": -3, "chords": -9, "arp": -11, "lead": -7, "fx": -11},
    riser="up_pink_bp_warm", layer_energy={"bass": 0.2, "chords": 0.15, "arp": 0.55, "lead": 0.45}))

# The Arabic preset plays maqsum; ``Conditioning.rhythm = "baladi"`` (or "mixed", which alternates by phrase) swaps these in.
BALADI = {"dum": ["x.x.....x.......", "x.x.....x.....o."],       # dum dum . tak dum . tak .
          "tak": ["......x.....x...", "......x.....x..g"]}

SCALES = {"minor": (0, 2, 3, 5, 7, 8, 10), "major": (0, 2, 4, 5, 7, 9, 11), "dorian": (0, 2, 3, 5, 7, 9, 10),
          "phrygian_dominant": (0, 1, 4, 5, 7, 8, 10), "hijaz": (0, 1, 4, 5, 7, 8, 10),
          "minor_pent": (0, 3, 5, 7, 10), "major_pent": (0, 2, 4, 7, 9)}
MODE_SCALE = {"minor": "minor", "major": "major", "dorian": "dorian", "phrygian_dominant": "hijaz"}
VEL = {"x": 1.0, "o": 0.7, "g": 0.38}
STYLE_ALIASES = {"house": "house", "tech-house": "tech_house", "tech_house": "tech_house", "techhouse": "tech_house",
                 "hip-hop": "boom_bap", "hip_hop": "boom_bap", "hiphop": "boom_bap", "boom-bap": "boom_bap",
                 "boom_bap": "boom_bap", "pop": "pop_dance", "dance": "pop_dance", "pop_dance": "pop_dance",
                 "pop-dance": "pop_dance", "amapiano": "amapiano", "afro": "afro_house", "afro_house": "afro_house",
                 "afro-house": "afro_house", "arabic": "arabic_pop", "arabic_pop": "arabic_pop", "arabic-pop": "arabic_pop",
                 "maqsum": "arabic_pop", "baladi": "arabic_pop"}


def preset_for(style: str) -> Preset:
    key = STYLE_ALIASES.get(style.strip().lower())
    if key is None:
        raise ValueError(f"unknown style {style!r}; known: {sorted(PRESETS)}")
    return PRESETS[key]
