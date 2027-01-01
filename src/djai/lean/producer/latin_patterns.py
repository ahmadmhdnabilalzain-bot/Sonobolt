"""The played Latin figures, as data in the score's own notation, and a montuno that follows the chords.

``tracks(part, from_, to)`` gives score tracks (one a stroke) for the bars ``from_`` up to ``to``; ``montuno(chords)`` gives
notes for a piano or a nylon guitar (tres). Timing and groove stay the score's (``swing``, ``groove``,
``pattern_tools.humanise``): nothing here moves a hit off the grid, accents are the letters (X x o g = 1.0 0.8 0.55 0.3).

**The grid.** Reggaeton runs at about half the count of salsa, so a salsa figure of two bars in eighth notes is written as one
bar of sixteenths here (the dembow's 3+3+2 is the 3-side of the clave on this grid).

**Sources** (search-result excerpts of 1 January 2027; the pages themselves could not be opened from this session, so check
the grids against them): tumbao strokes heel, tip, slap, tip, heel, tip, open, open (wikipedia.org/wiki/Tumbao,
wikiwand.com/en/Tumbao); son clave 1, 4, 7, 11, 13 and rumba clave 1, 4, 8, 11, 13 of 16 (en.wikipedia.org/wiki/Clave_(rhythm));
martillo in unbroken eighths (wikipedia.com/wiki/Bongos); campana rings on the beats (en.wikipedia.org/wiki/Salsa_(musical_structure)).
**Not sourced, our reading of common practice:** the exact cascara, mambo bell, guiro and montuno figures, the accents, the
fills and the muted strokes between the bell's open ones.
"""
from __future__ import annotations

from collections.abc import Sequence

# Tone, measured beside the drums of the human drop (``latin_judge``): the strokes darkened at their source, then the group.
_DARK = {"kind": "eq", "lowpass": 6000}
_DARK_SHELL = {"kind": "eq", "lowpass": 5000}
_CLAP = {"kind": "eq", "bands": [[450, -3, 0.8], [3000, -3, 0.8]]}
# the drum group's strip: less hard middle, then compressor, soft saturation and a clip under the group's own peaks
GROUP = (
    {"kind": "eq", "bands": [[420, -3.5, 1.0], [1300, -5, 1.0], [3500, -4, 0.8]], "high_shelf_hz": 1500, "high_shelf_db": -3},
    {"kind": "eq", "high_shelf_hz": 9000, "high_shelf_db": 2},
    {"kind": "compressor", "ratio": 4, "threshold_db": -12, "attack_ms": 1, "release_ms": 80},
    {"kind": "saturation", "drive_db": 3, "mix": 0.5},
    {"kind": "clip", "drive_db": 0, "ceiling_db": -5, "relative": True},
)
GROUP_DB = 3.0         # the group's level after its strip: what the compressor and clip took, given back
KICK_CLIP = {"kind": "clip", "ceiling_db": -4, "relative": True}     # the kick's peak, before it meets the group
ROOM_DB = -14          # the short room every drum but the kick is sent to

# part -> rows of (stroke sound, pattern, extra track fields). One row is one track of the score.
PARTS: dict[str, tuple] = {
    "tumbao": (("latin.conga_muted", "o.......o.......", {"pan": -0.15, "level": -2}),      # heel
               ("latin.conga_muted", "..g...g...g.....", {"pan": -0.15, "level": -2, "values": {"tune": 3}}),      # tip
               ("hit.conga_slap", "....x...........", {"pan": -0.15}),
               ("latin.conga_open", "............x.x.", {"pan": -0.15})),
    "martillo": (("latin.bongo_high_muted", "X.o.x.o.x.o.x...", {"pan": 0.3, "level": -8}),
                 ("latin.bongo_low", "..............x.", {"pan": 0.3, "level": -3})),
    "cascara": (("latin.timbale_shell", "X.xx.x.xx.xx.x.x", {"pan": 0.35, "level": -8, "strip": [_DARK_SHELL]}),),
    "campana": (("latin.bell_low", "X...x...X...x...", {"pan": 0.2}),
                ("latin.bell_low_muted", "..o...o...o...oo", {"pan": 0.2})),
    "mambo_bell": (("latin.bell", "X.x.xx.x.x.xx.x.", {"pan": 0.2, "level": -9}),),
    "guiro": (("latin.guiro_long", "x.......x.......", {"pan": -0.35, "level": -5, "strip": [_DARK]}),
              ("latin.guiro_short", "....o.o.....o.o.", {"pan": -0.35, "level": -8, "strip": [_DARK]})),
    "maracas": (("hit.maracas", "xgogxgogxgogxgog", {"pan": -0.4, "level": -8}),),
    "clave_son": (("latin.clave", "x..x..x...x.x...", {"pan": 0.4}),),
    "clave_rumba": (("latin.clave", "x..x...x..x.x...", {"pan": 0.4}),),
    # the dembow's snare as a stack: the kit's clap on top of a recorded dembow snare and a rim
    "dembow_layers": (("kit.reggaeton_clap", "...X..X....X..X.", {"level": -6, "strip": [_CLAP]}),
                      ("hit.snare_dembow", "...x..x....x..x.", {"level": -11}),
                      ("hit.rim_cross", "...o..x....o..x.", {"pan": 0.15, "level": -13})),
}

