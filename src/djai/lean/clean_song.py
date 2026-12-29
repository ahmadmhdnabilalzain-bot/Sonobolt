"""A song as it may be played in a clean mix, made from its separated parts (DJAI-660: a clean order is never sent with a word nobody vouches for).

``plan`` decides by the words, line by line: a sung line sings when it comes from published words that were matched to this recording, its place is sure, and it holds no word
of the explicit list. Everywhere else the song plays without its voice: a marked line as a whole, a line that is not sure, and whatever is sung outside every line. A song whose
sure lines cover less than ``KNOWN_SHARE`` of its singing plays without its voice throughout, and one that is mainly in Arabic sings by the owner's policy (``analysis.explicit``).

``render`` plays the recording itself where nothing is taken out, and the sum of the other parts where the voice is.

Limits: the explicit list is English and provisional (``analysis.explicit.LIMITS``); a word it does not know is not marked. The place of a line is an estimate; ``PAD_S`` is added on both sides
of what is taken out. What of a voice the splitter left in the other parts stays. Nobody has listened to a song made this way.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .analysis import explicit
from .song_repair import sung

AS_IT_IS, IN_PLACES, NO_VOICE = "as it is", "in places without its voice", "without its voice"
KNOWN_SHARE = 0.6                  # of the singing: under this the words of the song are not known well enough
PAD_S, FADE_S = 0.12, 0.03
GAP_S = 0.5                        # singing outside every line for less than this is the end or the breath of one


@dataclass(frozen=True)
class Plan:
    kind: str
    sings: tuple[tuple[float, float], ...]        # seconds in which the voice is heard, when it is not heard throughout
    marked: int                                   # sung lines that hold a word of the list
    known: float                                  # share of the singing that lies in sure lines
    why: str                                      # no word of the song


def _words(line: dict) -> list[dict]:
    if line.get("words"):
        return [{"id": k, "text": str(w.get("word") or w.get("text") or w.get("w") or ""), "start_s": float(w["start_s"]), "end_s": float(w["end_s"])} for k, w in enumerate(line["words"])]
    parts = str(line.get("text") or "").split()
    step = (float(line["end_s"]) - float(line["start_s"])) / max(len(parts), 1)       # only the order counts for the list
    return [{"id": k, "text": t, "start_s": float(line["start_s"]) + k * step, "end_s": float(line["start_s"]) + (k + 1) * step} for k, t in enumerate(parts)]


def _joined(spans: list[tuple[float, float]], gap: float = 0.0) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted(spans):
        if out and a - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def plan(lines: list[dict] | None, vocals: np.ndarray, rate: int, heard: tuple[str, ...] = ()) -> Plan:
    """``lines``: ``[{start_s, end_s, certainty, text, from}]`` of ``structure``, None without a matched published text. ``vocals``: the voice part of the recording.
    ``heard``: the words a speech model heard, only to tell the language of a song without a matched text."""
    voice = sung(vocals, rate)
    if not voice.any():
        return Plan(AS_IT_IS, (), 0, 1.0, "nobody sings in it")
    spoken = [w for line in lines or [] for w in _words(line)] or [{"id": k, "text": t} for k, t in enumerate(heard)]
    if explicit.is_arabic_song(spoken):
        return Plan(AS_IT_IS, (), 0, 1.0, "mainly in Arabic: sung as it is, by the owner's policy")
    if not lines:
        return Plan(NO_VOICE, (), 0, 0.0, "no published words were matched to this recording")
    sure = [x for x in lines if x.get("certainty") == "sure" and x.get("from", "reference") == "reference"]
    marked = [x for x in lines if explicit.find(_words(x))]
    t = (np.arange(len(voice)) + 0.5) / 100
    inside = np.zeros(len(voice), bool)
    for x in sure:
        inside |= (t >= float(x["start_s"]) - PAD_S) & (t <= float(x["end_s"]) + GAP_S)
    known = float((voice & inside).sum() / voice.sum())
    if known < KNOWN_SHARE:
        return Plan(NO_VOICE, (), len(marked), round(known, 3), "too little of its singing is known for sure")
    out = [(float(x["start_s"]) - PAD_S, float(x["end_s"]) + GAP_S) for x in marked]                     # a held last word goes with its line
    loose = np.flatnonzero(np.diff(np.concatenate(([0], (voice & ~inside).astype(int), [0]))))
    out += [(a / 100 - PAD_S, b / 100 + PAD_S) for a, b in zip(loose[::2], loose[1::2])]
    out = _joined(out)
    if not out:
        return Plan(AS_IT_IS, (), 0, round(known, 3), "every sung line is known, and none holds a marked word")
    sings, at = [], 0.0
    for a, b in out:
        if a > at:
            sings.append((round(at, 3), round(a, 3)))
        at = max(at, b)
    if at < len(vocals) / rate:
        sings.append((round(at, 3), round(len(vocals) / rate, 3)))
    return Plan(IN_PLACES, tuple(sings), len(marked), round(known, 3), "marked and doubtful lines play without the voice")


def gate(made: Plan, frames: int, rate: int) -> np.ndarray:
    """How much of the voice is heard, per frame: 0 or 1 with short fades that lie inside what is sung, so that a taken-out span is out from its first sample."""
    if made.kind != IN_PLACES:
        return np.full(frames, 1.0 if made.kind == AS_IT_IS else 0.0, np.float32)
    fade = max(1, int(FADE_S * rate))
    out = np.zeros(frames, np.float32)
    for a, b in made.sings:
        i, j = max(0, int(a * rate)), min(frames, int(b * rate))
        if j - i <= 2 * fade:
            continue
        out[i:j] = 1.0
        if i > 0:
            out[i:i + fade] = np.linspace(0, 1, fade)
        if j < frames:
            out[j - fade:j] = np.linspace(1, 0, fade)
    return out


def render(mix: np.ndarray, others: np.ndarray, made: Plan, rate: int) -> np.ndarray:
    """``mix``: the recording; ``others``: its parts without the voice, the same length."""
    if made.kind == AS_IT_IS:
        return mix
    heard = gate(made, len(mix), rate)[:, None]
    return (mix * heard + others * (1 - heard)).astype(np.float32)
