"""Bounded tempo map, headline BPM, tempo-change flag and loop-length cross-check (BUILD-LIST items 12, 13, 15).

Pure functions of beat times and numbers, tested on synthetic grids.

* ``segments`` (item 12; study 359 F2): flatten any beat list into constant-tempo pieces. A piece grows while a
  least-squares line ``t = t0 + k * period`` through its beats predicts every beat within ``eps_ms``; on a breach
  it closes before the offending beat. Every piece stores its own ``max_err_ms``; ``eps_ms`` is the bound. The
  bound is on the reconstructed beat times inside pieces, not on the gap between two pieces.
* ``headline`` (item 12; 359 F3): one number and a range for a dynamic track: beat-weighted mean of the per-beat
  tempo, and the 5th and 95th percentile as min and max so one noisy beat does not set them.
* ``tempo_change_flags`` (item 13; 349 G7, 360 F3): local windows of the beat list, flag only. A *tempo change*
  is a jump of the windowed least-squares tempo; a *phase jump* is the same tempo with the next window's beats
  displaced from the previous window's line by a sizeable part of a beat. Both are located to a beat by a
  two-line change-point fit.
* ``bpm_from_length`` / ``loop_check`` / ``snap_to_whole_bars`` (item 15; 355 20, 358 11, 361 16): for short loops
  whose length is a whole number of bars, the tempo follows from the length. Used as a cross-check that can mark
  a tracker value low-confidence, never to overwrite it.
* ``compare_estimates``: the hook for the second independent estimator (item 14, pending the VirtualDJ /
  music-tempo study). It only classifies how two tempos relate.

Constants are provisional and were not tuned on audio. Flags are heuristics, not probabilities.
"""
from __future__ import annotations

import math

import numpy as np

EPS_MS = 2.0                      # default bound on a piece's reconstruction error (study 359 F2)
MIN_PIECE_BEATS = 2
STORE_MARGIN_S = 0.00015          # eps is reduced by this so start_s (10 us) and period_s (10 ns) rounding stays inside it
WINDOW_S = 16.0                   # local window for the change flags (study 349 G7)
TEMPO_JUMP_BPM = 1.0              # and at least TEMPO_JUMP_FRAC of the tempo
TEMPO_JUMP_FRAC = 0.01
PHASE_JUMP_BEATS = 0.15           # displacement, in beats, of the next window against the previous line
PHASE_JUMP_MIN_MS = 40.0
LOOP_BARS = (1, 2, 4, 8)
LOOP_TOL = 0.015                  # tracker vs candidate (355 20)
LOOP_MAX_S = 20.0
SNAP_BAR_TOL = 0.05               # absolute error in bars (358 11)
SNAP_TEMPO_TOL = 0.05


# --------------------------------------------------------------------------------------- tempo map
def _line(t: np.ndarray) -> tuple[float, float, float]:
    """Least-squares ``t = t0 + k * period`` for ``k = 0..n-1``; returns ``(t0, period, max_abs_err_s)``."""
    n = len(t)
    k = np.arange(n, dtype=float)
    kb, tb = k.mean(), t.mean()
    den = float(((k - kb) ** 2).sum())
    period = float(((k - kb) * (t - tb)).sum() / den) if den > 0 else float(t[-1] - t[0])
    t0 = float(tb - period * kb)
    return t0, period, float(np.abs(t - (t0 + period * k)).max())


