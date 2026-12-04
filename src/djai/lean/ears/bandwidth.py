"""Source quality: occupied bandwidth and the lossy-encode cutoff.

``measure(x, rate)`` takes the long-term average spectrum and reports

* ``obw99_hz``: the span holding 99 % of the signal power (0.5 % cut from each tail), and
* ``cutoff_hz``: where the spectrum falls off a cliff (at least ``MIN_DROP_DB`` between the 1.5 kHz below and the
  1.5 kHz above, steepest point wins), the signature of an MP3/AAC low-pass. ``None`` when there is no cliff.

Stereo input is judged on the per-bin maximum of the two channels' spectra, so content in one channel only (a side
signal above the cutoff) is not hidden by the mean. ``verdict`` says what the wall means for the file: ``full_band``
(no wall), ``upsampled`` (the wall sits at an older, lower Nyquist, 22.05 or 24 kHz in a 88.2 kHz or higher file, as
an exact resample leaves it), ``fake_lossless`` (a wall in a file whose container is lossless) or ``lossy_source``
(a wall, container not known to be lossless).

``lossy_likely`` is a heuristic flag, not a probability: some old recordings and band-limited sources roll off
sharply with no lossy encode in their history. Clips shorter than ``MIN_SECONDS`` and silence give ``None``
fields and a ``status`` saying why; nothing is guessed. Not measured on our songs yet.
"""
from __future__ import annotations

import numpy as np

from ..analysis.spectrum import power_spectrum, to_channels

MIN_SECONDS = 1.0
MIN_DROP_DB = 25.0
STEP_HZ = 100.0                # width of the averaging cells of the dB curve
SIDE_HZ = (500.0, 2000.0)      # shoulder = 500..2000 Hz below the candidate; floor = 500..2000 Hz above
SEARCH_FROM_HZ = 5000.0
SILENCE_MS = 1e-14             # mean square (-67 dBFS peak-equivalent is far above it); below this: silence


def _obw(freqs: np.ndarray, power: np.ndarray, fraction: float = 0.99):
    cum = np.cumsum(power)
    total = cum[-1]
    tail = (1.0 - fraction) / 2.0
    lo = float(freqs[int(np.searchsorted(cum, tail * total))])
    hi = float(freqs[min(int(np.searchsorted(cum, (1.0 - tail) * total)), len(freqs) - 1)])
    return lo, hi


def _db_curve(freqs: np.ndarray, power: np.ndarray, step_hz: float):
    """Mean power in cells of ``step_hz`` as dB (relative; only differences matter)."""
    cell = np.minimum((freqs // step_hz).astype(int), int(freqs[-1] // step_hz))
    n = cell.max() + 1
    sums = np.bincount(cell, weights=power, minlength=n)
    counts = np.maximum(np.bincount(cell, minlength=n), 1)
    return 10.0 * np.log10(np.maximum(sums / counts, 1e-30)), (np.arange(n) + 0.5) * step_hz


def find_cutoff(freqs: np.ndarray, power: np.ndarray, min_drop_db: float = MIN_DROP_DB) -> dict:
    """Steepest cliff in the dB spectrum. Returns ``{"cutoff_hz", "drop_db", "steepness_db_per_khz"}`` (cutoff None if none)."""
    db, centre = _db_curve(freqs, power, STEP_HZ)
    nyq = float(freqs[-1])
    near, far = (int(round(s / STEP_HZ)) for s in SIDE_HZ)
    best = (0.0, None)
    for j in range(int(SEARCH_FROM_HZ / STEP_HZ), len(db) - near):
        below = db[max(0, j - far):max(1, j - near + 1)]
        above = db[j + near:min(len(db), j + far + 1)]
        if len(above) < 3 or centre[min(len(db) - 1, j + far)] > nyq + STEP_HZ:
            continue
        drop = float(np.median(below) - np.median(above))
        if drop > best[0]:
            best = (drop, j)
    drop, j = best
    if j is None or drop < min_drop_db:
        return {"cutoff_hz": None, "drop_db": round(drop, 1), "steepness_db_per_khz": None}
    below = float(np.median(db[max(0, j - far):max(1, j - near + 1)]))
    above = float(np.median(db[j + near:min(len(db), j + far + 1)]))
    mid = (below + above) / 2.0
    k = j - far
    k = max(k, 0)
    while k < len(db) - 1 and db[k] > mid:          # first cell under the half-way level
        k += 1
    cutoff = float(centre[k])
    span = max(2, int(round(1000.0 / STEP_HZ)))
    seg = db[max(0, k - span // 2):k + span // 2 + 1]
    steep = float(seg.max() - seg.min()) / (STEP_HZ * (len(seg) - 1) / 1000.0) if len(seg) > 1 else None
    return {"cutoff_hz": round(cutoff, 0), "drop_db": round(drop, 1),
            "steepness_db_per_khz": None if steep is None else round(steep, 1)}


# Original Nyquist frequencies (Hz) of common sample rates: a resampled file has its wall there.
ORIGINAL_NYQUISTS = (8000.0, 11025.0, 12000.0, 16000.0, 22050.0, 24000.0)
UPSAMPLE_MARGIN_HZ = 700.0


def verdict(cutoff_hz, rate: int, container_lossless: bool | None = None) -> str:
    """What a wall (or none) means for the file, see the module doc. ``unknown`` when there is nothing to judge."""
    if cutoff_hz is None:
        return "full_band"
    for nyq0 in ORIGINAL_NYQUISTS:
        if abs(cutoff_hz - nyq0) <= UPSAMPLE_MARGIN_HZ and rate >= 4 * nyq0 - 1000:
            return "upsampled"                  # the file's rate is at least twice the original rate
    return "fake_lossless" if container_lossless else "lossy_source"


def measure(x, rate: int, container_lossless: bool | None = None) -> dict:
    """Occupied bandwidth, lossy cutoff and verdict of a mono or (frames, channels) signal."""
    chans = to_channels(x)
    empty = {"obw99_hz": None, "cutoff_hz": None, "lossy_likely": None, "drop_db": None, "steepness_db_per_khz": None,
             "verdict": None}
    if len(chans[0]) < MIN_SECONDS * rate:
        return {**empty, "status": "insufficient_audio", "reason": f"need at least {MIN_SECONDS:g} s of audio"}
    spectra = [power_spectrum(c, rate) for c in chans]
    freqs = spectra[0][0]
    ms = np.max([sp[1] for sp in spectra], axis=0)                       # per-channel maximum, bin by bin
    if float(ms.sum()) < SILENCE_MS:
        return {**empty, "status": "silent", "reason": "no signal power"}
    lo, hi = _obw(freqs, ms)
    cliff = find_cutoff(freqs, ms)
    return {"status": "ok", "obw99_hz": round(hi - lo, 0), "obw99_low_hz": round(lo, 0), "obw99_high_hz": round(hi, 0),
            "cutoff_hz": cliff["cutoff_hz"], "drop_db": cliff["drop_db"],
            "steepness_db_per_khz": cliff["steepness_db_per_khz"], "lossy_likely": cliff["cutoff_hz"] is not None,
            "verdict": verdict(cliff["cutoff_hz"], rate, container_lossless),
            "score_kind": "heuristic",
            "limits": ["a sharp natural roll-off (old or band-limited source) also reads as a cutoff",
                       "needs at least 1 s of audio and content above 5 kHz to judge"]}
