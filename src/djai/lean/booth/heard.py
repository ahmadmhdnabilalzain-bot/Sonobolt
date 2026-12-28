"""What the DJ would hear of a song and the sheet's one number a bar does not say (DJ wishes 11, 12, 13, 15): where kick
and snare fall in sixteenths, the metre and a rhythm's name, an energy estimate and the notes of the sung tune. Measured
once per song and kept beside it in ``heard.json``.

    python -m djai.lean.booth.heard SONG_FOLDER

What is not supported by the measurement says "not known". The metre is read on the song's own beat grid: a triplet
feel within the beat, or drums that repeat every 3 or 9 beats. A rhythm is named only where kick and snare sit on that
name's sixteenths in half the drum bars or more; names that share their drums (Gulf, dembow, Afrobeats) are not told apart,
and dabke has no kick and snare pattern here. Energy is ``lean.energy``'s estimate from drums, bass, voice and timbre,
fitted on 27 songs: not loudness alone, and not a fact. The tune is a pitch tracker's reading of the voice part.

On eight real songs' separated parts (28 December 2026, not checked by ear): one rhythm was named, the snare reading picks
up other drums on several, most sung notes came out "fair" or "unsure", and it took 10 to 24 seconds a song.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np

from . import song as deck_song
from .song import BEATS

VERSION = 1
NAME = "heard.json"
STEPS = 16
PHRASE = 8
NOTES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
# name: (kick sixteenths, snare sixteenths); one hit more than these in a bar is allowed, one fewer is not
RHYTHMS = {"maqsum": ({0, 8}, {2, 6, 12}), "saidi": ({0, 6, 8}, {2, 12}), "baladi": ({0, 2, 8}, {6, 12}),
           "four on the floor": ({0, 4, 8, 12}, set()), "3-3-2 low drum (Gulf, dembow, Afrobeats share it)": ({0, 3, 6, 8, 11, 14}, set())}
NAMED_SHARE = 0.5
WEAK = 0.3              # an energy estimate under this confidence is said to be weak
REPEATS = 0.15          # how much more the drums must repeat at 3 or 9 beats than at 4


def _hits(song) -> dict[str, np.ndarray]:
    """Frames of every kick and snare in the drum part."""
    from .. import beat_layer
    from . import check

    drums = np.asarray(song.audio["drums"], np.float32).mean(axis=1) * song.scale
    if not np.abs(drums).max() > 0.01:
        return {"kick": np.zeros(0), "snare": np.zeros(0)}
    return {"kick": np.asarray(check._kicks(drums, song.rate), float),
            "snare": np.asarray(beat_layer._Drums(drums, song.rate).onsets("snare")[0], float)}


def _beats_of(song, frames: np.ndarray) -> np.ndarray:
    return (frames - song.beat0) / (song.at(2) - song.at(1)) * BEATS


def bar_steps(song, hits: dict[str, np.ndarray]) -> dict[str, list[list[int]]]:
    """``{"kick"|"snare": [sorted sixteenths of each bar]}``."""
    out = {}
    for role, frames in hits.items():
        bars = [set() for _ in range(song.bars)]
        for place in np.round(_beats_of(song, frames) * 4).astype(int):
            if 0 <= place < song.bars * STEPS:
                bars[place // STEPS].add(int(place % STEPS))
        out[role] = [sorted(b) for b in bars]
    return out


def metre(song, hits: dict[str, np.ndarray]) -> str | None:
    """``"4/4"``, ``"6/8 or triplets"``, ``"three"``, ``"nine"``, or None where the drums do not say."""
    beats = np.concatenate([_beats_of(song, f) for f in hits.values()])
    total = song.bars * BEATS
    beats = beats[(beats >= -0.1) & (beats < total - 0.1)]
    if len(beats) < 16:
        return None
    part = beats % 1
    triplet = float(np.mean(np.minimum(np.abs(part - 1 / 3), np.abs(part - 2 / 3)) < 0.06))
    straight = float(np.mean(np.minimum.reduce([np.abs(part - x) for x in (0.25, 0.5, 0.75)]) < 0.06))
    if triplet >= 0.2 and triplet >= 2 * straight:
        return "6/8 or triplets"
    shape = np.zeros((total, 8))                        # which quarters of each beat have a kick, and a snare
    for k, frames in enumerate(hits.values()):
        for place in np.round(_beats_of(song, frames) * 4).astype(int):
            if 0 <= place < total * 4:
                shape[place // 4, k * 4 + place % 4] = 1
    norm = np.linalg.norm(shape, axis=1)

    def repeats(lag: int) -> float:
        a, b = shape[:-lag], shape[lag:]
        both = (norm[:-lag] > 0) | (norm[lag:] > 0)
        if both.sum() < 8:
            return 0.0
        return float(np.mean((a[both] * b[both]).sum(1) / np.maximum(norm[:-lag][both] * norm[lag:][both], 1e-9)))

    three, four, eight, nine = (repeats(n) for n in (3, 4, 8, 9))
    if three > max(four, eight) + REPEATS and three > 0.6:
        return "three"
    if nine > max(four, eight) + REPEATS and nine > 0.6:
        return "nine"
    return "4/4" if max(four, eight) > 0.6 else None


def rhythm(steps: dict[str, list[list[int]]]) -> tuple[str, float] | None:
    """``(name, share of the drum bars)`` where one named pattern holds half of them, else None."""
    bars = [(set(k), set(s)) for k, s in zip(steps["kick"], steps["snare"]) if k or s]
    if len(bars) < 4:
        return None
    found = {}
    for name, (kick, snare) in RHYTHMS.items():
        fits = [k >= kick and len(k - kick) <= 1 and s >= snare and (not snare or len(s - snare) <= 1) for k, s in bars]
        found[name] = float(np.mean(fits))
    name = max(found, key=found.get)
    return (name, round(found[name], 2)) if found[name] >= NAMED_SHARE else None


def sung_phrase(song) -> int | None:
    """The first bar (from 1) of the eight bars in which the voice sounds most; None where it never does."""
    voice = np.abs(np.asarray(song.audio["vocals"][::64], np.float32)).mean(axis=1) * song.scale
    if not len(voice) or voice.max() <= 0.02:
        return None
    step = (song.at(2) - song.at(1)) / 64
    loud = [np.mean(voice[int(song.at(b + 1) / 64):int(song.at(b + 1) / 64 + PHRASE * step)] > 0.02)
            for b in range(0, max(song.bars - PHRASE + 1, 1), PHRASE)]
    best = int(np.argmax(loud))
    return best * PHRASE + 1 if loud[best] > 0.05 else None


def tune(song, first: int, bars: int = PHRASE) -> list[dict]:
    """The sung notes from bar ``first``: ``{"bar", "beat", "note", "beats", "sure"}``, bar and beat from 1."""
    import librosa

    beat = 60.0 / song.bpm * song.rate
    a, b = int(song.at(first)), int(song.at(min(first + bars, song.bars + 1)))
    x = song.read("vocals", a, b).mean(axis=1)
    rate, hop = 22050, 256
    y = librosa.resample(x, orig_sr=song.rate, target_sr=rate, res_type="soxr_mq")
    f0, voiced, prob = librosa.pyin(y, fmin=65.0, fmax=1050.0, sr=rate, hop_length=hop)
    midi = np.where(voiced, np.round(69 + 12 * np.log2(np.where(voiced, f0, 440.0) / 440.0)), -1).astype(int)
    loud = librosa.feature.rms(y=y, hop_length=hop)[0][:len(midi)]
    midi[loud < max(0.1 * loud.max(), 0.005)] = -1
    out, start = [], 0
    for k in range(1, len(midi) + 1):
        if k < len(midi) and midi[k] == midi[start]:
            continue
        length = (k - start) * hop / rate * song.rate / beat
        if midi[start] >= 0 and length >= 0.2:
            at = start * hop / rate * song.rate / beat
            sure = float(np.mean(prob[start:k]))
            out.append({"bar": first + int(at // BEATS), "beat": round(at % BEATS + 1, 2),
                        "note": f"{NOTES[midi[start] % 12]}{midi[start] // 12 - 1}", "beats": round(length, 2),
                        "sure": "sure" if sure >= 0.6 else "fair" if sure >= 0.3 else "unsure"})
        start = k
    return out


def energy(song) -> dict | None:
    from .. import energy as estimate

    stems = {name: np.asarray(song.audio[name], np.float32) * song.scale for name in ("drums", "bass", "vocals", "other")}
    found = estimate.estimate(np.asarray(song.audio["mix"], np.float32) * song.scale, stems, song.rate, song.bpm)
    return {"energy": found["energy"], "confidence": found["confidence"]}


def measure(folder: str | Path) -> dict:
    """All of it, from the audio. A part that cannot be measured is None and is logged."""
    song = deck_song.load(folder)
    hits = _hits(song)
    steps = bar_steps(song, hits)
    first = sung_phrase(song)
    out = {"steps": steps, "metre": metre(song, hits), "rhythm": rhythm(steps), "energy": None, "tune": []}
    for key, find in (("energy", lambda: energy(song)), ("tune", lambda: tune(song, first) if first else [])):
        try:
            out[key] = find()
        except (ValueError, FloatingPointError) as exc:          # too short or too quiet to say anything
            logging.getLogger(__name__).warning("%s of %s not measured: %s", key, Path(folder).name, exc)
    return out


def heard(folder: str | Path) -> dict:
    """``measure``, kept in the folder and done again only when the audio or the grid has changed."""
    folder = Path(folder)
    stamp = [VERSION, *((folder / n).stat().st_mtime_ns for n in ("mix.npy", "song.json"))]
    try:
        kept = json.loads((folder / NAME).read_text(encoding="utf-8"))
        if kept["stamp"] == stamp:
            return kept
    except (OSError, ValueError, KeyError):
        pass
    out = {"stamp": stamp, **measure(folder)}
    try:
        (folder / NAME).write_text(json.dumps(out), encoding="utf-8")
    except OSError:          # a folder that cannot be written is measured again next time
        pass
    return out


def _sixteenths(bars: list[list[int]]) -> str:
    """The pattern most of ``bars`` have: ``x`` on a sixteenth hit in half of the bars that have drums or more."""
    played = [b for b in bars if b]
    if not played:
        return "." * STEPS
    return "".join("x" if sum(k in b for b in played) * 2 >= len(played) else "." for k in range(STEPS))


def text(folder: str | Path) -> str:
    """What the DJ reads about one song: metre, rhythm, kick and snare for each section, and the sung notes."""
    folder = Path(folder)
    found = heard(folder)
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    named = found.get("rhythm")
    out = [f"SONG {record['no']} | metre {found.get('metre') or 'not known'} | rhythm "
           + (f"{named[0]} ({named[1]:.0%} of the drum bars)" if named else "not known")]
    bars = int(record["bars"])
    spans = [(s["label"], int(s["start_bar"]), int(s["end_bar"])) for s in record.get("sections") or []] or \
            [("bars", a, min(a + PHRASE, bars)) for a in range(0, bars, PHRASE)]
    steps = found["steps"]
    out.append("  kick and snare in sixteenths of a bar (x = in half the section's drum bars or more; a detector, the snare often catches other drums):")
    out += [f"    {label} {a + 1}-{z}: kick {_sixteenths(steps['kick'][a:z])}  snare {_sixteenths(steps['snare'][a:z])}"
            for label, a, z in spans if any(steps["kick"][a:z]) or any(steps["snare"][a:z])]
    if len(out) == 2:
        out[1] = "  kick and snare: no drum hits found"
    if found.get("tune"):
        out.append("  the tune as sung, bar.beat note (beats), ? = less sure (a pitch tracker's reading, check by ear):")
        out.append("    " + ", ".join(f"{n['bar']}.{n['beat']:g} {n['note']} ({n['beats']:g}){'' if n['sure'] == 'sure' else '?'}"
                                      for n in found["tune"]))
    return "\n".join(out)


def facts(noted: dict, found: dict) -> list[str]:
    """The song list's words about singer, year, style, energy, metre and rhythm, each as tagged, noted, measured or unknown."""
    out = [f"{label} {noted[key]} (tagged)" if noted.get(key) else f"{label} unknown"
           for key, label in (("artist", "singer"), ("year", "year"), ("genre", "style"))]
    if noted.get("energy"):
        out.append(f"energy {noted['energy']}/10 (noted)")
    elif found.get("energy"):
        weak = ", weak" if found["energy"]["confidence"] < WEAK else ""
        out.append(f"energy {found['energy']['energy']:.2f} of 1 (measured{weak})")
    else:
        out.append("energy unknown")
    out.append(f"metre {found['metre']} (measured)" if found.get("metre") else "metre not known")
    out.append(f"rhythm {found['rhythm'][0]} (measured)" if found.get("rhythm") else "rhythm not known")
    return out


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.heard")
    ap.add_argument("folder")
    sys.stdout.write(text(ap.parse_args(argv).folder) + "\n")


if __name__ == "__main__":
    main()
