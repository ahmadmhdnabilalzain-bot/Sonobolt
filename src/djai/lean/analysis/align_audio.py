"""Audio-to-audio offset finder (PR-9, docs/analysis/ANALYSIS-SPEC.md): coarse cross-correlation plus drift windows.

Used to prove that a clean render is sample-aligned with the original everywhere outside the cut spans, and
(later) for stem-sum QA. Sign convention: a positive lag means ``test`` is LATE, i.e. ``test[n] ~ ref[n - lag]``.

Method: ``find_offset`` correlates a few loud 20 s excerpts of ``ref`` against the matching, widened excerpts of
``test`` (FFT, normalised by the energy of the overlapped test samples) and returns the lag of the best excerpt
and how many excerpts agree. ``drift_windows`` then cuts the signal into windows (default 2 s), skips silent ones and
any window that touches an excluded span (plus a margin), and finds each window's lag within a small search range
around the coarse offset; a clock drift shows as lags that grow with time. ``prove_aligned`` runs both and states
a verdict: offset 0 and every window lag 0. Lags are whole samples, refined to a fraction of a sample by parabolic
interpolation of the correlation peak (reported, never used for the verdict).

Limits: the correlation needs content that is not periodic over the search range (a bare click track or a steady
tone can give several equal peaks; ``peak_ratio`` says how clear the winner is). A window that is all noise-like
content has a sharp peak; a very quiet window is skipped, not passed. Whole-sample accuracy only.
"""
from __future__ import annotations

import numpy as np

_EPS = 1e-20


def _mono(x: np.ndarray) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    return a.mean(axis=1) if a.ndim == 2 else a


def _next_pow2(n: int) -> int:
    return 1 << max(1, (n - 1).bit_length())


def xcorr_lag(ref: np.ndarray, test: np.ndarray, start: int, length: int, search: int) -> dict:
    """Lag of ``test`` against ``ref`` over ``ref[start:start+length]``, searched within +-``search`` samples.

    Returns ``{"lag", "lag_frac", "corr", "peak_ratio"}`` or None when the excerpt is silent or out of range.
    corr is the normalised correlation at the peak (1.0 = identical shape); peak_ratio is peak / second-best peak
    outside +-2 samples of it (1.0 = ambiguous, large = clear)."""
    ref, test = _mono(ref), _mono(test)
    start = max(0, int(start))
    length = min(int(length), len(ref) - start)
    lo = start - search
    if length <= 2 * search + 16 or lo < 0 or start + length + search > len(test):
        return None
    x = ref[start:start + length]
    y = test[lo:start + length + search]
    ex = float(np.dot(x, x))
    if ex < 1e-12:
        return None
    nfft = _next_pow2(len(x) + len(y))
    cc = np.fft.irfft(np.fft.rfft(y, nfft) * np.conj(np.fft.rfft(x, nfft)), nfft)[:2 * search + 1]
    cs = np.concatenate(([0.0], np.cumsum(y * y)))
    ey = cs[length:length + 2 * search + 1] - cs[:2 * search + 1]
    norm = cc / (np.sqrt(ex * np.maximum(ey, 0.0)) + _EPS)
    k = int(np.argmax(norm))
    frac = 0.0
    if 0 < k < len(norm) - 1:
        a, b, c = norm[k - 1], norm[k], norm[k + 1]
        den = a - 2 * b + c
        frac = float(0.5 * (a - c) / den) if abs(den) > 1e-12 else 0.0
    rest = np.concatenate((norm[:max(0, k - 2)], norm[k + 3:]))
    second = float(rest.max()) if rest.size else 0.0
    return {"lag": k - search, "lag_frac": k - search + frac, "corr": float(norm[k]),
            "peak_ratio": float(norm[k] / second) if second > 1e-9 else float("inf")}


