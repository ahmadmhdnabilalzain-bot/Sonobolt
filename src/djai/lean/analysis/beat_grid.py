"""Record block ``beat_grid`` (docs/analysis/ANALYSIS-SPEC.md, sections 3.1 PR-2 and 3.3).

Three jobs, all pure functions of arrays so synthetic click tracks can test them:

* ``stability_table``: the owner's rule "a static grid must have a stable tempo with no drift" as five numbers
  (beat-interval CV, largest residual, drift per minute, end-to-end drift, drum-offset range) against
  provisional limits.
* ``lock_static``: least-squares BPM over all detected beats, stored to ``BPM_DECIMALS`` (5) decimals, grid ``t0 + k * period``.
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

from ..grid import (FRAME_S, Grid, assign_to_beats, quantised_fit, refine_grid, smooth_beats,
                    tempo_change_points)
from . import gridaudit
from . import xcheck_beatroot
from .schema import status_block

# beat_interval_cv_pct is a reported diagnostic only: Beat This beats are frame-quantised (20 ms), which is
# zero-mean jitter, not drift, and alone gives a CV above the spec's provisional 1.0 %. The decision rests on the
# least-squares fit: largest residual, drift and end-to-end drift (and drum offsets).
QUANTISATION_MS = 20.0
LIMITS = {"max_abs_residual_ms": 20.0, "drift_ms_per_min": 3.0,
          "end_to_end_drift_ms": 10.0, "drum_offset_range_ms": 15.0}
BPM_DECIMALS = 5             # stored BPM precision of a locked static grid (drift: see lock_static)
MIN_BEATS = 16               # fewer matched beats: the table says "not enough beats", mode is dynamic
TEMPO_MERGE_BPM = 0.5        # tempo_map: a beat whose local tempo is within this of the segment mean joins it
DRUM_WINDOW_BARS = 8
HIGH_PRECISION_TRACKER = "small0"
SUSTAIN_BEATS = 9            # residual limits look at the running median of this many beats, not at single beats
KICK_AGREE_S = 0.005         # round tempo: every 8-bar window's kick median this near the song's
HIT_P90_SLACK_S = 0.002      # a replaced grid may not loosen a set of hits' p90 by more than this (noise below it)
HIT_SHARE_SLACK = 0.02       # ... nor lose more than this share of them within 10 ms
UNSURE_OFFSET_S, UNSURE_P90_S = 0.010, 0.020     # "not sure": a window's kicks this far off, or the song's this loose
FLAM_S = 0.020               # kicks this far off the grid are heard as two hits when another deck is on its beat
CARRY_BARS = 2               # an edge without drums longer than this takes the line of the part with drums
CARRY_FIT_S = 0.010          # ... when the grid there lies this near one line (95th percentile)
UNSURE_MS = 25.0             # held-out error of both the curve and the straight grid above this: the tempo is not sure
EARN_GAIN = 0.85             # a curve stays only if its held-out error is below this share of the straight grid's
EARN_BLOCK_BARS = 8          # blocks held out in turn
EARN_MIN_COVER = 0.3         # share of beats with a drum hit for the drums to be the judge (else the detections)
ROUND_STEPS = (1.0, 0.5)     # round tempos tried, whole BPM first (productions are mostly made at these)
ROUND_MAX_BPM = 0.05         # never move the fitted tempo further than this
ROUND_DRIFT_S = FRAME_S      # tracker output in whole frames: a drift of one frame over the song cannot be seen
ROUND_END_S = 0.010          # most a round grid may move against the hits from first to last quarter
ROUND_SEGMENTS = 8           # pieces whose median residuals give the fit's own standard error
ROUND_MIN_ON = 0.9           # share of detections that must sit on one constant line
ROUND_MIN_WINDOWS = 3        # 8-bar drum windows needed before drums may overrule a tracker excursion
ROUND_MIN_HITS, ROUND_LOCAL_S = 4, 0.010     # drum hits around an excursion, and how close they must stay
ONSET_BIAS_S = 0.004         # ``grid.drum_onsets`` reads this much early (synthetic and AAM kicks, tune half)
ALIGN_WINDOW_S, ALIGN_MIN_HITS, ALIGN_MAX_IQR_S = 0.05, 32, 0.015
# optional blocks of the beat_grid record written by other stages under ``grid_v2``; passed through when present
OPTIONAL_BLOCKS = ("timing", "hot_start", "half_beat", "grid_qa", "downbeat_evidence", "start_prior")


# ------------------------------------------------------------------------------------ stability table
def _mad_keep(x: np.ndarray, k: float = 3.0) -> np.ndarray:
    med = np.median(x)
    mad = np.median(np.abs(x - med)) * 1.4826
    return np.abs(x - med) <= k * max(mad, 0.010)   # floor: quantised beats give MAD ~ 0, which would drop every non-median interval


def fit_line(det: np.ndarray, period0: float) -> tuple[float, float]:
    """Least-squares ``t = t0 + k * period`` over every detected beat close to the grid (integer ``k`` from
    rounding, not from the detection order). Two passes: a first fit, then a refit on the beats within
    3 sigma of it, so a missed or double-time detection cannot tilt the BPM. Frame-quantised detections that one
    line explains to +-10 ms get the exact-interval refinement (``grid.quantised_fit``)."""
    det = np.sort(np.asarray(det, float))
    period, t0 = float(period0), float(det[0])
    for _ in range(3):
        k = np.round((det - t0) / period)
        r = det - (t0 + k * period)
        on = np.abs(r) < 0.25 * period
        if on.sum() < 4:
            break
        sd = float(r[on].std())
        keep = on & (np.abs(r) < max(3 * sd, 0.01))
        if keep.sum() < 4:          # the line starts out of phase (a stray first beat): centre on the beats instead
            keep = on & (np.abs(r - np.median(r[on])) < max(3 * sd, 0.01))
        if keep.sum() < 4:
            break
        period, t0 = (float(v) for v in np.polyfit(k[keep], det[keep], 1))
    k = np.round((det - t0) / period)
    on = np.abs(det - (t0 + k * period)) < min(0.25 * period, 0.03)
    return quantised_fit(det[on], k[on], period, t0)


def sustained(x: np.ndarray, n: int = SUSTAIN_BEATS) -> np.ndarray:
    """Running median of ``n`` values (window cut at the ends): one stray detection disappears, a stretch of
    ``n // 2 + 1`` or more off-line beats stays."""
    h = n // 2
    return np.array([np.median(x[max(0, i - h):i + h + 1]) for i in range(len(x))])


