"""Grid audit ``grid_qa`` (BUILD-LIST item 5; sources 356 F7, 347 8.1) and the band-flux helper it shares.

An independent witness for the beat grid: it looks only at the audio's onset energy and the grid's beat times, not
at how the grid was made. Per section (default 16 bars) it reports onset energy

* **on the beat** (beat time, a small window), **on the half beat** (midway to the next beat),
* **even versus odd** beats of the section,
* the **best shift** (the offset of the grid, within half a beat, that puts the most energy on the beats),

each as a ratio to the section's mean envelope (unit-less; 1.0 = average), and a hint:

* ``ok``;
* ``offset``: the best shift is more than ``OFFSET_MS`` away and holds clearly more energy than the grid does;
* ``half_tempo``: the grid is half the true tempo (the half-beat positions carry about as much energy as the beats);
* ``double_tempo``: the grid is twice the true tempo (alternate beats are much weaker than the others).

Tempo-octave hints read the **low band** (20-150 Hz, kick) when the section has kick energy, because eighth-note
hats put energy on half beats of a perfectly good grid; else the full band. Offset reads the full band.

Limits (heuristic, fixed thresholds, not tuned on our songs): a half-time groove (kick only on 1 and 3) looks like
``double_tempo``; a track with no steady onsets (ambient, rubato) shows low ratios and no hint is raised
(``hint = "no_evidence"``). Hints are suspicions for a person or a later stage to check, not corrections, and the
shares are heuristic scores, not probabilities.

Two track-level figures sit next to the sections: ``onset_agreement`` (share of beats on a peak of the flux, complex-domain
and high-frequency-content onset functions; ``onset_odf.py``) and ``beat_support`` (share of onset salience the grid
covers and the longest run of beats with no onset; also meant for ``beat_grid.stability``).
"""
from __future__ import annotations

import numpy as np
from scipy.signal import resample_poly

from .attack import attack_offset

ANALYSIS_RATE = 22050
FRAME = 1024
HOP = 128                          # 5.8 ms at 22.05 kHz
KICK_BAND = (20.0, 150.0)
CLAP_BAND = (600.0, 4000.0)
HAT_BAND = (4000.0, 10000.0)
FULL_BAND = (20.0, 10000.0)

SECTION_BARS = 16
BEAT_TOL_S = 0.020                 # energy at a position = max of the envelope within +-this
OFFSET_MS = 40.0
OFFSET_GAIN = 1.5                  # best-shift energy must be this times the grid's
HALF_TEMPO_RATIO = 0.9             # half-beat / on-beat energy at or above this
DOUBLE_TEMPO_RATIO = 0.5           # weaker alternate beat / stronger alternate beat at or below this
MIN_ON_BEAT = 0.4                  # on-beat ratio (to section mean) below this: nothing to judge
MIN_BEATS = 8
TIMING_SEARCH_MS = 30.0            # how far from the grid the attack search looks (wider than the placement's 15 ms)
TIMING_FLAG_MS = 10.0              # median attack-to-beat offset at or above this: the grid is off the hits
PLATEAU = 0.97                     # shifts within this share of the best energy count as one plateau