# one-bar fills as (sound, [step, velocity]): steps count sixteenths from 1, halves are thirty-seconds
FILLS: dict[str, tuple] = {
    "timbal_roll": (("latin.timbale_high", [(13, 0.35), (13.5, 0.4), (14, 0.48), (14.5, 0.55), (15, 0.64), (15.5, 0.72),
                                            (16, 0.82), (16.5, 0.92)]),),
    "timbal_break": (("latin.timbale_high", [(9, 0.9), (10, 0.5), (12, 0.85), (15, 0.8), (15.5, 0.85), (16, 0.95)]),
                     ("latin.timbale_low", [(11, 0.85), (13, 0.9), (14, 0.7)]),
                     ("latin.timbale_rim", [(16.5, 1.0)])),
}


def tracks(part: str, from_: int, to: int, *, name: str | None = None) -> list[dict]:
    """Score tracks of one figure from bar ``from_`` up to ``to``."""
    out = []
    for i, (sound, pattern, more) in enumerate(PARTS[part]):
        out.append({"name": f"{name or part} {i + 1}", "sound": sound,
                    "play": [{"pattern": pattern, "from": from_, "to": to}], **more})
    return out


def fill(which: str, bar: int) -> list[dict]:
    """Score tracks of a fill in bar ``bar``."""
    return [{"name": f"{which} {bar} {i + 1}", "sound": sound,
             "play": [{"hits": [[1, step, v, 0] for step, v in steps], "bars": 1, "from": bar, "to": bar + 1}]}
            for i, (sound, steps) in enumerate(FILLS[which])]


# ---- the montuno -----------------------------------------------------------------------------------------------------------

# (step, which tones): 0 root, 1 third, 2 fifth of the chord; "o" plays it in two octaves (the guajeo's accent)
FIGURE = ((1, "o0"), (4, "1"), (5, "2"), (7, "o0"), (9, "1"), (11, "o2"), (12, "1"), (14, "2"), (15, "o0"))
CHORD = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 10), "m7": (0, 3, 10), "dim": (0, 3, 6), "maj7": (0, 4, 7),
         "6": (0, 4, 7), "m6": (0, 3, 7), "sus2": (0, 2, 7), "sus4": (0, 5, 7), "aug": (0, 4, 8), "m7b5": (0, 3, 6)}
ROOTS = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
         "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def chord_tones(chord: str, low: int = 60) -> tuple[int, int, int]:
    """``"Gm"`` -> root, third, fifth as MIDI numbers, the root in the octave from ``low``."""
    chord = chord.split("/")[0]                    # a slash chord's bass note is the bass player's matter
    root = chord[:2] if chord[1:2] in ("#", "b") else chord[:1]
    kind = chord[len(root):]
    if root not in ROOTS or kind not in CHORD:
        raise ValueError(f"no chord {chord!r}: a root and one of {', '.join(repr(k) for k in CHORD)}")
    base = low + (ROOTS[root] - low) % 12
    return tuple(base + step for step in CHORD[kind])


def clear_of(figure: Sequence[Sequence], lead: Sequence[Sequence], lowest: int = 48, highest: int = 91) -> list[list]:
    """A figure kept out of a melody's way, both as ``[bar, step, length, pitch, velocity]`` from the same bar 1, pitches in
    MIDI numbers. Register first: the figure moves by whole octaves to where the fewest of its notes fall among the melody's
    (staying from ``lowest`` to ``highest``, the player's range; above the melody on a tie, as a tres sits). Then rhythm: a stroke that falls where the melody starts a note is left
    out."""
    if not lead or not figure:
        return [list(n) for n in figure]
    low, high = min(n[3] for n in lead) - 1, max(n[3] for n in lead) + 1
    def cost(shift):
        moved = [n[3] + shift for n in figure]
        if min(moved) < lowest or max(moved) > highest:
            return (len(moved) + 1, 0, 0)
        return (sum(low <= x <= high for x in moved), abs(shift), -shift)
    shift = min(range(-24, 25, 12), key=cost)
    starts = [(n[0], n[1]) for n in lead]
    taken = lambda n: any(bar == n[0] and abs(step - n[1]) < 0.75 for bar, step in starts)
    return [[*n[:3], n[3] + shift, n[4]] for n in figure if not taken(n)]


def montuno(chords: Sequence[str], low: int = 60, velocity: float = 0.75, octaves: bool = True) -> list[list]:
    """Notes ``[bar, step, length, pitch, velocity]``, one chord a bar. ``octaves``: double the accents an octave up (a
    piano does; the tres doubles its own strings). The last stroke of a bar (the "and" of 4) already
    plays the next bar's chord, as a montuno anticipates; after the last bar comes the first again."""
    out: list[list] = []
    for bar, chord in enumerate(chords, 1):
        here = chord_tones(chord, low)
        after = chord_tones(chords[bar % len(chords)], low)
        for step, what in FIGURE:
            tones = after if step == FIGURE[-1][0] else here
            accent = what.startswith("o")
            pitch = tones[int(what[-1])]
            v = round(min(1.0, velocity + (0.15 if accent else -0.05)), 2)
            out.append([bar, step, 1.4, pitch, v])
            if accent and octaves:
                out.append([bar, step, 1.4, pitch + 12, v])
    return out
