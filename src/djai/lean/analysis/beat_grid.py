"""Record block ``beat_grid`` (docs/analysis/ANALYSIS-SPEC.md, sections 3.1 PR-2 and 3.3).

Three jobs, all pure functions of arrays so synthetic click tracks can test them:

* ``stability_table``: the owner's rule "a static grid must have a stable tempo with no drift" as five numbers
  (beat-interval CV, largest residual, drift per minute, end-to-end drift, drum-offset range) against
  provisional limits.
* ``lock_static``: least-squares BPM over all detected beats, stored to 3 decimals, grid ``t0 + k * period``.
* ``decide``: the same table chooses the mode and re-checks a locked static grid; a failing static grid becomes
  ``dynamic`` (tempo curve) with the failed measure named in ``mode_reason``.

``build(ctx)`` packages the decision (written by ``upgrade.upgrade_analysis`` into ``grid_v2.beat_grid``, or
recomputed from the cached grid and ``beats.json`` for an older record) into the record block.

Limits are provisional (spec 3.3) and heuristic: the gate says "steady enough to lock one tempo", not
"correct". Nothing here was tuned on audio yet; ``docs/analysis/measurements/beat-grid.md`` says what was run.
"""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np

from ..grid import Grid, refine_grid
from . import xcheck_beatroot
from .schema import status_block

# beat_interval_cv_pct is a reported diagnostic only: Beat This beats are frame-quantised (20 ms), which is
# zero-mean jitter, not drift, and alone gives a CV above the spec's provisional 1.0 %. The decision rests on the
# least-squares fit: largest residual, drift and end-to-end drift (and drum offsets).
QUANTISATION_MS = 20.0
LIMITS = {"max_abs_residual_ms": 20.0, "drift_ms_per_min": 3.0,
          "end_to_end_drift_ms": 10.0, "drum_offset_range_ms": 15.0}
MIN_BEATS = 16               # fewer matched beats: the table says "not enough beats", mode is dynamic
TEMPO_MERGE_BPM = 0.5        # tempo_map: a beat whose local tempo is within this of the segment mean joins it
DRUM_WINDOW_BARS = 8
HIGH_PRECISION_TRACKER = "small0"


# ------------------------------------------------------------------------------------ stability table
def _mad_keep(x: np.ndarray, k: float = 3.0) -> np.ndarray:
    med = np.median(x)
    mad = np.median(np.abs(x - med)) * 1.4826
    return np.abs(x - med) <= k * max(mad, 0.010)   # floor: quantised beats give MAD ~ 0, which would drop every non-median interval


def fit_line(det: np.ndarray, period0: float) -> tuple[float, float]:
    """Least-squares ``t = t0 + k * period`` over every detected beat close to the grid (integer ``k`` from
    rounding, not from the detection order). Two passes: a first fit, then a refit on the beats within
    3 sigma of it, so a missed or double-time detection cannot tilt the BPM."""
    det = np.sort(np.asarray(det, float))
    period, t0 = float(period0), float(det[0])
    for _ in range(3):
        k = np.round((det - t0) / period)
        r = det - (t0 + k * period)
        on = np.abs(r) < 0.25 * period
        if on.sum() < 4:
            break
        sd = float(r[on].std())
        on &= np.abs(r) < max(3 * sd, 0.01)
        period, t0 = (float(v) for v in np.polyfit(k[on], det[on], 1))
    return period, t0


