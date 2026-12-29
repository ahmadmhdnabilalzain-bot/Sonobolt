"""Sections with bars from the lines sung on a recording (DJAI-569). Pure functions.

The text says which lines belong together (blank lines, and lines that come back); the recording says which of them are
sung, when and how often. A part is one sung block. Its name:

* chorus: the block of words that comes back most often;
* prechorus: a block that comes back and leads into the chorus each time;
* bridge: words sung once, after the second chorus and before the last;
* verse: every other block with words.

A rest of ``REST_BARS`` or more is an instrumental; the bars before the first part are the intro, after the last the
outro. A shorter rest belongs to the part before it, so no splinters appear. A part starts on the phrase bar: the bar
of its first word, or the next one when the word is a pickup, moved by at most one bar onto the song's four-bar phase.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from difflib import SequenceMatcher

import numpy as np

REST_BARS = 4.0            # a longer rest than this is a part of its own
SAME_BLOCK = 0.6           # share of lines two blocks have in common to count as the same words
SAME_OPENING = 0.75        # likeness of a block's first words to a published part's opening words
PICKUP_BEATS = 1.5         # a first word this close before a bar line leads into that bar
PHRASE_BARS = 4
BEATS = 4
_SURE_SHARE, _LIKELY_SHARE = 0.7, 0.4


@dataclass(frozen=True)
class Line:
    """One sung line. ``key``: its words, folded; ``stanza``: which blank-line block of the text (None: unknown)."""

    key: str
    start_s: float
    end_s: float
    certainty: str
    stanza: int | None = None


@dataclass(frozen=True)
class Grid:
    """The recording's bars: bar 0 starts at ``first_s``, ``bars`` of them, each four beats at ``bpm``."""

    first_s: float
    bpm: float
    bars: int

    @property
    def bar_s(self) -> float:
        return BEATS * 60.0 / self.bpm

    def bar(self, seconds: float) -> float:
        return (seconds - self.first_s) / self.bar_s

    def at(self, bar: int) -> float:
        return self.first_s + bar * self.bar_s


@dataclass(frozen=True)
class BarGrid:
    """A recording whose bars are not all one length: ``edges`` are the bar lines in seconds."""

    edges: tuple[float, ...]

    @property
    def bars(self) -> int:
        return max(len(self.edges) - 1, 0)

    @property
    def bar_s(self) -> float:
        return float(np.median(np.diff(self.edges)))

    def bar(self, seconds: float) -> float:
        k = int(np.clip(np.searchsorted(self.edges, seconds, side="right") - 1, 0, max(self.bars - 1, 0)))
        return k + (seconds - self.edges[k]) / (self.edges[k + 1] - self.edges[k])

    def at(self, bar: int) -> float:
        if 0 <= bar <= self.bars:
            return float(self.edges[bar])
        end = self.bars if bar > self.bars else 0
        return float(self.edges[end] + (bar - end) * self.bar_s)


@dataclass(frozen=True)
class Part:
    label: str
    start_bar: int
    end_bar: int               # exclusive
    lines: tuple[int, ...]     # numbers into the sung lines, [] for a part without words
    first_word_s: float | None
    certainty: str
    why: tuple[str, ...] = ()


def phrase_phase(bar_levels_db: Sequence[Sequence[float]], bars_per_phrase: int = PHRASE_BARS) -> tuple[int, float]:
    """``bar_levels_db``: per instrument (drums, bass, harmony), the level of every bar. Returns the bar number modulo
    ``bars_per_phrase`` where changes gather, and how clearly (share of the change beyond an even spread, 0..1)."""
    change = np.zeros(len(bar_levels_db[0]) if len(bar_levels_db) else 0)
    for level in bar_levels_db:
        x = np.maximum(np.asarray(level, float), -60.0)
        change[1:] += np.abs(np.diff(x))
    if change.sum() <= 0:
        return 0, 0.0
    totals = np.array([change[p::bars_per_phrase].sum() for p in range(bars_per_phrase)])
    share = totals.max() / totals.sum()
    even = 1.0 / bars_per_phrase
    return int(totals.argmax()), float((share - even) / (1 - even))


