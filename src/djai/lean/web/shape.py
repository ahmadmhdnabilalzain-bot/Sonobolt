"""The finished mix's shape, for the Ready page's landscape.

Coarse band levels across the mix's whole length: 16 log-spaced bands from 40 Hz to 4 kHz, 512 columns, each a byte for
-60..0 dB (8 kB, about 11 kB as base64). Sixteen numbers per 1/512 of the mix (about 28 s of a four-hour mix): no audio,
nothing that could rebuild it, no title.

Made once, by the job's worker when the mix is rendered (``pipeline.describe``), and kept in the job's result as
``mix_shape``; the web request only reads it (``routes/mixes.py``), so no request ever decodes audio. ffmpeg's output is read
in fixed blocks into a fixed-size accumulator: memory does not grow with the mix's length. Deleted with the mix
(``retention.purge_job_audio``).
"""
from __future__ import annotations

import base64
import subprocess
from pathlib import Path

import numpy as np

BANDS, COLUMNS, RATE, FFT = 16, 512, 8000, 1024
FRAMES_PER_COLUMN = 8          # at most this many spectra per column are computed: the CPU cost is bounded too
_FREQS = np.fft.rfftfreq(FFT, 1 / RATE)
_EDGES = np.geomspace(40, RATE / 2, BANDS + 1)
_MEMBER = np.stack([(_FREQS >= lo) & (_FREQS < hi) for lo, hi in zip(_EDGES[:-1], _EDGES[1:])]).astype(np.float64)
_MEMBER /= np.maximum(_MEMBER.sum(axis=1, keepdims=True), 1)          # a band's mean bin power, whatever its width
_WIN = np.hanning(FFT)
_NORM = _WIN.sum() ** 2 / 4


class Accumulator:
    """Band power per column of a signal of known length, fed in blocks of any size. Holds one partial frame and a
    (COLUMNS, BANDS) sum, nothing more."""

    def __init__(self, total_samples: int):
        self.frames = max(1, total_samples // FFT)
        self.stride = max(1, self.frames // (COLUMNS * FRAMES_PER_COLUMN))          # use every stride-th frame
        self.sum = np.zeros((COLUMNS, BANDS))
        self.count = np.zeros(COLUMNS)
        self.buf = np.zeros(0, np.float32)
        self.index = 0

    def feed(self, block: np.ndarray) -> None:
        self.buf = np.concatenate([self.buf, block])
        n = self.buf.size // FFT
        for k in range(n):
            frame = self.buf[k * FFT:(k + 1) * FFT]
            if self.index % self.stride == 0:
                col = min(COLUMNS - 1, self.index * COLUMNS // self.frames)
                power = np.abs(np.fft.rfft(frame * _WIN)) ** 2 / _NORM
                self.sum[col] += _MEMBER @ power
                self.count[col] += 1
            self.index += 1
        self.buf = self.buf[n * FFT:]

    def levels(self) -> np.ndarray:
        if self.index < COLUMNS:
            raise ValueError("too short for a shape")
        mean = self.sum / np.maximum(self.count, 1)[:, None]
        for c in np.flatnonzero(self.count == 0):          # a column no frame landed in (rounding): its neighbour's level
            mean[c] = mean[c - 1] if c else mean[c + 1]
        return np.clip((10 * np.log10(mean + 1e-12) + 60) / 60 * 255, 0, 255).astype(np.uint8)


def levels(x: np.ndarray) -> np.ndarray:
    """(COLUMNS, BANDS) uint8 levels of a mono signal at RATE held in memory (tests, and the same maths as ``compute``)."""
    acc = Accumulator(x.size)
    acc.feed(x.astype(np.float32))
    return acc.levels()


def pack(lv: np.ndarray, duration_s: float) -> dict:
    return {"bands": BANDS, "columns": COLUMNS, "duration_s": round(float(duration_s), 2),
            "data": base64.b64encode(lv.tobytes()).decode()}


def compute(mix: Path, duration_s: float, block_bytes: int = 1 << 16) -> dict:
    """The shape of a mix file of known duration, streamed from ffmpeg (mono, 8 kHz) in fixed blocks. Raises ValueError."""
    acc = Accumulator(int(duration_s * RATE))
    try:
        with subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(mix), "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as p:
            while block := p.stdout.read(block_bytes):
                acc.feed(np.frombuffer(block[: len(block) // 2 * 2], np.int16).astype(np.float32) / 32768)
            if p.wait(timeout=60):
                raise ValueError("ffmpeg could not read the mix")
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("the mix could not be read") from exc
    return pack(acc.levels(), duration_s)
