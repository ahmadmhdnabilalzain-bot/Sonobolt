"""What the engine's audio tagger hears (DJAI-683): a second opinion on our made sounds and on whole remixes, while nobody
can listen for the producer.

    python -m djai.lean.producer.likeness sounds [NAME ...] [--json FILE]      # made sounds beside recordings
    python -m djai.lean.producer.likeness remix MIX.wav [--score score.json] [--against ORIGINAL]

The tagger is ``lean/tagger.py`` (Cnn14, 527 AudioSet classes, local, no cost); its weights are read from
``DJAI_PANNS_DIR``. The recordings are the producer's packs (``packs fetch``).

Method, for a sound. Its **family** says which AudioSet classes count as a hit. One short **phrase** for that family is
played by the made sound, by **recordings** of the family and by recordings of other families (the **controls**), each on
the same notes, brought to the same level and given the same faint noise floor: the tagger learned from sound tracks, and
digital silence between notes is so strange to it that a plain snare scores nothing (``NOISE_DB``; ``--floor`` changes it). The family score of a clip is the highest score among the family's classes.
``heard``: the made sound reaches half of what the recordings reach and three times the best control. ``partly``: it is
at least ``FLOOR`` and three times the control, but under half the recordings. ``no``: neither. ``cannot tell``: the recordings themselves
do not reach ``FLOOR`` or three times the controls, so the tagger cannot judge this family. ``near`` is a second number:
the likeness (cosine) of the tagger's inner description to the recordings' minus that to the nearest control.

Limits: the scores are heuristic, not probabilities, and the tagger was trained on YouTube sound tracks, not on single
instruments. A high score says the tagger puts the clip with that class, not that a listener would; a low one can be the
tagger's blindness. Never tune a sound to these numbers alone.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from . import sound_registry
from .sound_registry import Event

RATE, TAGGER_RATE = 44100, 32000
LEVEL_DB = -20.0                      # RMS the tagger hears every clip at
NOISE_DB = -50.0                      # a seeded noise floor under every clip, relative to that
WINDOW_S = 10.0                       # the tagger takes 1 to 10 seconds
FLOOR, OVER, SHARE = 0.05, 3.0, 0.5   # see the method above


@dataclass(frozen=True)
class Family:
    classes: tuple                    # AudioSet display names that count as this family
    recorded: tuple                   # recorded sounds of the family: the yardstick
    controls: tuple                   # recorded sounds that are not


FLUTE, ORGAN, PIANO, NYLON, STRINGS, MARIMBA = "wind.flute", "organ.pipe", "piano.grand", "guitar.nylon", "strings.section", "mallet.marimba"
_NOT_DRUMS = (FLUTE, ORGAN, STRINGS)
_PLUCKED = ("Plucked string instrument", "Guitar", "Acoustic guitar", "Mandolin", "Banjo", "Sitar", "Zither", "Harp")
_BELLS = ("Mallet percussion", "Marimba, xylophone", "Glockenspiel", "Vibraphone", "Bell", "Tubular bells")

FAMILIES = {
    "kick": Family(("Bass drum", "Drum", "Drum kit", "Drum machine", "Percussion"), ("hit.kick_house", "hit.kick_deep", "hit.kick_808"), _NOT_DRUMS),
    "snare": Family(("Snare drum", "Drum", "Drum kit", "Drum machine", "Percussion"), ("hit.snare_club", "hit.snare_acoustic"), _NOT_DRUMS),
    "clap": Family(("Clapping", "Drum machine", "Percussion", "Drum"), ("hit.clap_house", "hit.clap_group"), _NOT_DRUMS),
    "hat": Family(("Hi-hat", "Cymbal", "Percussion", "Drum kit"), ("hit.hat_tight", "hit.hat_real"), _NOT_DRUMS),
    "ride": Family(("Cymbal", "Hi-hat", "Percussion", "Drum kit"), ("hit.ride", "hit.ride_bell"), _NOT_DRUMS),
    "shaker": Family(("Rattle (instrument)", "Maraca", "Percussion", "Tambourine"), ("hit.shaker_soft", "hit.cabasa"), _NOT_DRUMS),
    "percussion": Family(("Percussion", "Drum", "Wood block", "Tambourine", "Tabla"), ("hit.darbuka_dum", "hit.conga", "hit.bongo_high"), _NOT_DRUMS),
    "bass": Family(("Bass guitar", "Double bass"), ("bass.finger", "bass.upright"), (FLUTE, MARIMBA, ORGAN)),
    "plucked": Family(_PLUCKED, (NYLON, "guitar.steel"), (FLUTE, ORGAN, STRINGS)),
    "zither": Family(_PLUCKED, ("zither.tranh", "zither.prime"), (FLUTE, ORGAN, STRINGS)),
    "flute": Family(("Flute", "Wind instrument, woodwind instrument"), (FLUTE,), (PIANO, NYLON, STRINGS)),
    "reed": Family(("Wind instrument, woodwind instrument", "Bagpipes", "Clarinet", "Saxophone"), ("reed.chanter", "reed.oboe"),
                   (PIANO, NYLON, MARIMBA)),
    "organ": Family(("Organ", "Electronic organ", "Hammond organ"), (ORGAN,), (PIANO, NYLON, FLUTE)),
    "piano": Family(("Piano",), (PIANO, "piano.house"), (FLUTE, STRINGS, ORGAN)),
    "epiano": Family(("Electric piano", "Piano"), ("epiano.rhodes", "epiano.wurli"), (FLUTE, STRINGS, ORGAN)),
    "marimba": Family(_BELLS, (MARIMBA,), (FLUTE, STRINGS, ORGAN)),
    "kalimba": Family(_BELLS, ("mallet.kalimba",), (FLUTE, STRINGS, ORGAN)),
    "bell": Family(_BELLS, ("mallet.vibes",), (FLUTE, STRINGS, ORGAN)),
    "brass": Family(("Brass instrument", "Trumpet", "Trombone", "French horn"), ("brass.stabs",), (PIANO, NYLON, MARIMBA)),
    "voice": Family(("Singing", "Choir", "Synthetic singing", "Humming", "Vocal music"), ("choir.ah",), (PIANO, NYLON, ORGAN)),
    "synth": Family(("Synthesizer", "Electronic music"), (), (PIANO, NYLON, FLUTE)),          # no recording of a synth here
}

# made sounds by the start of their name; the first that fits
MADE = {"kick.": "kick", "snare.": "snare", "clap.": "clap", "hat.": "hat", "ride.": "ride", "shaker.": "shaker", "perc.": "percussion",
        "bass.slap": "bass", "bass.": "synth", "synth.pluck_bright": "zither", "synth.pluck_wood": "plucked", "synth.pluck_metal": "plucked", "string.": "plucked", "lead.flute": "flute", "synth.pipe_airy": "flute",
        "synth.reed_loud": "reed", "keys.organ": "organ", "keys.piano": "piano", "keys.epiano": "epiano", "mallet.made_marimba": "marimba",
        "mallet.made_kalimba": "kalimba", "bell.": "bell", "stab.brass": "brass", "lead.vocal": "voice", "lead.": "synth", "pluck.": "synth",
        "pad.": "synth", "stab.": "synth", "chords.": "synth"}


def family_of(name: str) -> str | None:
    return next((family for start, family in MADE.items() if name.startswith(start)), None)


# ---- phrases ---------------------------------------------------------------------------------------------------------------

LINE = ((62, 1), (65, 1), (67, 1), (69, 2), (67, 1), (65, 1), (63.5, 1), (62, 2), (69, 1), (72, 1), (70, 1), (69, 3))          # (pitch, eighths)
SLOW = ((69, 6), (67, 2), (65, 4), (63.5, 2), (62, 6))
CHORDS = ((62, 65, 69), (60, 65, 69), (58, 62, 65), (57, 61, 64))
BASS = ((38, 2), (38, 1), (45, 1), (41, 2), (43, 2), (38, 2), (36, 1), (37, 1), (38, 4))
DRUMS = {"kick": "x...x...x...x...", "snare": "....x.......x...", "clap": "....x.......x...", "hat": "x.x.x.x.x.x.x.x.",
         "ride": "x.x.x.x.x.x.x.x.", "shaker": "xoxoxoxoxoxoxoxo", "percussion": "x..x..x...x.x..."}
EIGHTH = 60 / 124 / 2


def _fit(pitches: list, low: float, high: float) -> int:
    """The whole octaves that bring most of ``pitches`` into ``low`` to ``high``."""
    return max((0, -12, 12, -24, 24), key=lambda by: sum(low <= p + by <= high for p in pitches))


def _line(notes, low, high, hold: float = 0.92) -> list[Event]:
    by = _fit([p for p, _ in notes], low, high)
    out, at = [], 0.0
    for i, (pitch, length) in enumerate(notes):
        out.append(Event(at, length * EIGHTH * hold, pitch + by, 0.85, i))
        at += length * EIGHTH
    return out


def _chords(low, high, beats: float, hits: tuple) -> list[Event]:
    by = _fit([p for c in CHORDS for p in c], low, high)
    out = []
    for bar, chord in enumerate(CHORDS):
        for start, length in hits:
            out += [Event((bar * beats + start) * 2 * EIGHTH, length * 2 * EIGHTH, p + by, 0.85, len(out) + i) for i, p in enumerate(chord)]
    return out


def phrases(family: str, sound) -> list[list[Event]]:
    """The phrases ``sound`` is judged on, as a member of ``family``; recordings and controls of the family play the same."""
    low, high = sound.low, sound.high
    if family in DRUMS:
        hits = [(step, {"x": 0.9, "o": 0.6}[c]) for step, c in enumerate(DRUMS[family] * 2) if c != "."]
        return [[Event(step * EIGHTH / 2, EIGHTH / 2, 0.0, v, i) for i, (step, v) in enumerate(hits)]]
    if family == "bass" or sound.role == "bass":
        return [_line(BASS, low, high)]
    if sound.name.startswith("pad.") or sound.role == "texture":
        return [_chords(low, high, 4, ((0, 4),))]
    if family in ("organ", "piano", "epiano", "brass") or (family == "synth" and sound.role == "chords"):
        return [_chords(low, high, 4, ((0, 1.5), (1.5, 0.5), (2.5, 1.0))), _chords(low, high, 2, ((0, 1.9),))]
    return [_line(LINE, low, high), _line(SLOW, low, high, 1.0)]


# ---- hearing ---------------------------------------------------------------------------------------------------------------

def load_tagger() -> Callable:
    """Cnn14 as ``hear(mono at 32 kHz) -> (scores, embedding)``, with ``.labels``; from ``DJAI_PANNS_DIR``."""
    from .. import tagger          # deferred: torch and 330 MB of weights

    model = tagger.Cnn14Inference(Path(os.environ.get("DJAI_PANNS_DIR", tagger.MODEL_ROOT)))

    def hear(x):
        return model.embed(x)

    hear.labels = [row["display_name"] for row in model.labels]
    return hear


def hear(audio: np.ndarray, rate: int, tag: Callable, floor: float = NOISE_DB) -> tuple[np.ndarray, np.ndarray]:
    """The mean scores and description of ``audio`` (frames,) or (frames, 2), in windows of up to ``WINDOW_S``."""
    x = np.asarray(audio, np.float32)
    x = x if x.ndim == 1 else x.mean(axis=1)
    if rate != TAGGER_RATE:
        g = int(np.gcd(rate, TAGGER_RATE))
        x = resample_poly(x, TAGGER_RATE // g, rate // g).astype(np.float32)
    size = int(WINDOW_S * TAGGER_RATE)
    parts = [x[i:i + size] for i in range(0, max(len(x), 1), size)]
    if len(parts) > 1 and len(parts[-1]) < 3 * TAGGER_RATE:          # a short end says little
        parts = parts[:-1]
    got = []
    for part in parts:
        loud = float(np.sqrt(np.mean(part.astype(np.float64) ** 2))) if len(part) else 0.0
        if loud < 1e-5:
            continue
        part = np.pad(part, (0, max(0, TAGGER_RATE - len(part)))) * np.float32(10 ** (LEVEL_DB / 20) / loud)
        hiss = np.random.default_rng(len(got)).standard_normal(len(part)).astype(np.float32)
        part = np.clip(part + np.float32(10 ** ((LEVEL_DB + floor) / 20)) * hiss, -1.0, 1.0)
        got.append(tag(part))
    if not got:
        raise ValueError("there is nothing to hear: silence")
    return np.mean([s for s, _ in got], axis=0), np.mean([e for _, e in got], axis=0)


def family_score(scores: np.ndarray, labels: list, family: str) -> float:
    return float(max(scores[labels.index(c)] for c in FAMILIES[family].classes if c in labels))


def top(scores: np.ndarray, labels: list, n: int = 4) -> list:
    return [[labels[i], round(float(scores[i]), 3)] for i in np.argsort(scores)[::-1][:n]]


def verdict(made: float, recorded: float | None, control: float) -> str:
    if recorded is None:          # no recording of the family: only the controls to go by
        return "heard" if made >= max(FLOOR, OVER * control) else "no"
    if recorded < max(FLOOR, OVER * control):
        return "cannot tell"
    if made >= max(SHARE * recorded, OVER * control):
        return "heard"
    return "partly" if made >= max(FLOOR, OVER * control) else "no"


def _cos(a: np.ndarray, b: np.ndarray) -> float:
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def _play(sound, events) -> np.ndarray:
    return sound.make(events, RATE, sound.values())


def judge(names: list[str], tag: Callable, play: Callable = _play, floor: float = NOISE_DB) -> dict:
    """``{name: {family, verdict, score, recorded, control, near, top, recorded_by, controls_by}}`` for made sounds."""
    known, heard = sound_registry.sounds(), {}

    def of(name: str, phrase: list, key: tuple):          # recordings play each phrase once
        if key not in heard:
            heard[key] = hear(play(known[name], phrase), RATE, tag, floor)
        return heard[key]

    out = {}
    for name in names:
        family, sound = family_of(name), known[name]
        if family is None:
            continue
        spec, mine = FAMILIES[family], phrases(family_of(name), sound)
        got = [hear(play(sound, p), RATE, tag, floor) for p in mine]

        def others(group):
            table = {}
            for other in group:
                if other in known and known[other].ready():
                    clips = [of(other, p, (other, tuple((e.start, e.pitch, e.length) for e in p))) for p in mine]
                    table[other] = clips
            return table

        real, wrong = others(spec.recorded), others(spec.controls)
        if not wrong or (spec.recorded and not real):
            out[name] = {"family": family, "verdict": "not measured: the recordings are not here (packs fetch)"}
            continue
        mean = lambda clips: float(np.mean([family_score(s, tag.labels, family) for s, _ in clips]))
        made, control = mean(got), max(mean(c) for c in wrong.values())
        recorded = float(np.mean([mean(c) for c in real.values()])) if real else None
        near = None
        if real:
            me = np.mean([e for _, e in got], axis=0)
            like = lambda clips: _cos(me, np.mean([e for _, e in clips], axis=0))
            near = round(float(np.mean([like(c) for c in real.values()]) - max(like(c) for c in wrong.values())), 3)
        out[name] = {"family": family, "verdict": verdict(made, recorded, control), "score": round(made, 3),
                     "recorded": None if recorded is None else round(recorded, 3), "control": round(control, 3), "near": near,
                     "top": top(np.mean([s for s, _ in got], axis=0), tag.labels),
                     "recorded_by": {k: round(mean(c), 3) for k, c in real.items()}, "controls_by": {k: round(mean(c), 3) for k, c in wrong.items()}}
    return out


# ---- a whole remix -----------------------------------------------------------------------------------------------------------

STYLE_CLASSES = ("Music", "Dance music", "Electronic music", "Electronic dance music", "House music", "Techno", "Trance music",
                 "Hip hop music", "Pop music", "Middle Eastern music", "Singing")


def sections_of(score: dict) -> list[tuple[str, float, float]]:
    """``(name, from seconds, to seconds)`` of a remix score's sections."""
    beat = 60.0 / float(score["bpm"])
    return [(s.get("name") or s.get("kind", "?"), (s["from"] - 1) * 4 * beat, (s["to"] - 1) * 4 * beat) for s in score["sections"]]