def stability_table(det: np.ndarray, period: float, t0: float, *, drum_offsets_ms=None,
                    limits: dict | None = None) -> dict:
    """The section 3.3 table of ``det`` (detected beat times) against the line ``t0 + k * period``.

    Residuals are taken after the best constant offset (their median): a constant offset (the drum snap) is not
    drift. ``drum_offsets_ms`` = median grid-to-drum-hit offset per 8-bar window (None = no drums measured; the
    measure is then ``null`` and does not block ``static``, but the table says so)."""
    lim = dict(LIMITS if limits is None else limits)
    det = np.sort(np.asarray(det, float))
    out = {"beat_interval_cv_pct": None, "beat_interval_cv_corrected_pct": None, "max_abs_residual_ms": None, "drift_ms_per_min": None,
           "end_to_end_drift_ms": None, "drum_offset_range_ms": None, "matched_beats": 0,
           "interval_outliers": 0, "static_ok": False, "failed": [], "thresholds": lim}
    k = np.round((det - t0) / period)
    r = det - (t0 + k * period)
    on = np.abs(r) < 0.25 * period
    # one detection per grid beat (the closest), as ``assign_to_beats`` does
    order = np.lexsort((np.abs(r), k))
    seen, keep = set(), []
    for i in order:
        if on[i] and k[i] not in seen:
            seen.add(k[i])
            keep.append(i)
    keep = np.array(sorted(keep, key=lambda i: det[i]), int)
    out["matched_beats"] = int(len(keep))
    if len(keep) < MIN_BEATS:
        out["failed"] = ["too_few_beats"]
        return out
    tt, rr = det[keep], r[keep]
    rr = rr - np.median(rr)
    ibi = np.diff(tt)
    ok = _mad_keep(ibi)
    out["interval_outliers"] = int((~ok).sum())
    out["beat_interval_cv_pct"] = round(float(ibi[ok].std() / ibi[ok].mean() * 100), 3)
    # same CV with the variance of a uniform quantisation step (sqrt(2) x step/sqrt(12) per interval) removed
    q_var = 2 * (QUANTISATION_MS / 1000) ** 2 / 12
    out["beat_interval_cv_corrected_pct"] = round(float(
        np.sqrt(max(ibi[ok].var() - q_var, 0.0)) / ibi[ok].mean() * 100), 3)
    out["max_abs_residual_ms"] = round(float(np.abs(rr).max() * 1000), 2)
    slope = float(np.polyfit(tt - tt[0], rr, 1)[0])                      # s per s
    out["drift_ms_per_min"] = round(slope * 60 * 1000, 3)
    out["end_to_end_drift_ms"] = round(float(abs(rr[-1]) * 1000), 2)
    if drum_offsets_ms is not None and len(drum_offsets_ms) >= 2:
        out["drum_offset_range_ms"] = round(float(np.ptp(drum_offsets_ms)), 2)
    checks = {"max_abs_residual_ms": out["max_abs_residual_ms"],
              "drift_ms_per_min": abs(out["drift_ms_per_min"]),
              "end_to_end_drift_ms": out["end_to_end_drift_ms"],
              "drum_offset_range_ms": out["drum_offset_range_ms"]}
    out["failed"] = [n for n, v in checks.items() if v is not None and v > lim[n]]
    out["static_ok"] = not out["failed"]
    return out


def drum_offsets_by_window(beats: np.ndarray, onsets: np.ndarray, bpb: int, *, bars: int = DRUM_WINDOW_BARS,
                           tol_s: float = 0.08) -> list[float]:
    """Median (drum onset - nearest grid beat) in ms over every ``bars``-bar window, onsets within ``tol_s``.
    Windows with fewer than 4 matched onsets are skipped."""
    beats = np.asarray(beats, float)
    onsets = np.sort(np.asarray(onsets, float))
    if len(beats) < 2 or not len(onsets):
        return []
    n = bars * bpb
    out = []
    for a in range(0, len(beats) - n + 1, n):
        seg = beats[a:a + n]
        lo, hi = np.searchsorted(onsets, seg[0] - tol_s), np.searchsorted(onsets, seg[-1] + tol_s)
        ons = onsets[lo:hi]
        if not len(ons):
            continue
        j = np.clip(np.searchsorted(seg, ons), 1, n - 1)
        near = np.where(np.abs(ons - seg[j - 1]) <= np.abs(ons - seg[j]), seg[j - 1], seg[j])
        d = ons - near
        d = d[np.abs(d) <= tol_s]
        if len(d) >= 4:
            out.append(float(np.median(d)) * 1000)
    return out


