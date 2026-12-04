"""Source quality: mains hum (a 50 or 60 Hz comb).

Per segment of ``SEG_SECONDS`` (a long Hann FFT, about 0.7 Hz bins) the peak at ``k * f0`` (k = 1..6, +/-1 bin)
is compared with the median of the surrounding +/-10 bins (the nearest bins excluded). A harmonic counts when it
stands ``MIN_RATIO_DB`` above that median. A segment shows hum when at least ``MIN_HARMONICS`` harmonics of one
mains frequency do; the track is flagged when the *median* segment does, so a passing bass note does not trip it.

Heuristic, not a probability. Limits: music with sustained tonal bass on a 50/60 Hz comb (for example notes at
100, 150 and 200 Hz) can look like hum; a hum whose fundamental is missing but harmonics are present is still
found when 3 of the 6 harmonics show. Needs about 1.5 s of audio at 44.1 kHz; shorter input returns
``insufficient_audio``. Not measured on our songs yet.
"""
from __future__ import annotations

import numpy as np

from ..analysis.spectrum import frame_power, mono, to_dbfs

MAINS_HZ = (50.0, 60.0)
HARMONICS = 6
MIN_RATIO_DB = 12.0
MIN_HARMONICS = 3
MAX_BIN_HZ = 1.0               # coarser resolution than this cannot separate a comb from music
SEG_SECONDS = 1.5
_SKIP = 2                      # bins next to the peak that are left out of the surrounding median
_SPAN = 10


def _fft_size(rate: int) -> int:
    n = 1
    while n < rate * SEG_SECONDS:
        n <<= 1
    return n


def _segment_hits(p: np.ndarray, bin_hz: float, f0: float) -> tuple[list[int], float]:
    """Harmonic numbers standing out in one power spectrum, and the strongest tone level (dBFS)."""
    hits, level = [], -np.inf
    for k in range(1, HARMONICS + 1):
        c = int(round(k * f0 / bin_hz))
        if c + _SPAN + 1 >= len(p):
            break
        peak = p[c - 1:c + 2].max()
        around = np.r_[p[c - _SPAN:c - _SKIP], p[c + _SKIP + 1:c + _SPAN + 1]]
        floor = float(np.median(around))
        if floor <= 0.0:
            floor = 1e-30
        if 10.0 * np.log10(max(float(peak), 1e-30) / floor) >= MIN_RATIO_DB:
            hits.append(k)
            level = max(level, float(to_dbfs(p[c - 2:c + 3].sum())))
    return hits, level


def detect(x, rate: int) -> dict:
    """Mains-hum comb detection. ``hum`` is True, False, or None when the audio is too short to judge."""
    x = mono(x)
    n_fft = _fft_size(int(rate))
    bin_hz = rate / n_fft
    base = {"hum": None, "mains_hz": None, "harmonics": [], "level_dbfs": None, "score_kind": "heuristic"}
    if bin_hz > MAX_BIN_HZ or len(x) < n_fft:
        return {**base, "status": "insufficient_audio", "reason": f"need at least {n_fft} samples at {rate} Hz"}
    starts = np.arange(0, len(x) - n_fft + 1, n_fft)                       # non-overlapping segments
    per_f0 = {f0: [] for f0 in MAINS_HZ}
    levels = {f0: [] for f0 in MAINS_HZ}
    for s in starts:
        p = frame_power(x[None, s:s + n_fft], n_fft)[0]
        for f0 in MAINS_HZ:
            hits, level = _segment_hits(p, bin_hz, f0)
            per_f0[f0].append(hits)
            levels[f0].append(level)
    counts = {f0: float(np.median([len(h) for h in per_f0[f0]])) for f0 in MAINS_HZ}
    best = max(MAINS_HZ, key=lambda f: counts[f])
    tied = counts[MAINS_HZ[0]] == counts[MAINS_HZ[1]]
    if counts[best] < MIN_HARMONICS or tied:
        return {**base, "status": "ok", "hum": False, "segments": int(len(starts)),
                "limits": ["music with sustained tonal bass on a 50/60 Hz comb can look like hum"]}
    sustained = [h for h in per_f0[best] if len(h) >= MIN_HARMONICS]
    seen = sorted({k for h in sustained for k in h})
    finite = [v for v in levels[best] if np.isfinite(v)]
    return {**base, "status": "ok", "hum": True, "mains_hz": best, "harmonics": [int(k * best) for k in seen],
            "level_dbfs": round(float(np.median(finite)), 1) if finite else None, "segments": int(len(starts)),
            "sustained_fraction": round(len(sustained) / len(starts), 2),
            "limits": ["music with sustained tonal bass on a 50/60 Hz comb can look like hum"]}