def segments(beats, *, eps_ms: float = EPS_MS) -> list[dict]:
    """Greedy constant-tempo pieces of ``beats`` (see module doc). Each piece:
    ``{start_s, end_s, bpm, start_beat, n_beats, max_err_ms}`` (``start_s``/``end_s`` are its first and last beat
    of the fitted line, ``bpm`` is 60 / fitted period to 3 decimals, ``period_s`` the period to 10 ns,
    ``max_err_ms`` the largest miss of a detected beat inside the piece). One beat or none: no pieces."""
    t = np.sort(np.asarray(beats, float))
    n = len(t)
    if n < 2:
        return []
    eps = max(eps_ms / 1000.0 - STORE_MARGIN_S, 1e-5)     # leave room for the rounding of the stored fields
    out, a = [], 0
    while a < n:
        if n - a < MIN_PIECE_BEATS:      # a lone trailing beat: its own piece, previous period, error 0
            prev = out[-1]
            out.append({"start_s": round(float(t[a]), 5), "end_s": round(float(t[a]), 5), "bpm": prev["bpm"],
                        "period_s": prev["period_s"], "start_beat": int(a), "n_beats": 1, "max_err_ms": 0.0,
                        "_t0": float(t[a]), "_period": prev["_period"]})
            break
        b = a + MIN_PIECE_BEATS          # exclusive end; two beats always fit exactly
        best = _line(t[a:b])
        while b < n:
            cand = _line(t[a:b + 1])
            if cand[2] > eps:
                break
            best, b = cand, b + 1
        t0, period, err = best
        out.append({"start_s": round(float(t0), 5), "end_s": round(float(t0 + period * (b - a - 1)), 5),
                    "bpm": round(60.0 / period, 3), "period_s": round(float(period), 8),
                    "start_beat": int(a), "n_beats": int(b - a),
                    "max_err_ms": round(err * 1000, 3), "_t0": t0, "_period": period})
        a = b
    return out


def reconstruct(pieces: list[dict], n_beats: int | None = None) -> np.ndarray:
    """Beat times implied by ``pieces`` (each piece steps its fitted period from its fitted start). Works on the
    unrounded fit stored by ``segments``; for a rounded record use ``reconstruct_rounded``."""
    out = []
    for p in pieces:
        out.extend(p["_t0"] + p["_period"] * np.arange(p["n_beats"]))
    return np.asarray(out[:n_beats] if n_beats else out, float)


def reconstruct_rounded(pieces: list[dict]) -> np.ndarray:
    """Beat times a reader gets from the *stored* fields only: ``start_s`` plus ``k * period_s``. Differs from
    ``reconstruct`` by the rounding of ``start_s`` and ``period_s``."""
    out = []
    for p in pieces:
        out.extend(p["start_s"] + p["period_s"] * np.arange(p["n_beats"]))
    return np.asarray(out, float)


def tempo_map_block(beats, *, eps_ms: float = EPS_MS) -> dict:
    """The record sub-block ``bpm.tempo_map_bounded``: pieces without private fields, ``eps_ms``, the largest
    error actually reached (``max_err_ms``, measured on the reconstruction from the *stored* fields, so the
    rounding is included) and a ``method``/``limits`` note."""
    t = np.sort(np.asarray(beats, float))
    pieces = segments(t, eps_ms=eps_ms)
    if not pieces:
        return {"status": "not_run", "reason": "fewer than two beats"}
    rec = reconstruct_rounded(pieces)
    used = t[:len(rec)]
    realised = float(np.abs(rec - used).max() * 1000) if len(rec) else 0.0
    return {"eps_ms": eps_ms, "max_err_ms": round(realised, 3),
            "pieces": [{k: v for k, v in p.items() if not k.startswith("_")} for p in pieces],
            "method": "greedy least-squares pieces; a piece closes before the first beat the line misses by eps_ms",
            "limits": ["The bound covers beats inside pieces as stored (start_s to 10 us, period_s to 10 ns).",
                       "Tight eps on frame-quantised beats gives many short pieces; eps is a reader's choice."]}


# --------------------------------------------------------------------------------------- headline
def per_beat_tempo(beats, pieces: list[dict] | None = None) -> np.ndarray:
    """Tempo at every beat: the piece's BPM when ``pieces`` are given, else from a centred 5-beat span (a single
    interval is too noisy on frame-quantised beats). Length equals ``len(beats)``."""
    t = np.sort(np.asarray(beats, float))
    n = len(t)
    if n < 2:
        return np.zeros(n)
    if pieces:
        out = np.empty(n)
        for p in pieces:
            out[p["start_beat"]:p["start_beat"] + p["n_beats"]] = p["bpm"]
        last = pieces[-1]["start_beat"] + pieces[-1]["n_beats"]
        out[last:] = pieces[-1]["bpm"]
        return out
    h = 2
    lo = np.clip(np.arange(n) - h, 0, n - 1)
    hi = np.clip(np.arange(n) + h, 0, n - 1)
    return 60.0 * (hi - lo) / np.maximum(t[hi] - t[lo], 1e-9)