def align_offset(beats: np.ndarray, onsets: np.ndarray | None) -> dict:
    """Constant shift that puts the grid on the drum hits: median (nearest onset - beat) over the beats with an
    onset within ``ALIGN_WINDOW_S``, plus the onset detector's bias. Not applied (``offset_s`` 0) with fewer than
    ``ALIGN_MIN_HITS`` hits or an inter-quartile range above ``ALIGN_MAX_IQR_S``. The IQR gate keeps this to tight (mostly
    programmed) drums; loose human playing keeps the tracker's grid. Limit: assumes the drums play on the beat;
    a tight but consistently late drum part moves the grid with it."""
    out = {"offset_s": 0.0, "applied": False, "hits": 0, "iqr_ms": None}
    if onsets is None or not len(onsets):
        return out
    b = np.asarray(beats, float)
    on = np.sort(np.asarray(onsets, float))
    j = np.clip(np.searchsorted(on, b), 1, max(1, len(on) - 1))
    lo, hi = on[j - 1], on[np.minimum(j, len(on) - 1)]
    d = np.where(np.abs(lo - b) <= np.abs(hi - b), lo, hi) - b
    d = d[np.abs(d) <= ALIGN_WINDOW_S]
    out["hits"] = int(len(d))
    if len(d) < ALIGN_MIN_HITS:
        return out
    iqr = float(np.subtract(*np.percentile(d, [75, 25])))
    out["iqr_ms"] = round(iqr * 1000, 2)
    if iqr <= ALIGN_MAX_IQR_S:
        out.update(offset_s=float(np.median(d)) + ONSET_BIAS_S, applied=True)
    return out


