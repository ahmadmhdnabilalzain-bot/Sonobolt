"""Which lead, chord and pad sound a song gets (DJAI-683): two customers must not get the same ones.

    python -m djai.lean.producer.tone_sets BOOTH_FOLDER [--style house] [--seed N]

``choose(style, card(material), seed=0)`` gives ``{"lead", "lead_width", "chords", "pad", "pad_alone", "chords_db_alone", "why"}``;
in a drop where no take plays, ``pad_alone`` holds the chords at 0 dB and the chords stand ``chords_db_alone`` higher. What the song gives decides where it
can: a tune of long notes takes a held sound and one of short notes a struck or plucked one; a song whose own instrument
is bright takes a darker sound beside it, a dull one a brighter; a song the singer fills takes quiet chords and a dark
pad; quarter tones leave out what cannot play them; and the lead's range has to hold the tune. Among what is left the
number made from the song picks (``drum_sets.number``), so that a song always gets the same sounds and two songs rarely
do. **Nobody has heard whether a choice suits its song.**

The lists are what a style allows; a lead is never a sound its card rules out for the job. Limits: brightness and how
much the singer sings are coarse readings, the thresholds were set on six songs, and "held" and "bright" of each sound are
this file's own tags from measurements of the sounds alone.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass

import numpy as np

from . import drum_sets, instrument_fit, score as scores, sound_registry, styles

HELD_SIXTEENTHS = 3.0                     # a tune whose middle note is this long or longer is held
BRIGHT_OWN, DULL_OWN = 8.0, 4.0           # % of the song's own instrument over 2 kHz: from there up bright, down dull
DENSE, SPARSE = 0.85, 0.65                 # share of the bars sung in: from there up the singer fills the song, down sparse
DARK, MID, BRIGHT = 0, 1, 2

# sound -> (holds its notes, how bright)
_TAGS = {
    "zither.qanun": (False, BRIGHT), "zither.tranh": (False, BRIGHT), "strings.violin": (True, MID), "wind.flute": (True, DARK),
    "reed.oboe": (True, BRIGHT), "organ.accordion": (True, MID), "reed.sax": (True, MID), "lead.flute": (True, DARK),
    "mallet.marimba": (False, DARK), "mallet.made_marimba": (False, MID), "mallet.kalimba": (False, DARK),
    "mallet.made_kalimba": (False, DARK), "synth.pluck_bright": (False, BRIGHT), "pluck.sharp_string": (False, MID),
    "pluck.pop": (False, MID), "synth.reed_loud": (True, BRIGHT), "synth.pipe_airy": (True, MID), "lead.rave": (True, BRIGHT),
    "lead.club": (True, MID), "keys.house_piano": (False, MID), "keys.organ_stab": (False, MID), "keys.piano": (False, BRIGHT),
    "guitar.nylon": (False, DARK),
    "pad.warm": (True, DARK), "pad.dark": (True, DARK), "pad.atmos": (True, BRIGHT), "pad.moving": (True, MID),
    "strings.section": (True, MID), "keys.epiano": (False, MID), "keys.organ_deep": (True, DARK), "keys.organ": (True, MID),
    "stab.deep": (False, DARK), "stab.saw": (False, BRIGHT), "stab.brass": (False, MID), "stab.noise": (False, BRIGHT),
    "chords.wide": (True, BRIGHT), "epiano.wurli": (False, MID), "latin.tres": (False, BRIGHT),
}
# what each style allows. Lead: the instrument beside the song's tune; recordings first where the style asks for them.
LEADS = {
    "club": ("zither.qanun", "zither.tranh", "guitar.nylon", "mallet.marimba", "strings.violin", "wind.flute", "reed.oboe",
             "organ.accordion", "reed.sax"),
    "afro_house": ("zither.qanun", "strings.violin", "mallet.marimba", "mallet.made_marimba", "mallet.kalimba",
                   "mallet.made_kalimba", "wind.flute", "lead.flute"),
    "amapiano": ("wind.flute", "lead.flute", "reed.sax", "pluck.pop", "keys.piano", "zither.tranh", "synth.pipe_airy"),
    "house": ("keys.house_piano", "pluck.pop", "zither.tranh", "reed.sax", "strings.violin"),      # a stab stands still as a lead
    "reggaeton": ("pluck.pop", "pluck.sharp_string", "synth.pluck_bright", "keys.piano", "guitar.nylon", "reed.sax"),
    "future_rave": ("lead.rave", "lead.club", "synth.pluck_bright", "synth.reed_loud", "pluck.sharp_string", "pluck.pop"),
}
# A chord sound fills the middle: at least 39 % of its power in 250 Hz to 1.2 kHz and 9 % of it over 630 Hz, measured on
# four held triads of each. Left out for that: pad.warm, pad.dark, keys.epiano, keys.organ_deep (the soft and low ones).
CHORDS = {
    "club": ("chords.wide", "keys.piano", "stab.brass", "keys.organ"),
    "afro_house": ("stab.deep", "keys.organ", "epiano.wurli", "keys.piano"),
    "amapiano": ("epiano.wurli", "keys.organ", "keys.piano", "keys.organ_stab"),
    "house": ("keys.house_piano", "keys.organ_stab", "keys.organ"),          # stab.deep left the middle empty
    "reggaeton": ("keys.piano", "latin.tres", "stab.brass", "keys.organ"),
    "future_rave": ("chords.wide", "stab.saw", "stab.brass"),
}
# Where nothing of the recording plays in a drop, the middle is ours to fill. Measured on made drops of store songs 66 and 99
# (third octaves outside the releases, limit 35): chords up, and a held sound that fills under them. House's chords are short
# stabs with gaps between them, so they stand higher. The lead's usual strip widens it and then loses 1.2 to 1.3 dB in mono.
ALONE_DB = {"house": 8.0}                                   # every other style: ALONE_DB_USUAL
ALONE_DB_USUAL = 4.0
FILLING_PADS = ("pad.atmos", "pad.moving", "strings.section")      # at 0 dB, where the pad is alone with the chords
LEAD_WIDTH = {"club": 0.6}          # the strip "width" of a lead on the usual lead strip; club's sends are the louder
LEAD_WIDTH_USUAL = 0.8
NOT_WHOLE = 0.2                     # narrower by this again where the lead's own sound loses over 1 dB in mono
# dB over the role's usual level at which a lead starts, so that it stands some 5 dB over the drums as first rendered
LEAD_DB = {"house": 6.5, "house:deep": 3.0}        # "style:variant" first, then the style, then LEAD_DB_USUAL; deep house stays soft
LEAD_DB_USUAL = 5.0
PADS = ("pad.warm", "pad.atmos", "pad.moving", "pad.dark", "keys.organ_deep", "strings.section")


@dataclass(frozen=True)
class Card:
    """What of a song steers its tones."""
    number: int                          # made from the song itself (drum_sets.number)
    low: float | None = None             # the tune's lowest and highest note, MIDI
    high: float | None = None
    note_len: float | None = None        # its middle note, sixteenths
    quarter: bool = False                # the tune has quarter tones
    oriental: bool = False
    own_bright: float | None = None      # % of its own instrument's energy over 2 kHz
    singing: float | None = None         # share of its bars with words


def _covered(spans: list) -> float:
    total, at = 0.0, float("-inf")
    for a, b in sorted(spans):
        if b > max(a, at):
            total, at = total + b - max(a, at), b
    return total


def _brightness(material) -> float | None:
    figure = getattr(material, "figure", None) or {}
    try:
        a, b = figure["take"] if figure.get("take") else (1, material.bars + 1)
        x = np.asarray(material.take("melody", a, b, material.bpm), np.float64).mean(axis=1)
    except Exception:  # noqa: BLE001 - a stand-in, or a part that cannot be read: the number decides instead
        return None
    power = np.abs(np.fft.rfft(x)) ** 2
    if power.sum() <= 0:
        return None
    return float(100 * power[np.fft.rfftfreq(len(x), 1 / material.rate) >= 2000].sum() / power.sum())


def _singing(material) -> float | None:
    """The share of the bars the singer sings in: by the words where they were read, else by how loud the voice part is."""
    words = getattr(material, "words", None) or []
    if words:
        return _covered([(w["from"], w["to"]) for w in words]) / material.bars
    try:
        x = np.asarray(material.take("voice", 1, material.bars + 1, material.bpm), np.float64).mean(axis=1)
    except Exception:  # noqa: BLE001 - as for the brightness
        return None
    levels = np.array([10 * np.log10(np.mean(np.square(bar)) + 1e-12) for bar in np.array_split(x, material.bars)])
    return float(np.mean(levels > np.percentile(levels, 95) - 20.0)) if levels.max() > -60 else 0.0


def card(material) -> Card:
    tunes = getattr(material, "tunes", None) or {}
    bass = (getattr(material, "figure", None) or {}).get("part") == "bass"          # a returning bass is no tune for a lead
    tune = (None if bass else tunes.get("riff")) or tunes.get("sung") or tunes.get("hook")
    notes = tune["notes"] if isinstance(tune, dict) else getattr(tune, "notes", None)
    pitches = [scores.midi(n[3]) for n in notes or []]
    quarter = any(0.3 <= abs(p - round(p)) for p in pitches)
    return Card(drum_sets.number(drum_sets.card(material)), min(pitches) if pitches else None, max(pitches) if pitches else None,
                float(np.median([n[2] for n in notes])) if notes else None, quarter,
                quarter or bool(getattr(material, "maqam", None)) or instrument_fit.arabic(material), _brightness(material), _singing(material))


def _bends(sound) -> bool:
    """A synthesis plays any pitch; of the recordings only those a player bends (``instrument_fit``)."""
    return sound.licence == "own synth" or any(f.sound == sound.name and f.bends for f in instrument_fit.FITS)


def _fitting(names: tuple, of: Card, job: str) -> list[str]:
    known, out = sound_registry.sounds(), []
    for name in names:
        sound = known.get(name)
        if sound is None or not sound.ready() or (job == "lead" and of.quarter and not _bends(sound)):
            continue
        if job == "lead":
            limit = sound.not_for.get(sound_registry.DROP_LEAD)
            if limit is not None and not limit.narrow:
                continue
            if of.low is not None and instrument_fit.octave_for(of.low, of.high, sound.low, sound.high) is None:
                continue
        out.append(name)
    return out


def played(rows: list, bars: int, seed: int = 0) -> list[list]:
    """``[bar, step, length, pitch, velocity]`` rows of a tune as a player gives them over ``bars`` bars of it: the beat
    struck harder than what lies between, no two strokes alike in strength or length, and in every fourth bar the last long
    note turned to its upper neighbour and back. The tune's own pitches only (so quarter tones stay); the same seed, the
    same hand."""
    rng = np.random.default_rng((6832, seed))
    long_ = max(int(max(r[0] + (r[1] - 1 + r[2]) / 16 for r in rows) - 1e-9), 1) if rows else 1
    pitches = sorted({r[3] for r in rows})
    out = []
    for bar in range(1, bars + 1):
        here = [r for r in rows if int(r[0]) == (bar - 1) % long_ + 1]
        turned = max((k for k, r in enumerate(here) if r[2] >= 2), default=None) if bar % 4 == 0 else None
        for k, r in enumerate(here):
            _, step, length, pitch, velocity = r[:5]
            accent = 0.08 if (step - 1) % 4 == 0 else -0.06 if (step - 1) % 2 else 0.0
            strength = round(float(np.clip(velocity * (1.0 + accent + 0.14 * rng.uniform(-1.0, 1.0)), 0.25, 1.0)), 2)
            held = round(float(length * rng.uniform(0.82, 1.0)), 2)
            if k != turned:
                out.append([bar, step, held, pitch, strength])
                continue
            above = next((p for p in pitches if p > pitch), pitch + 2)
            part = round(float(length) / 4, 2)
            out += [[bar, step, part, pitch, strength], [bar, round(step + part, 2), part, above, round(0.8 * strength, 2)],
                    [bar, round(step + 2 * part, 2), round(float(length) - 2 * part, 2), pitch, strength]]
    return out


def _mono(sound) -> float:
    """What a lead's mono figure counts for: whole (within 1 dB) 1, nearly (within 2 dB) a half."""
    lost = sound.mono_db
    return 1.0 if lost is None or lost <= sound_registry.LEAD_MONO_DB else 0.5 if lost <= 2.0 else 0.0