def find_offset(ref: np.ndarray, test: np.ndarray, sr: int, *, max_ms: float = 250.0, excerpt_s: float = 20.0,
                excerpts: int = 3) -> dict:
    """Coarse offset of ``test`` against ``ref`` in samples, from up to ``excerpts`` loud excerpts.

    Returns ``{"offset_samples", "offset_ms", "corr", "agree", "tried", "excerpts": [...]}``; ``offset_samples`` is
    None when no excerpt had usable content. ``agree`` is how many excerpts gave the winning lag."""
    r, t = _mono(ref), _mono(test)
    search = int(round(max_ms * sr / 1000.0))
    length = int(min(excerpt_s * sr, len(r) - 2 * search, len(t) - 2 * search))
    if length <= 2 * search + 16:
        return {"offset_samples": None, "offset_ms": None, "corr": None, "agree": 0, "tried": 0, "excerpts": []}
    nblk = max(1, (len(r) - search - length) // max(1, length // 2))
    hop = max(1, length // 2)
    starts = [search + i * hop for i in range(nblk) if search + i * hop + length + search <= len(t)]
    power = [float(np.mean(r[s:s + length] ** 2)) for s in starts]
    chosen = sorted(np.argsort(power)[::-1][:excerpts])
    found = []
    for i in chosen:
        got = xcorr_lag(r, t, starts[i], length, search)
        if got is not None:
            found.append({"start_s": starts[i] / sr, **got})
    if not found:
        return {"offset_samples": None, "offset_ms": None, "corr": None, "agree": 0, "tried": 0, "excerpts": []}
    lags = [f["lag"] for f in found]
    best = max(set(lags), key=lambda v: (lags.count(v), max(f["corr"] for f in found if f["lag"] == v)))
    top = max((f for f in found if f["lag"] == best), key=lambda f: f["corr"])
    return {"offset_samples": int(best), "offset_ms": best * 1000.0 / sr, "corr": top["corr"],
            "agree": lags.count(best), "tried": len(found), "excerpts": found}


def drift_windows(ref: np.ndarray, test: np.ndarray, sr: int, *, offset: int = 0, win_s: float = 2.0,
                  search_ms: float = 5.0, exclude=(), margin_ms: float = 10.0, min_corr: float = 0.5) -> list[dict]:
    """Per-window lag of ``test`` against ``ref`` around ``offset`` samples.

    ``exclude`` is a list of ``(start_s, end_s)`` (or dicts with start_s/end_s) that windows must not touch
    (+``margin_ms``). Silent windows and windows whose peak correlation is below ``min_corr`` get
    ``usable: False`` (reported, not counted). Each entry: t_s, lag (samples, relative to ``offset``), lag_frac,
    corr, peak_ratio, usable."""
    r, t = _mono(ref), _mono(test)
    shift = int(offset)
    t = np.roll(t, -shift) if shift else t        # undo the coarse offset; the wrapped edge is never inside a window
    search = int(round(search_ms * sr / 1000.0))
    win = int(round(win_s * sr))
    skip = []
    for s in exclude:
        a, b = (s["start_s"], s["end_s"]) if isinstance(s, dict) else s
        skip.append((int((a - margin_ms / 1000.0) * sr), int((b + margin_ms / 1000.0) * sr)))
    out = []
    pos = search + max(0, -shift)
    guard = max(0, shift)
    while pos + win + search <= min(len(r), len(t)) - guard:
        if any(pos < b and pos + win > a for a, b in skip):
            pos += win
            continue
        got = xcorr_lag(r, t, pos, win, search)
        if got is None:
            out.append({"t_s": pos / sr, "usable": False, "reason": "silent"})
        else:
            out.append({"t_s": pos / sr, **got, "usable": bool(got["corr"] >= min_corr)})
        pos += win
    return out


def prove_aligned(ref: np.ndarray, test: np.ndarray, sr: int, spans=(), *, max_ms: float = 250.0, win_s: float = 2.0,
                  search_ms: float = 5.0, min_windows: int = 1) -> dict:
    """Verdict that ``test`` is sample-aligned with ``ref`` outside ``spans`` (dicts with start_s/end_s).

    ``aligned`` is True when the coarse offset is 0, at least ``min_windows`` windows were usable and every usable
    window's lag is 0. The coarse excerpts are chosen blind to the spans; windows that touch a span are skipped."""
    coarse = find_offset(ref, test, sr, max_ms=max_ms)
    off = coarse["offset_samples"]
    wins = drift_windows(ref, test, sr, offset=off or 0, win_s=win_s, search_ms=search_ms, exclude=list(spans))
    usable = [w for w in wins if w.get("usable")]
    lags = [w["lag"] for w in usable]
    drift = int(max((abs(v) for v in lags), default=0))
    slope = None
    if len(usable) >= 3:
        slope = float(np.polyfit([w["t_s"] for w in usable], lags, 1)[0])      # samples per second
    ok = off == 0 and len(usable) >= min_windows and drift == 0
    return {"aligned": bool(ok), "offset_samples": off, "offset_ms": coarse["offset_ms"], "offset_corr": coarse["corr"],
            "offset_agree": f"{coarse['agree']}/{coarse['tried']}", "windows": len(wins), "windows_usable": len(usable),
            "max_abs_drift_samples": drift, "drift_samples_per_s": slope,
            "limits": "whole-sample lags from normalised cross-correlation; silent or span-touching windows are skipped"}