def headline(beats, *, mode: str = "dynamic", value: float | None = None, pieces: list[dict] | None = None) -> dict:
    """``{average, min, max, average_time_weighted, method}``. ``average`` is the plain mean of the per-beat
    tempo (what rekordbox calls the average BPM); ``average_time_weighted`` = total beats / total time (the
    tempo a clock would measure). ``min``/``max`` are the 5th and 95th percentile of the per-beat tempo. A
    ``static`` grid with ``value`` reports it three times."""
    t = np.sort(np.asarray(beats, float))
    if len(t) < 2:
        return {"status": "not_run", "reason": "fewer than two beats"}
    true_avg = 60.0 * (len(t) - 1) / float(t[-1] - t[0])
    if mode == "static":
        v = round(float(value if value is not None else true_avg), 3)
        return {"average": v, "min": v, "max": v, "average_time_weighted": round(true_avg, 3),
                "method": "static grid: one tempo"}
    tb = per_beat_tempo(t, pieces)
    return {"average": round(float(tb.mean()), 3), "min": round(float(np.percentile(tb, 5)), 3),
            "max": round(float(np.percentile(tb, 95)), 3), "average_time_weighted": round(true_avg, 3),
            "method": "mean of the per-beat tempo; min/max = 5th/95th percentile of it"}


# ------------------------------------------------------------------------------ tempo-change flag
def _windows(t: np.ndarray, window_s: float) -> list[tuple[int, int]]:
    """Non-overlapping beat-index ranges of about ``window_s`` seconds (at least 8 beats)."""
    out, a = [], 0
    while a < len(t):
        b = int(np.searchsorted(t, t[a] + window_s, side="left"))
        b = max(b, a + 8)
        if len(t) - b < 8:
            b = len(t)
        if b - a >= 8:
            out.append((a, b))
        a = b
    return out


def _change_point(t: np.ndarray, a: int, b: int) -> int:
    """Index in ``[a + 3, b - 3]`` where two lines through ``t[a:j]`` and ``t[j:b]`` fit best."""
    best, bj = math.inf, (a + b) // 2
    for j in range(a + 3, b - 2):
        sse = 0.0
        for lo, hi in ((a, j), (j, b)):
            seg = t[lo:hi]
            t0, per, _ = _line(seg)
            sse += float(((seg - (t0 + per * np.arange(len(seg)))) ** 2).sum())
        if sse < best:
            best, bj = sse, j
    return bj


def _classify(t: np.ndarray, j: int, span: int = 24) -> dict | None:
    """Fit a line on up to ``span`` beats before beat ``j`` and after it; ``None`` if either side has < 6 beats.
    ``phase_s`` is where beat ``j`` sits against the earlier line extended one period, wrapped to +-half a period."""
    pre, post = t[max(0, j - span):j], t[j:j + span]
    if len(pre) < 6 or len(post) < 6:
        return None
    t0p, perp, _ = _line(pre)
    _, pern, _ = _line(post)
    phase = float(t[j] - (t0p + perp * len(pre)))
    phase -= perp * round(phase / perp)
    return {"before_bpm": 60.0 / perp, "after_bpm": 60.0 / pern, "phase_s": phase, "period_s": perp}


