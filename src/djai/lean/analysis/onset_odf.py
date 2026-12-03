"""Onset-detection functions (flux, complex-domain, HFC, energy) and the grid-agreement figure
(analysers study SA-1/SA-2/SA-3, via the coordinator; new module, the existing ``grid.drum_onsets`` is unchanged).

``odf(x, rate, kind)`` returns one number per STFT frame (512 samples, hop 128, at 22.05 kHz: 23 ms / 5.8 ms):

* ``flux``: log-compressed rectified magnitude difference (the kind of function ``grid.drum_onsets`` uses; own
  implementation here so the figure compares three views of the same STFT);
* ``complex``: complex-domain distance. Each bin's next value is predicted from the last two frames (magnitude of the
  previous frame, phase advanced by the previous phase step); the function is the summed distance between the
  prediction and the actual bin, counting only bins that did not fall in magnitude (rectified). A pitch change at
  constant level moves phase but not magnitude, so ``flux`` stays near zero where this one peaks;
* ``hfc``: high-frequency content, sum of magnitude weighted by (bin + 1): sees hats, claps and clicks, ignores bass.
  The raw function is returned; peak picking uses its rise;
* ``energy``: positive difference of frame energy.

``onset_agreement`` = for each function, the share of grid beats that have an onset peak within +-``TOL_S`` of the
beat. It is a QA figure for the grid ("is the grid on something the audio does at all"), not a beat tracker.

Limits: heuristic shares, fixed thresholds (peak height at least a quarter of the function's 99th percentile, local
maximum within two frames, 40 ms minimum gap), not probabilities and not tuned on real songs. A section with no
onsets (a breakdown) pulls every share down; ``complex`` and ``flux`` differ on tonal material, which is the point
of reporting both. Peak times are frame centres; on synthetic kick and click trains every function's peak lands within
+-8 ms of the true onset (flux is up to 6-8 ms early), well inside the 30 ms tolerance.
"""
from __future__ import annotations

import numpy as np

from .gridaudit import to_analysis_rate

FRAME = 512
HOP = 128
KINDS = ("flux", "complex", "hfc", "energy")
TOL_S = 0.030
PEAK_FRAC = 0.25
PEAK_HALF = 2                      # a peak is the maximum within +-this many frames
MIN_GAP_S = 0.040