# ------------------------------------------------------------------------------------ static lock
def lock_static(grid: Grid, det: np.ndarray, *, offset_s: float = 0.0) -> tuple[Grid, dict]:
    """Rebuild a constant-tempo grid from the detected beats: one BPM by least squares over all of them, stored
    to 3 decimals, every beat ``t0 + k * 60 / bpm``. ``offset_s`` is a constant shift to keep (the drum snap)."""
    period0 = 60.0 / grid.bpm
    period, t0 = fit_line(det, period0)
    bpm = round(60.0 / period, 3)
    period = 60.0 / bpm                       # the stored BPM is the one the grid uses, so the check sees it
    # re-derive t0 for the rounded period (least squares with the slope fixed)
    k = np.round((np.asarray(det, float) - t0) / period)
    t0 = float(np.median(np.asarray(det, float) - k * period))
    t0 += offset_s
    kmin = -int(np.floor(t0 / period))
    kmax = int(np.floor((grid.duration - t0) / period))
    ks = np.arange(kmin, kmax + 1)
    beats = t0 + ks * period
    keep = (beats >= 0) & (beats < grid.duration)
    beats = beats[keep]
    # same first beat as the grid it replaces, so beat indices (and the bar phase vote) stay comparable
    beats = beats[int(np.argmin(np.abs(beats - grid.beats[0]))):]
    # keep the bar phase: the beat that was the downbeat stays one
    old_down = grid.beats[grid.bar_beat_index] if len(grid.beats) > grid.bar_beat_index else grid.beats[0]
    j = int(np.argmin(np.abs(beats - old_down)))
    new = replace(grid, beats=beats, bpm=bpm, regular=True, method="constant_fit",
                  bar_beat_index=int(j % grid.beats_per_bar), tempo_bpm=[bpm] * len(beats),
                  bar_confidence=None, downbeat_index=None)
    return new, {"bpm": bpm, "period_s": period, "t0_s": t0, "offset_s": offset_s}


# ------------------------------------------------------------------------------------ mode decision
def _reason_static(st: dict, resid_ms: float | None) -> str:
    parts = [f"max residual {st['max_abs_residual_ms']} ms",
             f"drift {st['drift_ms_per_min']} ms/min", f"end drift {st['end_to_end_drift_ms']} ms"]
    if st["drum_offset_range_ms"] is not None:
        parts.append(f"drum offset range {st['drum_offset_range_ms']} ms")
    return "all limits met (" + ", ".join(parts) + ")"


def _reason_failed(st: dict) -> str:
    if st["failed"] == ["too_few_beats"]:
        return f"too few matched beats ({st['matched_beats']} < {MIN_BEATS}) to verify a constant tempo"
    lim = st["thresholds"]
    bits = []
    for n in st["failed"]:
        v = st[n]
        bits.append(f"{n} {v} > {lim[n]}")
    return "stability limit failed: " + "; ".join(bits)