def tempo_change_flags(beats, *, window_s: float = WINDOW_S, other_points=None) -> dict:
    """Flag a tempo change or a phase jump from local windows of ``beats``. Flag only: nothing is changed.

    A window boundary whose windowed tempo or boundary phase looks odd is *located* to a beat by a two-line
    change-point fit, then classified on the lines either side of that beat: ``tempo_change`` if the two tempos
    differ by more than 1 BPM and 1 %, else ``phase_jump`` if the beat sits more than 0.15 of a beat (and 40 ms)
    off the earlier line, else dropped (a window that merely straddled a change). Returns ``{flag, tempo_change,
    phase_jump, events: [{kind, at_s, beat_index, before_bpm, after_bpm, phase_ms}], windows, method, limits}``;
    ``flag`` is ``none``, ``tempo_change``, ``phase_jump``, ``both`` or ``not_enough_beats``. ``other_points``
    (times of an independent change-point list, such as ``grid.tempo_change_points``) adds ``agreement``."""
    t = np.sort(np.asarray(beats, float))
    wins = _windows(t, window_s) if len(t) >= 16 else []
    base = {"method": f"{window_s:g} s windows of the beat list; boundary located by a two-line change-point fit "
                      "and classified on the lines either side",
            "limits": ["Reads the beat list, not the audio: a wrong detection is invisible here.",
                       f"Thresholds ({TEMPO_JUMP_BPM:g} BPM / {TEMPO_JUMP_FRAC:.0%} tempo, {PHASE_JUMP_BEATS:g} beat "
                       "phase) are provisional and untuned.",
                       "A change shorter than one window may be missed."]}
    if len(wins) < 2:
        return {"flag": "not_enough_beats", "tempo_change": False, "phase_jump": False, "events": [],
                "windows": len(wins), **base}
    fits = [_line(t[a:b]) for a, b in wins]
    events: list[dict] = []
    for i in range(1, len(wins)):
        a, b = wins[i]
        pa, _ = wins[i - 1]
        t0p, perp, _ = fits[i - 1]
        bp, bn = 60.0 / perp, 60.0 / fits[i][1]
        k = np.round((t[a] - t0p) / perp)
        phase_s = float(t[a] - (t0p + perp * k))
        odd = (abs(bn - bp) > max(TEMPO_JUMP_BPM, TEMPO_JUMP_FRAC * bp)
               or abs(phase_s) > max(PHASE_JUMP_BEATS * perp, PHASE_JUMP_MIN_MS / 1000))
        if not odd:
            continue
        j = _change_point(t, pa, b)
        if any(abs(j - e["beat_index"]) <= 4 for e in events):
            continue
        c = _classify(t, j)
        if c is None:
            continue
        if abs(c["after_bpm"] - c["before_bpm"]) > max(TEMPO_JUMP_BPM, TEMPO_JUMP_FRAC * c["before_bpm"]):
            kind = "tempo_change"
        elif abs(c["phase_s"]) > max(PHASE_JUMP_BEATS * c["period_s"], PHASE_JUMP_MIN_MS / 1000):
            kind = "phase_jump"
        else:
            continue
        events.append({"kind": kind, "at_s": round(float(t[j]), 3), "beat_index": int(j),
                       "before_bpm": round(c["before_bpm"], 3), "after_bpm": round(c["after_bpm"], 3),
                       "phase_ms": round(c["phase_s"] * 1000, 2)})
    tc = any(e["kind"] == "tempo_change" for e in events)
    pj = any(e["kind"] == "phase_jump" for e in events)
    out = {"flag": "both" if tc and pj else "tempo_change" if tc else "phase_jump" if pj else "none",
           "tempo_change": tc, "phase_jump": pj, "events": events, "windows": len(wins), **base}
    if other_points is not None:
        mine = [e["at_s"] for e in events]
        theirs = [float(x) for x in other_points]
        agree = any(abs(m - y) <= window_s / 2 for m in mine for y in theirs)
        out["agreement"] = "agree" if agree else "only_windows" if mine else "only_other" if theirs else "none"
    return out


# ------------------------------------------------------------------------------ loop-length checks
def bpm_from_length(seconds: float, *, bars=LOOP_BARS, beats_per_bar: int = 4, window=(70.0, 180.0)) -> list[dict]:
    """Tempo candidates of a loop that is a whole number of bars long: ``60 * bars * beats_per_bar / seconds``
    for each bar count, kept when inside ``window``. Pure arithmetic: it knows nothing about the audio."""
    if seconds <= 0:
        return []
    out = []
    for b in bars:
        v = 60.0 * b * beats_per_bar / seconds
        if window[0] <= v <= window[1]:
            out.append({"bars": int(b), "bpm": round(v, 3)})
    return out


