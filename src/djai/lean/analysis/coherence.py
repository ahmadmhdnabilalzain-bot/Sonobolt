"""Tempo coherence and the side-lobe mirror test (BUILD-LIST item 10; study 360 F1/F3; item 9 support terms).

Pure functions of an onset envelope (or of beat times turned into one), so synthetic click tracks can test them.

* ``tempo_coherence``: windowed phasor ``R`` in [0, 1] at one tempo. The envelope is cut into windows of
  ``window_s`` (50 % overlap, never fewer than two beat periods). In each window the complex sum of the onset
  envelope at the beat frequency gives a phasor; its *clarity* is ``|z| / sum(onset)``. Every window phasor is
  normalised to unit length, weighted by clarity only, summed over the windows and divided by the sum of
  weights. ``R`` is 1 when every window agrees on the beat phase at that tempo and collapses when the tempo is
  wrong, because a tempo error rotates the phase window after window. A constant tempo with a phase jump
  (an edit) reads low at the true tempo.
* ``coherence_curve`` / ``fit_check``: scan a tempo span and compare the peak with the fitted tempo.
* ``mirror_lobe_test``: reflect a decisive side peak across the tested tempo. If the mirror point keeps most of
  the peak's coherence, the track has matching lobes on both sides of a null: the signature of a phase
  discontinuity, not of a wrong tempo.
* ``tempo_support``: ACF and Fourier terms for the soft tempo score in ``bpm_window.fold_to_window``.

All numbers are heuristics, not probabilities. Constants below are provisional; none was tuned on audio.
``coherence_from_times`` runs on a beat list, so it checks the grid for self-consistency, not the audio.
"""
from __future__ import annotations

import numpy as np

HOP_S = 0.005                 # envelope frame for beat-time envelopes
WINDOW_S = 4.0                # study 360 F1
MIN_WINDOW_PERIODS = 2.0
SCAN_SPAN_BPM = 0.5
SCAN_STEP_BPM = 0.02
FIT_PEAK_MIN_OFFSET_BPM = 0.1     # peak this far from the fit AND at least twice as coherent: the fit is wrong
FIT_PEAK_RATIO = 2.0
FIT_OFF_MIN_OFFSET_BPM = 0.04     # softer flag for a clean, single-grid track (two scan steps)
FIT_OFF_CLEAN_R = 0.9
MIRROR = {"span_frac": 0.02, "step_bpm": 0.02, "min_coherence": 0.5, "peak_ratio": 2.0, "min_move_bpm": 0.3,
          "mirror_ratio": 0.7}


# --------------------------------------------------------------------------------------- envelopes
def envelope_from_times(times, strengths=None, *, hop_s: float = HOP_S, duration_s: float | None = None) -> np.ndarray:
    """An impulse envelope: each time is split between its two nearest frames (linear), so a beat between frames
    does not add quantisation noise. ``strengths`` default to 1."""
    t = np.asarray(times, float)
    if not len(t):
        return np.zeros(1)
    s = np.ones(len(t)) if strengths is None else np.asarray(strengths, float)
    end = float(t.max()) if duration_s is None else float(duration_s)
    n = int(np.ceil(end / hop_s)) + 3
    env = np.zeros(n)
    pos = t / hop_s
    i = np.floor(pos).astype(int)
    frac = pos - i
    ok = (i >= 0) & (i + 1 < n)
    np.add.at(env, i[ok], s[ok] * (1 - frac[ok]))
    np.add.at(env, i[ok] + 1, s[ok] * frac[ok])
    return env


