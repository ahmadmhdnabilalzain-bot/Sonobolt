"""Where inside a finished song the count slips: the song against itself, no tracker and no model (DJAI-662).

Rule, written before any real song was read:

* Each bar: how strongly the sound rises on each of its 16 sixteenths, in a low, a mid and a high band. A block is the
  mean of ``BLOCK`` bars from bar ``FIRST`` on; nearly silent bars are left out.
* A band of a block can tell a shift when the block's profile, moved by it, no longer matches itself (1 - correlation at
  least ``TELL``) and its strongest sixteenth reaches ``FAINT`` of the strongest band's (less is another band's leakage). A block speaks when at least ``BANDS_NEEDED`` bands can tell some shift of ``SHIFTS``.
* From some block on, two neighbouring speaking blocks that fit all earlier ones better at the same shift than at 0, by
  ``MARGIN``, in ``BANDS_NEEDED`` bands that can tell it, are a slip. The bar is then looked for around the block's start.
* "ok" only where at least ``SPEAKING`` of the blocks after the first speak and none of them leans to another shift.
  It holds for the shifts the song's own pattern can tell (in ``SPEAKING`` of those blocks, ``BANDS_NEEDED`` bands);
  the others are not known, and where it can tell none the whole answer is "not known".

``TELL``, ``MARGIN`` and ``FAINT`` are fixed on made files. Limits: a pattern that repeats on every beat cannot tell a slip by a
beat; a slip before the second block has no earlier song to be compared with; the bar is found to about a bar.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt

STEPS, BLOCK, FIRST = 16, 16, 9              # sixteenths in a bar of four beats; bars in a block; the intro ends before bar 9
SHIFTS = (1, -1, 2, -2, 4, -4)               # sixteenths: one, half a beat, a beat
BANDS = (("lowpass", 180.0), ("bandpass", (180.0, 2500.0)), ("highpass", 2500.0))
TELL, MARGIN, FAINT = 0.3, 0.15, 0.1
BANDS_NEEDED, SPEAKING = 2, 2 / 3
HOP_S, SMOOTH_S = 0.0025, 0.01
QUIET = 0.25                                 # a bar holding less than this share of a usual bar's rises says nothing


def _rises(mono: np.ndarray, rate: int) -> np.ndarray:
    """``(bands, frames)`` every ``HOP_S``: how fast each band's level rises."""
    hop, out = max(int(HOP_S * rate), 1), []
    for kind, hz in BANDS:
        y = sosfiltfilt(butter(4, hz, kind, fs=rate, output="sos"), mono).astype(np.float32)
        level = np.sqrt(np.maximum(uniform_filter1d(y * y, max(int(SMOOTH_S * rate), 1))[::hop], 0.0))
        out.append(np.maximum(np.diff(level, prepend=level[:1]), 0.0))
    return np.stack(out)


def profiles(mono: np.ndarray, rate: int, lines: np.ndarray) -> np.ndarray:
    """``(bars, bands, STEPS)``: the strongest rise about each sixteenth; ``lines``: the second of every bar line, one more
    than there are bars."""
    rises, per_s = _rises(np.asarray(mono, np.float32), rate), rate / max(int(HOP_S * rate), 1)
    out = np.zeros((len(lines) - 1, len(BANDS), STEPS))
    for bar, (a, b) in enumerate(zip(lines[:-1], lines[1:])):
        step = (b - a) / STEPS
        for k in range(STEPS):
            lo, hi = (int(round((a + (k + side) * step) * per_s)) for side in (-0.5, 0.5))
            part = rises[:, max(lo, 0):max(hi, 0)]
            if part.shape[1]:
                out[bar, :, k] = part.max(axis=1)
    return out


