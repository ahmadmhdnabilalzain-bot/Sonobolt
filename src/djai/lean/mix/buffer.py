"""Disk-backed render buffer: mix.wav memory-mapped, and whole-mix passes in chunks (DJAI-064)."""
from __future__ import annotations

import mmap
import struct
from pathlib import Path

import numpy as np
import soundfile as sf

from ..gainride import apply_envelope
from ..levels import BLOCK, _chunk_tp, _db, block_gains

# --------------------------------------------------------------------- disk-backed master
WAV_KEEP_MAX_S = 3600.0   # mix.wav is kept up to this length; longer sets keep mix.mp3 only
STREAM_CHUNK = 1 << 20    # frames per chunk of every whole-mix pass
SIGNALS_F32_MAX_MIN = 15  # per-deck diagnostic spans are float32 below this length, float16 above


def _wav_header(frames: int, rate: int, rf64: bool) -> bytes:
    """Header of a float32 stereo WAV (RF64 when the data passes 4 GB)."""
    data = frames * 8
    fmt = b"fmt " + struct.pack("<IHHIIHH", 16, 3, 2, rate, rate * 8, 8, 32)
    if not rf64:
        return b"RIFF" + struct.pack("<I", 36 + data) + b"WAVE" + fmt + b"data" + struct.pack("<I", data)
    ds64 = b"ds64" + struct.pack("<IQQQI", 28, 72 + data, data, frames, 0)
    return b"RF64" + struct.pack("<I", 0xFFFFFFFF) + b"WAVE" + ds64 + fmt + b"data" + struct.pack("<I", 0xFFFFFFFF)


class WavBuffer:
    """The render buffer: a float32 stereo WAV file, memory-mapped (``data``).

    The OS pages it to disk, and ``drop()`` releases this process's mapped pages
    (``MADV_DONTNEED``; the data stays in the page cache / on disk), so the
    resident set stays at about one deck's working arrays for any set length.
    ``finalize(frames)`` writes the final header and truncates the file."""

    def __init__(self, path: Path, frames: int, rate: int):
        self.path, self.rate = Path(path), int(rate)
        self.rf64 = frames * 8 > 0xFFFFFFFF - 1024
        self.hdr = len(_wav_header(frames, rate, self.rf64))
        with open(self.path, "wb") as f:
            f.write(_wav_header(frames, rate, self.rf64))
            f.truncate(self.hdr + frames * 8)          # sparse: zeros cost no disk until written
        self.data = np.memmap(self.path, dtype="<f4", mode="r+", offset=self.hdr, shape=(frames, 2))

    def drop(self) -> None:
        mm = getattr(self.data, "_mmap", None)
        if mm is None:
            return
        try:
            self.data.flush()
            mm.madvise(mmap.MADV_DONTNEED)
        except (AttributeError, OSError, ValueError):
            pass

    def finalize(self, frames: int) -> None:
        self.data.flush()
        self.data = None
        with open(self.path, "r+b") as f:
            f.write(_wav_header(frames, self.rate, self.rf64))
            f.truncate(self.hdr + frames * 8)


def release_pages(arr) -> None:
    """Release this process's resident pages of a memory-mapped array (no-op otherwise)."""
    mm = getattr(arr, "_mmap", None)
    if mm is not None:
        try:
            mm.madvise(mmap.MADV_DONTNEED)
        except (AttributeError, OSError, ValueError):
            pass


def open_wav_frames(path: Path, mode: str = "r") -> np.ndarray:
    """Memory map of a float32 stereo WAV/RF64 (``mode`` "r" read-only, "r+" to edit in place)."""
    info = sf.info(str(path))
    hdr = Path(path).stat().st_size - info.frames * 8
    return np.memmap(path, dtype="<f4", mode=mode, offset=hdr, shape=(info.frames, 2))


def ride_wav(path: Path, env: np.ndarray) -> None:
    """Apply a gain-ride envelope (``gainride.apply_envelope``) to a WAV in place."""
    mm = open_wav_frames(path, "r+")
    apply_envelope(mm, env)
    mm.flush()
    release_pages(mm)


def scale_wav(path: Path, gain: float) -> None:
    """Uniform gain on a ``WavBuffer`` WAV in place, chunk by chunk."""
    mm = open_wav_frames(path, "r+")
    for a in range(0, len(mm), STREAM_CHUNK):
        mm[a:a + STREAM_CHUNK] *= np.float32(gain)
        if (a // STREAM_CHUNK) % 16 == 15:
            mm.flush()
            release_pages(mm)
    mm.flush()
    del mm


def _last_sounding(out: np.ndarray, buf: "WavBuffer | None" = None, thr: float = 1e-6) -> int:
    """Index of the last frame above ``thr`` (scanned from the end in chunks)."""
    for b in range(len(out), 0, -STREAM_CHUNK):
        a = max(0, b - STREAM_CHUNK)
        nz = np.nonzero(np.abs(out[a:b]).max(axis=1) > thr)[0]
        if len(nz):
            return a + int(nz[-1])
    return len(out) - 1


def stream_master_limit(out: np.ndarray, rate: int, ceiling_dbtp: float, buf: "WavBuffer | None" = None,
                        margin_db: float = 0.1) -> dict:
    """The last-resort true-peak clamp (``levels.master_limit(verify=False)`` in chunks, releasing mapped
    pages after each one).  The gain ride (``gainride``) is the primary peak control, so this runs on an
    already-ridden buffer and is expected to touch 0 frames: ``frames_clamped`` counts them."""
    ceiling = float(10 ** ((ceiling_dbtp - margin_db) / 20))
    n = len(out)
    nb = -(-n // BLOCK)
    peaks = np.zeros(nb, np.float32)
    ch = (STREAM_CHUNK // BLOCK) * BLOCK
    for a in range(0, n, ch):
        b = min(n, a + ch)
        tp = _chunk_tp(out, a, b)
        k = -(-len(tp) // BLOCK)
        pad = np.zeros(k * BLOCK, np.float32)
        pad[:len(tp)] = tp
        peaks[a // BLOCK:a // BLOCK + k] = pad.reshape(k, BLOCK).max(axis=1)
        if buf is not None and (a // ch) % 16 == 15:
            buf.drop()
    before = _db(peaks.max(initial=0.0))
    g = block_gains(peaks, ceiling, rate)
    worst_at = round(int(np.argmin(g)) * BLOCK / rate, 2) if len(g) else None
    limited = float(np.mean(g < 0.999))
    clamped = 0
    if limited > 0:
        for a in range(0, n, ch):
            b = min(n, a + ch)
            x = (np.arange(a, b) + 0.5) / BLOCK - 0.5
            gf = np.interp(x, np.arange(nb), g).astype(np.float32)
            seg = out[a:b]
            pk = np.abs(seg).max(axis=1)
            over = pk * gf > ceiling
            gf[over] = ceiling / pk[over]
            clamped += int(np.count_nonzero(gf < 0.9999))
            seg *= gf[:, None]
            if buf is not None and (a // ch) % 16 == 15:
                buf.drop()
    if buf is not None:
        buf.drop()
    est = _db(float((peaks * g).max(initial=0.0)))
    return {"ceiling_dbtp": ceiling_dbtp, "input_true_peak_dbtp": round(before, 2),
            "output_true_peak_dbtp_estimate": round(est, 2),
            "max_gain_reduction_db": round(-_db(float(g.min(initial=1.0))), 2), "max_reduction_at_s": worst_at,
            "fraction_limited": round(limited, 5), "frames_clamped": clamped}