def _window_bounds(n: int, frame_s: float, bpm: float, window_s: float) -> list[tuple[int, int]]:
    period = 60.0 / bpm
    w = max(window_s, MIN_WINDOW_PERIODS * period)
    wn = max(int(round(w / frame_s)), 4)
    hop = max(wn // 2, 1)
    if n < wn:
        return []
    return [(a, a + wn) for a in range(0, n - wn + 1, hop)]


def _phasors(onset: np.ndarray, frame_s: float, bpm: float, window_s: float):
    """Per-window complex sum at the beat frequency and the window energy (sum of the envelope)."""
    n = len(onset)
    bounds = _window_bounds(n, frame_s, bpm, window_s)
    if not bounds:
        return None
    w = 2 * np.pi * frame_s * bpm / 60.0
    z = np.exp(-1j * w * np.arange(n)) * onset
    cz = np.concatenate([[0j], np.cumsum(z)])
    ce = np.concatenate([[0.0], np.cumsum(onset)])
    a = np.array([b[0] for b in bounds])
    b = np.array([b[1] for b in bounds])
    return cz[b] - cz[a], ce[b] - ce[a]


def tempo_coherence(onset, frame_s: float, bpm: float, *, window_s: float = WINDOW_S) -> float | None:
    """Mean resultant length ``R`` of the clarity-weighted window phasors at ``bpm``; ``None`` for a silent or
    too-short envelope or ``bpm <= 0``. 1 = every window agrees on the beat phase."""
    onset = np.asarray(onset, float)
    if bpm <= 0 or frame_s <= 0 or not len(onset) or not np.isfinite(onset).all() or onset.max() <= 0:
        return None
    out = _phasors(np.clip(onset, 0, None), frame_s, bpm, window_s)
    if out is None:
        return None
    z, e = out
    mag = np.abs(z)
    live = (e > 1e-12) & (mag > 1e-12)
    if not live.any():
        return None
    clarity = np.where(live, mag / np.where(e > 1e-12, e, 1.0), 0.0)
    unit = np.where(live, z / np.where(mag > 1e-12, mag, 1.0), 0.0)
    total = clarity.sum()
    if total <= 0:
        return None
    return float(min(abs((clarity * unit).sum()) / total, 1.0))


def coherence_from_times(times, bpm: float, *, window_s: float = WINDOW_S) -> float | None:
    """``tempo_coherence`` of a beat-time list (grid self-consistency; says nothing about the audio)."""
    t = np.asarray(times, float)
    if len(t) < 4:
        return None
    return tempo_coherence(envelope_from_times(t), HOP_S, bpm, window_s=window_s)


def coherence_curve(onset, frame_s: float, bpm: float, *, span: float = SCAN_SPAN_BPM, step: float = SCAN_STEP_BPM,
                    window_s: float = WINDOW_S) -> tuple[np.ndarray, np.ndarray]:
    """``(bpms, R)`` over ``bpm +- span``; ``R`` is NaN where undefined."""
    grid = bpm + np.arange(-round(span / step), round(span / step) + 1) * step
    r = np.array([np.nan if (v := tempo_coherence(onset, frame_s, float(g), window_s=window_s)) is None else v
                  for g in grid])
    return grid, r


def _apex(grid: np.ndarray, r: np.ndarray) -> tuple[float, float]:
    """Highest point with parabolic interpolation (clamped to one step)."""
    i = int(np.nanargmax(r))
    if 0 < i < len(r) - 1 and np.isfinite(r[i - 1]) and np.isfinite(r[i + 1]):
        a, b, c = r[i - 1], r[i], r[i + 1]
        d = a - 2 * b + c
        off = 0.0 if d == 0 else float(np.clip(0.5 * (a - c) / d, -1, 1))
        step = grid[1] - grid[0]
        return float(grid[i] + off * step), float(b - 0.25 * (a - c) * off)
    return float(grid[i]), float(r[i])


def fit_check(onset, frame_s: float, bpm: float, *, span: float = SCAN_SPAN_BPM, step: float = SCAN_STEP_BPM,
              window_s: float = WINDOW_S) -> dict:
    """Coherence at the fitted ``bpm`` and at the best tempo within ``+-span``:
    ``{r_fit, r_peak, peak_bpm, peak_offset_bpm, fit_wrong, fit_off}`` or ``{"status": "not_run", ...}``.

    ``fit_wrong``: the peak is more than 0.1 BPM away and at least twice as coherent as the fit (study 360 F1).
    ``fit_off``: a clean single-grid track (R at the peak >= 0.9) whose peak is two or more scan steps from the
    fit: the fit is probably a few hundredths of a BPM out. Heuristic flags, not proofs."""
    grid, r = coherence_curve(onset, frame_s, bpm, span=span, step=step, window_s=window_s)
    if not np.isfinite(r).any():
        return {"status": "not_run", "reason": "silent or too short for a coherence scan"}
    r_fit = tempo_coherence(onset, frame_s, bpm, window_s=window_s)
    peak, r_peak = _apex(grid, r)
    off = peak - bpm
    r_fit = float(r_fit or 0.0)
    return {"r_fit": round(r_fit, 4), "r_peak": round(float(r_peak), 4), "peak_bpm": round(peak, 3),
            "peak_offset_bpm": round(off, 3),
            "fit_wrong": bool(abs(off) > FIT_PEAK_MIN_OFFSET_BPM and r_peak >= FIT_PEAK_RATIO * r_fit),
            "fit_off": bool(abs(off) >= FIT_OFF_MIN_OFFSET_BPM and r_peak >= FIT_OFF_CLEAN_R
                            and r_peak > r_fit + 0.005)}


# ---------------------------------------------------------------------------------- mirror lobe test
def mirror_lobe_test(coh_fn, bpm: float, *, span_frac: float = MIRROR["span_frac"],
                     step_bpm: float = MIRROR["step_bpm"], **limits) -> dict:
    """Side-lobe mirror test. ``coh_fn(bpm) -> R | None``.

    Scan ``bpm +- span_frac * bpm``. The best point is a *decisive* peak when its R >= 0.5, >= 2x R(bpm) and it
    lies >= 0.3 BPM from ``bpm``. Reflect it across ``bpm``: if R at the mirror point is >= 70 % of the peak's,
    both sides carry matching lobes around a null at ``bpm``: a phase discontinuity (edit, breakdown re-entering
    off the grid), not a tempo error. Skipped (``lobes`` False, ``checked`` False) when ``2 * R(bpm) > 1``
    because no peak could then be decisive. Returns ``{lobes, checked, peak, peak_r, mirror_ratio, r_at_bpm}``."""
    cfg = {**MIRROR, **limits}
    r0 = coh_fn(bpm)
    base = {"lobes": False, "checked": False, "peak": None, "peak_r": None, "mirror_ratio": None,
            "r_at_bpm": None if r0 is None else round(float(r0), 4)}
    if r0 is None or 2 * r0 > 1:
        return base
    half = span_frac * bpm
    pts = bpm + np.arange(-round(half / step_bpm), round(half / step_bpm) + 1) * step_bpm
    vals = []
    for p in pts:
        v = coh_fn(float(p))
        vals.append(-1.0 if v is None else float(v))
    vals = np.asarray(vals)
    far = np.abs(pts - bpm) >= cfg["min_move_bpm"]
    base["checked"] = True
    if not far.any():
        return base
    idx = int(np.argmax(np.where(far, vals, -1.0)))
    peak, pr = float(pts[idx]), float(vals[idx])
    if pr < cfg["min_coherence"] or pr < cfg["peak_ratio"] * r0:
        return {**base, "peak": round(peak, 3), "peak_r": round(pr, 4)}
    mv = coh_fn(2 * bpm - peak)
    ratio = 0.0 if mv is None else float(mv) / pr
    return {**base, "lobes": bool(ratio >= cfg["mirror_ratio"]), "peak": round(peak, 3), "peak_r": round(pr, 4),
            "mirror_ratio": round(ratio, 3)}


# --------------------------------------------------------------------------------- support terms
def acf_at(onset, frame_s: float, bpm: float) -> float:
    """Normalised autocorrelation of the (mean-removed) envelope at the beat lag, clipped to [0, 1]; the mean of
    the first two multiples of the lag so one missing beat does not zero it. 0 for silence or a short signal."""
    x = np.asarray(onset, float)
    if bpm <= 0 or len(x) < 8:
        return 0.0
    x = x - x.mean()
    den = float((x * x).sum())
    if den <= 0:
        return 0.0
    lag = 60.0 / bpm / frame_s
    vals = []
    for m in (1, 2):
        lo = int(np.floor(lag * m))
        if lo + 1 >= len(x):
            break
        f = lag * m - lo
        c = (1 - f) * float((x[:-lo] * x[lo:]).sum() if lo else den) + f * float((x[:-lo - 1] * x[lo + 1:]).sum())
        vals.append(c / den)
    return float(np.clip(np.mean(vals), 0.0, 1.0)) if vals else 0.0


def fourier_at(onset, frame_s: float, bpm: float, *, window_s: float = 20.0) -> float:
    """Mean over 20 s windows of ``|z| / sum(onset)`` at the beat frequency (0..1); the veto term in the soft
    tempo score. Unlike ``tempo_coherence`` it ignores phase agreement between windows."""
    onset = np.clip(np.asarray(onset, float), 0, None)
    out = _phasors(onset, frame_s, bpm, window_s) if bpm > 0 and len(onset) and onset.max() > 0 else None
    if out is None:
        return 0.0
    z, e = out
    live = e > 1e-12
    return float(np.mean(np.abs(z[live]) / e[live])) if live.any() else 0.0


def tempo_support(onset, frame_s: float, bpm: float) -> dict:
    """``{acf, fourier}`` at ``bpm`` for ``bpm_window.fold_to_window(support=...)``."""
    return {"acf": round(acf_at(onset, frame_s, bpm), 4), "fourier": round(fourier_at(onset, frame_s, bpm), 4)}


def support_for_candidates(onset, frame_s: float, bpm: float, factors=(1.0, 2.0, 0.5)) -> dict[float, dict]:
    """``{factor: {acf, fourier}}`` for the octave candidates of a detected tempo."""
    return {f: tempo_support(onset, frame_s, bpm * f) for f in factors}
