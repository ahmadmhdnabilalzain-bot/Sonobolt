"""Pull a generated or re-timed layer onto a reference bar grid, anchor by anchor, and say plainly when it cannot be done.

Lesson read in DJAI-299: the MusicGen remixer generates a backing track, finds that track's downbeats, matches each to the nearest
downbeat of the input song, and time-warps the backing with those pairs as anchors (WSOLA, a time-domain stretcher). A match that is
farther than a threshold is replaced by "keep where it is". Two weak spots there: a pinned wrong beat bends its neighbours, and
nothing says when the whole job was hopeless. We keep the idea (anchors between downbeats, warped piece by piece) and change the rest.

Method. ``plan`` pairs each generated downbeat with the nearest reference downbeat within ``tol_s`` (default a quarter of a bar).
A pair is dropped, not pinned, when two generated beats want the same reference beat and it is not the nearer, when it would cross
a neighbour, or when it is out of range; the warp then runs straight through the gap. The plan reports how many beats matched,
the least and most stretch any piece needs, and ``ok``: at least 70 % matched and every piece between ``1/max_ratio`` and
``max_ratio``. ``lock`` renders the warp with ``stretch.warp`` (resampling for ratios within 2 % of 1, Rubber Band beyond), shifts the
start so the first anchor lands exactly, and leaves the head and tail at their own speed.

Limits. It needs two downbeat lists that are already right; it cannot repair a wrong bar count, and a half-bar mix-up in the
generated grid passes as long as the beats are near ones. Stretching a layer by more than about 10 % damages it, so ``max_ratio``
defaults to 1.15. The audio is only as good as the stretcher: pitch moves with varispeed ratios (within 2 %: up to 35 cents).
Measured on synthetic click tracks only; no real generated audio exists here yet.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..stretch import warp

MIN_MATCHED = 0.7
MAX_RATIO = 1.15


@dataclass
class LockPlan:
    pairs: list[tuple[float, float]]            # (generated time, reference time) in seconds, increasing in both
    matched_share: float                        # share of generated downbeats that kept a pair
    min_ratio: float                            # smallest and largest source/reference length of a piece between pairs
    max_ratio: float
    ok: bool
    reasons: list[str] = field(default_factory=list)


def plan(gen_downbeats, ref_downbeats, tol_s: float | None = None, max_ratio: float = MAX_RATIO,
         min_matched: float = MIN_MATCHED) -> LockPlan:
    g = np.asarray(gen_downbeats, float)
    r = np.asarray(ref_downbeats, float)
    if len(g) < 2 or len(r) < 2:
        return LockPlan([], 0.0, 1.0, 1.0, False, ["needs at least two downbeats on each side"])
    if np.any(np.diff(g) <= 0) or np.any(np.diff(r) <= 0):
        raise ValueError("downbeats must be strictly increasing")
    tol = tol_s if tol_s is not None else 0.25 * float(np.median(np.diff(r)))
    j = np.abs(g[:, None] - r[None, :]).argmin(axis=1)
    cand = [(i, int(j[i])) for i in range(len(g)) if abs(g[i] - r[j[i]]) <= tol]
    best: dict[int, int] = {}                   # reference beat -> the nearer generated beat
    for i, jj in cand:
        if jj not in best or abs(g[i] - r[jj]) < abs(g[best[jj]] - r[jj]):
            best[jj] = i
    pairs: list[tuple[float, float]] = []
    for jj in sorted(best):
        gi, rj = float(g[best[jj]]), float(r[jj])
        if pairs and (gi <= pairs[-1][0] or rj <= pairs[-1][1]):
            continue
        pairs.append((gi, rj))
    share = len(pairs) / len(g)
    ratios = [(a1 - a0) / (b1 - b0) for (a0, b0), (a1, b1) in zip(pairs, pairs[1:])]
    lo, hi = (min(ratios), max(ratios)) if ratios else (1.0, 1.0)
    reasons = []
    if len(pairs) < 2:
        reasons.append("fewer than two beats matched")
    if share < min_matched:
        reasons.append(f"only {share:.0%} of the generated downbeats matched a reference downbeat")
    if ratios and (lo < 1 / max_ratio or hi > max_ratio):
        reasons.append(f"a piece needs {lo:.3f}x to {hi:.3f}x: past the {max_ratio:.2f}x limit")
    return LockPlan(pairs, share, lo, hi, not reasons, reasons)


def lock(pcm: np.ndarray, rate: int, plan_: LockPlan, keep_pitch: bool = False) -> np.ndarray:
    """Warp stereo float PCM (frames, 2) so its anchors land on the reference times. Output frame 0 is reference time 0 and the
    output ends where the source's tail ends after the last anchor. Raises ValueError if the plan has fewer than two pairs."""
    if len(plan_.pairs) < 2:
        raise ValueError("a lock needs at least two anchor pairs")
    x = np.asarray(pcm, np.float32)
    if x.ndim == 1:
        x = np.repeat(x[:, None], 2, axis=1)
    s = [int(round(a * rate)) for a, _ in plan_.pairs]
    o = [int(round(b * rate)) for _, b in plan_.pairs]
    shift = o[0] - s[0]
    if shift > 0:                                # the source starts late: silence in front brings it to its slot
        x = np.concatenate([np.zeros((shift, x.shape[1]), np.float32), x])
        s = [v + shift for v in s]
    elif shift < 0:                              # the source starts early: its head is cut
        x = x[-shift:]
        s = [v + shift for v in s]
    bounds, lens = [0], []
    if o[0] > 0:                                 # head: same speed, first anchor already in place
        bounds.append(s[0])
        lens.append(o[0])
    for k in range(1, len(s)):
        bounds.append(s[k])
        lens.append(o[k] - o[k - 1])
    tail = len(x) - s[-1]
    if tail > 0:
        bounds.append(len(x))
        lens.append(tail)
    if any(n <= 0 for n in lens) or any(b1 <= b0 for b0, b1 in zip(bounds, bounds[1:])):
        raise ValueError("anchors do not give increasing pieces")
    return warp(x, bounds, lens, rate, keep_pitch)


def alignment_error_ms(downbeats, reference) -> dict:
    """How far each downbeat sits from the nearest reference downbeat, in milliseconds: median, 95th percentile and worst."""
    a, r = np.asarray(downbeats, float), np.asarray(reference, float)
    if not len(a) or not len(r):
        return {"median_ms": None, "p95_ms": None, "max_ms": None}
    d = np.abs(a[:, None] - r[None, :]).min(axis=1) * 1000.0
    return {"median_ms": round(float(np.median(d)), 2), "p95_ms": round(float(np.percentile(d, 95)), 2),
            "max_ms": round(float(d.max()), 2)}