def _pick(names: tuple, of: Card, job: str, style: str, seed: int, held: bool | None, bright: int | None) -> str | None:
    fitting = _fitting(names, of, job)
    if not fitting:
        return None
    points = {n: (2 if held is not None and _TAGS[n][0] == held else 0) + (1 if bright is not None and _TAGS[n][1] == bright else 0)
              + (_mono(sound_registry.sounds()[n]) if job == "lead" else 0)
              for n in fitting}
    best = max(points.values())
    pool = [n for n in fitting if points[n] == best]
    # never fewer than three to pick from, where three can play: the next best join them, each a third as likely
    rest = sorted((n for n in fitting if points[n] < best), key=lambda n: -points[n])
    if len(pool) < 3 and rest:
        pool = pool * 3 + rest[:3 - len(pool)]
    at = int.from_bytes(hashlib.sha256(f"{of.number}:{style}:{job}:{seed}".encode()).digest()[:6], "big")
    return pool[at % len(pool)]


def choose(style: str, of: Card, seed: int = 0, variant: str | None = None) -> dict:
    """``{"lead", "lead_width", "chords", "pad", "pad_alone", "chords_db_alone", "why"}``; None for a job nothing here can do. Another ``seed``, another choice."""
    why = []
    held = None if of.note_len is None else of.note_len >= HELD_SIXTEENTHS
    if held is not None:
        why.append("its tune holds its notes: a held lead" if held else "its tune is of short notes: a struck or plucked lead")
    bright = None
    if of.own_bright is not None and of.own_bright >= BRIGHT_OWN:
        bright = MID
        why.append("its own instrument is bright: a softer colour beside it")
    elif of.own_bright is not None and of.own_bright <= DULL_OWN:
        bright = BRIGHT
        why.append("its own instrument is dull: a bright colour beside it")
    behind = None
    if of.singing is not None and of.singing >= DENSE:
        behind = DARK
        why.append("the singer fills it: dark chords and pad under the voice")
    elif of.singing is not None and of.singing <= SPARSE:
        behind = BRIGHT
        why.append("the singer leaves room: brighter chords and pad")
    if of.quarter:
        why.append("quarter tones: only what can play them leads")
    lead = _pick(LEADS[style], of, "lead", style, seed, held, bright)
    narrow = sound_registry.width_to_lead(sound_registry.sounds()[lead]) if lead else None
    width = LEAD_WIDTH.get(style, LEAD_WIDTH_USUAL) - (NOT_WHOLE if narrow else 0.0)
    return {"lead": lead, "lead_width": round(min(narrow or 1.0, width), 2),
            "chords": _pick(CHORDS[style], of, "chords", style, seed, None, behind),
            "pad": _pick(PADS, of, "pad", style, seed, None, behind), "pad_alone": _pick(FILLING_PADS, of, "pad", style, seed, None, behind),
            "chords_db_alone": ALONE_DB.get(style, ALONE_DB_USUAL), "lead_db": LEAD_DB.get(f"{style}:{variant}", LEAD_DB.get(style, LEAD_DB_USUAL)),
            "why": "; ".join(why) or "by the song's number"}


def main(argv: list[str]) -> int:
    from . import material      # deferred: slow

    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.tone_sets", description=__doc__.splitlines()[0])
    ap.add_argument("folder")
    ap.add_argument("--style", choices=styles.names())
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    got = card(material.load(args.folder))
    sys.stdout.write(f"{got}\n")
    for style in [args.style] if args.style else styles.names():
        s = choose(style, got, args.seed)
        sys.stdout.write(f"{style:12} lead {s['lead']} | chords {s['chords']} | pad {s['pad']} | {s['why']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
