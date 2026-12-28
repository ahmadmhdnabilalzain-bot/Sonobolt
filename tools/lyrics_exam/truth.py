"""What is in a song and in an edition of it: words and sections, from human word times (DJAI-569).

A stanza of the written lyrics is a section. One that comes back (tokens alike by ``SAME``) is a chorus, another of four
lines or more a verse, the rest ``other``; before the first word is the intro, after the last the outro, and a silence of
``BREAK_S`` between stanzas a break. A border sits on the downbeat nearest the stanza's first word.

Limits: the word times are the dataset's; the section names are this rule's reading of the written lyrics, not a
listener's, and the downbeats are a tracker's. An edition only moves, repeats or drops stretches of the original, so its
truth follows exactly from the original's.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

import numpy as np

SAME, BREAK_S, VERSE_LINES = 0.7, 8.0, 4
LABELS = ("intro", "verse", "chorus", "break", "outro", "other")


ARABIC_SPELLINGS = str.maketrans("ىة", "يه")      # two spellings of one sound, both common


def token(word: str) -> str:
    """A word as compared: lower case, no accents or punctuation."""
    text = unicodedata.normalize("NFKD", word.lower().replace("\u0640", "")).translate(ARABIC_SPELLINGS)
    return re.sub(r"[^\w]|_", "", "".join(c for c in text if not unicodedata.combining(c)))


@dataclass(frozen=True)
class Stanza:
    lines: tuple[tuple[str, ...], ...]      # raw words, line by line
    words: tuple[tuple[float, float], ...]  # (start, end) of each word, in order


def stanzas(lyrics: str, times: list[tuple[float, float]]) -> list[Stanza]:
    """The written stanzas with their word times; ``ValueError`` unless the counts agree."""
    blocks = [[line.split() for line in b.split("\n") if line.split()] for b in lyrics.replace("\r", "").split("\n\n")]
    blocks = [b for b in blocks if b]
    if sum(len(line) for b in blocks for line in b) != len(times):
        raise ValueError("the lyrics and the word times disagree")
    out, at = [], 0
    for block in blocks:
        n = sum(map(len, block))
        out.append(Stanza(tuple(map(tuple, block)), tuple(times[at:at + n])))
        at += n
    return out


def names(parts: list[Stanza]) -> list[str]:
    keys = [[token(w) for line in s.lines for w in line] for s in parts]
    out = []
    for i, key in enumerate(keys):
        repeated = any(j != i and SequenceMatcher(None, key, other, autojunk=False).ratio() >= SAME
                       for j, other in enumerate(keys))
        out.append("chorus" if repeated else "verse" if len(parts[i].lines) >= VERSE_LINES else "other")
    return out


def nearest(values: np.ndarray, t: float) -> float:
    return float(values[int(np.argmin(np.abs(values - t)))])


def song(parts: list[Stanza], downbeats: np.ndarray, seconds: float) -> dict:
    """``{"sections": [[start, end, label]], "words": [[start, end, token, raw, line]]}`` of the original."""
    starts = [min(nearest(downbeats, s.words[0][0]), s.words[0][0] + 0.5) for s in parts]
    sections, words, line = [], [], 0
    if starts[0] > 0:
        sections.append([0.0, starts[0], "intro"])
    for i, (part, name) in enumerate(zip(parts, names(parts))):
        last = part.words[-1][1]
        following = starts[i + 1] if i + 1 < len(parts) else seconds
        end, gap = following, None
        if following - last >= BREAK_S:
            end = min(max(nearest(downbeats, last), last), following)
            gap = "break" if i + 1 < len(parts) else "outro"
        sections.append([starts[i], end, name])
        if gap and following > end:
            sections.append([end, following, gap])
        flat = iter(part.words)
        for row in part.lines:
            for raw in row:
                a, b = next(flat)
                words.append([a, b, token(raw), raw, line])
            line += 1
    return {"sections": [s for s in sections if s[1] > s[0]], "words": words}


def edit(truth: dict, pieces: list[tuple[float, float]]) -> dict:
    """The truth of the file made of the original's stretches ``pieces`` one after another."""
    sections, words, at = [], [], 0.0
    for a, b in pieces:
        for s0, s1, name in truth["sections"]:
            lo, hi = max(s0, a), min(s1, b)
            if hi - lo > 1e-6:
                new = [at + lo - a, at + hi - a, name]
                if sections and sections[-1][2] == name and abs(sections[-1][1] - new[0]) < 1e-6 and lo > s0 + 1e-6:
                    sections[-1][1] = new[1]        # one section cut by a splice of the same stretch stays one
                else:
                    sections.append(new)
        words += [[at + w0 - a, at + w1 - a, *rest] for w0, w1, *rest in truth["words"] if a <= (w0 + w1) / 2 < b]
        at += b - a
    return {"sections": sections, "words": words}


def faster(truth: dict, ratio: float) -> dict:
    return {"sections": [[a / ratio, b / ratio, n] for a, b, n in truth["sections"]],
            "words": [[a / ratio, b / ratio, *rest] for a, b, *rest in truth["words"]]}
