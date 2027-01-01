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

# part -> rows of (stroke sound, pattern, extra track fields). One row is one track of the score.
PARTS: dict[str, tuple] = {
    "tumbao": (("latin.conga_muted", "o.......o.......", {"pan": -0.15}),      # heel
               ("latin.conga_muted", "..g...g...g.....", {"pan": -0.15, "values": {"tune": 3}}),      # tip
               ("hit.conga_slap", "....x...........", {"pan": -0.15}),
               ("latin.conga_open", "............x.x.", {"pan": -0.15})),
    "martillo": (("latin.bongo_high_muted", "X.o.x.o.x.o.x...", {"pan": 0.3, "level": -4}),
                 ("latin.bongo_low", "..............x.", {"pan": 0.3, "level": -3})),
    "cascara": (("latin.timbale_shell", "X.xx.x.xx.xx.x.x", {"pan": 0.35, "level": -5}),),
    "campana": (("latin.bell_low", "X...x...X...x...", {"pan": 0.2}),
                ("latin.bell_low_muted", "..o...o...o...oo", {"pan": 0.2})),
    "mambo_bell": (("latin.bell", "X.x.xx.x.x.xx.x.", {"pan": 0.2, "level": -5}),),
    "guiro": (("latin.guiro_long", "x.......x.......", {"pan": -0.35}),
              ("latin.guiro_short", "....o.o.....o.o.", {"pan": -0.35, "level": -3})),
    "maracas": (("hit.maracas", "xgogxgogxgogxgog", {"pan": -0.4, "level": -4}),),
    "clave_son": (("latin.clave", "x..x..x...x.x...", {"pan": 0.4}),),
    "clave_rumba": (("latin.clave", "x..x...x..x.x...", {"pan": 0.4}),),
    # the dembow's snare as a stack: the kit's clap on top of a recorded dembow snare and a rim
    "dembow_layers": (("kit.reggaeton_clap", "...X..X....X..X.", {}),
                      ("hit.snare_dembow", "...x..x....x..x.", {"level": -6}),
                      ("hit.rim_cross", "...o..x....o..x.", {"pan": 0.15, "level": -8})),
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
CHORD = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 10), "m7": (0, 3, 10), "dim": (0, 3, 6)}
ROOTS = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
         "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def chord_tones(chord: str, low: int = 60) -> tuple[int, int, int]:
    """``"Gm"`` -> root, third, fifth as MIDI numbers, the root in the octave from ``low``."""
    root = chord[:2] if chord[1:2] in ("#", "b") else chord[:1]
    kind = chord[len(root):]
    if root not in ROOTS or kind not in CHORD:
        raise ValueError(f"no chord {chord!r}: a root and one of {', '.join(repr(k) for k in CHORD)}")
    base = low + (ROOTS[root] - low) % 12
    return tuple(base + step for step in CHORD[kind])


def montuno(chords: Sequence[str], low: int = 60, velocity: float = 0.75) -> list[list]:
    """Notes ``[bar, step, length, pitch, velocity]``, one chord a bar. The last stroke of a bar (the "and" of 4) already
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
            if accent:
                out.append([bar, step, 1.4, pitch + 12, v])
    return out