def loop_check(tracker_bpm: float, seconds: float, *, bars=LOOP_BARS, beats_per_bar: int = 4,
               window=(70.0, 180.0), tol: float = LOOP_TOL, max_seconds: float = LOOP_MAX_S) -> dict:
    """Cross-check a tracker tempo against the loop length of a short clip.

    ``{applicable, candidates, matched, low_confidence, octave_ambiguous}``. ``low_confidence`` is true when the
    clip is a plausible loop (``seconds <= max_seconds``), there is at least one candidate in ``window``, and
    the tracker value is more than ``tol`` (1.5 %) from every one. ``octave_ambiguous`` is true when two
    candidates are a factor 2 apart: the length alone cannot tell a 2x error, so a matching value is then only
    weak support. Never changes the tracker value."""
    cands = bpm_from_length(seconds, bars=bars, beats_per_bar=beats_per_bar, window=window)
    base = {"applicable": False, "candidates": cands, "matched": None, "low_confidence": False,
            "octave_ambiguous": False}
    if seconds > max_seconds or seconds <= 0 or tracker_bpm <= 0:
        return {**base, "reason": "not a short loop" if seconds > max_seconds else "no tempo or length"}
    if not cands:
        return {**base, "reason": "no bar count puts the length in the tempo window"}
    amb = any(abs(a["bpm"] / b["bpm"] - 2.0) < 0.02 for a in cands for b in cands if a is not b)
    hit = next((c for c in cands if abs(tracker_bpm - c["bpm"]) / c["bpm"] <= tol), None)
    return {**base, "applicable": True, "matched": hit, "low_confidence": hit is None, "octave_ambiguous": amb,
            "reason": ("tracker tempo matches a whole-bar length" if hit else
                       f"tracker tempo is more than {tol:.1%} from every whole-bar candidate")}


def snap_to_whole_bars(bpm: float, seconds: float, *, beats_per_bar: int = 4, bar_tol: float = SNAP_BAR_TOL,
                       tempo_tol: float = SNAP_TEMPO_TOL) -> dict:
    """Loop snap (study 358 11): ``bars = seconds * bpm / (60 * beats_per_bar)``. If the absolute error to the
    nearest whole bar is <= ``bar_tol`` and the implied tempo is within ``tempo_tol`` of ``bpm``, the snapped
    tempo is ``bars * 60 * beats_per_bar / seconds``. The tolerance is absolute in bars, so a long file with a
    little drift is refused. For clips exported as loops, never for songs."""
    if bpm <= 0 or seconds <= 0:
        return {"snapped": False, "bpm": bpm, "bars": None}
    bars = seconds * bpm / (60.0 * beats_per_bar)
    k = round(bars)
    if k < 1 or abs(bars - k) > bar_tol:
        return {"snapped": False, "bpm": bpm, "bars": round(bars, 3)}
    implied = k * 60.0 * beats_per_bar / seconds
    if abs(implied - bpm) / bpm > tempo_tol:
        return {"snapped": False, "bpm": bpm, "bars": round(bars, 3)}
    return {"snapped": True, "bpm": round(implied, 3), "bars": int(k)}


# --------------------------------------------------------------------- second estimator (item 14 hook)
def compare_estimates(primary: float, second: float | None, *, tol: float = 0.02) -> dict:
    """Hook for the second independent tempo estimator (BUILD-LIST item 14, waiting for the VirtualDJ /
    music-tempo study). ``second`` is whatever that estimator reports; ``None`` = not run. Classifies the
    relation only: ``agree`` (within ``tol``), ``octave`` (x2 or /2), ``three_halves`` (x3/2 or x2/3, the
    harmful kind), or ``disagree``. A relation other than ``agree`` is a flag, not a correction."""
    if second is None or second <= 0 or primary <= 0:
        return {"status": "not_run", "reason": "no second estimator yet (item 14)"}
    r = second / primary
    for name, ratios in (("agree", (1.0,)), ("octave", (2.0, 0.5)), ("three_halves", (1.5, 2 / 3))):
        for q in ratios:
            if abs(r / q - 1) <= tol:
                return {"relation": name, "ratio": round(r, 4), "flag": name != "agree"}
    return {"relation": "disagree", "ratio": round(r, 4), "flag": True}