def to_analysis_rate(x: np.ndarray, rate: int) -> tuple[np.ndarray, int]:
    """Mono float64 at ``ANALYSIS_RATE`` (or lower if the input is lower)."""
    y = np.asarray(x, np.float64)
    y = y.mean(axis=1) if y.ndim == 2 else y
    if rate > ANALYSIS_RATE:
        from math import gcd
        g = gcd(int(rate), ANALYSIS_RATE)
        y = resample_poly(y, ANALYSIS_RATE // g, int(rate) // g)
        rate = ANALYSIS_RATE
    return y, int(rate)


def band_flux(x: np.ndarray, rate: int, band: tuple[float, float], *, frame: int = FRAME,
              hop: int = HOP, compress: float = 1e4) -> tuple[np.ndarray, float]:
    """Onset envelope of one band: sum of STFT magnitudes in ``band``, log-compressed
    (``log1p(compress * m / max m)``), positive rise per frame. Returns ``(flux, frames_per_second)``; flux[i]
    belongs to the frame centred at ``(i * hop + frame / 2) / rate`` s. ``x`` should already be at
    ``to_analysis_rate``."""
    y = np.asarray(x, np.float64)
    if len(y) < frame:
        return np.zeros(0), rate / hop
    f = np.fft.rfftfreq(frame, 1 / rate)
    sel = (f >= band[0]) & (f < min(band[1], rate / 2))
    if not sel.any():
        return np.zeros(1 + (len(y) - frame) // hop), rate / hop
    win = np.hanning(frame)
    n = 1 + (len(y) - frame) // hop
    mag = np.empty(n)
    for a in range(0, n, 2048):                       # bounded memory
        fr = np.arange(a, min(n, a + 2048))
        idx = np.arange(frame)[None, :] + hop * fr[:, None]
        mag[fr] = np.abs(np.fft.rfft(y[idx] * win, axis=1))[:, sel].sum(axis=1)
    top = mag.max()
    if top <= 1e-12:
        return np.zeros(n), rate / hop
    c = np.log1p(compress * mag / top)
    return np.maximum(np.diff(c, prepend=c[0]), 0.0), rate / hop


def band_share(x: np.ndarray, band: tuple[float, float], rate: int) -> float:
    """Share of the signal's spectral energy inside ``band`` (one FFT over the whole signal): an absolute
    activity gate, because ``band_flux`` normalises each band to its own peak and so cannot tell a quiet leak
    from a real part. 0 for silence."""
    y = np.asarray(x, np.float64)
    if len(y) < 16:
        return 0.0
    p = np.abs(np.fft.rfft(y)) ** 2
    f = np.fft.rfftfreq(len(y), 1 / rate)
    tot = float(p.sum())
    return float(p[(f >= band[0]) & (f < band[1])].sum() / tot) if tot > 0 else 0.0


def energy_at(env: np.ndarray, fps: float, times: np.ndarray, tol_s: float, lag_s: float) -> np.ndarray:
    """Max of ``env`` within +-``tol_s`` of each time (``lag_s`` = half a frame: flux index i is centred at i * hop + lag_s)."""
    n = len(env)
    out = np.zeros(len(times))
    w = max(1, int(round(tol_s * fps)))
    c = np.round((np.asarray(times, float) - lag_s) * fps).astype(int)
    for i, k in enumerate(c):
        lo, hi = max(0, k - w), min(n, k + w + 1)
        if hi > lo:
            out[i] = env[lo:hi].max()
    return out


def _section_scores(env: np.ndarray, fps: float, lag_s: float, beats: np.ndarray, mean_env: float,
                    period: float, step_s: float) -> dict:
    on = energy_at(env, fps, beats, BEAT_TOL_S, lag_s)
    mid = energy_at(env, fps, 0.5 * (beats[:-1] + beats[1:]), BEAT_TOL_S, lag_s)
    even, odd = on[0::2].mean(), on[1::2].mean() if len(on) > 1 else on.mean()
    lim = 0.5 * period
    shifts = np.arange(-lim, lim, step_s)
    prof = np.array([energy_at(env, fps, beats + s, BEAT_TOL_S, lag_s).mean() for s in shifts])
    k = int(np.argmax(prof))
    ok = prof >= PLATEAU * prof[k]                    # the +-tol window makes a plateau: take the middle of its run
    a = b = k
    while a > 0 and ok[a - 1]:
        a -= 1
    while b < len(prof) - 1 and ok[b + 1]:
        b += 1
    k = (a + b) // 2
    z = max(mean_env, 1e-12)
    return {"on": float(on.mean() / z), "half": float(mid.mean() / z) if len(mid) else 0.0,
            "even": float(even / z), "odd": float(odd / z), "shift_s": float(shifts[k]),
            "shift_gain": float(prof[k] / max(on.mean(), 1e-12)), "mean_env": float(mean_env)}


def audit(x: np.ndarray, rate: int, beats: np.ndarray, beats_per_bar: int = 4, *,
          downbeat_beat_index: list | None = None, section_bars: int = SECTION_BARS) -> dict:
    """The ``grid_qa`` block for one track: ``{"method", "sections": [...], "summary": {...}, "limits": [...]}``.

    ``beats`` are the grid beat times (s, analysis timeline). ``section_bars`` bars make one section; the last
    partial section is kept if it has at least ``MIN_BEATS`` beats."""
    beats = np.asarray(beats, float)
    y, r = to_analysis_rate(x, rate)
    full, fps = band_flux(y, r, FULL_BAND)
    low, _ = band_flux(y, r, KICK_BAND)
    lag = FRAME / 2 / r
    first_down = int(downbeat_beat_index[0]) if downbeat_beat_index else 0
    n_sec = section_bars * beats_per_bar
    sections = []
    counts: dict[str, int] = {}
    mean_full = float(full.mean()) if len(full) else 0.0
    mean_low = float(low.mean()) if len(low) else 0.0
    start = max(0, first_down)
    for a in range(start, len(beats) - 1, n_sec):
        seg = beats[a:a + n_sec + 1]               # one extra beat so the last half beat exists
        if len(seg) - 1 < MIN_BEATS:
            break
        b = seg[:-1]
        period = float(np.median(np.diff(seg)))
        step = HOP / r
        lo_t, hi_t = max(0, int((b[0] - 0.5) * fps)), min(len(full), int((seg[-1] + 0.5) * fps))
        mf = float(full[lo_t:hi_t].mean()) if hi_t > lo_t else mean_full
        ml = float(low[lo_t:hi_t].mean()) if hi_t > lo_t else mean_low
        sf = _section_scores(full, fps, lag, seg, mf, period, step)
        sl = _section_scores(low, fps, lag, seg, ml, period, step)
        use_low = sl["on"] >= 1.0 and ml > 0.05 * max(mean_low, 1e-12)   # the section has kick hits on the grid
        tempo = sl if use_low else sf
        flags = []
        if sf["on"] < MIN_ON_BEAT and sf["shift_gain"] < OFFSET_GAIN:
            hint = "no_evidence"
        else:
            if abs(sf["shift_s"]) * 1000 > OFFSET_MS and sf["shift_gain"] >= OFFSET_GAIN:
                flags.append("offset")
            if tempo["half"] >= HALF_TEMPO_RATIO * tempo["on"] and tempo["on"] >= MIN_ON_BEAT and "offset" not in flags:
                flags.append("half_tempo")
            lo_alt, hi_alt = sorted((tempo["even"], tempo["odd"]))
            if hi_alt > 0 and tempo["on"] >= MIN_ON_BEAT and lo_alt / hi_alt <= DOUBLE_TEMPO_RATIO and "offset" not in flags:
                flags.append("double_tempo")
            hint = flags[0] if flags else "ok"
        counts[hint] = counts.get(hint, 0) + 1
        sections.append({
            "start_beat": int(a), "end_beat": int(a + len(b)), "start_s": round(float(b[0]), 3),
            "end_s": round(float(seg[-1]), 3), "hint": hint, "flags": flags,
            "on_beat": round(sf["on"], 3), "half_beat": round(sf["half"], 3),
            "even_beats": round(sf["even"], 3), "odd_beats": round(sf["odd"], 3),
            "best_shift_ms": round(sf["shift_s"] * 1000, 1), "shift_gain": round(sf["shift_gain"], 2),
            "tempo_band": "low" if use_low else "full"})
    n = len(sections)
    ao = attack_offset(x, rate, beats, search_ms=TIMING_SEARCH_MS)
    timing = {"offset_ms": ao["offset_ms"], "spread_ms": ao["spread_ms"], "usable": ao["usable"],
              "flagged": bool(ao["usable"] and abs(ao["offset_ms"]) >= TIMING_FLAG_MS),
              "method": f"median (10 % attack rise - beat) within +-{TIMING_SEARCH_MS:g} ms; flag at {TIMING_FLAG_MS:g} ms"}
    from . import onset_odf                      # lazy: onset_odf imports to_analysis_rate from this module
    agree, support = onset_odf.grid_figures(x, rate, beats)
    return {
        "method": f"onset-energy audit, {section_bars}-bar sections, STFT {FRAME}/{HOP} at {ANALYSIS_RATE} Hz, "
                  "log-compressed positive flux; tempo-octave hints from the 20-150 Hz band",
        "sections": sections,
        "timing_offset": timing,
        "onset_agreement": agree,
        "beat_support": support,
        "summary": {"sections": n, "ok": counts.get("ok", 0),
                    "flagged": {k: v for k, v in sorted(counts.items()) if k not in ("ok", "no_evidence")},
                    "no_evidence": counts.get("no_evidence", 0),
                    "ok_share": round(counts.get("ok", 0) / n, 3) if n else None},
        "limits": ["Hints are heuristic suspicions from fixed thresholds, not corrections or probabilities.",
                   "A half-time groove (kick on 1 and 3 only) can read as double_tempo.",
                   "Not measured on real songs yet."],
    }
