"""Audio-side tempo estimator: octave-band envelopes summed, then an autocorrelation (BUILD-LIST item 14, second
estimator; study bpm-detectors-1 A1, A5, A8, B4). It reads **audio**, where ``xcheck_tempo`` reads onset times, so
the two are different views of one job; both report into ``bpm.xcheck_tempo``.

1. ``dwt_envelope``: four Daubechies-4 analysis levels (own filter taps, written from the public coefficient
   table), each band rectified, brought to one rate (fs / 16) by block means and mean-removed, the bands and the
   final approximation summed. **No per-band normalisation**: the study measured that as worse.
2. ``acf_candidates``: un-normalised autocorrelation (the triangular bias is useful; normalising by N - L made
   octave errors worse), the top-K peaks in 40-220 BPM with parabolic refinement. Each candidate carries
   ``support_2x`` = ACF at twice the lag over its own peak and ``support_half`` = ACF at half the lag over it.
3. ``estimate``: the candidates go through the existing tempo prior and window fold
   (``bpm_window.fold_to_window``), never straight to a reported value: the raw argmax reads 172 BPM accented and
   half-time patterns as 86 (the study's table).
4. ``windowed``: 6 s windows with a 1.5 s hop; windows the silence audit marks invalid are skipped (not
   zero-filled); the per-window tempos are aggregated in log2 space (``bpm_window.aggregate_windows``), with an
   agreement share and a tempo-change flag. Agreement measures stability, not correctness: a consistently wrong
   octave also agrees.

Heuristic scores, not probabilities. Measured only on synthetic audio (``tests/test_analysis_tempo_acf.py``)."""
from __future__ import annotations

import numpy as np

from . import audit, bpm_window

LEVELS = 4
DB4 = np.array([0.2303778133088964, 0.7148465705529154, 0.6308807679298587, -0.02798376941685985,
                -0.18703481171888114, 0.030841381835986965, 0.032883011666982945, -0.010597401784997278])
DB4_HIGH = DB4[::-1] * np.array([1, -1] * 4)             # quadrature mirror of the scaling filter
LO_BPM, HI_BPM = 40.0, 220.0
TOP_K = 4
WIN_S, HOP_S = 6.0, 1.5
MIN_WINDOWS = 3
AMBIGUOUS_SCORE = 0.75          # another octave of the value, inside the window, with this share of the best peak
CHANGE_RUN = 3                  # consecutive windows in each cluster that make a tempo change


