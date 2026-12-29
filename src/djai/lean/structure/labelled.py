"""Published lyrics that carry part labels, matched to what is sung (DJAI-668).

The input is plain text, whatever it came from: a label line (``[Verse]``, ``Pre-Chorus:``, ``المذهب``), an optional
line saying who sings, then the lyric lines; a label may have no lines (a music break). The same words may be called
different things in different places, so each sung line is matched to one published line *in order*: going on to the
next line costs nothing, leaving the order (a repeat, a cut) costs a little. The published label then names the part;
a part with no matched line keeps the reader's own name, and says so.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from difflib import SequenceMatcher

from .parts import Grid, Line, Part
from .tokens import tokenize

LABELS = {"intro": "intro", "verse": "verse", "pre chorus": "prechorus", "prechorus": "prechorus", "chorus": "chorus",
          "post chorus": "postchorus", "postchorus": "postchorus", "hook": "chorus", "refrain": "chorus",
          "bridge": "bridge", "outro": "outro", "instrumental": "instrumental", "music": "instrumental",
          "break": "instrumental", "interlude": "instrumental", "مقدمة": "intro", "المقدمة": "intro",
          "كوبليه": "verse", "الكوبليه": "verse", "مقطع": "verse", "المذهب": "chorus", "مذهب": "chorus",
          "اللازمة": "chorus", "الخاتمة": "outro", "موسيقى": "instrumental", "فاصل": "instrumental"}
_SINGER = re.compile(r"vocal|singer|chorus group|كورال|المغني|الكورس", re.I)
ALIKE = 0.75                     # a sung line this like a published one is that line
FORWARD, BACK, ASIDE, UNMATCHED = 0.2, 0.4, 0.6, 1.5


@dataclass(frozen=True)
class Block:
    name: str
    lines: tuple[str, ...]
    singer: str = ""


def _label(row: str) -> str | None:
    """The part a label line names, or None for any other line."""
    bare = row.strip()
    marked = bare.startswith("[") or bare.endswith(":")
    core = re.sub(r"[\[\]():\-_.]+", " ", bare).strip().lower()
    core = " ".join(w for w in core.split() if not w.isdigit())
    if core in LABELS:
        return LABELS[core]
    if marked and bare.startswith("["):              # "[Verse 1: somebody]"
        head = " ".join(w for w in re.split(r"[:\-–|]", bare.strip("[]"))[0].lower().split() if not w.isdigit())
        return LABELS.get(head)
    return None


def parse(text: str) -> list[Block]:
    """The labelled blocks of ``text``; [] when it holds no label. Lines before the first label are dropped."""
    out: list[tuple[str, list[str], str]] = []
    for row in text.splitlines():
        if not row.strip():
            continue
        name = _label(row)
        if name:
            out.append((name, [], ""))
        elif out:
            last = out[-1]
            if not last[1] and not last[2] and _SINGER.search(row) and len(row.split()) <= 4:
                out[-1] = (last[0], last[1], row.strip())
            elif tokenize(row):
                last[1].append(row.strip())
    return [Block(name, tuple(lines), singer) for name, lines, singer in out]


def place_names(sung: Sequence[str], blocks: Sequence[Block]) -> list[int | None]:
    """For each sung line (folded words, in time order) the number of the block it was sung from, or None."""
    rows = [(b, " ".join(tokenize(line))) for b, block in enumerate(blocks) for line in block.lines]
    if not rows or not sung:
        return [None] * len(sung)
    opens = [j == 0 or rows[j - 1][0] != rows[j][0] for j in range(len(rows))]

    def miss(a: str, b: str) -> float:
        like = 1.0 if a == b else SequenceMatcher(None, a, b).ratio()
        return 1.0 - like if like >= ALIKE else UNMATCHED

    def move(i: int, j: int) -> float:
        if j == i + 1:
            return 0.0
        if opens[j]:
            return FORWARD if j > i else BACK
        return ASIDE

    cost = [miss(sung[0], key) + (0.0 if j == 0 else FORWARD if opens[j] else ASIDE) for j, (_, key) in enumerate(rows)]
    back: list[list[int]] = []
    for said in sung[1:]:
        step = [min(range(len(rows)), key=lambda i: cost[i] + move(i, j)) for j in range(len(rows))]
        cost = [cost[step[j]] + move(step[j], j) + miss(said, rows[j][1]) for j in range(len(rows))]
        back.append(step)
    j = min(range(len(rows)), key=cost.__getitem__)
    path = [j]
    for step in reversed(back):
        path.append(step[path[-1]])
    return [rows[j][0] if miss(said, rows[j][1]) < UNMATCHED else None for said, j in zip(sung, reversed(path))]


def apply(parts: Sequence[Part], lines: Sequence[Line], blocks: Sequence[Block], grid: Grid) -> list[Part]:
    """``parts`` renamed by the published order. A part whose lines come from blocks of different names is cut at the
    bar where the next block's first line starts."""
    said = place_names([line.key for line in lines], blocks)
    out: list[Part] = []
    for part in parts:
        runs: list[tuple[str, list[int]]] = []
        for i in part.lines:
            if said[i] is None:
                if runs:
                    runs[-1][1].append(i)
                continue
            name = blocks[said[i]].name
            if runs and runs[-1][0] == name:
                runs[-1][1].append(i)
            else:
                runs.append((name, [i]))
        if not runs:
            out.append(replace(part, why=(*part.why, "not found in the published order")))
            continue
        runs[0] = (runs[0][0], [i for i in part.lines if i < runs[0][1][0]] + runs[0][1])
        start = part.start_bar
        for n, (name, members) in enumerate(runs):
            end = part.end_bar
            if n + 1 < len(runs):
                end = min(max(int(round(grid.bar(lines[runs[n + 1][1][0]].start_s))), start + 1), part.end_bar)
            if end <= start:                                   # no bar left to cut: it stays with the run before
                out[-1] = replace(out[-1], lines=(*out[-1].lines, *members))
                continue
            out.append(replace(part, label=name, start_bar=start, end_bar=end, lines=tuple(members),
                               first_word_s=lines[members[0]].start_s if n else part.first_word_s,
                               why=(*part.why, "named by the published order")))
            start = end
    return out
