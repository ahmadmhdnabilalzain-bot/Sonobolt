"""Lines of known text placed on frame-wise character probabilities (CTC), one Viterbi pass (DJAI-569).

The recording is the truth: a line may be left out or sung again, and anything sung that is not in the text goes to a
filler state. With ``jump_penalty`` None the lines are sung once each, in order (plain forced alignment). Otherwise a
jump costs ``jump_penalty``, and every character of a line passed over (at the start, in a jump forward, at the end)
costs ``skip_cost``: singing that is only faint costs less than that and stays placed, a part that was cut costs more
and is left out. The blank is marked down by ``blank_bias``: on sung voice these models put it above the character they
half hear, and then a line sung a second time would never be worth taking. ``open_ends``: the audio is a stretch out
of a recording, so the lines before the first and after the last one heard in it cost nothing.

States of a line with tokens ``c1..cn``: ``c1 b1 c2 b2 .. cn bn`` (``b``: blank), then a filler after it. A line is
entered from the line before it (or that line's filler) at no cost, and from any other line's end at a jump's cost.
The filler scores each frame as its likeliest symbol less ``filler_margin``, or as the blank when that is better, so
silence costs nothing and a line wins over it only where the audio holds its characters about that well. Pure functions; times are frame indices.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Placed:
    """One sung pass of a line. ``tokens``: ``(first frame, last frame, score)`` of every token; a score is the best
    log probability of the token in its frames less the frame's likeliest symbol (0: exactly what was heard)."""

    line: int
    tokens: tuple[tuple[int, int, float], ...]

    @property
    def start(self) -> int:
        return self.tokens[0][0]

    @property
    def end(self) -> int:
        return self.tokens[-1][1]

    @property
    def score(self) -> float:
        return float(np.mean([t[2] for t in self.tokens]))


# Chosen on the tune half of the development set, 27 Dec 2026 (docs/lyrics/MEASURED.md).
JUMP_COST, SKIP_COST, BLANK_BIAS = 3.0, 2.0, 4.0

_STAY, _STEP, _SKIP = 0, 1, 2
_FROM_PREV, _FROM_JUMP = 3, 4


def decode(logp: np.ndarray, lines: Sequence[Sequence[int]], *, blank: int = 0, jump_penalty: float | None = None,
           skip_cost: float = SKIP_COST, filler_margin: float = 2.0, blank_bias: float = BLANK_BIAS,
           open_ends: bool = False) -> list[Placed]:
    """``logp``: ``(frames, symbols)`` log probabilities. ``lines``: token ids of every line, none empty. Returns the
    sung passes in time order; [] when the text cannot fit the audio."""
    frames, n_lines = len(logp), len(lines)
    if not frames or not n_lines or any(len(x) == 0 for x in lines):
        return []
    logp = np.array(logp, np.float64)
    logp[:, blank] -= blank_bias
    sizes = np.array([2 * len(x) for x in lines])
    first = np.concatenate(([0], np.cumsum(sizes)[:-1]))      # state of c1 of every line
    last = first + sizes - 2                                  # state of cn; bn is the one after it
    total = int(sizes.sum())
    symbol = np.full(total, blank)
    for k, ids in enumerate(lines):
        symbol[first[k]:first[k] + sizes[k]:2] = ids
    is_char = np.zeros(total, bool)
    is_char[0::2] = True
    head = np.zeros(total, bool)
    head[first] = True
    # c_i may also come from c_{i-1} straight, past the blank, unless both are the same character
    skip_ok = np.zeros(total, bool)
    skip_ok[2:] = is_char[2:] & ~head[2:] & (symbol[2:] != symbol[:-2])

    best_symbol = logp.max(axis=1)
    free = jump_penalty is not None
    state = np.full(total, -np.inf)
    filler = np.full(n_lines, -np.inf)
    opening = 0.0                                             # filler before the first line sung
    back = np.zeros((frames, total), np.int8)
    f_back = np.zeros((frames, n_lines), np.int8)             # 0 stayed, 1 came from cn, 2 from bn
    jump_from = np.zeros((frames, n_lines), np.int32)         # the line a jump into each line leaves; -1: the start
    end_from = np.zeros((frames, n_lines), np.int32)          # state that ends each line at the frame before
    before = np.concatenate(([0.0], np.cumsum([len(x) for x in lines])))     # characters ahead of every line
    end_skip = 0.0 if open_ends else skip_cost
    lines_at = np.arange(n_lines)

    for t in range(frames):
        ends = np.stack((filler, state[last], state[last + 1]))
        which = ends.argmax(axis=0)
        end = ends[which, lines_at]
        end_from[t] = np.where(which == 0, -1, np.where(which == 1, last, last + 1))

        stay = state.copy()
        step = np.concatenate(([-np.inf], state[:-1]))
        step[head] = -np.inf
        skip = np.concatenate(([-np.inf, -np.inf], state[:-2]))
        skip[~skip_ok] = -np.inf
        options = np.stack((stay, step, skip))
        choice = options.argmax(axis=0)
        new = options[choice, np.arange(total)]

        prev = np.concatenate(([-np.inf], end[:-1]))
        prev[0] = opening
        jump = np.full(n_lines, -np.inf)
        if free:
            jump, jump_from[t] = _jumps(end, before, skip_cost, opening, end_skip)
            jump -= jump_penalty
            jump[0] += jump_penalty if jump_from[t, 0] < 0 else 0.0      # starting at the first line is no jump
        enter = np.maximum(prev, jump)
        take = enter > new[first]
        choice[first[take]] = np.where(prev[take] >= jump[take], _FROM_PREV, _FROM_JUMP)
        new[first[take]] = enter[take]

        state = new + logp[t, symbol]
        back[t] = choice

        fill_opts = np.stack((filler, ends[1], ends[2]))
        fc = fill_opts.argmax(axis=0)
        f_back[t] = fc
        cost = max(best_symbol[t] - filler_margin, logp[t, blank])
        filler = fill_opts[fc, np.arange(n_lines)] + cost
        opening += cost

    final = np.stack((filler, state[last], state[last + 1]))
    if free:
        final = final - end_skip * (before[-1] - before[1:])         # the lines after the last one sung
    else:
        final = final[:, -1:]
    if not np.isfinite(final.max()) or (open_ends and opening >= final.max()):     # a stretch may hold no line at all
        return []
    where, k = np.unravel_index(int(final.argmax()), final.shape)
    k = int(k) if free else n_lines - 1
    at = -1 if where == 0 else int(last[k] if where == 1 else last[k] + 1)
    return _walk(logp, best_symbol, lines, first, symbol, back, f_back, jump_from, end_from, at, k)


