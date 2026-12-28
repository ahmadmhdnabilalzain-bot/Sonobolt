"""Known lyric lines timed on a recording's voice part, with a certainty from two models' agreement (DJAI-569).

Each witness is one acoustic model's output; the first places the lines, the others only confirm. Both are decoded on
their own, so agreement is measured, not forced:

* ``sure``: another witness puts the same words within ``SURE_S``;
* ``likely``: within ``LIKELY_S``;
* ``unsure``: nobody confirms it (and every line when there is only one witness).

One pass follows the text's order, so a recording that moves a part elsewhere leaves it unexplained, or puts other
lines on it that nobody confirms. So with two witnesses, every stretch not covered by a confirmed line is decoded again
against the whole text. What is found there counts only when confirmed too; an unconfirmed line of the first look stays
(as ``unsure``) only where nothing confirmed lies over it.

Lines with the same words are one and the same to the comparison: audio cannot tell the second chorus line from the
first. How often each grade is right is in docs/lyrics/MEASURED.md.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .acoustic import FRAME_S, Emissions, spell
from .ctc_decode import JUMP_COST, Placed, decode

SURE_S, LIKELY_S = 0.1, 0.5
GAP_ROWS = 200           # an unexplained stretch of 4 s or more is searched again


@dataclass(frozen=True)
class Witness:
    """One model's hearing of the voice part and the symbols it writes with."""

    emissions: Emissions
    vocabulary: dict[str, int]


@dataclass(frozen=True)
class SungLine:
    """One sung pass of line ``line`` of the text. ``words``: ``(word number in the line, start, end)`` in seconds."""

    line: int
    start_s: float
    end_s: float
    words: tuple[tuple[int, float, float], ...]
    certainty: str
    score: float


@dataclass(frozen=True)
class _Spelled:
    line: int
    key: str                       # the words as written by the first witness: equal key, same line to the ear
    ids: tuple[int, ...]
    word_of: tuple[int, ...]       # word number of every token, -1 for the space between words


def _spelled(texts: Sequence[str], witness: Witness) -> list[_Spelled]:
    out = []
    for n, text in enumerate(texts):
        ids, word_of = [], []
        for w, word in enumerate(text.split()):
            chars = [c for c in spell(word, witness.vocabulary) if c in witness.emissions.column]
            if not chars:
                continue
            if ids and " " in witness.emissions.column:
                ids.append(witness.emissions.column[" "])
                word_of.append(-1)
            ids += [witness.emissions.column[c] for c in chars]
            word_of += [w] * len(chars)
        if ids:
            out.append(_Spelled(n, " ".join(spell(text, witness.vocabulary)), tuple(ids), tuple(word_of)))
    return out


def _gaps(spans: Sequence[tuple[int, int]], rows: int) -> list[tuple[int, int]]:
    """The stretches of ``GAP_ROWS`` or more that no span ``(first row, last row)`` covers."""
    out, reached = [], 0
    for a, b in [*sorted(spans), (rows, rows)]:
        if a - reached >= GAP_ROWS:
            out.append((reached, a))
        reached = max(reached, b + 1)
    return out


def _hear(spelled: Sequence[_Spelled], logp, jump_penalty: float | None) -> list[tuple[_Spelled, Placed]]:
    return [(spelled[p.line], p) for p in decode(logp, [s.ids for s in spelled], jump_penalty=jump_penalty)]


def _again(spelled: Sequence[_Spelled], logp, stretches: Sequence[tuple[int, int]]) -> list[tuple[_Spelled, Placed]]:
    """Each stretch decoded on its own against the whole text."""
    out = []
    for a, b in stretches:
        for p in decode(logp[a:b], [s.ids for s in spelled], jump_penalty=JUMP_COST, open_ends=True):
            out.append((spelled[p.line], Placed(p.line, tuple((x + a, y + a, v) for x, y, v in p.tokens))))
    return out


def certainty(start_s: float, key: str, confirmations: Sequence[Sequence[tuple[str, float]]]) -> str:
    """``confirmations``: per other witness, ``(words, start)`` of everything it placed."""
    apart = min((abs(start_s - s) for other in confirmations for k, s in other if k == key), default=None)
    if apart is None or apart > LIKELY_S + 1e-9:
        return "unsure"
    return "sure" if apart <= SURE_S + 1e-9 else "likely"


def place(texts: Sequence[str], witnesses: Sequence[Witness], *, rearranged: bool = True) -> list[SungLine]:
    """``texts``: the lines in the order the words were published. ``rearranged``: let lines be left out, repeated or
    moved (the recording may be another edit); False forces every line once, in order. Returns the sung lines in time
    order."""
    if not witnesses:
        return []
    jump = JUMP_COST if rearranged else None
    spelled = [_spelled(texts, w) for w in witnesses]
    keys = {s.line: s.key for s in spelled[0]}                      # everyone is compared in the first's spelling
    heard = [_hear(x, w.emissions.logp, jump) for x, w in zip(spelled, witnesses)]

    def graded(found, others) -> list[tuple[_Spelled, Placed, str]]:
        said = [[(keys.get(s.line, s.key), p.start * FRAME_S) for s, p in other] for other in others]
        return [(s, p, certainty(p.start * FRAME_S, keys.get(s.line, s.key), said)) for s, p in found]

    chosen = graded(heard[0], heard[1:])
    if rearranged and len(witnesses) > 1:
        confirmed = [x for x in chosen if x[2] != "unsure"]
        stretches = _gaps([(p.start, p.end) for _, p, _ in confirmed], len(witnesses[0].emissions.logp))
        second = [_again(x, w.emissions.logp, stretches) for x, w in zip(spelled, witnesses)]
        found = graded(second[0], [a + b for a, b in zip(heard[1:], second[1:])])
        confirmed += [x for x in found if x[2] != "unsure"]
        kept = [x for x in chosen if x[2] == "unsure" and not any(
            x[1].start <= p.end and p.start <= x[1].end for _, p, _ in confirmed)]
        chosen = sorted(confirmed + kept, key=lambda x: x[1].start)
    out = []
    for s, p, how_sure in chosen:
        words: dict[int, list[float]] = {}
        for (a, b, _), w in zip(p.tokens, s.word_of):
            if w >= 0:
                words.setdefault(w, [a * FRAME_S, 0.0])[1] = (b + 1) * FRAME_S
        out.append(SungLine(s.line, p.start * FRAME_S, (p.end + 1) * FRAME_S,
                            tuple((w, round(a, 2), round(b, 2)) for w, (a, b) in sorted(words.items())),
                            how_sure, p.score))
    return out