def _halve(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """One analysis level: (approximation, detail), each decimated by two."""
    lo = np.convolve(x, DB4)[: len(x) + len(DB4) - 1][::2]
    hi = np.convolve(x, DB4_HIGH)[: len(x) + len(DB4) - 1][::2]
    return lo, hi


def dwt_envelope(x, rate: int) -> tuple[np.ndarray, float]:
    """``(envelope, envelope_rate)`` with ``envelope_rate = rate / 2**LEVELS``. Mono mean of multichannel input."""
    y = np.asarray(x, np.float64)
    y = y.mean(axis=1) if y.ndim == 2 else y
    step = 2 ** LEVELS
    n = len(y) // step
    if n < 8:
        return np.zeros(0), rate / step
    total = np.zeros(n)
    approx = y
    for level in range(LEVELS):
        approx, detail = _halve(approx)
        band = np.abs(detail)
        k = 2 ** (LEVELS - level - 1)                      # block-mean down to the common rate
        m = min(len(band) // k, n)
        pooled = band[: m * k].reshape(m, k).mean(axis=1)
        pooled = pooled - pooled.mean()
        total[:m] += pooled
    m = min(len(approx), n)
    last = np.abs(approx[:m])
    total[:m] += last - last.mean()                        # the final approximation, as the study describes
    return total, rate / step


def acf_candidates(env, env_rate: float, *, lo: float = LO_BPM, hi: float = HI_BPM, k: int = TOP_K) -> list[dict]:
    """Top-``k`` ACF peaks as ``[{bpm, score, support_2x, support_half}]``, best first; ``[]`` for a flat or
    short envelope. ``score`` is the peak over the zero-lag value; supports are relative to the peak itself."""
    e = np.asarray(env, float)
    if len(e) < 16 or not np.any(e):
        return []
    n = 1 << int(np.ceil(np.log2(2 * len(e))))
    f = np.fft.rfft(e - e.mean(), n)
    acf = np.fft.irfft(f * np.conj(f), n)[: len(e)]
    if acf[0] <= 0:
        return []
    lag_lo, lag_hi = int(np.floor(env_rate * 60.0 / hi)), int(np.ceil(env_rate * 60.0 / lo))
    lag_hi = min(lag_hi, len(acf) - 2)
    if lag_lo < 2 or lag_hi <= lag_lo:
        return []
    seg = acf[lag_lo:lag_hi + 1]
    peaks = [i + lag_lo for i in range(1, len(seg) - 1) if seg[i] > seg[i - 1] and seg[i] >= seg[i + 1] and seg[i] > 0]
    peaks.sort(key=lambda i: -acf[i])

    def at(lag: float) -> float:
        i = int(round(lag))
        return float(acf[i]) if 0 <= i < len(acf) else 0.0

    out: list[dict] = []
    for i in peaks:
        a, b, c = acf[i - 1], acf[i], acf[i + 1]
        d = a - 2 * b + c
        off = 0.0 if d == 0 else float(np.clip(0.5 * (a - c) / d, -1, 1))
        lag = i + off
        bpm = 60.0 * env_rate / lag
        if any(abs(bpm / o["bpm"] - 1) < 0.03 for o in out):      # a wide peak is one candidate
            continue
        pk = float(b - 0.25 * (a - c) * off)
        out.append({"bpm": round(bpm, 3), "score": round(pk / acf[0], 4),
                    "support_2x": round(max(at(2 * lag), 0.0) / pk, 4),
                    "support_half": round(max(at(lag / 2), 0.0) / pk, 4)})
        if len(out) >= k:
            break
    return out


def estimate(x, rate: int, *, window: tuple[float, float] | None = None, rhythm: str | None = None) -> dict:
    """One tempo for a clip: candidates -> prior and fold. ``{bpm, detected, factor, reason, octave_ambiguous, alternate,
    candidates}`` (ambiguous: another octave inside the window holds >= 75 % of the best peak; the ACF alone
    cannot say 86 from 172 on accented or half-time patterns) or a ``not_run`` marker (silence, too short). ``window`` defaults to the 70-180 default window."""
    env, er = dwt_envelope(x, rate)
    cands = acf_candidates(env, er)
    if not cands:
        return {"status": "not_run", "reason": "silent, flat or too short for an autocorrelation"}
    lo, hi = window or tuple(bpm_window.default_window())
    best = cands[0]
    # the evidence for each octave of the best candidate is the ACF peak nearest that tempo, relative to the best
    support = {f: {"acf": _acf_near(cands, best["bpm"] * f), "fourier": 1.0} for f in bpm_window.OCTAVES}
    value, factor, reason = bpm_window.fold_to_window(best["bpm"], lo, hi, support=support, rhythm=rhythm)
    other = next((c for c in cands[1:] if lo <= c["bpm"] <= hi and c["score"] >= AMBIGUOUS_SCORE * best["score"]
                  and any(abs(c["bpm"] / (value * f) - 1) < 0.03 for f in (2.0, 0.5))), None)
    return {"bpm": round(value, 3), "detected": best["bpm"], "factor": factor, "reason": reason,
            "octave_ambiguous": other is not None, "alternate": other["bpm"] if other else None,
            "candidates": cands}


def _acf_near(cands: list[dict], bpm: float) -> float:
    """Score of the candidate within 3 % of ``bpm`` (0 if none), over the best candidate's score."""
    top = cands[0]["score"] or 1.0
    hit = [c["score"] for c in cands if abs(c["bpm"] / bpm - 1) < 0.03]
    return max(hit, default=0.0) / top


def windowed(x, rate: int, *, win_s: float = WIN_S, hop_s: float = HOP_S, report: dict | None = None) -> dict:
    """Per-window tempos, skipping silent windows, aggregated octave-aware.

    ``report`` is ``audit.silence_report(x, rate)`` (computed here when absent); a window is skipped when
    ``audit.window_valid`` says it is mostly silent. Returns ``{bpm, agreement, octave_ambiguous, clusters,
    windows: [{start_s, bpm}], skipped, tempo_change, change_points}`` or a ``not_run`` marker (fewer than
    ``MIN_WINDOWS`` valid windows). ``agreement`` = share of valid windows in the winning cluster; a flat or
    consistently wrong octave still reads 1.0."""
    y = np.asarray(x, np.float64)
    y = y.mean(axis=1) if y.ndim == 2 else y
    rep = report if report is not None else audit.silence_report(y, rate)
    w, h = int(win_s * rate), int(hop_s * rate)
    wins, skipped = [], 0
    for a in range(0, max(len(y) - w, -1) + 1, h):
        s0 = a / rate
        if not audit.window_valid(rep, s0, s0 + win_s):
            skipped += 1
            continue
        est = estimate(y[a:a + w], rate)
        if "bpm" in est:
            wins.append({"start_s": round(s0, 3), "bpm": est["bpm"]})
        else:
            skipped += 1
    if len(wins) < MIN_WINDOWS:
        return {"status": "not_run", "reason": f"fewer than {MIN_WINDOWS} valid windows ({skipped} skipped)"}
    agg = bpm_window.aggregate_windows([v["bpm"] for v in wins])
    changes = _change_points(wins, agg)
    return {"bpm": agg["bpm"], "agreement": agg["agreement"], "octave_ambiguous": agg["octave_ambiguous"],
            "clusters": agg["clusters"], "windows": wins, "skipped": skipped, "tempo_change": bool(changes),
            "change_points": changes,
            "limits": ["Stability, not correctness: a consistently wrong octave also agrees.",
                       "Measured only on synthetic audio; windows and thresholds are provisional."]}


def _change_points(wins: list[dict], agg: dict) -> list[float]:
    """Start times where a run of ``CHANGE_RUN`` windows in one tempo cluster is followed by a run in another
    that is not an octave of it (an octave split is ambiguity, not a change)."""
    ids = [bpm_window.cluster_of(v["bpm"], agg["clusters"]) for v in wins]
    runs, start = [], 0
    for i in range(1, len(ids) + 1):
        if i == len(ids) or ids[i] != ids[start]:
            if i - start >= CHANGE_RUN:
                runs.append((ids[start], start))
            start = i
    out = []
    for (c1, _), (c2, s2) in zip(runs, runs[1:]):
        r = agg["clusters"][c2]["bpm"] / agg["clusters"][c1]["bpm"]
        if not any(abs(np.log2(r) - k) < 0.08 for k in (-1, 0, 1)):
            out.append(wins[s2]["start_s"])
    return out
