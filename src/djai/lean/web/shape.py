"""The finished mix's shape, for the Ready page's landscape (``GET /api/jobs/{id}/shape``).

Coarse band levels across the mix's whole length: 24 log-spaced bands from 40 Hz to 4 kHz, 1024 columns, each a byte for
-60..0 dB. That is 24 numbers per 1/1024 of the mix (about 3.5 s of a one-hour mix): no audio, nothing that could rebuild it,
no title. Made from ``mix.mp3`` with ffmpeg (mono, 8 kHz) when first asked, and kept in memory only, so nothing is left on disk
when the mix is deleted.
"""
from __future__ import annotations

import base64
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np

BANDS, COLUMNS, RATE, FFT = 24, 1024, 8000, 1024


def levels(x: np.ndarray, rate: int = RATE) -> np.ndarray:
    """(COLUMNS, BANDS) uint8 band levels of a mono signal. Each column: the mean power spectrum of up to 8 frames in it."""
    if x.size < COLUMNS * FFT // 4:
        raise ValueError("too short for a shape")
    freqs = np.fft.rfftfreq(FFT, 1 / rate)
    edges = np.geomspace(40, rate / 2, BANDS + 1)
    member = np.stack([(freqs >= lo) & (freqs < hi) for lo, hi in zip(edges[:-1], edges[1:])]).astype(np.float32)
    member /= np.maximum(member.sum(axis=1, keepdims=True), 1)          # a band's mean bin power, whatever its width
    win = np.hanning(FFT).astype(np.float32)
    out = np.empty((COLUMNS, BANDS), np.uint8)
    for c, seg in enumerate(np.array_split(x, COLUMNS)):
        starts = np.linspace(0, max(0, seg.size - FFT), num=min(8, max(1, seg.size // FFT))).astype(int)
        frames = np.stack([np.pad(seg[s:s + FFT], (0, max(0, FFT - seg[s:s + FFT].size))) for s in starts]) * win
        power = (np.abs(np.fft.rfft(frames, axis=1)) ** 2).mean(axis=0) / (win.sum() ** 2 / 4)
        db = 10 * np.log10(member @ power + 1e-12)
        out[c] = np.clip((db + 60) / 60 * 255, 0, 255).astype(np.uint8)
    return out


@lru_cache(maxsize=16)
def _cached(path: str, mtime: float) -> dict:
    # ponytail: decodes the whole mix into memory (about 170 MB for a four-hour mix at 8 kHz); stream it in columns if the
    # server's memory ever gets tight.
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                         capture_output=True, check=True, timeout=300).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    return {"bands": BANDS, "columns": COLUMNS, "duration_s": round(x.size / RATE, 2),
            "data": base64.b64encode(levels(x).tobytes()).decode()}


def of(mix: Path) -> dict:
    """The shape of a finished mix file; raises ``ValueError`` when it cannot be read (no ffmpeg, not audio, too short)."""
    try:
        return _cached(str(mix), mix.stat().st_mtime)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("the mix could not be read") from exc
