"""The DJ agent names a song's parts, from one sheet and a brief of rules in words (DJAI-569).

Off unless ``DJAI_LYRICS_DJ_NAMES=on`` and ``DJAI_DJ_MODEL`` names his pinned model (DJAI-542). Switched on, the
sheet, with the first words of every sung line, goes to that model through ``dj_doors`` (command line client or API;
no tool, no file, no web): one call a song. Borders stay the reader's. Songs sung in Arabic keep the classifier's names, and so does
every song when he does not answer or answers out of form. His "sure" counts only where the classifier gives the same
name; how often each is right: docs/lyrics/MEASURED.md.

The sheet and the answer hold lyric text: neither is logged or kept.
"""
from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from . import dj_doors
from .naming import KINDS, Heard
from .parts import BEATS, Grid, Line, Part

log = logging.getLogger("djai.lean.structure.dj_names")

SWITCH, MODEL = "DJAI_LYRICS_DJ_NAMES", "DJAI_DJ_MODEL"
CHROMA_RATE, HOP = 22050, 512
FIRST_WORDS = 8
AS_PARTS = {"pre_chorus": "prechorus", "post_chorus": "postchorus", "build": "other", "drop": "other",
            "breakdown": "other"}                      # the reader's names for his
BRIEF = """You name the parts of a song from a sheet. Judge only from the sheet and what you know about song form in general.
The sheet lists parts in order with their bars. Borders were found by a machine and may be wrong.
Names allowed: intro, verse, pre_chorus, chorus, post_chorus, bridge, build, drop, breakdown, instrumental, outro.
Rules:
- A chorus comes back with the same words (and tune); it usually carries the song's main line and is loud and full.
- A verse keeps a tune that returns but has new words each time.
- A pre_chorus is the short part that leads into the chorus each time; it may repeat its words.
- A post_chorus is a short tag or hook straight after a chorus.
- A bridge has new words and a new tune, once, late in the song.
- intro is before the singing part of the song starts, outro after it ends; either may contain some voice.
- instrumental, build, drop, breakdown: little or no singing. build rises into a drop or chorus; drop is the full-band
  peak of a dance track; breakdown is a quiet stretch with drums and bass mostly out.
Answer with JSON only: {"parts":[{"no":1,"name":"...","certainty":"sure|likely|unsure","reason":"a few words"}],
"borders_wrong":[{"after_part":1,"bar":12,"reason":"..."}]}. One entry for every part, in order. A reason may quote words that are in the sheet (in double quotes), never words from anywhere else."""
# Added for songs sung in Arabic (28 Dec 2026). Written from his errors on 5 songs, so those cannot prove them.
ARABIC = """
More rules for this song:
- A song may open with its refrain, right after the intro, quiet and without drums: what returns later with the same
  words is the chorus wherever it stands, also first.
- A block that returns with the same words and tune is the chorus. Call it pre_chorus or post_chorus only when another,
  different repeated block comes right after or before it each time.
- Singing that runs on to the end after the last full chorus, falling in level or over changed music, is the outro."""

Ask = Callable[[str, str], str]


@dataclass(frozen=True)
class Sound:
    """The stems the sheet reads, at ``rate``. ``drums`` may keep its channels, the harmony is mono."""

    drums: np.ndarray
    harmony: np.ndarray                                  # bass and the melody, for the tune
    rate: int