def stability_table(det: np.ndarray, period: float, t0: float, *, drum_offsets_ms=None,
                    limits: dict | None = None) -> dict:
    """The section 3.3 table of ``det`` (detected beat times) against the line ``t0 + k * period``.

    Residuals are taken after the best constant offset (their median): a constant offset (the drum snap) is not
    drift. ``drum_offsets_ms`` = median grid-to-drum-hit offset per 8-bar window (None = no drums measured; the
    measure is then ``null`` and does not block ``static``, but the table says so)."""
    lim = dict(LIMITS if limits is None else limits)
    det = np.sort(np.asarray(det, float))
    out = {"beat_interval_cv_pct": None, "beat_interval_cv_corrected_pct": None, "max_abs_residual_ms": None,
           "max_abs_residual_raw_ms": None, "drift_ms_per_min": None,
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
    held = sustained(rr)
    out["max_abs_residual_raw_ms"] = round(float(np.abs(rr).max() * 1000), 2)
    out["max_abs_residual_ms"] = round(float(np.abs(held).max() * 1000), 2)
    slope = float(np.polyfit(tt - tt[0], rr, 1)[0])                      # s per s
    out["drift_ms_per_min"] = round(slope * 60 * 1000, 3)
    out["end_to_end_drift_ms"] = round(float(abs(np.median(rr[-SUSTAIN_BEATS:])) * 1000), 2)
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
def _constant_grid(grid: Grid, bpm: float, t0: float) -> Grid:
    """``grid`` rebuilt as ``t0 + k * 60 / bpm``, same first beat and same downbeat."""
    period = 60.0 / bpm
    kmin = -int(np.floor(t0 / period))
    kmax = int(np.floor((grid.duration - t0) / period))
    beats = t0 + np.arange(kmin, kmax + 1) * period
    beats = beats[(beats >= 0) & (beats < grid.duration)]
    # same first beat as the grid it replaces, so beat indices (and the bar phase vote) stay comparable
    beats = beats[int(np.argmin(np.abs(beats - grid.beats[0]))):]
    # keep the bar phase: the beat that was the downbeat stays one
    old_down = grid.beats[grid.bar_beat_index] if len(grid.beats) > grid.bar_beat_index else grid.beats[0]
    j = int(np.argmin(np.abs(beats - old_down)))
    return replace(grid, beats=beats, bpm=bpm, regular=True, method="constant_fit",
                   bar_beat_index=int(j % grid.beats_per_bar), tempo_bpm=[bpm] * len(beats),
                   bar_confidence=None, downbeat_index=None, anchors=None)


def _ending_as(new: Grid, old: Grid) -> Grid:
    """``new`` without beats past the last beat of the grid it replaces (a straight line adds one in a silent tail)."""
    keep = new.beats <= old.beats[-1] + 30.0 / new.bpm
    return replace(new, beats=new.beats[keep], tempo_bpm=new.tempo_bpm[:int(keep.sum())])


def _drums_hold(grid: Grid, onsets: np.ndarray, times: np.ndarray) -> bool:
    """True when around every one of ``times`` (two bars each side) the drum hits sit where they sit in the whole
    song against ``grid``: at least ``ROUND_MIN_HITS`` of them, median within ``ROUND_LOCAL_S``."""
    on = np.sort(np.asarray(onsets, float))
    j = np.clip(np.searchsorted(grid.beats, on), 1, len(grid.beats) - 1)
    near = np.where(np.abs(on - grid.beats[j - 1]) <= np.abs(on - grid.beats[j]), grid.beats[j - 1], grid.beats[j])
    close = np.abs(on - near) <= 0.08
    on, diff = on[close], (on - near)[close]
    if not len(on):
        return False
    reach = 2 * grid.beats_per_bar * 60.0 / grid.bpm
    for t in times:
        here = diff[np.abs(on - t) <= reach]
        if len(here) < ROUND_MIN_HITS or abs(float(np.median(here) - np.median(diff))) > ROUND_LOCAL_S:
            return False
    return True


def _robust_line(obs: np.ndarray, use: np.ndarray) -> tuple[float, float] | None:
    """``(period, t0)`` of ``obs[k] ~ t0 + k * period`` over ``use``, refitted on the beats within 30 ms of it."""
    k = np.arange(len(obs), dtype=float)
    m = use & np.isfinite(obs)
    if m.sum() < MIN_BEATS:
        return None
    for _ in range(4):
        slope, icpt = np.polyfit(k[m], obs[m], 1)
        r = obs - (icpt + slope * k)
        centre = float(np.median(r[m]))
        near = use & np.isfinite(obs) & (np.abs(np.nan_to_num(r - centre, nan=np.inf)) < 0.03)
        if near.sum() < MIN_BEATS:
            break
        m = near
    return float(slope), float(icpt + centre)


def earn_curve(grid: Grid, det: np.ndarray, *, onsets: np.ndarray | None = None,
               hits: tuple = ()) -> tuple[Grid, dict]:
    """A tempo curve has to beat one straight grid on beats of the same song that neither was fitted to.

    Blocks of ``EARN_BLOCK_BARS`` bars are held out in turn: a smoothed curve and a straight line are fitted on the
    others and scored on them (mean absolute error about the training offset, capped at 50 ms), against the drum hits
    near each beat (the detections when drums cover under ``EARN_MIN_COVER`` of the beats). The grid is returned
    unchanged unless the straight line is at least as good as ``curve / EARN_GAIN``; then it becomes that line.
    Loose playing (the hits' inter-quartile range about the line above ``ALIGN_MAX_IQR_S``) keeps the curve. With
    ``hits`` given (the product) the line is taken only if no hit sits worse on it (``_hits_hold``)."""
    info: dict = {"applied": False}
    if grid.method != "tempo_curve" or grid.downbeat_index is not None:
        return grid, info
    beats = np.asarray(grid.beats, float)
    obs, judge = None, "drums"
    if onsets is not None and len(onsets):
        obs = assign_to_beats(beats, np.asarray(onsets, float), tol=0.12)
    if obs is None or np.isfinite(obs).sum() < EARN_MIN_COVER * len(beats):
        obs, judge = assign_to_beats(beats, np.asarray(det, float)), "detections"
    k = np.arange(len(beats), dtype=float)
    fold = (np.arange(len(beats)) // (EARN_BLOCK_BARS * grid.beats_per_bar)) % 2
    errors: dict[str, list] = {"curve": [], "line": []}
    for held in (0, 1):
        train, test = fold != held, (fold == held) & np.isfinite(obs)
        line = _robust_line(obs, train)
        if line is None or test.sum() < MIN_BEATS:
            continue
        fit_on = np.where(train, obs, np.nan)
        curve = smooth_beats(fit_on, change_points=tempo_change_points(fit_on))[0]
        seen = train & np.isfinite(obs)
        for name, pred in (("curve", curve), ("line", line[1] + line[0] * k)):
            offset = np.median(obs[seen] - pred[seen])
            errors[name].extend(np.minimum(np.abs(obs[test] - pred[test] - offset), 0.05))
    if not errors["line"]:
        return grid, info
    curve_ms, line_ms = (1000 * float(np.mean(errors[n])) for n in ("curve", "line"))
    info.update(judge=judge, curve_ms=round(curve_ms, 2), line_ms=round(line_ms, 2))
    whole = _robust_line(obs, np.ones(len(beats), bool))
    if curve_ms < EARN_GAIN * line_ms or whole is None or whole[0] <= 0:
        return grid, info
    period, t0 = whole
    if judge == "drums":
        t0 += ONSET_BIAS_S
    line_grid = _constant_grid(grid, 60.0 / period, t0)
    spread = obs - (whole[1] + whole[0] * k)
    spread = spread[np.isfinite(spread)]
    info["line_iqr_ms"] = round(float(np.subtract(*np.percentile(spread, [75, 25]))) * 1000, 2)
    if info["line_iqr_ms"] > ALIGN_MAX_IQR_S * 1000:      # loose, human playing keeps the tracker's grid
        return grid, info
    line_grid = _ending_as(line_grid, grid)
    if hits and not _hits_hold(grid, line_grid, onsets, hits):
        info["hits_sit_worse"] = True
        return grid, info
    info["applied"] = True
    return line_grid, info


def tempo_unsure(decision: dict) -> str | None:
    """A sentence for the DJ when neither a curve nor a straight grid can predict this song's own held-out beats
    (``earn_curve``'s errors, both above ``UNSURE_MS``), else None. Only curve grids are judged."""
    e = (decision.get("mode_evidence") or {}).get("earn_curve") or {}
    if "line_ms" not in e or min(e["curve_ms"], e["line_ms"]) <= UNSURE_MS:
        return None
    return (f"not sure of the tempo: beats held back from the fit are missed by {min(e['curve_ms'], e['line_ms']):.0f} "
            f"ms on average ({e['judge']}); set the grid by ear")


def _end_drift(grid: Grid, times: np.ndarray, reach_s: float = 0.08) -> float | None:
    """How far ``times`` (drum hits, or detections) move against ``grid`` from the first quarter of their span to the
    last: difference of the two median offsets, seconds. None with fewer than ``ROUND_MIN_HITS`` in either."""
    t = np.sort(np.asarray(times, float))
    if len(t) < 2 or len(grid.beats) < 2:
        return None
    j = np.clip(np.searchsorted(grid.beats, t), 1, len(grid.beats) - 1)
    near = np.where(np.abs(t - grid.beats[j - 1]) <= np.abs(t - grid.beats[j]), grid.beats[j - 1], grid.beats[j])
    close = np.abs(t - near) <= reach_s
    t, d = t[close], (t - near)[close]
    if not len(t):
        return None
    quarter = (t[-1] - t[0]) / 4
    first, last = d[t <= t[0] + quarter], d[t >= t[-1] - quarter]
    if min(len(first), len(last)) < ROUND_MIN_HITS:
        return None
    return float(np.median(last) - np.median(first))


def kick_fit(grid: Grid, kicks: np.ndarray) -> dict | None:
    """How the kicks sit on ``grid`` (kicks within 80 ms of a beat): ``offsets`` (s), their ``p90`` about their
    median, the share within 10 ms of it, and ``windows`` as ``(first_s, last_s, median_s)`` per 8 bars with 4 or
    more. None with fewer than ``MIN_BEATS`` kicks near the grid."""
    t = np.sort(np.asarray(kicks, float))
    beats = np.asarray(grid.beats, float)
    if len(t) < MIN_BEATS or len(beats) < 2:
        return None
    j = np.clip(np.searchsorted(beats, t), 1, len(beats) - 1)
    j = np.where(np.abs(t - beats[j - 1]) <= np.abs(t - beats[j]), j - 1, j)
    d = t - beats[j]
    near = np.abs(d) <= 0.08
    d, j = d[near], j[near]
    if len(d) < MIN_BEATS:
        return None
    block = j // (DRUM_WINDOW_BARS * grid.beats_per_bar)
    windows = [(float(beats[j[block == b]].min()), float(beats[j[block == b]].max()), float(np.median(d[block == b])))
               for b in np.unique(block) if (block == b).sum() >= 4]
    centred = np.abs(d - np.median(d))
    return {"offsets": d, "p90": float(np.percentile(centred, 90)), "within10": float((centred <= 0.010).mean()),
            "median": float(np.median(d)), "windows": windows,
            "abs_p90": float(np.percentile(np.abs(d), 90)), "abs_within10": float((np.abs(d) <= 0.010).mean())}


def _kicks_agree(old: Grid, new: Grid, kicks: np.ndarray) -> bool:
    """The strict test of a round tempo: kicks in 3 or more windows, every window near the song's own median on the
    round grid, and the kicks no looser on it than on the grid it replaces."""
    a, b = kick_fit(old, kicks), kick_fit(new, kicks)
    if a is None or b is None or len(b["windows"]) < ROUND_MIN_WINDOWS:
        return False
    return (all(abs(w[2] - b["median"]) <= KICK_AGREE_S for w in b["windows"])
            and _no_hit_crosses(old, new, kicks))


def _as_shipped(grid: Grid, onsets: np.ndarray | None) -> Grid:
    """``grid`` after the drum alignment ``decide`` gives the final grid."""
    shift = align_offset(grid.beats, onsets)
    return replace(grid, beats=grid.beats + shift["offset_s"]) if shift["applied"] else grid


def _hits_hold(old: Grid, new: Grid, onsets: np.ndarray | None, hits: tuple) -> bool:
    """The gate of every rule that replaces a grid: no set of ``hits`` (kicks, other hits) nor the drum onsets sits
    worse on ``new`` than on ``old``, both as they would ship. A set too small to judge either grid is passed over."""
    old, new = _as_shipped(old, onsets), _as_shipped(new, onsets)
    sets = [h for h in (*hits, onsets) if h is not None and kick_fit(old, h) is not None]
    return all(_no_hit_crosses(old, new, h) for h in sets)


def _no_hit_crosses(old: Grid, new: Grid, hits: np.ndarray) -> bool:
    """True when ``hits`` sit no worse on ``new`` than on ``old``: neither their median offset nor their p90 distance
    goes from under ``UNSURE_OFFSET_S`` to over it, a p90 that was under ``UNSURE_P90_S`` does not grow by more than
    ``HIT_P90_SLACK_S`` (a wider one is off-beat hits, not the grid) and the
    share within 10 ms does not fall by more than ``HIT_SHARE_SLACK``. With too few hits to judge either grid, False."""
    a, b = kick_fit(old, hits), kick_fit(new, hits)
    if a is None or b is None:
        return False
    return (not (abs(a["median"]) <= UNSURE_OFFSET_S < abs(b["median"]))
            and not (a["abs_p90"] <= UNSURE_OFFSET_S < b["abs_p90"])
            and (a["abs_p90"] > UNSURE_P90_S or b["abs_p90"] <= a["abs_p90"] + HIT_P90_SLACK_S)
            and b["abs_within10"] >= a["abs_within10"] - HIT_SHARE_SLACK)


def carry_back(grid: Grid, *, onsets: np.ndarray | None, hits: tuple = ()) -> tuple[Grid, dict]:
    """Where a song starts or ends without drums, take the line of the part that has them.

    The tracker alone places the beats of such an edge and reads a quiet intro early or late. Only when the edge is
    longer than ``CARRY_BARS`` bars, the drums hold one tempo (3 or more windows within the static limit) and the
    grid where they play lies within ``CARRY_FIT_S`` of one straight line; that line then replaces the whole grid."""
    info: dict = {"applied": False}
    if onsets is None or not len(onsets) or grid.downbeat_index is not None:
        return grid, info
    beats = np.asarray(grid.beats, float)
    obs = assign_to_beats(beats, np.asarray(onsets, float), tol=0.12)
    have = np.flatnonzero(np.isfinite(obs))
    if len(have) < MIN_BEATS:
        return grid, info
    edge = max(int(have[0]), len(beats) - 1 - int(have[-1]))
    if edge <= CARRY_BARS * grid.beats_per_bar:
        return grid, info
    line = _robust_line(obs, np.ones(len(beats), bool))
    if line is None:
        return grid, info
    k = np.arange(len(beats), dtype=float)
    gap = beats - (line[1] + line[0] * k)
    off = gap - np.median(gap[have])
    if np.percentile(np.abs(off[have]), 95) > CARRY_FIT_S or np.abs(off).max() <= CARRY_FIT_S:
        return grid, info
    new = _constant_grid(grid, 60.0 / line[0], float(line[1] + np.median(gap[have])))
    new = _ending_as(new, grid)
    windows = drum_offsets_by_window(new.beats, onsets, new.beats_per_bar)
    if len(windows) < ROUND_MIN_WINDOWS or np.ptp(windows) > LIMITS["drum_offset_range_ms"]:
        return grid, info
    if hits and not _hits_hold(grid, new, onsets, hits):
        info["hits_sit_worse"] = True
        return grid, info
    info.update(applied=True, edge_beats=edge, moved_ms=round(float(np.abs(off).max()) * 1000, 1))
    return new, info


def grid_unsure(grid: Grid, kicks: np.ndarray) -> list[str]:
    """Sentences for the DJ where the grid may be more than ``UNSURE_OFFSET_S`` off, from the kicks on it."""
    fit = kick_fit(grid, kicks)
    if fit is None:
        return ["not sure of the grid: too few kicks to check it; check it by ear"]
    out = [f"not sure of the grid from {a:.0f} to {b:.0f} s: the kicks sit {m * 1000:+.0f} ms from it"
           for a, b, m in fit["windows"] if abs(m) > UNSURE_OFFSET_S]
    if fit["p90"] > UNSURE_P90_S:
        out.append(f"not sure of the grid: the kicks scatter {fit['p90'] * 1000:.0f} ms about it (loose playing, "
                   "swing or off-beat kicks)")
    beats = np.asarray(grid.beats, float)
    lead = float(np.min(kicks)) - float(beats[0])
    if grid.method == "tempo_curve" and lead > (CARRY_BARS * grid.beats_per_bar) * 60.0 / grid.bpm:
        out.append(f"not sure of the grid in the first {lead:.0f} s: no kicks there")
    return out


def dj_marks(grid: Grid, kicks: np.ndarray) -> list[str]:
    """Where the DJ should not loop or beat-match by the grid (a narrower list than ``grid_unsure``, which is for the
    record): 8 bars whose kicks sit over ``FLAM_S`` from it, or two windows in a row over ``UNSURE_OFFSET_S`` the same
    way (16 bars, the length of a blend). Scattered kicks and too few kicks do not change what he does, so they stay
    in the record."""
    fit = kick_fit(grid, kicks)
    if fit is None:
        return []
    w = fit["windows"]
    bad = [abs(m) > FLAM_S for _, _, m in w]
    for i in range(len(w) - 1):
        a, b = w[i][2], w[i + 1][2]
        if min(abs(a), abs(b)) > UNSURE_OFFSET_S and a * b > 0:
            bad[i] = bad[i + 1] = True
    spans: list[list[float]] = []
    for i, (first, last, m) in enumerate(w):
        if not bad[i]:
            continue
        if spans and i > 0 and bad[i - 1]:
            spans[-1][1] = last
            spans[-1][2] = max(spans[-1][2], m, key=abs)
        else:
            spans.append([first, last, m])
    return [f"do not loop or beat-match by the grid from {a:.0f} to {b:.0f} s: the kicks sit {m * 1000:+.0f} ms from it"
            for a, b, m in spans]


def round_tempo(grid: Grid, det: np.ndarray, *, onsets: np.ndarray | None = None, kicks: np.ndarray | None = None,
                hits: tuple = ()) -> tuple[Grid, dict]:
    """Take a round tempo (whole, then half BPM) when the detections cannot tell it from the fitted one.

    All of these must hold, else the grid is returned unchanged: nearly every detection sits on one constant line;
    the round tempo is inside that fit's own uncertainty (3 standard errors from the median residuals of
    ``ROUND_SEGMENTS`` pieces, or, for detections in whole tracker frames, ``ROUND_DRIFT_S`` of drift over the song,
    whichever is wider) and within
    ``ROUND_MAX_BPM`` of it; and at the round tempo neither the detections nor the drum hits drift past the static
    limits. An excursion of the detections is overruled only where the drums play on the round grid around it. With ``kicks`` given (the product), ``_kicks_agree`` must hold too.
    Last, the drum
    hits (else the detections) of the last quarter may not sit more than ``ROUND_END_S`` from those of the first
    against the round grid. A song whose tempo moves fails the first or last test. Limits: a production at, say, 127.98 BPM is
    indistinguishable from 128 and is rounded (at most ``ROUND_MAX_BPM``, 1 ms per 5 beats at 120 BPM)."""
    det = np.sort(np.asarray(det, float))
    info: dict = {"applied": False}
    if len(det) < MIN_BEATS or grid.downbeat_index is not None:      # a shifted bar would be lost
        return grid, info
    period, t0 = fit_line(det, 60.0 / grid.bpm)
    k = np.round((det - t0) / period)
    r = det - (t0 + k * period)
    on = np.abs(r) < min(0.25 * period, 0.05)
    info["fit_bpm"] = round(60.0 / period, 4)
    if on.mean() < ROUND_MIN_ON or on.sum() < MIN_BEATS:
        return grid, info
    k, r, d = k[on], r[on], det[on]
    parts = [i for i in np.array_split(np.arange(len(k)), ROUND_SEGMENTS) if len(i)]
    x = np.array([k[i].mean() for i in parts])
    y = np.array([np.median(r[i]) for i in parts])
    x = x - x.mean()
    sxx = float((x ** 2).sum())
    if sxx <= 0:
        return grid, info
    slope = float((x * (y - y.mean())).sum() / sxx)
    err = y - y.mean() - slope * x
    se = float(np.sqrt((err ** 2).sum() / max(len(x) - 2, 1) / sxx))
    framed = bool(np.abs((d - d[0]) / FRAME_S - np.round((d - d[0]) / FRAME_S)).max() < 1e-3)
    tol = max(3 * se, ROUND_DRIFT_S / float(k.max() - k.min()) if framed else 0.0)     # seconds per beat
    for step in ROUND_STEPS:
        bpm = round(60.0 / period / step) * step
        if bpm <= 0 or abs(bpm - 60.0 / period) > ROUND_MAX_BPM or abs(60.0 / bpm - period) > tol:
            continue
        p = 60.0 / bpm
        rest = d - k * p
        off_line = np.abs(sustained(rest - np.median(rest))) > LIMITS["max_abs_residual_ms"] / 1000
        # a constant grid keeps its phase (it carries the drum snap); a curve's wobbles, so the detections give it
        if grid.regular:
            kg = np.round((grid.beats - np.median(rest)) / p)
            phase = float(np.median(grid.beats - kg * p))
        else:
            phase = float(np.median(rest[~off_line])) if (~off_line).any() else float(np.median(rest))
        new = _constant_grid(grid, bpm, phase)
        windows = [] if onsets is None else drum_offsets_by_window(new.beats, onsets, new.beats_per_bar)
        if len(windows) and np.ptp(windows) > LIMITS["drum_offset_range_ms"]:
            continue
        # where the detections leave the line, only drums playing on it there can overrule the tracker
        if off_line.any() and (len(windows) < ROUND_MIN_WINDOWS or not _drums_hold(new, onsets, d[off_line])):
            continue
        # the end against the start: a tempo a few hundredths off a round one is only visible here
        drift = None if onsets is None else _end_drift(new, onsets)
        if drift is None:
            drift = _end_drift(new, d[~off_line])
        if drift is not None and abs(drift) > ROUND_END_S:
            info["end_drift_ms"] = round(drift * 1000, 1)
            continue
        new = _ending_as(new, grid)
        if (kicks is not None and not _kicks_agree(grid, new, kicks)) or (hits and not _hits_hold(grid, new, onsets, hits)):
            info["kicks_disagree"] = True
            continue
        info.update(applied=True, bpm=bpm, tolerance_bpm=round(tol * 3600 / period ** 2 / 60, 4))
        return new, info
    return grid, info


def lock_static(grid: Grid, det: np.ndarray, *, offset_s: float = 0.0) -> tuple[Grid, dict]:
    """Rebuild a constant-tempo grid from the detected beats: one BPM by least squares over all of them, stored
    to ``BPM_DECIMALS`` decimals, every beat ``t0 + k * 60 / bpm``. The stored BPM is what the grid is built from,
    so rounding error accumulates as drift: 3 decimals drifted about 1.8 ms over 1000 beats at 128 BPM, 5 decimals
    stay under 0.03 ms. ``offset_s`` is a constant shift to keep (the drum snap)."""
    period0 = 60.0 / grid.bpm
    period, t0 = fit_line(det, period0)
    bpm = round(60.0 / period, BPM_DECIMALS)
    period = 60.0 / bpm                       # the stored BPM is the one the grid uses, so the check sees it
    # re-derive t0 for the rounded period (least squares with the slope fixed)
    k = np.round((np.asarray(det, float) - t0) / period)
    t0 = float(np.median(np.asarray(det, float) - k * period))
    t0 += offset_s
    new = _constant_grid(grid, bpm, t0)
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


def _reason_pieces(g: Grid) -> str:
    return (f"piecewise constant grid, {len(g.anchors)} anchors at "
            + ", ".join(f"{a['start_s']:.2f} s ({a['bpm']:.2f} BPM)" for a in g.anchors))


def _sync_anchors(g: Grid) -> None:
    """``start_s`` of every anchor re-read from the beats (the drum snap moves them after ``refine_grid``)."""
    if g.anchors:
        g.anchors = [{**a, "start_s": round(float(g.beats[a["start_beat"]]), 4)} for a in g.anchors]


def _choose_mode(grid0: Grid, raw_beats: np.ndarray, downbeats: np.ndarray, refined: Grid, rinfo: dict, *,
                 onsets: np.ndarray | None = None, alt_beats: np.ndarray | None = None, snap_offset_s: float = 0.0,
                 limits: dict | None = None, min_bar_s: float = 1.5) -> tuple[Grid, dict]:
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

    if refined.anchors:
        _sync_anchors(refined)
        _, info, cand = static_candidate(refined)
        ev["static_candidate"] = {"bpm": info["bpm"], **{k: cand[k] for k in
                                  ("max_abs_residual_ms", "drift_ms_per_min",
                                   "end_to_end_drift_ms", "drum_offset_range_ms", "failed")}}
        return refined, {"mode": "dynamic", "mode_reason": _reason_pieces(refined),
                         "mode_evidence": ev, "stability": cand, "rechecked": False}
    steady = static_candidate(refined) if refined.method == "tempo_curve" else None
    if steady is not None and not steady[2]["static_ok"]:
        # the held-out drum check (or the residual rule) chose the curve and no single tempo passes: dynamic.
        # The table of the best constant fit says how far from steady the track is.
        _, info, cand = steady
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
                        "lock": {"bpm": info["bpm"], "bpm_decimals": BPM_DECIMALS, "method": "least squares over all detected beats"}}
    # a constant grid that fails the check becomes dynamic: rebuild with the tempo curve
    curve, cinfo = refine_grid(grid0, raw, np.asarray(downbeats, float), alt_beats=alt_beats, onsets=drums,
                               mode="curve", min_bar_s=min_bar_s)
    curve.beats = np.clip(curve.beats + snap_offset_s, 0, curve.duration)
    _sync_anchors(curve)
    ev["static_candidate"] = {"bpm": info["bpm"], **{k: cand[k] for k in
                              ("max_abs_residual_ms", "drift_ms_per_min",
                               "end_to_end_drift_ms", "drum_offset_range_ms", "failed")}}
    ev["curve_vs_detections_ms"] = cinfo.get("curve_vs_detections_ms")
    why = _reason_failed(cand) + ("; " + _reason_pieces(curve) if curve.anchors else "")
    return curve, {"mode": "dynamic", "mode_reason": why, "mode_evidence": ev,
                   "stability": cand, "rechecked": True, "curve_info": {
                       k: cinfo.get(k) for k in ("applied", "tempo_range_bpm", "curve_vs_detections_ms")}}


def decide(grid0: Grid, raw_beats: np.ndarray, downbeats: np.ndarray, refined: Grid, rinfo: dict, *,
           onsets: np.ndarray | None = None, alt_beats: np.ndarray | None = None, snap_offset_s: float = 0.0,
           limits: dict | None = None, min_bar_s: float = 1.5, kicks: np.ndarray | None = None,
           other_hits: np.ndarray | None = None) -> tuple[Grid, dict]:
    """Choose ``static`` or ``dynamic`` for one track and return (final grid, decision): ``_choose_mode``, then
    the constant shift of ``align_offset`` onto the drum onsets (``mode_evidence.alignment``). The shift is measured
    on the final grid, so it also replaces whatever ``snap_offset_s`` left over."""
    grid, decision = _choose_mode(grid0, raw_beats, downbeats, refined, rinfo, onsets=onsets, alt_beats=alt_beats,
                                  snap_offset_s=snap_offset_s, limits=limits, min_bar_s=min_bar_s)
    hits = tuple(h for h in (kicks, other_hits) if h is not None)
    grid, earned = earn_curve(grid, np.asarray(raw_beats, float), hits=hits,
                              onsets=None if onsets is None else np.asarray(onsets, float))
    decision["mode_evidence"]["earn_curve"] = earned
    if earned["applied"]:
        decision.update(mode="static", mode_reason=(
            f"a straight grid does as well as the curve on held-out beats ({earned['line_ms']} ms against "
            f"{earned['curve_ms']} ms)"))
    grid, rounded = round_tempo(grid, np.asarray(raw_beats, float), kicks=kicks, hits=hits,
                                onsets=None if onsets is None else np.asarray(onsets, float))
    decision["mode_evidence"]["round_tempo"] = rounded
    if rounded["applied"] and decision["mode"] != "static":
        decision.update(mode="static", mode_reason=f"one round tempo, {rounded['bpm']:g} BPM, explains the detected beats")
    grid, carried = carry_back(grid, onsets=None if onsets is None else np.asarray(onsets, float), hits=hits)
    decision["mode_evidence"]["carry_back"] = carried
    align = align_offset(grid.beats, onsets)
    if align["applied"]:
        grid.beats = np.clip(grid.beats + align["offset_s"], 0, grid.duration)
        _sync_anchors(grid)
    decision["mode_evidence"]["alignment"] = align
    return grid, decision


def with_beat_support(stability: dict, support: dict) -> dict:
    """A copy of the stability table with the ``beat_support`` figure (``onset_odf.beat_support``) added:
    ``{"support", "unsupported_run_max", "beats_supported_share", "flags", ...}``. It does not change ``static_ok``
    or ``failed``: coverage is reported next to the five numbers, not yet part of the static/dynamic gate."""
    return {**stability, "beat_support": support}


# ------------------------------------------------------------------------------------ half-beat check
HALF_BEAT_BANDS = {"kick": gridaudit.KICK_BAND, "clap": gridaudit.CLAP_BAND, "hat": gridaudit.HAT_BAND}
HALF_BEAT_WEIGHTS = {"kick": 1.0, "clap": 0.5, "hat": 0.5}      # clap: +, hat: - (an off-beat hat supports the grid)
HALF_BEAT_SCORE_LIMIT = -0.25      # on-beat score at or below this: the grid looks half a beat off
HALF_BEAT_PHASE_LIMIT = 0.3        # and the kick body sits more than this fraction of a beat from the grid
PHASE_BAND = (20.0, 70.0)
MIN_PHASE_CLARITY = 0.10
MIN_BAND_SHARE = 1e-3             # a band with less than this share of the spectral energy has no term
HALF_BEAT_COMPRESS = 30.0          # gentler log compression than the audit's, so a quiet leak stays small
SILENT_FRAC = 0.002                # mean band energy at beat+half-beat positions below this share of its peak: no term


def kick_phase_offset(x: np.ndarray, rate: int, beats: np.ndarray) -> dict:
    """Where the kick body sits relative to the grid, as a fraction of a beat in [-0.5, 0.5).

    Sub-bass (20-70 Hz) onset flux, summed as a phasor at the beat period (fractional beat position from the
    actual beat times, so a tempo curve works): ``offset_beats`` > 0 = the kick lands after the grid beat.
    ``clarity`` = |phasor| / total flux, 0 (no periodic kick) to 1. ``ok`` is False for silence or clarity under
    ``MIN_PHASE_CLARITY``. The flux frame is about 20 ms early on a kick (STFT edge), a bias of about 0.04 beat
    at 120 BPM, small against the 0.3 limit."""
    beats = np.asarray(beats, float)
    y, r = gridaudit.to_analysis_rate(x, rate)
    flux, fps = gridaudit.band_flux(y, r, PHASE_BAND)
    out = {"offset_beats": None, "clarity": 0.0, "ok": False}
    if len(flux) < 4 or len(beats) < 4 or flux.max() <= 0:
        return out
    t = (np.arange(len(flux)) * gridaudit.HOP + gridaudit.FRAME / 2) / r
    inside = (t >= beats[0]) & (t <= beats[-1])
    if not inside.any():
        return out
    w, f = flux[inside], np.interp(t[inside], beats, np.arange(len(beats)))
    z = np.sum(w * np.exp(-2j * np.pi * f))
    out["clarity"] = round(float(abs(z) / max(w.sum(), 1e-12)), 4)
    out["offset_beats"] = round(float((-np.angle(z) / (2 * np.pi) + 0.5) % 1.0 - 0.5), 4)
    out["ok"] = out["clarity"] >= MIN_PHASE_CLARITY
    return out


def half_beat_check(x: np.ndarray, rate: int, beats: np.ndarray, *, padded: bool = False) -> dict:
    """Is the grid half a beat off the groove? Reported as a *suspicion*; the grid is not changed.

    Three terms, each ``(on - off) / (on + off)`` for the band's onset energy on the beats vs midway between them:
    kick (20-150 Hz, +), clap (600-4000 Hz, +), hat (4000-10000 Hz, -; a hat on the half beat supports the grid).
    ``score`` is their weighted mean over the bands that have energy, in [-1, 1]; +1 = on the beat. The grid is
    ``suspect`` only if the score is at or below ``HALF_BEAT_SCORE_LIMIT`` **and** the kick phase
    (``kick_phase_offset``) is more than ``HALF_BEAT_PHASE_LIMIT`` of a beat from the grid (ratio alone broke as
    many grids as it fixed in the published rule this follows). No kick evidence = neutral (never suspect), so a
    kickless intro is left alone.

    ``padded=True`` skips the check (``status: skipped``): run it on the original audio, not a hot-start-padded
    copy. Heuristic: a score, not a probability; not measured on real songs."""
    out = {"suspect": False, "score": None, "terms": {}, "kick_phase": None, "status": "ok", "reason": "",
           "score_kind": "heuristic"}
    if padded:
        out.update(status="skipped", reason="padded audio inflates the gating ratio; check the original")
        return out
    beats = np.asarray(beats, float)
    if len(beats) < gridaudit.MIN_BEATS:
        out.update(status="skipped", reason="too few beats")
        return out
    y, r = gridaudit.to_analysis_rate(x, rate)
    lag = gridaudit.FRAME / 2 / r
    mids = 0.5 * (beats[:-1] + beats[1:])
    terms, num, den = {}, 0.0, 0.0
    for name, band in HALF_BEAT_BANDS.items():
        env, fps = gridaudit.band_flux(y, r, band, compress=HALF_BEAT_COMPRESS)
        if not len(env) or env.max() <= 0 or gridaudit.band_share(y, band, r) < MIN_BAND_SHARE:
            terms[name] = None                                        # no energy in this band at all
            continue
        on = gridaudit.energy_at(env, fps, beats, gridaudit.BEAT_TOL_S, lag).sum()
        off = gridaudit.energy_at(env, fps, mids, gridaudit.BEAT_TOL_S, lag).sum()
        if on + off <= SILENT_FRAC * len(beats) * env.max():         # band is effectively silent at the grid
            terms[name] = None
            continue
        v = float((on - off) / (on + off))
        terms[name] = round(v, 4)
        sign = -1.0 if name == "hat" else 1.0
        num += HALF_BEAT_WEIGHTS[name] * sign * v
        den += HALF_BEAT_WEIGHTS[name]
    out["terms"] = terms
    if terms.get("kick") is None or den <= 0:
        out["reason"] = "no kick evidence: neutral"
        return out
    out["score"] = round(num / den, 4)
    kp = kick_phase_offset(x, rate, beats)
    out["kick_phase"] = kp
    phase_far = kp["ok"] and abs(kp["offset_beats"]) > HALF_BEAT_PHASE_LIMIT
    low = out["score"] <= HALF_BEAT_SCORE_LIMIT
    out["suspect"] = bool(low and phase_far)
    out["reason"] = ("score %.2f and kick phase %.2f beat: grid looks half a beat off" % (out["score"], kp["offset_beats"])
                     if out["suspect"] else
                     "on-beat score and kick phase agree with the grid" if not low and not phase_far else
                     "score and kick phase disagree: not flagged")
    return out


# ------------------------------------------------------------------------------------ tempo map
def tempo_map(beats: np.ndarray, tempo_bpm: list | None, bpm: float, *, merge_bpm: float = TEMPO_MERGE_BPM,
              anchors: list | None = None) -> list[dict]:
    """Piecewise-constant tempo: consecutive beats whose local tempo is within ``merge_bpm`` of the running
    segment mean share one entry. Static grid (no curve) = one entry. Each entry: first beat time, last beat time
    of the segment, mean BPM (3 decimals), index of its first beat. A piecewise grid's ``anchors`` always start a new
    entry (a pause keeps the tempo but moves the grid)."""
    beats = np.asarray(beats, float)
    if len(beats) < 2:
        return []
    if not tempo_bpm or len(tempo_bpm) != len(beats):
        return [{"start_s": round(float(beats[0]), 4), "end_s": round(float(beats[-1]), 4),
                 "bpm": round(float(bpm), 3), "start_beat": 0}]
    tb = np.asarray(tempo_bpm, float)
    breaks = {int(x["start_beat"]) for x in anchors or []}
    segs, a, tot, n = [], 0, tb[0], 1
    for j in range(1, len(tb)):
        if j not in breaks and abs(tb[j] - tot / n) <= merge_bpm:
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
        "tempo_map": tempo_map(beats, g.tempo_bpm if dec["mode"] == "dynamic" else None, g.bpm, anchors=g.anchors),
        "bar_confidence": [round(float(c), 3) for c in bar_conf],
        "phase_shifts": [{"at_s": o.get("at_s"), "beats_in_bar": o.get("beats"), "evidence": "vote+beat_this"}
                         for o in (v2.get("rebar") or {}).get("odd_bars", [])],
        "high_precision": high,
    }
    for key in OPTIONAL_BLOCKS:                      # optional fields written by the timing stages (item 1-8)
        if isinstance(v2.get(key), dict):
            block[key] = v2[key]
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