def start_bar(first_word_s: float, grid: Grid, phase: int | None) -> int:
    """The phrase bar of a part whose first word is at ``first_word_s``."""
    at = grid.bar(first_word_s)
    bar = int(np.floor(at))
    if (bar + 1 - at) * BEATS <= PICKUP_BEATS:
        bar += 1
    if phase is not None:
        for near in (bar, bar - 1, bar + 1):
            if near % PHRASE_BARS == phase:
                bar = near
                break
    return int(np.clip(bar, 0, max(grid.bars - 1, 0)))


def blocks(lines: Sequence[Line], grid: Grid) -> list[list[int]]:
    """Sung lines cut into blocks: at a new stanza of the text, at a line sung again, at a long rest, and where lines
    that come back give way to lines sung once (two or more on each side)."""
    count: dict[str, int] = {}
    for line in lines:
        count[line.key] = count.get(line.key, 0) + 1
    back = [count[x.key] > 1 for x in lines]
    out: list[list[int]] = []
    for i, line in enumerate(lines):
        new = not out
        if not new:
            block = out[-1]
            prev = lines[block[-1]]
            rest = (line.start_s - prev.end_s) / grid.bar_s
            stanzas = line.stanza is not None and prev.stanza is not None and line.stanza != prev.stanza
            again = line.stanza is not None and line.stanza == prev.stanza and any(
                lines[j].key == line.key for j in block) and lines[block[0]].key == line.key and len(block) > 1
            turn = (line.stanza is None and len(block) > 1 and back[i] != back[block[-1]]
                    and back[block[-1]] == back[block[-2]] and i + 1 < len(lines) and back[i + 1] == back[i])
            new = stanzas or again or turn or rest >= REST_BARS
        if new:
            out.append([i])
        else:
            out[-1].append(i)
    return out


def names(lines: Sequence[Line], cut: Sequence[Sequence[int]]) -> tuple[list[str], list[str]]:
    """A name for every block and why it has it."""
    words = [frozenset(lines[i].key for i in b) for b in cut]
    family = list(range(len(cut)))
    for a in range(len(cut)):
        for b in range(a):
            if len(words[a] & words[b]) / len(words[a] | words[b]) >= SAME_BLOCK:
                family[a] = family[b]
                break
    members = {f: [i for i, g in enumerate(family) if g == f] for f in set(family)}
    repeated = [f for f, m in members.items() if len(m) > 1]
    out, why = ["verse"] * len(cut), ["words sung once"] * len(cut)
    if not repeated:
        return out, why
    chorus = max(repeated, key=lambda f: (len(members[f]), sum(len(cut[i]) for i in members[f])))
    for i in members[chorus]:
        out[i], why[i] = "chorus", f"these words come back {len(members[chorus])} times"
    for f in repeated:
        if f != chorus and all(i + 1 < len(cut) and family[i + 1] == chorus for i in members[f]):
            for i in members[f]:
                out[i], why[i] = "prechorus", "comes back and leads into the chorus each time"
    sung = members[chorus]
    if len(sung) >= 3:
        for i in range(sung[1] + 1, sung[-1]):
            if len(members[family[i]]) == 1 and out[i] == "verse":
                out[i], why[i] = "bridge", "words sung once between the later choruses"
    return out, why


def certainty(grades: Sequence[str]) -> str:
    if not grades:
        return "unsure"
    sure = sum(g == "sure" for g in grades) / len(grades)
    placed = sum(g != "unsure" for g in grades) / len(grades)
    return "sure" if sure >= _SURE_SHARE else "likely" if placed >= _LIKELY_SHARE else "unsure"


