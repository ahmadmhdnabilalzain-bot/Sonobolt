"""Which of the recorded instruments suit the song's own instrumental tune, if any (DJAI-683, board row 12).

``best(material)`` gives at most three, best first, each with its reason, its octave and the ornaments that suit, and the
play that puts it under the recording: the song's own notes on the recording's own strokes, never a tune of ours. It reads
four facts: the scale (a maqam or quarter tones), the range of the tune, the speed of its notes and the instruments the
original plays (``originals``, as whoever heard it names them). Where nothing fits it returns nothing, and the recorded tune
stands alone. A sung line is never given to an instrument (DJAI-702).

The weights below are our judgement of common practice, written as points; they are not measured and not a probability.
Nothing here was judged by ear.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from . import score as sc
from . import sound_registry

MOST, NEEDED = 3, 2.0            # how many are offered, and the points an instrument needs to be offered at all
FAST_S, SLOW_S = 0.2, 0.45       # the usual gap between two strokes: under the one quick, over the other slow


@dataclass(frozen=True)
class Fit:
    sound: str
    family: str                  # what an original instrument is matched on
    oriental: float              # points where the song is in a maqam or has quarter tones
    western: float               # points where it does not
    quick: float                 # points added for quick notes, and taken for slow ones
    bends: bool                  # can a player of it give a quarter tone
    ornament: float              # the share of ornaments that suits it
    character: str


FITS = (
    Fit("zither.qanun", "zither", 3.0, 0.5, 0.5, True, 0.4, "plucked qanun, the usual answering instrument of Arabic music"),
    Fit("strings.violin", "bowed", 2.5, 1.5, -0.5, True, 0.0, "solo violin, singing and legato"),
    Fit("strings.violin_short", "bowed", 2.0, 1.0, 0.5, True, 0.0, "solo violin, short bow"),
    Fit("organ.accordion", "accordion", 1.5, 1.0, 0.0, True, 0.0, "button accordion, held"),
    Fit("wind.bamboo", "flute", 1.0, 0.5, -0.5, True, 0.5, "breathy bamboo flute (not a ney)"),
    Fit("fiddle.erhu", "bowed", 0.5, 0.5, -0.5, True, 0.0, "erhu, a sliding two-string fiddle"),
    Fit("lute.sitar", "lute", 0.0, 0.0, 0.5, True, 0.3, "sitar"),
    Fit("zither.tranh", "zither", 1.0, 0.5, 0.5, True, 0.2, "dan tranh zither (not a qanun)"),
    Fit("guitar.nylon", "guitar", 0.0, 2.0, 0.5, False, 0.0, "nylon guitar"),
    Fit("piano.house", "piano", 0.0, 2.0, 0.5, False, 0.0, "bright piano"),
    Fit("mallet.marimba", "mallet", 0.0, 1.5, 0.5, False, 0.0, "marimba"),
    Fit("mallet.balafon", "mallet", 0.0, 1.0, 0.5, False, 0.0, "balafon"),
    Fit("wind.flute", "flute", 0.5, 1.0, -0.5, True, 0.0, "concert flute"),
    Fit("reed.sax", "reed", 0.5, 1.0, -0.5, True, 0.0, "straight soprano sax"),
)
# words a listener may use for what the original plays, and the family they belong to
HEARD = {"qanun": "zither", "kanun": "zither", "zither": "zither", "dulcimer": "zither", "santur": "zither", "santoor": "zither",
         "koto": "zither", "guzheng": "zither", "oud": "lute", "buzuq": "lute", "bouzouki": "lute", "saz": "lute", "lute": "lute",
         "sitar": "lute", "violin": "bowed", "strings": "bowed", "fiddle": "bowed", "rababa": "bowed", "cello": "bowed",
         "accordion": "accordion", "ney": "flute", "nay": "flute", "flute": "flute", "bansuri": "flute", "mizmar": "reed",
         "zurna": "reed", "oboe": "reed", "sax": "reed", "saxophone": "reed", "clarinet": "reed", "guitar": "guitar",
         "piano": "piano", "keyboard": "piano", "marimba": "mallet", "balafon": "mallet", "xylophone": "mallet"}


def facts(material) -> dict | None:
    """What is read of the song's instrumental tune; None where it has none (no figure on an instrument returns)."""
    figure = getattr(material, "figure", None)
    if not figure or figure.get("part") not in ("melody", "bass") or figure["part"] == "bass" or not figure.get("raw"):
        return None
    rows = sorted(figure["raw"], key=lambda n: (n[0], n[1]))
    pitches = [sc.midi(n[3]) for n in rows]
    at = [((n[0] - 1) * 16 + n[1] - 1) * 15.0 / material.bpm for n in rows]
    loop = figure["bars"] * 240.0 / material.bpm
    gaps = np.diff([*at, at[0] + loop])
    quarter = any(0.3 <= abs(p - round(p)) for p in pitches)
    return {"low": min(pitches), "high": max(pitches), "gap_s": float(np.median(gaps)), "quarter_tones": quarter,
            "oriental": quarter or bool(getattr(material, "maqam", None)), "take": list(figure["take"]), "sure": figure.get("state") == "sure"}


def octave_for(low: float, high: float, floor: float, ceiling: float) -> int | None:
    """The octave shift that puts ``low`` to ``high`` inside the instrument and nearest its middle; None where none does."""
    inside = [k for k in (0, 1, -1, 2, -2) if floor <= low + 12 * k and high + 12 * k <= ceiling]
    middle = (floor + ceiling) / 2
    return min(inside, key=lambda k: (abs((low + high) / 2 + 12 * k - middle), abs(k))) if inside else None


def best(material, originals: Sequence[str] = (), *, most: int = MOST) -> list[dict]:
    """``[{sound, points, reason, octave, values, play}]``, best first; [] where nothing fits.

    ``values`` are the track's, ``play`` a score play without ``from`` and ``to``: the caller puts it where the recorded
    tune is taken (any song bars may stand in ``song``; those given are where the figure is clearest)."""
    song = facts(material)
    if song is None:
        return []
    known = sound_registry.sounds()
    heard = {HEARD[w] for name in originals for w in str(name).lower().replace("-", " ").split() if w in HEARD}
    found = []
    for fit in FITS:
        sound = known.get(fit.sound)
        if sound is None or not sound.ready() or (song["quarter_tones"] and not fit.bends):
            continue
        octave = octave_for(song["low"], song["high"], sound.low, sound.high)
        if octave is None:
            continue
        points = fit.oriental if song["oriental"] else fit.western
        reasons = [fit.character]
        if song["quarter_tones"]:
            reasons.append("it can give the tune's quarter tones")
        elif song["oriental"] and fit.oriental >= 2:
            reasons.append("the song is in a maqam")
        if song["gap_s"] < FAST_S:
            points += fit.quick
            reasons += ["suits its quick notes"] if fit.quick > 0 else []
        elif song["gap_s"] > SLOW_S:
            points -= fit.quick
            reasons += ["suits its held notes"] if fit.quick < 0 else []
        if fit.family in heard:
            points += 2.0
            reasons.append("the original plays an instrument of its family")
        if points < NEEDED:
            continue
        values = {}
        if "ornament" in sound.params:
            # the recording has its own ornaments and its own timing: none added to the tune, no loosening
            values = {"ornament": 0.0, "loose": 0.0}
        found.append({"sound": fit.sound, "points": points, "reason": "; ".join(reasons), "octave": octave, "values": values,
                      "ornaments_if_alone": fit.ornament,
                      "play": {"under": "melody", "song": song["take"], "octave": octave}})
    found.sort(key=lambda f: -f["points"])
    return found[:most]