def decide(grid0: Grid, raw_beats: np.ndarray, downbeats: np.ndarray, refined: Grid, rinfo: dict, *,
           onsets: np.ndarray | None = None, alt_beats: np.ndarray | None = None, snap_offset_s: float = 0.0,
           limits: dict | None = None) -> tuple[Grid, dict]:
    """Choose ``static`` or ``dynamic`` for one track and return (final grid, decision).

    ``grid0`` = ``build_grid`` output, ``refined``/``rinfo`` = ``refine_grid(grid0, ...)`` (the constant-vs-curve
    comparison on held-out drum hits is in ``rinfo["arbiter"]``). ``snap_offset_s`` = constant drum shift
    already applied to ``refined``. The decision dict is the content of the record's ``mode*``/``stability``
    fields; the grid is ``refined`` (curve), a freshly locked static grid, or the curve fallback."""
    raw = np.sort(np.asarray(raw_beats, float))
    drums = None if onsets is None else np.asarray(onsets, float)
    ev: dict = {}
    arb = rinfo.get("arbiter")
    if arb:
        ev["heldout_spread_const_ms"] = arb["input_iqr_ms"]
        ev["heldout_spread_curve_ms"] = arb["curve_iqr_ms"]
    ev["input_residual_ms"] = rinfo.get("input_residual_ms")
    ev["curve_vs_detections_ms"] = rinfo.get("curve_vs_detections_ms")

    def static_candidate(g: Grid):
        locked, info = lock_static(g, raw, offset_s=snap_offset_s)
        off = None if drums is None else drum_offsets_by_window(locked.beats, drums, locked.beats_per_bar)
        det = raw
        return locked, info, stability_table(det, info["period_s"], info["t0_s"] - info["offset_s"],
                                             drum_offsets_ms=off, limits=limits)

    if refined.method == "tempo_curve":
        # the held-out drum check (or the residual rule) chose the curve: dynamic. The table of the best
        # constant fit says how far from steady the track is.
        _, info, cand = static_candidate(refined)
        ev["static_candidate"] = {"bpm": info["bpm"], **{k: cand[k] for k in
                                  ("max_abs_residual_ms", "drift_ms_per_min",
                                   "end_to_end_drift_ms", "drum_offset_range_ms", "failed")}}
        if arb:
            why = (f"tempo curve cut held-out drum spread from {arb['input_iqr_ms']} ms (constant) to "
                   f"{arb['curve_iqr_ms']} ms")
        else:
            why = (f"tempo curve fits detected beats at {rinfo.get('curve_vs_detections_ms')} ms vs "
                   f"{rinfo.get('input_residual_ms')} ms for one tempo")
        if cand["failed"]:
            why += "; " + _reason_failed(cand)
        return refined, {"mode": "dynamic", "mode_reason": why, "mode_evidence": ev, "stability": cand,
                         "rechecked": False}
    locked, info, cand = static_candidate(refined)
    ev["fit_residual_ms"] = cand["max_abs_residual_ms"]
    if cand["static_ok"]:
        return locked, {"mode": "static", "mode_reason": _reason_static(cand, None), "mode_evidence": ev,
                        "stability": cand, "rechecked": True,
                        "lock": {"bpm": info["bpm"], "bpm_decimals": 3, "method": "least squares over all detected beats"}}
    # a constant grid that fails the check becomes dynamic: rebuild with the tempo curve
    curve, cinfo = refine_grid(grid0, raw, np.asarray(downbeats, float), alt_beats=alt_beats, onsets=drums,
                               mode="curve")
    curve.beats = np.clip(curve.beats + snap_offset_s, 0, curve.duration)
    ev["static_candidate"] = {"bpm": info["bpm"], **{k: cand[k] for k in
                              ("max_abs_residual_ms", "drift_ms_per_min",
                               "end_to_end_drift_ms", "drum_offset_range_ms", "failed")}}
    ev["curve_vs_detections_ms"] = cinfo.get("curve_vs_detections_ms")
    return curve, {"mode": "dynamic", "mode_reason": _reason_failed(cand), "mode_evidence": ev,
                   "stability": cand, "rechecked": True, "curve_info": {
                       k: cinfo.get(k) for k in ("applied", "tempo_range_bpm", "curve_vs_detections_ms")}}


# ------------------------------------------------------------------------------------ tempo map
def tempo_map(beats: np.ndarray, tempo_bpm: list | None, bpm: float, *, merge_bpm: float = TEMPO_MERGE_BPM) -> list[dict]:
    """Piecewise-constant tempo: consecutive beats whose local tempo is within ``merge_bpm`` of the running
    segment mean share one entry. Static grid (no curve) = one entry. Each entry: first beat time, last beat time
    of the segment, mean BPM (3 decimals), index of its first beat."""
    beats = np.asarray(beats, float)
    if len(beats) < 2:
        return []
    if not tempo_bpm or len(tempo_bpm) != len(beats):
        return [{"start_s": round(float(beats[0]), 4), "end_s": round(float(beats[-1]), 4),
                 "bpm": round(float(bpm), 3), "start_beat": 0}]
    tb = np.asarray(tempo_bpm, float)
    segs, a, tot, n = [], 0, tb[0], 1
    for j in range(1, len(tb)):
        if abs(tb[j] - tot / n) <= merge_bpm:
            tot += tb[j]
            n += 1
        else:
            segs.append((a, j, tot / n))
            a, tot, n = j, tb[j], 1
    segs.append((a, len(tb), tot / n))
    return [{"start_s": round(float(beats[a]), 4), "end_s": round(float(beats[min(b, len(beats) - 1)]), 4),
             "bpm": round(float(m), 3), "start_beat": int(a)} for a, b, m in segs]