def sections(lines: Sequence[Line], grid: Grid, phase: int | None = None) -> list[Part]:
    """``lines`` in time order. Parts cover the grid from bar 0 to its end without gaps or overlaps."""
    if not grid.bars:
        return []
    if not lines:
        return [Part("instrumental", 0, grid.bars, (), None, "unsure", ("no sung lines found",))]
    cut = blocks(lines, grid)
    labels, why = names(lines, cut)
    starts: list[int] = []
    for b in cut:
        bar = start_bar(lines[b[0]].start_s, grid, phase)
        starts.append(max(bar, starts[-1] + 1) if starts else bar)
    out: list[Part] = []
    if starts[0] > 0:
        out.append(Part("intro", 0, starts[0], (), None, "likely", ("before the first sung line",)))
    for k, b in enumerate(cut):
        start = min(starts[k], grid.bars - 1)
        nxt = starts[k + 1] if k + 1 < len(cut) else grid.bars
        last = int(np.ceil(grid.bar(lines[b[-1]].end_s) - 1e-6))
        end = nxt
        if nxt - last >= REST_BARS:
            end = last
            if phase is not None and (phase - end) % PHRASE_BARS <= 1:
                end += (phase - end) % PHRASE_BARS
        end = int(np.clip(end, start + 1, grid.bars))
        out.append(Part(labels[k], start, end, tuple(b), lines[b[0]].start_s,
                        certainty([lines[i].certainty for i in b]), (why[k],)))
        if end < nxt and end < grid.bars:
            label = "instrumental" if k + 1 < len(cut) else "outro"
            out.append(Part(label, end, int(min(nxt, grid.bars)), (), None, "likely", ("no singing here",)))
    return out


def rename(parts: Sequence[Part], lines: Sequence[Line], order: Sequence[tuple[str, str]]) -> list[Part]:
    """Parts with words take the name a published order gives the block that opens with the same words. ``order``:
    ``(name, opening words, folded)`` in the song's order. Blocks may repeat or be missing, so each is matched on its
    own; of several equal openings the next one in order is taken. A part that matches none keeps its name."""
    used, out = -1, []
    for part in parts:
        if part.lines:
            key = lines[part.lines[0]].key.split()
            found = [i for i, (_, opening) in enumerate(order) if opening.split() and SequenceMatcher(
                None, " ".join(key[:len(opening.split())]), opening).ratio() >= SAME_OPENING]
            if found:
                used = next((i for i in found if i > used), found[-1])
                part = replace(part, label=order[used][0], why=("named by the published order",))
        out.append(part)
    return out


def on_borders(lines: Sequence[Line], grid: Grid, borders: Sequence[int], phase: int | None = None) -> list[Part]:
    """Parts whose borders are where the music changes, named by the words sung in them. ``borders``: bar numbers the
    music finder chose. A change of name the music did not mark (no border within a bar of it) gets one of its own,
    never "sure"."""
    worded = sections(lines, grid, phase)
    name_of = {i: p.label for p in worded for i in p.lines}
    marked = sorted({0, grid.bars, *(b for b in borders if 0 < b < grid.bars)})
    added: set[int] = set()
    before = None
    for part in worded:
        if part.lines:
            if part.label != before and all(abs(part.start_bar - e) > 1 for e in marked):
                added.add(part.start_bar)
            before = part.label
    edges = sorted({*marked, *added})
    home: dict[int, list[int]] = {}
    for i, line in enumerate(lines):
        bar = start_bar(line.start_s, grid, None)                # a pickup belongs to the part it leads into
        home.setdefault(max(k for k, e in enumerate(edges[:-1]) if e <= bar), []).append(i)
    out: list[Part] = []
    for k, (a, b) in enumerate(zip(edges, edges[1:])):
        sung = home.get(k, [])
        if sung:
            names_here = [name_of[i] for i in sung]
            label = max(dict.fromkeys(names_here), key=names_here.count)
            grade = certainty([lines[i].certainty for i in sung])
            why = "border where the music changes, name from the words"
            if a in added:
                grade, why = "likely" if grade == "sure" else grade, "border from the words alone"
        else:
            later = any(j > k for j in home)
            label = "intro" if not out or not any(p.lines for p in out) else "instrumental" if later else "outro"
            grade, why = "likely", "no singing here"
        part = Part(label, a, b, tuple(sung), lines[sung[0]].start_s if sung else None, grade, (why,))
        if out and out[-1].label == label and not sung and not out[-1].lines:
            out[-1] = replace(out[-1], end_bar=b)
        else:
            out.append(part)
    return out