def _jumps(end: np.ndarray, before: np.ndarray, skip_cost: float, opening: float,
           head_cost: float) -> tuple[np.ndarray, np.ndarray]:
    """For every line, the best score of jumping into it (before the jump's own cost) and the line left (-1: the start).
    Forward over lines pays for their characters; back to an earlier line, or the same one, pays nothing more."""
    n = len(end)
    value = opening - head_cost * before[:-1]
    source = np.full(n, -1, np.int32)
    # forward: from a line a < j - 1, end[a] - skip_cost * (before[j] - before[a + 1])
    lifted = end + skip_cost * before[1:]
    best = np.maximum.accumulate(lifted)
    who = np.maximum.accumulate(np.where(lifted == best, np.arange(n), 0))
    if n > 2:
        ahead = best[:-2] - skip_cost * before[2:-1]
        take = ahead > value[2:]
        value[2:] = np.where(take, ahead, value[2:])
        source[2:] = np.where(take, who[:-2], source[2:])
    # back: from a line a >= j
    best_back = np.maximum.accumulate(end[::-1])
    who_back = n - 1 - np.maximum.accumulate(np.where(end[::-1] == best_back, np.arange(n), 0))
    best_back, who_back = best_back[::-1], who_back[::-1]
    take = best_back > value
    return np.where(take, best_back, value), np.where(take, who_back, source)


def _walk(logp, best_symbol, lines, first, symbol, back, f_back, jump_from, end_from, at: int, k: int) -> list[Placed]:
    """Back from the last frame: ``at`` is a state, or -1 for the filler after line ``k``."""
    passes: list[Placed] = []
    frames_of: dict[int, list[int]] = {}
    for t in range(len(logp) - 1, -1, -1):
        if at < 0:
            came = f_back[t, k]
            if came:
                base = first[k] + 2 * len(lines[k]) - 2
                at = int(base if came == 1 else base + 1)
            continue
        if symbol[at] != 0 or (at - first[k]) % 2 == 0:
            if (at - first[k]) % 2 == 0:
                frames_of.setdefault((at - first[k]) // 2, []).append(t)
        choice = back[t, at]
        if choice == _STEP:
            at -= 1
        elif choice == _SKIP:
            at -= 2
        elif choice in (_FROM_PREV, _FROM_JUMP):
            passes.append(_placed(logp, best_symbol, lines, k, frames_of))
            frames_of = {}
            if choice == _FROM_PREV:
                if k == 0:
                    break
                k -= 1
            else:
                k = int(jump_from[t, k])
                if k < 0:
                    break
            at = int(end_from[t, k])
    return passes[::-1]


def _placed(logp, best_symbol, lines, k: int, frames_of: dict[int, list[int]]) -> Placed:
    tokens = []
    for i, symbol in enumerate(lines[k]):
        at = frames_of[i]
        tokens.append((min(at), max(at), float(np.max(logp[at, symbol] - best_symbol[at]))))
    return Placed(k, tuple(tokens))