def _like(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Correlation along the last axis; 0 where either side is flat."""
    a, b = a - a.mean(axis=-1, keepdims=True), b - b.mean(axis=-1, keepdims=True)
    size = np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1)
    return np.where(size > 1e-12, (a * b).sum(axis=-1) / np.where(size > 1e-12, size, 1.0), 0.0)


def _tells(block: np.ndarray, shift: int) -> np.ndarray:
    """Per band: whether a move by ``shift`` would show."""
    top = block.max(axis=-1)
    heard = (np.ptp(block, axis=-1) > 1e-12) & (top >= FAINT * top.max())
    return heard & (1.0 - _like(block, np.roll(block, shift, axis=-1)) >= TELL)


def _leans(block: np.ndarray, earlier: np.ndarray) -> tuple[int, np.ndarray]:
    """``(shift, bands)``: the move of the earlier profile this block fits better than none, by ``MARGIN`` in at least
    ``BANDS_NEEDED`` bands that can tell it; ``(0, ...)`` where there is no such move."""
    best, found, most = 0, np.zeros(len(BANDS), bool), 0.0
    for shift in SHIFTS:
        gain = _like(block, np.roll(earlier, shift, axis=-1)) - _like(block, earlier)
        votes = _tells(block, shift) & (gain >= MARGIN)
        if votes.sum() >= BANDS_NEEDED and (total := float(gain[votes].sum())) > most:
            best, found, most = shift, votes, total
    return best, found


def _bar_of(bars: np.ndarray, start: int, earlier: np.ndarray, shift: int, votes: np.ndarray) -> int:
    """The bar (from 0) about ``start`` at which the move fits best to begin."""
    lo, hi = max(start - BLOCK, FIRST - 1 + 1), min(start + BLOCK, len(bars))
    part = bars[lo:hi]
    gain = (_like(part, np.roll(earlier, shift, axis=-1)) - _like(part, earlier))[:, votes].mean(axis=1)
    return lo + int(np.argmax([gain[k:].sum() - gain[:k].sum() for k in range(len(gain))]))


def read(mono: np.ndarray, rate: int, lines: np.ndarray) -> dict:
    """``{"verdict": "slip" | "ok" | "not known", "bar", "sixteenths", "told", "untold", "blocks", "speaking"}``; ``bar``
    from 1, ``sixteenths`` positive where the sound from there on comes later against the grid than before; ``told`` and
    ``untold``: the sizes of shift (in sixteenths) the song's pattern can and cannot tell."""
    bars = profiles(mono, rate, np.asarray(lines, float))
    weight = bars.sum(axis=(1, 2))
    loud = weight > QUIET * (np.median(weight[weight > 0]) if (weight > 0).any() else 0.0)
    blocks = []                                               # (first bar from 0, mean profile)
    for start in range(FIRST - 1, len(bars), BLOCK):
        here = np.arange(start, min(start + BLOCK, len(bars)))
        if loud[here].sum() >= 4:
            blocks.append((start, bars[here][loud[here]].mean(axis=0)))
    speaks = [(start, p) for start, p in blocks if np.any([_tells(p, s) for s in SHIFTS], axis=0).sum() >= BANDS_NEEDED]
    rest = [p for _, p in blocks[1:]]
    told = [s for s in sorted({abs(s) for s in SHIFTS})
            if rest and sum(_tells(p, s).sum() >= BANDS_NEEDED for p in rest) >= SPEAKING * len(rest)]
    out = {"verdict": "not known", "bar": None, "sixteenths": None, "told": told,
           "untold": sorted({abs(s) for s in SHIFTS} - set(told)), "blocks": len(blocks), "speaking": len(speaks)}
    leaning = False
    for k in range(1, len(speaks)):
        earlier = np.mean([p for _, p in speaks[:k]], axis=0)
        shift, votes = _leans(speaks[k][1], earlier)
        leaning = leaning or shift != 0
        if shift and k + 1 < len(speaks) and _leans(speaks[k + 1][1], earlier)[0] == shift:
            return {**out, "verdict": "slip", "bar": _bar_of(bars, speaks[k][0], earlier, shift, votes) + 1,
                    "sixteenths": int(shift)}
    after = [start for start, _ in blocks[1:]]
    if told and len(speaks) >= 3 and sum(start in after for start, _ in speaks) >= SPEAKING * len(after) and not leaning:
        out["verdict"] = "ok"
    return out
