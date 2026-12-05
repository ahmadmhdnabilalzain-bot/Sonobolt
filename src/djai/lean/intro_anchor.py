"""Intros v2, PR-1: where the song enters (the anchor). Plan: docs/products/INTROS-V2.md rules 1-6 and 7.5.

Pure functions on arrays. No audio is written and no stems are separated here; the caller passes the mix, the drum
and vocal stems (mono or stereo), the tracker downbeats and the genre record. PR-2 (loop, splices, FX) reads the
``plan`` dict that ``plan_anchor`` returns.

Constants carry a source tag: [owner] the owner's recipe (DJAI-371/380), [train] an existing constant in the analysis
modules, [#311] a policy taken from the archived PR #311, [mine] a starting value with no data behind it. Nothing is
tuned on real songs yet; every [mine] value is a heuristic threshold, not a probability, and the first real numbers
come from ``intros plan`` on the benchmark songs (PR-0) and the private set.

Reused, not copied (DJAI-368): ``analysis.audit.first_audible_s``, ``analysis.attack.attack_times``,
``analysis.gridaudit.band_flux``/``KICK_BAND`` and ``analysis.onset_odf`` (hit counts), ``analysis.tempo_map.
tempo_change_flags``, ``mashup.analyse`` (per-bar drum level) and ``mashup.vocal_activity``, ``intro.vocal_pickup``,
``analysis.bpm_window.priors`` (genre margin floor).
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .analysis import attack, gridaudit, onset_odf
from .analysis.audit import first_audible_s
from .analysis.bpm_window import priors
from .analysis.tempo_map import tempo_change_flags
from .ears.common import to_mono
from .intro import vocal_pickup
from .mashup import ACTIVITY_WIN_S, SILENT_DB, analyse, vocal_activity

CLEAN_TOL_S = 0.500            # [owner DJAI-448] |first audible - B0| <= this: clean start (songs start up to ~500 ms off the downbeat)
PICKUP_OVERLAY_MIN_S = 0.150   # [was CLEAN_TOL_S] a clean start whose first sound is this much ahead of B0 still has that lead overlaid on the last intro bar (the splice at the entry is judged on it)
PICKUP_BAR_FRACTION = 0.5      # [#311 PICKUP_BAR_FRACTION] longest pickup, in bars; longer is a lead_in
GROOVE_RATIO = 0.4             # [owner; amplitude (RMS) ratio, -7.96 dB, DJAI-380] bar drum RMS / median bar drum RMS
GROOVE_MIN_KICKS = 2           # [#311 GROOVE_MIN_KICKS] kick-band hits in a bar
GROOVE_MIN_ONSETS = 4          # [mine] or this many drum-stem onsets in a bar
GROOVE_RUN_BARS = 2            # [mine] bars b and b+1 must both qualify: one impact is not the anchor
GRID_STD_MS = 5.0              # [owner] downbeat-interval std over a window must be under this
GRID_CHECK_BARS = 8            # [owner] bars after the anchor that are checked
DOWNBEAT_SEARCH_MS = 60.0      # [mine] how far from a tracker downbeat a drum hit still counts as that downbeat's hit
FIT_MEDIAN_MS = 50.0           # [owner DJAI-445] median |attack - fitted grid| at most this
FIT_P90_MS = 50.0              # [owner DJAI-445] 90th percentile of |attack - fitted grid| at most this
FIT_OUTLIER_MS = 50.0          # [owner DJAI-445] a downbeat this far from the fitted line is not on the grid (spurious tracker downbeat)
FIT_MAX_OUTLIER_FRAC = 0.15    # [proposal] more than this share off the line: the grid is not one straight line (drift, tempo change)
FIT_DRIFT_OUTLIER_FRAC = 0.4   # [proposal] more than this share off the line over a whole song: the grid bends (drift, tempo change)
B0_FIT_MAX_FRAC = 0.125        # [proposal] B0 may move to the attack fit by at most this share of a bar (song 45: 0.08 yes, song 07: 0.35 no)
TEMPO_EVENT_NOTE_FRAC = 0.01   # [proposal] DJAI-447: not a gate. A tempo event inside the entry window is always reported; one under this share is flagged ``tempo_event_minor``
ENTRY_BARS = 24                # [proposal] the bar length of the song's first bars (not its median) sets the rigid grid that finds B_groove
BPM_FOLD_ABOVE = 180.0         # [proposal] a grid faster than this is read as double time (tracker counting half bars): fold to half
FIT_MIN_VALID = 5              # [proposal] downbeats with a drum attack needed in a 9-downbeat window
GRID_MISSING_FRAC = 0.12       # [mine] share of window downbeats that may lack a drum attack (1 of 9)
LOCAL_CHECK_BARS = 2       # [proposal] short local window when the 8-bar window drifts: entry to entry + this many bars
LOCAL_MIN_VALID = 3        # [proposal] downbeats with an attack the short window needs (entry, +1, +2)
ENTRY_MEDIAN_RATIO_TOL = 0.08   # [proposal] entry bar within this of half / double the whole-song downbeat median: a fold miss
GRID_RETRY_SHIFTS = 3          # [mine] when the first window fails, try it shifted by 1..3 bars before refusing
FILE_START_LEAD_S = 0.010      # [mine] full-intro output starts this long before the first audible sample
FULL_INTRO_FADE_S = 0.006      # [#311 DJAI-322] fade-in the exporter applies; ends before the first transient
DJ_INTRO_BARS = 8              # [owner] bars from the anchor that are inspected
DJ_INTRO_DRUM_RATIO = 0.5      # [owner] every one of those bars has drum RMS >= this x the median
DJ_INTRO_VOCAL_SHARE = 0.05    # [mine] vocal-active share of those bars below this (owner's unit not stated)
MAX_INTRO_S = 40.0             # [mine] a 16-bar intro longer than this becomes 8 bars
LONG_FAMILIES = ("house", "techno", "edm", "dnb", "dubstep", "amapiano")    # [owner / accepted DJAI-380] 16 bars
SHORT_FAMILIES = ("hip_hop", "pop", "reggaeton", "trap", "rnb", "rock", "metal", "ballad", "latin",
                  "afrobeats", "arabic")                                    # 8 bars


# --------------------------------------------------------------------------------------- rule 2: start class
def start_class(first_audible: float, b0: float, bar_s: float) -> str:
    """``clean``, ``pickup``, ``lead_in`` or ``grid_after_audio`` (the grid starts more than ``CLEAN_TOL_S`` after the
    music does; DJAI-448: not a refusal, ``plan_from_measurements`` hands it to the grid-free tier 4 with the offset as a note)."""
    gap = b0 - first_audible
    if abs(gap) <= CLEAN_TOL_S:
        return "clean"
    if gap < 0:
        return "grid_after_audio"
    return "pickup" if gap <= PICKUP_BAR_FRACTION * bar_s else "lead_in"


# --------------------------------------------------------------------------------------- rule 3: grid check
def grid_window_check(attack_downbeats_s, *, max_missing: int | None = None) -> dict:
    """Std (ms) of the per-bar intervals between attack-placed downbeats over one window. Beat This times are
    quantised to 20 ms (``beat_grid.QUANTISATION_MS``), so the input must be attack times, never raw tracker
    downbeats; NaN marks a downbeat with no usable drum attack (a fill, a drop-out, a soft kick).

    A NaN keeps its place in the sequence: the interval between two valid downbeats ``k`` bars apart is divided by
    ``k``, so a gap never inflates the std. Up to ``max_missing`` NaNs are tolerated (default
    ``floor(GRID_MISSING_FRAC * n)``: 1 of 9 downbeats, none of 5) and at least 3 downbeats must be valid.
    ``ok`` needs that and std < ``GRID_STD_MS``. Pass ``max_missing=len(window)`` to measure without gating."""
    t = np.asarray(attack_downbeats_s, float)
    n = int(len(t))
    valid = np.flatnonzero(~np.isnan(t))
    allowed = int(GRID_MISSING_FRAC * n) if max_missing is None else int(max_missing)
    out = {"n": n, "n_valid": int(len(valid)), "std_ms": None, "limit_ms": GRID_STD_MS, "ok": False, "reason": None}
    if len(valid) < 3:
        out["reason"] = "fewer than 3 downbeats" if n < 3 else "fewer than 3 downbeats with a usable attack"
        return out
    per_bar = np.diff(t[valid]) / np.diff(valid)
    out["std_ms"] = round(float(np.std(per_bar)) * 1000, 3)
    if n - len(valid) > allowed:
        out["reason"] = f"{n - len(valid)} downbeats without a usable attack (at most {allowed})"
    else:
        out["ok"] = out["std_ms"] < GRID_STD_MS
        out["reason"] = "ok" if out["ok"] else "live_drift"
    return out


def grid_fit_check(attack_downbeats_s, bar_s: float, *, min_valid: int = FIT_MIN_VALID, median_ms: float = FIT_MEDIAN_MS,
                   p90_ms: float = FIT_P90_MS, outlier_ms: float = FIT_OUTLIER_MS,
                   max_outlier_frac: float = FIT_MAX_OUTLIER_FRAC) -> dict:
    """Robust grid-fit test (replaces the interval-std test for the anchor window; the 5 ms interval std is
    below the ~7 ms jitter of a single attack measurement, so it refused steady programmed songs).

    Fits ``time = t0 + k * bar`` to the downbeats that have a drum attack (NaN = none: a fill or drop-out is simply
    absent). The bar index ``k`` comes from the time (``round((t - t_first) / bar_s)``), not from the tracker's
    count, so a spurious extra tracker downbeat does not shift the others. Points more than ``outlier_ms``
    off the first fit are dropped and the line is refitted. ``ok``: at least ``min_valid`` valid downbeats, at
    most ``max_outlier_frac`` of them dropped, median |residual| <= ``median_ms`` and 90th percentile
    <= ``p90_ms`` on the rest. The four limits default to the module constants (50 ms each, owner DJAI-445; the
    outlier share is a [proposal]); callers with their own scale pass them as keyword arguments. A tempo drift
    or change bends the points off one line, so most of them end up dropped or with large residuals: not ok.
    ``bar_fit_ms`` is the fitted bar length."""
    t = np.asarray(attack_downbeats_s, float)
    v = t[~np.isnan(t)]
    out = {"n": int(len(t)), "n_valid": int(len(v)), "n_outliers": None, "median_abs_ms": None, "p90_ms": None,
           "bar_fit_ms": None, "line": None, "limits_ms": [median_ms, p90_ms], "outlier_ms": outlier_ms, "ok": False, "drift": False,
           "reason": None}
    if len(v) < max(3, min_valid):
        out["reason"] = f"only {len(v)} downbeats with a usable attack (need {max(3, min_valid)})"
        return out
    d = np.diff(v)                                       # the bar length of THIS stretch, not the song's median
    local = float(np.median(d / np.maximum(1.0, np.round(d / bar_s))))
    k = np.round((v - v[0]) / local)
    keep = np.ones(len(v), bool)
    for _ in range(2):                                   # fit, drop points off the line, fit again
        if len(np.unique(k[keep])) < 2:                  # the points do not lie on one line: not an error, a bent grid
            out["reason"], out["drift"], out["n_outliers"] = "live_drift", True, int((~keep).sum())
            return out
        slope, icpt = np.polyfit(k[keep], v[keep], 1)
        res = v - (icpt + slope * k)
        keep = np.abs(res) <= outlier_ms * 1e-3
    n_out = int((~keep).sum())
    out["n_outliers"] = n_out
    out["bar_fit_ms"] = round(float(slope) * 1000, 3)
    out["line"] = (float(icpt), float(slope))            # time = line[0] + line[1] * k, k counted in ``bar_s`` steps from the first point
    if keep.sum() < max(3, min_valid - 1):
        out["reason"], out["drift"] = "live_drift", True
        return out
    r = np.abs(res[keep]) * 1000
    out["median_abs_ms"] = round(float(np.median(r)), 3)
    out["p90_ms"] = round(float(np.percentile(r, 90)), 3)
    # ``drift``: the line itself is bad (inlier residuals too big) or most points are off it. A minority of points in
    # the wrong place (tracker phase slips in a sparse section) is not drift: ok is False, drift is False.
    out["drift"] = bool(out["median_abs_ms"] > median_ms or out["p90_ms"] > p90_ms
                        or n_out > FIT_DRIFT_OUTLIER_FRAC * len(v))
    if n_out > max_outlier_frac * len(v):
        out["reason"] = "live_drift" if out["drift"] else "outliers"
    elif out["drift"]:
        out["reason"] = "live_drift"
    else:
        out["ok"], out["reason"] = True, "ok"
    return out


def mix_low_band(mix: np.ndarray, rate: int) -> np.ndarray:
    """The full mix's kick region (``ATTACK_ALT_BAND`` Hz), zero-phase 4th-order Butterworth, mono: the attack source for a song
    whose drum stem has too few hits to place the grid."""
    sos = butter(4, ATTACK_ALT_BAND, btype="bandpass", fs=rate, output="sos")
    return sosfiltfilt(sos, to_mono(mix).astype(np.float64)).astype(np.float32)


def attack_downbeats(drums: np.ndarray, rate: int, downbeats) -> np.ndarray:
    """Tracker downbeats moved onto the 10 % attack rise of the drum stem. The search is wider than the beat
    placement's +-15 ms (``DOWNBEAT_SEARCH_MS``) on purpose: a hit that is late or early by more than that is
    drift, and it must show up in the std with its real offset, not be dropped as "no attack" (a drifting drummer
    would then pass through the missing-attack tolerance). NaN only where there is no drum hit near the downbeat
    (a fill or a drop-out)."""
    return attack.attack_times(drums, rate, np.asarray(downbeats, float), search_ms=DOWNBEAT_SEARCH_MS)


# --------------------------------------------------------------------------------------- rule 4: B_groove
def hit_counts(drums: np.ndarray, rate: int, b0: float, bar_s: float, n_bars: int) -> tuple[np.ndarray, np.ndarray]:
    """``(kick_hits, drum_onsets)`` per bar from ``b0`` on a rigid grid: kick-band (20-150 Hz) onset peaks and
    all-band onset peaks of the drum stem."""
    y, r = gridaudit.to_analysis_rate(drums, rate)
    kick_fn, kick_fps = gridaudit.band_flux(y, r, gridaudit.KICK_BAND)
    all_fn, all_fps = onset_odf.odf(y, r, "flux")
    counts = []
    for fn, fps in ((kick_fn, kick_fps), (all_fn, all_fps)):
        idx, _ = onset_odf.peaks(fn, fps)
        bars = np.floor((onset_odf.peak_times(idx, fps) - b0) / bar_s).astype(int)
        counts.append(np.bincount(bars[(bars >= 0) & (bars < n_bars)], minlength=n_bars))
    kick, ons = counts
    return kick, ons


def bar_rms(drums_db: np.ndarray) -> np.ndarray:
    """Per-bar RMS amplitude from ``mashup.analyse`` ``drums_db`` (mean-square dB, so 10^(dB/20))."""
    return 10.0 ** (np.asarray(drums_db, float) / 20.0)


def groove_bar(drums_db, kick_hits, drum_onsets, *, b0_bar: int = 0) -> dict:
    """First bar ``b >= b0_bar`` such that bars ``b`` and ``b+1`` both have drum RMS >= 0.4 x the median bar drum
    RMS (amplitude ratio) and support (>= 2 kick-band hits or >= 4 drum onsets). ``{"bar": None, ...}`` when
    none qualifies."""
    rms = bar_rms(drums_db)
    med = float(np.median(rms)) if len(rms) else 0.0
    ok = (rms >= GROOVE_RATIO * med) & (rms > 10 ** (SILENT_DB / 20) * 2) & (
        (np.asarray(kick_hits) >= GROOVE_MIN_KICKS) | (np.asarray(drum_onsets) >= GROOVE_MIN_ONSETS))
    bar = None
    for b in range(max(0, b0_bar), len(ok) - GROOVE_RUN_BARS + 1):
        if ok[b:b + GROOVE_RUN_BARS].all():
            bar = b
            break
    return {"bar": bar, "median_rms": med, "threshold_rms": GROOVE_RATIO * med, "qualifying": ok.tolist()}


# --------------------------------------------------------------------------------------- 7.5: already a DJ intro
def has_dj_intro(drums_db, vocal_active, rate_frames_s: float, *, anchor_bar: int, bar_s: float) -> dict:
    """True when the first 8 bars from the anchor all have drum RMS >= 0.5 x the median bar drum RMS and fewer
    than 5 % of their 50 ms frames are vocal-active (``mashup.vocal_activity``). [owner rule; the vocal unit is
    [mine]]. ``vocal_active`` is the bool per frame of ``rate_frames_s`` seconds (0.05)."""
    rms = bar_rms(drums_db)
    seg = rms[anchor_bar:anchor_bar + DJ_INTRO_BARS]
    if len(seg) < DJ_INTRO_BARS or not len(rms):
        return {"has_dj_intro": False, "reason": "fewer than 8 bars after the anchor", "vocal_share": None}
    a = int(round(anchor_bar * bar_s / rate_frames_s))
    b = int(round((anchor_bar + DJ_INTRO_BARS) * bar_s / rate_frames_s))
    va = np.asarray(vocal_active, bool)[a:b]
    share = float(va.mean()) if len(va) else 0.0
    drums_ok = bool((seg >= DJ_INTRO_DRUM_RATIO * float(np.median(rms))).all())
    return {"has_dj_intro": drums_ok and share < DJ_INTRO_VOCAL_SHARE, "drums_every_bar": drums_ok,
            "vocal_share": round(share, 4), "reason": "ok"}


# --------------------------------------------------------------------------------------- rule 6: length
def intro_bars_for(family: str | None, margin: float | None, bpm: float) -> dict:
    """``{"bars": 8|16, "reason"}``. 16 for house/techno/edm/dnb/dubstep/amapiano when the genre margin is at least
    the floor (0.15, ``bpm_priors.json``); 8 for every other family, an unknown family, a low margin, or when 16
    bars would run past 40 s (BPM < 96)."""
    floor = priors()["genre_margin_floor"]
    if family not in LONG_FAMILIES + SHORT_FAMILIES:
        return {"bars": 8, "reason": "unknown family"}
    if margin is None or margin < floor:
        return {"bars": 8, "reason": f"genre margin under {floor}"}
    if family in SHORT_FAMILIES:
        return {"bars": 8, "reason": f"family {family}"}
    if 16 * 4 * 60.0 / bpm > MAX_INTRO_S:
        return {"bars": 8, "reason": f"16 bars at {bpm:.0f} BPM exceed {MAX_INTRO_S:g} s"}
    return {"bars": 16, "reason": f"family {family}"}


# --------------------------------------------------------------------------------------- the plan
def _pickup_before(vocals: np.ndarray, rate: int, t_s: float, bar_s: float) -> float:
    """Seconds of vocal pickup running up to ``t_s`` within the last half bar (``intro.vocal_pickup``; the song's
    own vocal floor = its 50 ms p95 - 15 dB, as ``mashup.vocal_activity``)."""
    v = np.asarray(vocals, np.float32)
    v = v if v.ndim == 2 else v[:, None]
    m = to_mono(v)
    win = int(ACTIVITY_WIN_S * rate)
    n = len(m) // win
    if n == 0:
        return 0.0
    db = 10 * np.log10(np.mean(m[:n * win].astype(np.float64).reshape(n, win) ** 2, axis=1) + 1e-12)
    ref = np.percentile(db[db > -90], 95) if np.any(db > -90) else -90.0
    floor = max(ref - 15.0, -45.0)
    frames = vocal_pickup(v, int(round(t_s * rate)), int(round(bar_s * rate)), rate, floor)
    return frames / rate


FOLD_TOL_MS = 40.0             # [proposal] a downbeat this far from the half-bar lattice is spurious and dropped before folding
BPM_SANE_MAX = 190.0           # [proposal] a folded grid must land at or under this (fold by 2, or by 4 when 2 is not enough)
FOLD_BAR_TOL = 0.02            # [proposal] the folded bar must be twice the half bar within this share, else no fold


def steady_from(downbeats, bar: float, *, run: int = 4, tol: float = 0.05) -> np.ndarray:
    """Indices of the sorted ``downbeats`` from the first one that starts ``run`` consecutive bars each within ``tol`` of
    ``bar`` (a [proposal] rule): drops the extra downbeats the tracker put on half bars before the grid settles."""
    d = np.diff(np.asarray(downbeats, float))
    ok = np.abs(d / bar - 1.0) <= tol
    for i in range(0, len(ok) - run + 1):
        if ok[i:i + run].all():
            return np.arange(i, len(downbeats))
    return np.arange(0)


def fold_lattice(downbeats, levels=None) -> tuple[np.ndarray, dict]:
    """The lattice part of ``fold_double_time`` on plain numbers: ``(indices, info)``, ``indices`` into the sorted
    ``downbeats`` that are kept. ``levels``: one drum level per downbeat (the kick-band RMS around it); ``None`` falls back to
    1 where the downbeat has any level at all (all equal: phase 0)."""
    db = np.asarray(downbeats, float)
    order = np.argsort(db, kind="stable")
    db = db[order]
    lv = None if levels is None else np.asarray(levels, float)[order]
    everything = np.arange(len(db))
    bar = float(np.median(np.diff(db))) if len(db) > 1 else 0.0
    info = {"folded": False, "bpm_from": round(240.0 / bar, 3) if bar > 0 else None, "bpm_to": None, "phase": None,
            "reason": None}
    if bar <= 0 or 240.0 / bar <= BPM_FOLD_ABOVE or len(db) < 8:
        return order[everything], info
    d = np.diff(db)
    f = 2 if 240.0 / bar / 2.0 <= BPM_SANE_MAX else 4      # the bar must land in a sane range: fold by 2, else by 4
    half = float(np.median(d / np.maximum(1.0, np.round(d / bar))))   # the lattice step (a beat for f = 4, a half bar for f = 2)
    k = np.round((db - db[0]) / half)
    keep = np.ones(len(db), bool)
    for _ in range(2):
        slope, icpt = np.polyfit(k[keep], db[keep], 1)
        res = db - (icpt + slope * k)
        keep = np.abs(res) <= FOLD_TOL_MS * 1e-3
    best: dict[int, int] = {}
    for i in np.flatnonzero(keep):
        if int(k[i]) not in best or abs(res[i]) < abs(res[best[int(k[i])]]):
            best[int(k[i])] = int(i)
    slots = sorted(best)
    level = {sl: (1.0 if lv is None else float(lv[best[sl]])) for sl in slots}
    mean = [np.mean([level[sl] for sl in slots if sl % f == par] or [0.0]) for par in range(f)]
    phase = int(np.argmax(mean))
    sel = [best[sl] for sl in slots if sl % f == phase]
    if len(sel) < 4:
        info["reason"] = "too few downbeats left after folding"
        return order[everything], info
    dk = np.diff(np.array([sl for sl in slots if sl % f == phase]))          # lattice steps, multiples of f
    folded = float(np.median(np.diff(db[sel]) / np.maximum(1.0, dk / float(f))))
    if abs(folded / (f * half) - 1.0) > FOLD_BAR_TOL:
        info["reason"] = f"folded bar {folded:.3f} s is not {f} times the lattice step {half:.3f} s"
        return order[everything], info
    info.update(folded=True, bpm_to=round(240.0 / folded, 3), phase=phase, factor=f)
    return order[np.array(sel)], info


ATTACK_SHARE_MIN = 0.5           # [proposal] fewer downbeats than this share with a drum-stem attack: take the mix's low-band attacks
ATTACK_ALT_BAND = (40.0, 150.0)  # [owner] Hz, the kick region of the full mix
BAR_SNAP_FRAC = 0.35           # [proposal] a tracker downbeat within this share of the local bar of the expected start is that bar's start


def regularize_bar_starts(downbeats, attacks, t0: float, bar_s: float, duration_s: float) -> tuple[np.ndarray, np.ndarray]:
    """One bar start per bar from ``t0`` on, from the tracker's downbeats and their attacks (NaN: none). Each next start is the
    downbeat (the attack time where there is one) nearest to ``previous + local bar`` within ``BAR_SNAP_FRAC`` of the local
    bar; extra downbeats (beats, onsets, a doubled grid) closer than that are skipped, and where the tracker has no downbeat
    the expected start is interpolated (``hit`` False). The local bar is the median of the last four bars, so a drift or a
    tempo change is followed. ``(starts, hit)``."""
    db = np.asarray(downbeats, float)
    att = np.asarray(attacks, float)
    i0 = int(np.argmin(np.abs(db - t0)))
    near = abs(db[i0] - t0) <= BAR_SNAP_FRAC * bar_s
    first = att[i0] if near and not np.isnan(att[i0]) else (db[i0] if near else t0)
    starts, hit = [float(first)], [bool(near and not np.isnan(att[i0]))]
    local = float(bar_s)
    while True:
        exp = starts[-1] + local
        if exp > duration_s - 0.5 * local:
            break
        k = np.flatnonzero(np.abs(db - exp) <= BAR_SNAP_FRAC * local)
        if len(k):
            j = k[np.argmin(np.abs(db[k] - exp))]
            has = not np.isnan(att[j])
            t = float(att[j] if has else db[j])
            if t <= starts[-1] + 0.5 * local:               # never go backwards or double up
                t, has = exp, False
        else:
            t, has = exp, False
        starts.append(t)
        hit.append(bool(has))
        if len(starts) >= 5:
            local = float(np.median(np.diff(starts[-5:])))
    return np.array(starts), np.array(hit, bool)


def downbeat_levels(drums: np.ndarray, rate: int, downbeats) -> np.ndarray:
    """RMS of the drum stem from 20 ms before to 120 ms after each downbeat (the real bar 1 carries the kick)."""
    x = to_mono(drums)
    out = np.zeros(len(downbeats))
    for i, t in enumerate(np.asarray(downbeats, float)):
        seg = x[max(0, int((t - 0.02) * rate)):int((t + 0.12) * rate)]
        out[i] = float(np.sqrt(np.mean(np.square(seg, dtype=np.float64)))) if len(seg) else 0.0
    return out


def fold_double_time(drums: np.ndarray, rate: int, downbeats) -> tuple[np.ndarray, dict]:
    """Beat This sometimes puts "downbeats" on every half bar of a song at 70-105 BPM, which reads as 140-210 BPM. When the
    grid is faster than ``BPM_FOLD_ABOVE``: index every downbeat on the half-bar lattice by its TIME (``round((t - t0) /
    half_bar)``, so missing and spurious downbeats do not shift the others), drop those more than ``FOLD_TOL_MS`` off the
    line, keep one hit per lattice slot, and keep the slots of one parity: the one whose drum hits (kick band) are stronger
    on average (the real bar 1 carries the kick, the half bar between may not). The folded bar must come out at twice the half bar
    within ``FOLD_BAR_TOL`` or nothing is folded (``reason``). ``{"folded", "bpm_from", "bpm_to", "phase", "reason"}``.
    A heuristic, not proof: a song that is really that fast is folded wrongly; the caller can pass ``fold_tempo=False``."""
    db = np.sort(np.asarray(downbeats, float))
    idx, info = fold_lattice(db, downbeat_levels(drums, rate, db))
    return db[idx], info


def plan_anchor(mix: np.ndarray, drums: np.ndarray, vocals: np.ndarray, rate: int, downbeats, *,
                family: str | None = None, margin: float | None = None, beats=None,
                grid_mode: str | None = None, full_intro: bool = False, fold_tempo: bool = True) -> dict:
    """Everything PR-2 needs to know about where this song enters, or the reason it is refused.

    ``downbeats``: Beat This downbeats of the mix (20 ms quantised; made on a hot-start-padded file by
    ``grid.estimate_beats``). ``beats`` (optional): all tracker beats, for ``tempo_change_flags``;
    ``grid_mode`` (optional): ``beat_grid.decide`` mode, ``dynamic`` flags ``live_drift``.
    Club edit (default): the song is entered at ``entry_s`` = the attack of ``B_groove``; a ``pickup`` span or a
    vocal pickup before ``B_groove`` goes in ``pickup_s`` for PR-2 to overlay on the last intro bar. Full intro:
    no loop; the output starts ``FILE_START_LEAD_S`` before the first audible sample.
    Refusals: ``status`` is ``refused`` with ``reason`` in silent_file, no_downbeats, no_groove (the fallback chain then
    builds from tier 3 or 4; only a silent file or a song under 2 bars gets no intro). ``grid_after_audio`` is ``status`` ``fallback``
    (DJAI-448): tier 4 with the measured offset in ``note``. Drift and tempo events are flags, never refusals. A song that already opens with a drum intro (``has_dj_intro``) is NOT refused or skipped (owner, 4 Dec): the flag is information only."""
    db = np.sort(np.asarray(downbeats, float))
    dur = min(len(to_mono(mix)), len(to_mono(drums))) / rate    # the audio that exists: a longer stem is not more song

    def bars(b0: float, bar_s: float):
        track = analyse("drums", {"drums": drums}, rate, 240.0 / bar_s, downbeat_s=b0)
        kick, ons = hit_counts(drums, rate, b0, bar_s, len(track.drums_db))
        return track.drums_db, kick, ons

    def dj(drums_db, anchor_bar: int, bar_s: float) -> dict:
        va = vocal_activity(to_mono(vocals), rate)
        return has_dj_intro(drums_db, va, ACTIVITY_WIN_S, anchor_bar=anchor_bar, bar_s=bar_s)

    att_drums = attack_downbeats(drums, rate, db) if len(db) >= 4 else np.zeros(0)
    alt = None
    if len(db) >= 4 and float(np.mean(~np.isnan(att_drums))) < ATTACK_SHARE_MIN:     # a sparse drum stem: measure the mix's kick region too
        alt = attack_downbeats(mix_low_band(mix, rate), rate, db)
    return plan_from_measurements(
        first_audible=first_audible_s(mix, rate), downbeats=db, attack_alt_all=alt,
        attack_all=att_drums,
        levels_all=downbeat_levels(drums, rate, db) if len(db) >= 4 and fold_tempo else None,
        duration_s=dur, bars=bars, dj_info=dj, pickup_before=lambda t, bar_s: _pickup_before(vocals, rate, t, bar_s),
        beats=beats, family=family, margin=margin, grid_mode=grid_mode, full_intro=full_intro, fold_tempo=fold_tempo)


def plan_from_measurements(*, first_audible, downbeats, attack_all, attack_alt_all=None, levels_all=None, duration_s: float, bars, dj_info,
                           pickup_before=None, beats=None, family: str | None = None, margin: float | None = None,
                           grid_mode: str | None = None, full_intro: bool = False, fold_tempo: bool = True) -> dict:
    """The anchor rules on measured numbers instead of audio (``plan_anchor`` measures, this decides). ``downbeats``: the
    tracker's, sorted; ``attack_all``: the attack time of each (NaN where no hit); ``levels_all``: drum level at each (for the
    double-time fold; ``None``: the fold sees all equal); ``bars(b0, bar_s) -> (drums_db, kick_hits, drum_onsets)`` (the
    last two may be ``None``: support taken as given); ``dj_info(drums_db, anchor_bar, bar_s)``: the ``has_dj_intro`` dict;
    ``pickup_before(t, bar_s)``: seconds of vocal pickup before ``t`` (``None``: none). ``attack_alt_all``: the attack time of each
    downbeat measured on the mix's low band; used in place of the drum stem's when fewer than ``ATTACK_SHARE_MIN`` of the
    downbeats have a drum attack and the mix finds more (``attack_source`` reports which). Regression tests replay real
    songs' measured lists through this function (tests/fixtures/intro_real, numbers only)."""
    out: dict = {"status": "refused", "reason": None, "mode": "full" if full_intro else "club",
                 "method": "rules 1-6 and 7.5 of docs/products/INTROS-V2.md; thresholds are starting values, "
                           "not probabilities, not tuned on real songs", "flags": []}
    t_aud = first_audible
    out["first_audible_s"] = t_aud
    if t_aud is None:
        out["reason"] = "silent_file"
        return out
    db = np.asarray(downbeats, float)
    if len(db) < 4:
        out["reason"] = "no_downbeats"
        return out
    att_all = np.asarray(attack_all, float)
    out["attack_source"] = "drums"
    if attack_alt_all is not None and len(att_all):
        alt_all = np.asarray(attack_alt_all, float)
        share_d, share_a = float(np.mean(~np.isnan(att_all))), float(np.mean(~np.isnan(alt_all)))
        out["attack_share"] = {"drums": round(share_d, 3), "mix_low": round(share_a, 3)}
        if share_d < ATTACK_SHARE_MIN and share_a > share_d:
            att_all = np.where(np.isnan(alt_all), att_all, alt_all)         # the mix's kick region places the grid
            out["attack_source"] = "mix_low"
    if fold_tempo:
        idx, fold = fold_lattice(db, levels_all)
        if fold["folded"]:
            out["flags"].append("tempo_folded")
            out["tempo_fold"] = fold
        elif fold["reason"]:
            out["flags"].append("tempo_fold_failed")
            out["tempo_fold"] = fold
        db, att = db[idx], att_all[idx]
    else:
        att = att_all
    bar_song = float(np.median(np.diff(db)))
    bar_s = float(np.median(np.diff(db[:ENTRY_BARS + 1])))
    ratio = bar_s / bar_song if bar_song > 0 else 1.0
    if fold_tempo and len(db) >= 8 and any(abs(ratio / r - 1.0) <= ENTRY_MEDIAN_RATIO_TOL for r in (0.25, 0.5, 2.0, 4.0)):
        # the entry's bar is half (or double) the song's median: extra downbeats on the half bars near the opening (song 20:
        # 3.52, 4.52, 5.02, 6.04 ahead of a steady 2.02 s grid). Keep the downbeats from where the grid settles on the median bar, flag it folded.
        keep = steady_from(db, bar_song)
        if len(keep) >= 8:
            db, att = db[keep], att[keep]
            out["flags"].append("tempo_folded")
            out["tempo_fold"] = {"folded": True, "reason": "entry_bar_vs_song_median", "bar_entry_s": round(bar_s, 4),
                                 "bar_song_median_s": round(bar_song, 4), "kept": int(len(keep))}
            bar_song = float(np.median(np.diff(db)))
            bar_s = float(np.median(np.diff(db[:ENTRY_BARS + 1])))      # a drifting song's median bar is not the bar at its start
    ok0 = not np.isnan(att[0])
    b0 = float(att[0]) if ok0 else float(db[0])
    if not ok0:
        out["flags"].append("b0_unrefined")
    out.update(b0_s=b0, bar_s=bar_s, bpm=round(240.0 / bar_s, 3))
    cls = start_class(t_aud, b0, bar_s)
    out["start_class"] = cls
    if full_intro:                                    # rule 5: no loop, no splice, no FX; the song is untouched
        out.update(status="ok", reason=None, entry_s=max(0.0, t_aud - FILE_START_LEAD_S), loop=False,
                   fade_in_s=FULL_INTRO_FADE_S)
        return out
    if cls == "grid_after_audio":
        # DJAI-448: not a refusal (music starts after the grid's first downbeat). The song's own start is the anchor the grid-free tier 4 uses; the measured offset is a note.
        off = b0 - t_aud
        out.update(status="fallback", reason=cls, grid_after_audio_s=round(float(-off), 3), entry_s=None, loop=False)
        out["note"] = (f"grid_after_audio: the first audible sound (at {t_aud:.3f} s) is {-off * 1000:.0f} ms after the first downbeat B0 ({b0:.3f} s) "
                       f"(limit for a clean start {CLEAN_TOL_S * 1000:.0f} ms, DJAI-448); not a refusal: the intro is built from the "
                       f"song's own opening (tier 4, no grid needed)")
        out["flags"].append("grid_after_audio")
        return out

    for _pass in range(2):      # pass 2 only when the entry's fitted bar differs from the first estimate: the bar count and
        # every per-bar array must come from the FINAL bar length (song 05: the first 25 raw downbeats include
        # beat-spaced spurious ones, median 1.62 s, the fitted entry bar is 2.0005 s; counting with 1.62 gave 119 bars)
        n_bars = max(0, int((duration_s - b0) // bar_s))     # whole bars that fit in the audio, from b0 to its end
        out["duration_s"] = round(float(duration_s), 3)
        drums_db, kick, ons = bars(b0, bar_s)
        drums_db = np.asarray(drums_db, float)[:n_bars]       # a bar grid never runs past the audio, whatever the callback measured
        kick = None if kick is None else np.asarray(kick)[:n_bars]
        ons = None if ons is None else np.asarray(ons)[:n_bars]
        ones = np.full(len(drums_db), GROOVE_MIN_KICKS)
        g = groove_bar(drums_db, ones if kick is None else kick, ones if ons is None else ons)
        out["n_bars"] = n_bars
        if g["bar"] is None:
            out["reason"] = "no_groove"
            return out
        bg = g["bar"]
        out.update(b_groove_bar=bg, b_groove_s=b0 + bg * bar_s, groove_median_rms=g["median_rms"])
        chk, shift = None, 0
        for shift in range(GRID_RETRY_SHIFTS + 1):           # the window is picked by time, so a spurious tracker downbeat
            lo = out["b_groove_s"] + (shift - 0.5) * bar_s   # before it cannot move it
            hi = out["b_groove_s"] + (shift + GRID_CHECK_BARS + 0.5) * bar_s
            if shift and hi > db[-1] + 0.5 * bar_s:
                break
            res = grid_fit_check(att[(db >= lo) & (db <= hi)], bar_s)
            chk = chk or res                                 # the report shows the first window if none passes
            if res["ok"]:
                chk = res
                break
        out["grid_check"] = {"first_8_bars": chk, "window_shift_bars": shift if chk["ok"] else None,
                             "whole_song": grid_fit_check(att, bar_s)}
        fit_bar = chk["bar_fit_ms"] / 1000.0 if chk["ok"] and chk["bar_fit_ms"] else None
        if fit_bar is None:
            break
        out["bar_s_song_median"] = bar_song
        redo = _pass == 0 and abs(fit_bar - bar_s) > 1e-3 * bar_s   # 0.1 %: below that the counts do not change
        bar_s = fit_bar
        out.update(bar_s=bar_s, bpm=round(240.0 / bar_s, 3))      # the entry's own bar
        if not ok0 and _pass == 0 and chk["line"] is not None:
            # B0 is the tracker's downbeat (no drum attack there: an intro without drums, song 45). The window's own attack
            # fit knows where the grid really sits: move B0 to that phase, within the same bar, and measure again from it.
            t0_fit, slope = chk["line"]
            b0_fit = t0_fit + round((b0 - t0_fit) / slope) * slope
            if abs(b0_fit - b0) > B0_FIT_MAX_FRAC * bar_s:
                # a phase jump, not a refinement (song 07: the tracker's early downbeats are free time, 0.64 s = 0.35 bar off
                # the grid the attacks fit): keep the tracker's phase and say so
                out["flags"].append("b0_fit_rejected")
            elif abs(b0_fit - b0) > 0.01:
                b0 = float(b0_fit)
                out.update(b0_s=b0)
                out["flags"].append("b0_from_fit")
                redo = True
        if not redo:
            break
    n_final = max(0, int((duration_s - out["b0_s"]) // out["bar_s"]))
    if n_final < out["n_bars"]:                             # the last fit moved the bar a hair: the count follows the final bar
        out["n_bars"] = n_final
    whole = out["grid_check"]["whole_song"]
    if not whole["ok"] and not whole["drift"]:
        out["flags"].append("whole_song_outliers")      # tracker downbeats in the wrong place elsewhere: reported only
    if whole["drift"] or grid_mode == "dynamic":
        out["flags"].append("whole_song_drift")         # the grid bends somewhere: reported; the intro needs only its local region
    measured = False        # plan on the song's own measured bar starts (`bar_starts_s`): local grid drifts or the tempo changes
    if not chk["ok"]:
        # the 8-bar window is not one straight grid (live playing). DJAI-406: that is not a refusal. Judge the short local
        # window (entry to entry + 2 bars, shifted like the long one); steady there -> plan normally, `live_drift_local_ok`
        # is information. Drifting even there -> plan on the song's own measured downbeats (`bar_starts_s`, grid-unsafe flag
        # `live_drift` so the picker keeps to beat-level effects); the renderer places each copy at its measured bar start.
        loc = None
        for sh in range(GRID_RETRY_SHIFTS + 1):
            lo_l = out["b_groove_s"] + (sh - 0.5) * bar_s
            hi_l = out["b_groove_s"] + (sh + LOCAL_CHECK_BARS + 0.5) * bar_s
            r = grid_fit_check(att[(db >= lo_l) & (db <= hi_l)], bar_s, min_valid=LOCAL_MIN_VALID)
            loc = loc or r
            if r["ok"]:
                loc = r
                break
        out["grid_check"]["local_window"] = loc
        if loc["ok"]:
            out["flags"].append("live_drift_local_ok")
        else:
            out["flags"].append("live_drift")
            measured = True
    if beats is not None:
        ev = tempo_change_flags(beats)["events"]
        lo, hi = out["b_groove_s"], out["b_groove_s"] + GRID_CHECK_BARS * bar_s
        # an event within one beat of the entry is the opening settling into the groove (free time, then the pulse), not a
        # change inside the window: it counts as "before"
        inside = [e for e in ev if lo + bar_s / 4.0 < e["at_s"] <= hi]
        for e in inside:
            e["bar_change_frac"] = round(abs(e["after_bpm"] - e["before_bpm"]) / max(e["before_bpm"], 1e-9), 4)
        out["tempo_events_in_window"] = inside
        # DJAI-440/447: an event is never a refusal and no size of it gates anything. Every event in the window is reported
        # with its measured change; the intro is retimed to the entry's local tempo (the fitted entry bar, or the measured
        # bar starts when the fit bends). Only the detector-error test below decides if the window's own fit contradicts it.
        # The window's own attack fit decides, at the 50 ms alignment limit (DJAI-445), whether the entry window is one
        # straight grid at its local tempo (the fitted bar is that tempo): then the events are notes only. When the fit bends the
        # intro is planned on the measured bar starts. Neither case refuses or depends on how big the event is.
        straight = bool(chk["ok"] and chk["median_abs_ms"] is not None and not chk["n_outliers"])
        if inside and straight:
            out["flags"].append("tempo_event_ignored")      # the window's fit is straight at the entry's tempo: the events are notes
            out["tempo_note"] = (f"tempo_event_ignored: {len(inside)} tempo event(s) in the 8-bar entry window "
                                 f"(largest {max(e['bar_change_frac'] for e in inside) * 100:.2f} % change) but the window's attack fit is "
                                 f"straight (median {chk['median_abs_ms']} ms against the {FIT_MEDIAN_MS:.0f} ms limit, nothing off the line); "
                                 f"a note, not a refusal: the intro uses the entry's fitted bar")
        elif inside:
            out["flags"].append("tempo_change")     # DJAI-406: no refusal; planned on the measured bar starts, flagged grid-unsafe
            if max(e["bar_change_frac"] for e in inside) <= TEMPO_EVENT_NOTE_FRAC:
                out["flags"].append("tempo_event_minor")
            out["detail"] = {"tempo_events": inside, "window_median_abs_ms": chk["median_abs_ms"]}
            out["tempo_note"] = (f"tempo_change: {len(inside)} tempo event(s) in the 8-bar entry window "
                                 f"(largest {max(e['bar_change_frac'] for e in inside) * 100:.2f} % change, first at "
                                 f"{min(e['at_s'] for e in inside):.2f} s); the window's attack fit is not straight "
                                 f"(limit {FIT_MEDIAN_MS:.0f} ms); a note, not a refusal: the intro is retimed to the entry's own tempo")
            measured = True
        if any(e["at_s"] > hi for e in ev):
            out["flags"].append("tempo_change_later")   # after the entry region: the loop search keeps to its tempo (intro_loop)
        elif any(e["at_s"] <= lo + bar_s / 4.0 for e in ev):
            out["flags"].append("tempo_change_before")
    if measured:
        starts, got = regularize_bar_starts(db, att, out["b_groove_s"], bar_s, duration_s)
        out["bar_starts_s"] = [round(float(t), 4) for t in starts]
        out["bar_starts_hit"] = [bool(h) for h in got]      # False: no drum attack, the tracker's downbeat or an interpolated bar stands in

    dj = dj_info(drums_db, bg, bar_s)
    out["has_dj_intro"] = dj
    if dj["has_dj_intro"]:                    # owner, 4 Dec: no song is skipped. Info only; the intro is built as usual
        out["flags"].append("has_dj_intro")
    out["intro"] = intro_bars_for(family, margin, 240.0 / bar_s)
    pickup = None
    if (cls == "pickup" or (cls == "clean" and b0 - t_aud > PICKUP_OVERLAY_MIN_S)) and bg == 0:
        pickup = (t_aud, b0)                           # the source mix [first audible, B0), unmodified
    elif bg > 0:                                       # skit/pad skipped; only a vocal pickup before B_groove stays
        p = 0.0 if pickup_before is None else pickup_before(out["b_groove_s"], bar_s)
        if p > 0:
            pickup = (out["b_groove_s"] - p, out["b_groove_s"])
    out.update(status="ok", reason=None, entry_s=out["b_groove_s"], loop=True, pickup_s=pickup,
               skipped_s=(0.0, out["b_groove_s"]))
    return out


# --------------------------------------------------------------------------------------- `intros plan` (no audio out)
def plan_song(song, stems_dir, *, family: str | None = None, margin: float | None = None,
              full_intro: bool = False) -> dict:
    """Run the anchor on one file: mix from ``song``, ``drums.*`` and ``vocals.*`` from ``stems_dir``, downbeats from
    Beat This (``grid.estimate_beats``, hot-start padded). Reads audio, writes none."""
    from pathlib import Path

    from . import audio_io, grid
    song, stems_dir = Path(song), Path(stems_dir)
    mix = audio_io.load(song)
    stems = {}
    for name in ("drums", "vocals"):
        found = sorted(stems_dir.glob(f"{name}.*"))
        if not found:
            return {"song": song.name, "status": "refused", "reason": "no_stems"}
        x = audio_io.load(found[0])
        stems[name] = x[:len(mix)] if len(x) >= len(mix) else np.concatenate(
            (x, np.zeros((len(mix) - len(x), 2), np.float32)))
    beats, downbeats = grid.estimate_beats(str(song))
    out = plan_anchor(mix, stems["drums"], stems["vocals"], audio_io.SAMPLE_RATE, downbeats, family=family,
                      margin=margin, beats=beats, full_intro=full_intro)
    out["song"] = song.name
    return out


def format_plan(p: dict) -> str:
    """One line per song: start class, B0, B_groove, N and the grid check. Numbers only; no claim about sound."""
    if p.get("status") == "fallback":
        return f"{p.get('song', '?')}: FALLBACK {p.get('reason')} (tier 4, no grid needed): {p.get('note')}"
    if p.get("status") != "ok":
        return f"{p.get('song', '?')}: REFUSED {p.get('reason')}"
    if p["mode"] == "full":
        return f"{p['song']}: full intro, starts {p['entry_s']:.3f} s, no loop"
    g = p["grid_check"]["first_8_bars"]
    return (f"{p['song']}: {p['start_class']}  B0 {p['b0_s']:.3f} s  B_groove bar {p['b_groove_bar']} "
            f"({p['b_groove_s']:.3f} s)  N {p['intro']['bars']}  grid median {g['median_abs_ms']} ms "
            f"({'pass' if g['ok'] else 'FAIL'})")
