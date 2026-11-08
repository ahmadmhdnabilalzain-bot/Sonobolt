"""Line onsets: the vocal-stem envelope and the calibrated first-word time (DJAI-078)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

ONSET_LEAD_S = 0.25       # a line's first word really starts this long before Whisper's word END ...
ONSET_LONG_S = 0.35       # ... when Whisper made the word longer than this (it stretches it back into the pause)
ONSET_SHORT_ADD_S = 0.1   # shorter first words: Whisper start + this
ONSET_WINDOW_S = 0.35     # a vocal-stem onset this close to that estimate is the onset


def vocal_envelope(path: str | Path, hop_s: float = 0.01) -> tuple[np.ndarray, float] | None:
    """10 ms mean-square envelope (dB) of the vocal stem, streamed (low memory)."""
    try:
        import soundfile as sf  # deferred: soundfile is only needed when a vocal stem is read; the structure package is otherwise numpy-only

        sr = sf.info(str(path)).samplerate
        hop = int(sr * hop_s)
        parts = []
        for blk in sf.blocks(str(path), blocksize=hop * 2000, dtype="float32", always_2d=True):
            m = blk.mean(axis=1)
            n = len(m) // hop
            parts.append(np.mean(m[:n * hop].reshape(n, hop) ** 2, axis=1))
        e = np.convolve(np.concatenate(parts), np.ones(3) / 3, mode="same")
        return 10 * np.log10(e + 1e-10), hop_s
    except Exception:
        return None


def onset_refiner(env: np.ndarray, hop: float, before: float = 1.2, after: float = 0.8,
                  quiet_s: float = 0.35, rise_db: float = 15.0):
    """Callable t -> vocal-stem onset near t, or None. An onset counts only where
    the stem was quiet (below half-way between floor and peak, in dB) for
    ``quiet_s`` before and stays loud for 100 ms - i.e. a line entering after a
    breath / instrumental gap. Limits: backing vocals or reverb tails filling the
    gap hide the onset (then None)."""
    q = max(1, int(quiet_s / hop))

    def refine(t: float, after: float = after) -> float | None:
        i0, i1 = max(0, int((t - before) / hop)), min(len(env), int((t + after) / hop))
        if i1 - i0 < 20:
            return None
        seg = env[i0:i1]
        floor = float(np.percentile(env[max(0, i0 - int(2 / hop)):i1], 10))
        peak = float(np.percentile(seg, 95))
        if peak - floor < rise_db:
            return None
        above = seg > floor + 0.5 * (peak - floor)
        cands = [j for j in range(q, len(seg) - 10) if above[j:j + 10].all() and not above[j - q:j].any()]
        if not cands:
            return None
        j = min(cands, key=lambda j: abs((i0 + j) * hop - t))
        return (i0 + j) * hop

    return refine


def calibrated_onset(start: float, end: float, refine=None) -> tuple[float, str]:
    """First-word onset of a line from Whisper word times (DJAI-078). Measured on the
    495 annotated line starts of 31-40 (JamendoLyrics): Whisper starts a line's first
    word early (median -0.27 s; -0.6 s when it reports the word > 0.6 s long) while
    its END is close (median end - 0.2 s = truth). Estimate = end - ``ONSET_LEAD_S``
    for words > ``ONSET_LONG_S``, else start + ``ONSET_SHORT_ADD_S``; a vocal-stem
    onset (``onset_refiner``) within ``ONSET_WINDOW_S`` of it replaces it. On those 495
    lines: |error| median 0.28 -> 0.07 s, within 0.3 s 52 % -> 92 % (fitted on the same
    songs: no held-out set)."""
    est = end - ONSET_LEAD_S if end - start > ONSET_LONG_S else start + ONSET_SHORT_ADD_S
    est = float(min(max(est, start), end))
    r = refine(start, after=1.3) if refine is not None else None
    if r is not None and abs(r - est) <= ONSET_WINDOW_S:
        return float(r), "calibrated+vocal_onset"
    return est, "calibrated"
