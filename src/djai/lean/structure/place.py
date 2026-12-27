"""Known lyric lines timed on a recording's voice part, with a certainty from two models' agreement (DJAI-569).

Each witness is one acoustic model's output; the first places the lines, the others only confirm. Both are decoded on
their own, so agreement is measured, not forced:

* ``sure``: another witness puts the same words within ``SURE_S``;
* ``likely``: within ``LIKELY_S``;
* ``unsure``: nobody confirms it (and every line when there is only one witness).

Lines with the same words are one and the same to the comparison: audio cannot tell the second chorus line from the
first. How often each grade is right is in docs/lyrics/MEASURED.md.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .acoustic import FRAME_S, Emissions, spell
from .ctc_decode import JUMP_COST, Placed, decode

SURE_S, LIKELY_S = 0.1, 0.5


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


def _hear(texts: Sequence[str], witness: Witness, jump_penalty: float | None) -> list[tuple[_Spelled, Placed]]:
    spelled = _spelled(texts, witness)
    placed = decode(witness.emissions.logp, [s.ids for s in spelled], jump_penalty=jump_penalty)
    return [(spelled[p.line], p) for p in placed]


def certainty(start_s: float, key: str, confirmations: Sequence[Sequence[tuple[str, float]]]) -> str:
    """``confirmations``: per other witness, ``(words, start)`` of everything it placed."""
    apart = min((abs(start_s - s) for other in confirmations for k, s in other if k == key), default=None)
    if apart is None or apart > LIKELY_S + 1e-9:
        return "unsure"
    return "sure" if apart <= SURE_S + 1e-9 else "likely"


def place(texts: Sequence[str], witnesses: Sequence[Witness], *, rearranged: bool = True) -> list[SungLine]:
    """``texts``: the lines in the order the words were published. ``rearranged``: let lines be left out or repeated
    (the recording may be another edit); False forces every line once, in order. Returns the sung lines in time
    order."""
    if not witnesses:
        return []
    jump = JUMP_COST if rearranged else None
    first = witnesses[0]
    heard = _hear(texts, first, jump)
    others = []
    for w in witnesses[1:]:
        keys = {s.line: s.key for s in _spelled(texts, first)}         # compared in the first witness's spelling
        others.append([(keys.get(s.line, s.key), p.start * FRAME_S) for s, p in _hear(texts, w, jump)])
    out = []
    for s, p in heard:
        words: dict[int, list[float]] = {}
        for (a, b, _), w in zip(p.tokens, s.word_of):
            if w >= 0:
                words.setdefault(w, [a * FRAME_S, 0.0])[1] = (b + 1) * FRAME_S
        out.append(SungLine(s.line, p.start * FRAME_S, (p.end + 1) * FRAME_S,
                            tuple((w, round(a, 2), round(b, 2)) for w, (a, b) in sorted(words.items())),
                            certainty(p.start * FRAME_S, s.key, others), p.score))
    return out