# ------------------------------------------------------------------------------------ the record block
def _load_beats(ctx):
    p = ctx.track_dir / "beats.json"
    if not p.is_file():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return np.asarray(d["beats"], float), np.asarray(d["downbeats"], float)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def block_from_record(rec: dict, raw: tuple | None = None) -> dict:
    """The record block from an ``analysis.json`` / ``analysis_v2.json`` record (``grid`` + ``grid_v2``).

    ``grid_v2.beat_grid`` (written by ``upgrade_analysis``) holds the decision. An older record without it gets
    the table recomputed from the cached grid against the raw Beat This beats (``raw``); drum offsets are then
    unknown and say so."""
    g = Grid.from_json(rec["grid"])
    v2 = rec.get("grid_v2") or {}
    dec = v2.get("beat_grid")
    flags = []
    if not dec:
        if raw is None:
            return status_block("failed", "no beat_grid decision in the cache and no beats.json to recompute it")
        det = raw[0]
        period, t0 = fit_line(det, 60.0 / g.bpm)
        cand = stability_table(det, period, t0)
        flags.append("recomputed_from_cache_without_drums")
        if g.regular or g.method != "tempo_curve":
            ok = cand["static_ok"]
            dec = {"mode": "static" if ok else "dynamic",
                   "mode_reason": (_reason_static(cand, None) if ok else _reason_failed(cand)) +
                                  "; recomputed from the cached grid, not the locked grid",
                   "mode_evidence": {}, "stability": cand}
        else:
            dec = {"mode": "dynamic", "mode_reason": "cached grid is a tempo curve; " + (
                _reason_failed(cand) if cand["failed"] else "constant fit would pass"),
                   "mode_evidence": {}, "stability": cand}
    beats = g.beats
    downs = g.downbeat_beats()
    vote = v2.get("phase_vote") or {}
    snap = rec.get("grid_drum_snap") or {}
    hp = v2.get("high_precision") or {}
    tracker = hp.get("second_tracker") or (HIGH_PRECISION_TRACKER if v2.get("second_tracker") else None)
    cues = [c for c in ("downbeats", "second_tracker", "kick", "bass", "chord", "section", "phrase", "lyrics")
            if c in (vote.get("agree") or {})]
    high = {"applied": bool(tracker), "second_tracker": tracker,
            "drum_snap_ms": round(float(snap["offset_ms"]), 2) if snap.get("applied") and
            isinstance(snap.get("offset_ms"), (int, float)) else None,
            "downbeat_vote": {"cues": cues, "margin": vote.get("margin")}}
    bar_conf = g.bar_confidence or []
    block = {
        "mode": dec["mode"], "mode_reason": dec["mode_reason"], "mode_evidence": dec.get("mode_evidence", {}),
        "stability": dec["stability"], "beats_per_bar": int(g.beats_per_bar),
        "beats": [round(float(t), 4) for t in beats],
        "downbeats": [round(float(beats[i]), 4) for i in downs if i < len(beats)],
        "downbeat_beat_index": [int(i) for i in downs if i < len(beats)],
        "tempo_map": tempo_map(beats, g.tempo_bpm if dec["mode"] == "dynamic" else None, g.bpm),
        "bar_confidence": [round(float(c), 3) for c in bar_conf],
        "phase_shifts": [{"at_s": o.get("at_s"), "beats_in_bar": o.get("beats"), "evidence": "vote+beat_this"}
                         for o in (v2.get("rebar") or {}).get("odd_bars", [])],
        "high_precision": high,
    }
    if flags:
        block["mode_evidence"] = {**block["mode_evidence"], "flags": flags}
    return block


def build(ctx) -> dict:
    """Called by the assembler. ``None`` context (or no analysis cache) = not run."""
    if ctx is None:
        return status_block("not_run", "no track context")
    rec = ctx.caches.get("analysis")
    if not rec or not isinstance(rec.get("grid"), dict):
        return status_block("not_run", "analysis.json has no grid: track not analysed (beat_grid, PR-2)")
    return xcheck_beatroot.attach(ctx, block_from_record(rec, _load_beats(ctx)))   # package B3 wiring: beat_grid.crosscheck
