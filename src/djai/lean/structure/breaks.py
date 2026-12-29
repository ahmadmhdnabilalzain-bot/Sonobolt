"""The owner's two rules for Khaleeji songs, as evidence in the naming (DJAI-668): a chorus is at least 8 bars, and a
chorus usually runs into an instrumental break.

``DJAI_LYRICS_BREAKS=on``; off until the owner has seen it. Three things, and no name is forced: a sung part that runs
into a break of ``BREAK_BARS`` or more has its odds of being the chorus multiplied by ``CHORUS_ODDS`` (of 13 such parts
in the owner's 8 labelled originals 10 were a chorus, so about 10 to 3); a sung block over ``LONG_BARS`` that runs into
one is cut 8 or 16 bars before its end when the words or the level change there, and says so when they do not; a sung
part under ``CHORUS_BARS`` is no chorus unless the part beside it is. Published labels are applied later and win.
Chords and backing voices are not looked at.
"""
from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import replace

import numpy as np

from .borders import Music
from .naming import KINDS
from .parts import Grid, Line, Part

SWITCH = "DJAI_LYRICS_BREAKS"
BREAK_BARS, CHORUS_BARS, LONG_BARS = 4, 8, 16
CHORUS_ODDS = 10 / 3
LOUDER_DB = 2.0
CHORUS = KINDS.index("chorus")


def enabled() -> bool:
    return os.environ.get(SWITCH, "").strip().lower() == "on"


def before_break(parts: Sequence[Part], i: int) -> bool:
    """Does sung part ``i`` run into ``BREAK_BARS`` or more without words, with singing again afterwards?"""
    if not parts[i].lines:
        return False
    bars, j = 0, i + 1
    while j < len(parts) and not parts[j].lines:
        bars += parts[j].end_bar - parts[j].start_bar
        j += 1
    return bars >= BREAK_BARS and j < len(parts)          # silence to the end is an outro, not a break


def _cut(part: Part, parts: Sequence[Part], lines: Sequence[Line], grid: Grid, music: Music) -> list[Part]:
    """``part`` in two, the second 8 or 16 bars long, where the words or the level change on an 8-bar line."""
    elsewhere = {lines[i].key for p in parts if p is not part for i in p.lines}
    found = []
    for tail in (8, 16):
        bar = part.end_bar - tail
        if bar - part.start_bar < CHORUS_BARS:
            continue
        after = [i for i in part.lines if grid.bar(lines[i].start_s) >= bar - 1]      # a pickup leads into its part
        ahead = [i for i in part.lines if i not in after]
        if not after or not ahead or grid.bar(lines[after[0]].start_s) > bar + 1:
            continue                                                                    # no line starts there
        returns = [float(np.mean([lines[i].key in elsewhere for i in which])) for which in (ahead, after)]
        level = list(music.level_db[part.start_bar:bar]), list(music.level_db[bar:part.end_bar])
        louder = float(np.median(level[1]) - np.median(level[0])) if level[0] and level[1] else 0.0
        words = returns[1] - returns[0]
        if words >= 0.5:
            found.append((2 + words, bar, ahead, after, "the words after it come back elsewhere"))
        elif louder >= LOUDER_DB:
            found.append((louder / 100, bar, ahead, after, f"the level rises {louder:.0f} dB there"))
    if not found:
        return [replace(part, why=(*part.why, "may hold a verse and a chorus: no border found on an 8-bar line"))]
    _, bar, ahead, after, why = max(found, key=lambda x: x[0])
    return [replace(part, end_bar=bar, lines=tuple(ahead), why=(*part.why, f"cut before the break: {why}")),
            replace(part, start_bar=bar, lines=tuple(after), first_word_s=lines[after[0]].start_s,
                    why=(*part.why, f"cut before the break: {why}"))]


def split(parts: Sequence[Part], lines: Sequence[Line], grid: Grid, music: Music) -> list[Part]:
    out: list[Part] = []
    for i, part in enumerate(parts):
        long = part.end_bar - part.start_bar > LONG_BARS
        out += _cut(part, parts, lines, grid, music) if long and before_break(parts, i) else [part]
    return out


def weigh(parts: Sequence[Part], chances: np.ndarray) -> np.ndarray:
    """``chances`` ``(parts, KINDS)`` with the two rules as evidence."""
    out = np.array(chances, float)
    for i in range(len(parts)):
        if before_break(parts, i):
            out[i, CHORUS] *= CHORUS_ODDS
            out[i] /= out[i].sum()
    named = out.argmax(axis=1)

    def run(i: int) -> int:
        """Bars of the unbroken row of sung chorus parts that part ``i`` stands in."""
        a = b = i
        while a > 0 and parts[a - 1].lines and named[a - 1] == CHORUS:
            a -= 1
        while b + 1 < len(parts) and parts[b + 1].lines and named[b + 1] == CHORUS:
            b += 1
        return parts[b].end_bar - parts[a].start_bar

    short = [i for i, part in enumerate(parts) if part.lines and named[i] == CHORUS and run(i) < CHORUS_BARS]
    for i in short:
        out[i, CHORUS] = 0.0
        out[i] /= max(out[i].sum(), 1e-12)
    return out