def remix_tags(audio: np.ndarray, rate: int, tag: Callable, sections: list | None = None) -> dict:
    """The style classes and the top labels, over the whole and by section (``sections``: ``sections_of``)."""
    def read(x):
        scores, _ = hear(x, rate, tag)
        return {"style": {c: round(float(scores[tag.labels.index(c)]), 3) for c in STYLE_CLASSES if c in tag.labels}, "top": top(scores, tag.labels, 6)}

    out = {"whole": read(audio), "sections": []}
    for name, a, b in sections or []:
        piece = audio[int(a * rate):int(b * rate)]
        if len(piece) >= rate and np.abs(piece).max() > 1e-4:
            out["sections"].append({"name": name, "from": round(a, 1), "to": round(b, 1), **read(piece)})
    return out


def _read(path: str) -> tuple[np.ndarray, int]:
    from ..audio_io import load

    return load(path, RATE), RATE


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.likeness", description="what the audio tagger hears")
    sub = ap.add_subparsers(dest="do", required=True)
    s = sub.add_parser("sounds")
    s.add_argument("name", nargs="*")
    s.add_argument("--json")
    s.add_argument("--floor", type=float, default=NOISE_DB, help="noise floor under every clip, dB")
    r = sub.add_parser("remix")
    r.add_argument("mix")
    r.add_argument("--score")
    r.add_argument("--against")
    a = ap.parse_args(argv)
    tag = load_tagger()
    if a.do == "sounds":
        known = sound_registry.sounds()
        names = a.name or [n for n, x in sorted(known.items()) if x.licence == "own synth" and family_of(n)]
        got = judge(names, tag, floor=a.floor)
        if a.json:
            Path(a.json).write_text(json.dumps(got, indent=1), encoding="utf-8")
        for name, g in got.items():
            if "score" in g:
                recorded = "-" if g["recorded"] is None else f"{g['recorded']:.3f}"
                sys.stdout.write(f"{name:22s} {g['family']:10s} {g['verdict']:11s} made {g['score']:.3f}  recorded {recorded:>5s}  "
                                 f"control {g['control']:.3f}  top: {', '.join(f'{k} {v:.2f}' for k, v in g['top'][:3])}\n")
            else:
                sys.stdout.write(f"{name:22s} {g['family']:10s} {g['verdict']}\n")
        return 0
    score = json.loads(Path(a.score).read_text(encoding="utf-8")) if a.score else None
    said = {"remix": remix_tags(*_read(a.mix), tag, sections_of(score) if score else None)}
    if a.against:
        said["original"] = remix_tags(*_read(a.against), tag)
    sys.stdout.write(json.dumps(said, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