def _beat_profiles(chroma: np.ndarray, grid: Grid, part: Part) -> np.ndarray:
    """One centred unit 12-note profile for every beat of the part."""
    step, out = HOP / CHROMA_RATE, []
    for k in range(part.start_bar * BEATS, part.end_bar * BEATS):
        a, b = (int(max(0.0, grid.at(n // BEATS) + (n % BEATS) * grid.bar_s / BEATS) / step) for n in (k, k + 1))
        v = chroma[:, a:b].mean(axis=1) if b > a and a < chroma.shape[1] else np.zeros(12)
        v = v - v.mean()
        out.append(v / (np.linalg.norm(v) + 1e-9))
    return np.array(out)


def _alike(p: np.ndarray, q: np.ndarray) -> float:
    """The best mean likeness of two beat runs, the shorter slid over the longer in whole bars."""
    if len(p) > len(q):
        p, q = q, p
    if not len(p):
        return 0.0
    return max(float((p * q[i:i + len(p)]).sum(axis=1).mean()) for i in range(0, len(q) - len(p) + 1, BEATS))


def sheet(parts: Sequence[Part], heard: Sequence[Heard], lines: Sequence[Line], grid: Grid, sound: Sound) -> str:
    """What he reads: every part with its bars, level, drums, voice, the parts like it and its lines' first words."""
    import librosa      # deferred: slow to import

    harmony = sound.harmony if sound.rate == CHROMA_RATE else librosa.resample(
        sound.harmony, orig_sr=sound.rate, target_sr=CHROMA_RATE)
    chroma = librosa.feature.chroma_cqt(y=harmony, sr=CHROMA_RATE, hop_length=HOP)
    runs = [_beat_profiles(chroma, grid, p) for p in parts]

    def loudness(a: int) -> float:
        piece = np.asarray(sound.drums[max(0, int(grid.at(a) * sound.rate)):max(0, int(grid.at(a + 1) * sound.rate))],
                           np.float64)
        return float(10 * np.log10(np.mean(piece ** 2) + 1e-12)) if len(piece) else -120.0

    drums = np.array([np.mean([loudness(k) for k in range(p.start_bar, min(p.end_bar, grid.bars))] or [-90.0])
                      for p in parts])
    levels = np.array([h.level_db for h in heard])
    rows = [f"SONG of {grid.bars} bars, {240.0 / grid.bar_s:.0f} BPM. {len(parts)} parts."]
    for n, (part, mine) in enumerate(zip(parts, heard)):
        same = []
        for m in range(len(parts)):
            if m == n:
                continue
            words = len(set(mine.keys) & set(heard[m].keys)) / max(1, len(set(mine.keys)))
            tune = _alike(runs[n], runs[m])
            if words >= 0.2 or tune >= 0.6:
                same.append(f"part {m + 1} (words {words * 100:.0f}%, music {tune * 100:.0f}%)")
        rows.append(f"PART {n + 1}: bars {part.start_bar + 1}-{part.end_bar}; level {levels[n] - levels.max():+.0f} dB "
                    f"from the loudest; drums {'in' if drums[n] > drums.max() - 12 else 'out'}; voice share "
                    f"{mine.voice:.2f}; alike: {', '.join(same) or 'none'}")
        for line in lines:
            if grid.at(part.start_bar) <= line.start_s + 0.3 < grid.at(part.end_bar):
                stanza = f" [stanza {line.stanza}]" if line.stanza is not None else ""
                rows.append(f"    {' '.join(line.key.split()[:FIRST_WORDS])}{stanza}")
    return "\n".join(rows)


def parse(answer: str, count: int) -> list[tuple[str, str]] | None:
    """``(name, certainty)`` for each of ``count`` parts, or None when the answer is out of form."""
    try:
        rows = json.loads(answer[answer.index("{"):answer.rindex("}") + 1])["parts"]
        if [r["no"] for r in rows] != list(range(1, count + 1)):
            return None
        out = [(r["name"], r["certainty"]) for r in rows]
    except (ValueError, KeyError, TypeError):
        return None
    if any(name not in KINDS or how not in ("sure", "likely", "unsure") for name, how in out):
        return None
    return out


def merged(spoken: Sequence[Part], classed: Sequence[Part], said: Sequence[tuple[str, str]]) -> list[Part]:
    """His names on the classifier's parts. ``spoken``: the same parts before naming, their certainty that of the
    words; a part is not "sure" over unconfirmed words."""
    out = []
    for words, part, (name, how) in zip(spoken, classed, said):
        label = AS_PARTS.get(name, name)
        if how == "sure" and not (label == part.label and (not words.lines or words.certainty == "sure")):
            how = "likely"
        out.append(replace(part, label=label, certainty=how, why=(*words.why, "named by the DJ")))
    return out


class Namer:
    def __init__(self, sound: Sound, ask: Ask):
        self.sound, self.ask = sound, ask

    @property
    def cost(self) -> dict | None:
        """What the calls so far cost, summed; None when the way in does not say."""
        spent = getattr(self.ask, "spent", None)
        if not spent:
            return None
        total = {k: sum(x[k] for x in spent) for k in ("tokens_in", "tokens_out", "usd")}
        return {"calls": len(spent), **total, "usd": round(total["usd"], 4)}

    def __call__(self, spoken: Sequence[Part], classed: list[Part], lines: Sequence[Line], grid: Grid,
                 heard: Sequence[Heard], *, arabic: bool = False) -> tuple[list[Part], bool]:
        """``(parts, he named them)``; the classifier's stand on any failure."""
        try:
            said = parse(self.ask(BRIEF + ARABIC if arabic else BRIEF,
                                  sheet(classed, heard, lines, grid, self.sound)), len(classed))
        except Exception as exc:  # noqa: BLE001 - a song is prepared with or without him
            log.warning("the DJ did not name the parts (%s)", type(exc).__name__)      # no message: it could quote words
            return classed, False
        if said is None:
            log.warning("the DJ's answer was out of form")
            return classed, False
        return merged(spoken, classed, said), True


def from_env(stems: Mapping[str, np.ndarray], rate: int, ask: Ask | None = None) -> Namer | None:
    """The step, when switched on and able to run. ``stems``: ``drums``, mono ``bass`` and mono ``other``."""
    if os.environ.get(SWITCH, "").strip().lower() != "on":
        return None
    if not {"drums", "bass", "other"} <= set(stems):
        return None
    if ask is None:
        model = os.environ.get(MODEL, "").strip()
        if not model:
            log.warning("%s is on and %s is not set: the classifier names the parts", SWITCH, MODEL)
            return None
        ask = dj_doors.door(model)
        if ask is None:
            return None
    return Namer(Sound(stems["drums"], stems["bass"] + stems["other"], rate), ask)


def of_folder(folder: Path, rate: int = 44100) -> Namer | None:
    """``from_env`` over a song folder's stems."""
    names = ("drums", "bass", "other")
    if os.environ.get(SWITCH, "").strip().lower() != "on" or not all((folder / f"{n}.npy").is_file() for n in names):
        return None
    scale = float(json.loads((folder / "song.json").read_text(encoding="utf-8")).get("scale", 1.0))
    stems = {n: np.asarray(np.load(folder / f"{n}.npy", mmap_mode="r"), np.float32) * scale for n in names}
    return from_env({n: x if n == "drums" else x.mean(axis=1) for n, x in stems.items()}, rate)