def stft(y: np.ndarray, frame: int = FRAME, hop: int = HOP) -> tuple[np.ndarray, np.ndarray]:
    """``(magnitude, phase)`` float32 arrays (frames, bins) of a Hann STFT; a signal shorter than a frame gives
    zero frames."""
    n = 1 + max(0, (len(y) - frame) // hop)
    bins = frame // 2 + 1
    mag = np.zeros((n, bins), np.float32)
    ph = np.zeros((n, bins), np.float32)
    if len(y) < frame:
        return mag, ph
    win = np.hanning(frame)
    for a in range(0, n, 1024):
        fr = np.arange(a, min(n, a + 1024))
        idx = np.arange(frame)[None, :] + hop * fr[:, None]
        z = np.fft.rfft(y[idx] * win, axis=1)
        mag[fr] = np.abs(z)
        ph[fr] = np.angle(z)
    return mag, ph


def odf(x: np.ndarray, rate: int, kind: str = "flux", *, _spec=None) -> tuple[np.ndarray, float]:
    """``(function, frames_per_second)``; frame ``i`` spans samples ``i * HOP .. i * HOP + FRAME`` of the signal at
    ``to_analysis_rate``."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}, not {kind!r}")
    if _spec is None:
        y, r = to_analysis_rate(x, rate)
        mag, ph = stft(y)
    else:
        mag, ph, r = _spec
    fps = r / HOP
    n = len(mag)
    out = np.zeros(n)
    if n < 3:
        return out, fps
    m = mag.astype(np.float64)
    if kind == "flux":
        top = m.max()
        if top > 0:
            c = np.log1p(100.0 * m / top)                 # per-bin log compression of the whole track
            out[1:] = np.maximum(c[1:] - c[:-1], 0.0).sum(axis=1)
    elif kind == "complex":
        p = ph.astype(np.float64)
        pred = 2 * p[1:-1] - p[:-2]                       # phase predicted for frame t from t-1 and t-2
        x_hat = m[1:-1] * np.exp(1j * pred)
        x_now = m[2:] * np.exp(1j * p[2:])
        dist = np.abs(x_now - x_hat)
        dist[m[2:] < m[1:-1]] = 0.0                       # rectify: a bin that fell in level is not an onset
        out[2:] = dist.sum(axis=1)
    elif kind == "hfc":
        out = (m * (np.arange(m.shape[1]) + 1)[None, :]).sum(axis=1)
    else:
        e = (m ** 2).sum(axis=1)
        out[1:] = np.maximum(np.diff(e), 0.0)
    return out, fps


def peaks(fn: np.ndarray, fps: float, kind: str = "flux", *, frac: float = PEAK_FRAC) -> tuple[np.ndarray, np.ndarray]:
    """``(frame indices, heights)`` of the onset peaks of ``fn``: local maxima within +-``PEAK_HALF`` frames, at
    least ``frac`` of the 99th percentile, at least ``MIN_GAP_S`` apart (the higher one is kept). ``hfc`` is
    peak-picked on its rise."""
    v = np.maximum(np.diff(fn, prepend=fn[:1]), 0.0) if kind == "hfc" else np.asarray(fn, float)
    if len(v) < 3 or v.max() <= 0:
        return np.zeros(0, int), np.zeros(0)
    ref = float(np.percentile(v, 99))
    thr = frac * (ref if ref > 0 else v.max())
    cand = []
    for i in range(1, len(v) - 1):
        lo, hi = max(0, i - PEAK_HALF), min(len(v), i + PEAK_HALF + 1)
        if v[i] >= thr and v[i] >= v[lo:hi].max() and v[i] > v[i - 1]:
            cand.append(i)
    gap = max(1, int(MIN_GAP_S * fps))
    keep: list[int] = []
    for i in cand:
        if keep and i - keep[-1] < gap:
            if v[i] > v[keep[-1]]:
                keep[-1] = i
        else:
            keep.append(i)
    idx = np.asarray(keep, int)
    return idx, v[idx]


def peak_times(idx: np.ndarray, fps: float, kind: str = "flux") -> np.ndarray:
    """Seconds of peak frames (the frame centre). ``kind`` is accepted for symmetry with ``peaks``."""
    return (np.asarray(idx, float) * HOP + FRAME / 2) / (fps * HOP)


def agreement(times: np.ndarray, beats: np.ndarray, tol_s: float = TOL_S) -> float | None:
    """Share of ``beats`` with a peak time within ``tol_s``; None with no beats."""
    beats = np.asarray(beats, float)
    if not len(beats):
        return None
    if not len(times):
        return 0.0
    j = np.clip(np.searchsorted(times, beats), 1, len(times) - 1) if len(times) > 1 else np.zeros(len(beats), int)
    near = np.minimum(np.abs(times[j] - beats), np.abs(times[np.maximum(j - 1, 0)] - beats))
    return float((near <= tol_s).mean())


def _spectrum(x: np.ndarray, rate: int, spec):
    if spec is not None:
        return spec
    y, r = to_analysis_rate(x, rate)
    mag, ph = stft(y)
    return mag, ph, r


def onset_agreement(x: np.ndarray, rate: int, beats: np.ndarray, *, tol_s: float = TOL_S,
                    kinds: tuple = ("flux", "complex", "hfc"), _spec=None) -> dict:
    """The ``grid_qa.onset_agreement`` block: ``{"flux", "complex", "hfc", "tol_ms", "n_beats", "kind": "heuristic",
    "method"}``; each share is in [0, 1]."""
    mag, ph, r = _spectrum(x, rate, _spec)
    beats = np.asarray(beats, float)
    out: dict = {}
    for k in kinds:
        fn, fps = odf(None, rate, k, _spec=(mag, ph, r))
        idx, _ = peaks(fn, fps, k)
        out[k] = None if not len(beats) else round(agreement(np.sort(peak_times(idx, fps, k)), beats, tol_s), 4)
    out.update(tol_ms=round(tol_s * 1000, 1), n_beats=int(len(beats)), kind="heuristic",
               method=f"share of beats with an onset-function peak within +-{tol_s * 1000:.0f} ms; STFT {FRAME}/{HOP} "
                      f"at {r} Hz")
    return out


# ------------------------------------------------------------------------------------ beat support
SUPPORT_PRE, SUPPORT_POST = 0.15, 0.30      # an onset supports a beat if it lies in [-15 %, +30 %] of the local period
LOW_SUPPORT = 0.75
LONG_RUN_BEATS = 8                          # two bars of 4/4 with nothing on the grid


def beat_support(x: np.ndarray, rate: int, beats: np.ndarray, *, _spec=None) -> dict:
    """Coverage of the grid by onsets (virtualdj study F16), for ``beat_grid.stability``.

    ``support`` = salience of the onset peaks (full-band ``flux``) that fall in a beat's window
    ``[beat - 15 % period, beat + 30 % period]`` (the strongest per beat) divided by the salience of all onset peaks
    on the grid's span. Tight spread says how close the hits are; this says how many hits the grid covers, so a grid
    that misses every second kick, or sits half a beat off, scores low where a tight IQR would not.
    ``unsupported_run_max`` = the longest run of consecutive beats with no onset in their window; a drum-free break
    shows up as a long run, not as a failure. ``beats_supported_share`` = share of beats with any onset.

    Flags: ``low_support`` below ``LOW_SUPPORT``; ``long_unsupported_run`` at ``LONG_RUN_BEATS`` or more.
    Limits: the onsets are those of the full mix, not the drum stem (a non-drum onset in a window counts as
    support), and a grid at double tempo scores high on ``support`` (every onset is covered) but 0.5 on
    ``beats_supported_share``. Heuristic, not a probability; not measured on real songs."""
    beats = np.asarray(beats, float)
    out = {"support": None, "unsupported_run_max": None, "beats_supported_share": None, "n_onsets": 0,
           "n_beats": int(len(beats)), "flags": [], "kind": "heuristic",
           "window": f"[-{SUPPORT_PRE:.0%}, +{SUPPORT_POST:.0%}] of the local period; onsets = full-band flux peaks"}
    if len(beats) < 2:
        out["flags"] = ["too_few_beats"]
        return out
    mag, ph, r = _spectrum(x, rate, _spec)
    fn, fps = odf(None, rate, "flux", _spec=(mag, ph, r))
    idx, height = peaks(fn, fps, "flux")
    t = peak_times(idx, fps)
    P = np.diff(beats)
    P = np.append(P, P[-1])
    lo, hi = beats - SUPPORT_PRE * P, beats + SUPPORT_POST * P
    in_span = (t >= lo[0]) & (t <= hi[-1])
    total = float(height[in_span].sum())
    out["n_onsets"] = int(in_span.sum())
    got = np.zeros(len(beats))
    for j in range(len(beats)):
        sel = (t >= lo[j]) & (t <= hi[j])
        if sel.any():
            got[j] = height[sel].max()
    sup = got > 0
    run = best = 0
    for v in sup:
        run = 0 if v else run + 1
        best = max(best, run)
    out["support"] = round(min(1.0, float(got.sum() / total)), 4) if total > 0 else 0.0
    out["unsupported_run_max"] = int(best)
    out["beats_supported_share"] = round(float(sup.mean()), 4)
    if out["support"] < LOW_SUPPORT:
        out["flags"].append("low_support")
    if best >= LONG_RUN_BEATS:
        out["flags"].append("long_unsupported_run")
    return out


def grid_figures(x: np.ndarray, rate: int, beats: np.ndarray) -> tuple[dict, dict]:
    """``(onset_agreement, beat_support)`` from one STFT."""
    spec = _spectrum(x, rate, None)
    return onset_agreement(x, rate, beats, _spec=spec), beat_support(x, rate, beats, _spec=spec)
