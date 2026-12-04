"""Calibrated band spectrum and the spectrogram strip (analysis_record/1 field ``spectrum``).

Calibration: levels are dBFS of a sine's *peak*, so a full-scale sine reads 0 dBFS and a 0.5-amplitude sine
reads -6.02 dBFS. A band level is the mean-square power in the band (Hann-windowed, Parseval-normalised, summed
over the band's bins, so window leakage that stays inside the band is counted), converted with
``10 log10(2 * ms)``. The levels are finite: anything below ``DB_FLOOR`` reads ``DB_FLOOR``.

The strip is a ``frames x bands`` uint8 matrix at ``fps`` frames per second (frame ``i`` is centred on
``i / fps`` s), each byte the band level mapped linearly from ``[DB_MIN, DB_MAX]`` to ``[0, 255]``
(0.376 dB per step). It is written as a sidecar ``spectrum.json`` next to ``waveform.json`` and the record holds
a small reference block (``record_block``), because the data is far too large for the record itself.

Limits: levels are a short-time-FFT estimate, not a loudness measure. Inputs shorter than ``MIN_SAMPLES``
return a status instead of a number. Not measured on our songs yet.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

import numpy as np
from scipy.signal import get_window

from .bands import band_edges, reduce_bands
from .schema import status_block

DB_FLOOR = -120.0
DB_MIN = -96.0
DB_MAX = 0.0
MIN_SAMPLES = 256
STRIP_SCHEMA = "spectrum_strip/1"
SIDECAR = "spectrum.json"
CAP_BYTES_PER_4_MIN = 600_000
DEFAULT_BANDS = 32
DEFAULT_FPS = 10
N_FFT = 4096
_CHUNK_FRAMES = 128


def mono(x) -> np.ndarray:
    """Float64 mono copy of a mono or (frames, channels) signal; NaN/inf become 0."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    elif x.ndim != 1:
        raise ValueError("expected a mono or (frames, channels) signal")
    return np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)


def to_channels(x) -> list[np.ndarray]:
    """Float64 channels of a mono or (frames, channels) signal (one array for mono); NaN/inf become 0."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        return [mono(x)]
    if x.ndim != 2 or x.shape[1] < 1:
        raise ValueError("expected a mono or (frames, channels) signal")
    return [mono(x[:, c]) for c in range(x.shape[1])]


def to_dbfs(mean_square) -> np.ndarray:
    """Mean-square power -> sine-peak dBFS, floored at ``DB_FLOOR`` (finite)."""
    ms = np.asarray(mean_square, dtype=np.float64)
    return np.maximum(10.0 * np.log10(np.maximum(2.0 * ms, 1e-30)), DB_FLOOR)


def _window(n_fft: int):
    w = get_window("hann", n_fft)                       # periodic Hann
    return w, float(np.sum(w * w))


def frame_power(frames: np.ndarray, n_fft: int) -> np.ndarray:
    """(n_frames, n_fft) samples -> (n_frames, n_fft // 2 + 1) per-bin mean-square contributions.

    Summing a row over all bins gives the frame's windowed mean square (Parseval); a sine of amplitude A puts
    A^2 / 2 into the bins around it.
    """
    w, wsum = _window(n_fft)
    spec = np.fft.rfft(frames * w, axis=-1)
    p = (spec.real ** 2 + spec.imag ** 2) / (n_fft * wsum)
    p[:, 1:-1] *= 2.0                                   # one-sided (even n_fft): fold negative frequencies in
    return p


def power_spectrum(x, rate: int, n_fft: int = N_FFT, overlap: float = 0.5):
    """Welch average. Returns ``(freqs_hz, mean_square_per_bin, n_fft_used)``; ``n_fft`` shrinks (to a power of
    two) for inputs shorter than one frame. Silence gives zeros, never NaN."""
    x = mono(x)
    n_fft = int(n_fft)
    if len(x) < n_fft:
        n_fft = max(16, 1 << max(len(x).bit_length() - 1, 0))      # largest power of two not above the length
    if len(x) < n_fft:
        x = np.pad(x, (0, n_fft - len(x)))
    hop = max(1, int(round(n_fft * (1.0 - overlap))))
    starts = np.arange(0, len(x) - n_fft + 1, hop)
    acc = np.zeros(n_fft // 2 + 1)
    for i in range(0, len(starts), _CHUNK_FRAMES):
        idx = starts[i:i + _CHUNK_FRAMES, None] + np.arange(n_fft)[None, :]
        acc += frame_power(x[idx], n_fft).sum(axis=0)
    return np.fft.rfftfreq(n_fft, 1.0 / rate), acc / max(len(starts), 1), n_fft


def band_spectrum(x, rate: int, n_bands: int = DEFAULT_BANDS, n_fft: int = N_FFT) -> dict:
    """Long-term band levels in calibrated dBFS (Welch average over the whole signal)."""
    x = mono(x)
    if len(x) < MIN_SAMPLES:
        return {"status": "insufficient_audio", "reason": f"need at least {MIN_SAMPLES} samples, got {len(x)}"}
    _, ms, used = power_spectrum(x, rate, n_fft)
    try:
        grid = band_edges(rate, used, n_bands)
    except ValueError as exc:
        return {"status": "insufficient_audio", "reason": str(exc)}
    return {"status": "ok", "rate": int(rate), "n_fft": used, "edges_hz": [round(float(f), 2) for f in grid["edges_hz"]],
            "levels_dbfs": [round(float(v), 2) for v in to_dbfs(reduce_bands(ms, grid["bin_edges"]))],
            "unit": "dBFS of sine peak (full-scale sine = 0)"}


# --- strip ---------------------------------------------------------------------------

def size_cap_bytes(duration_s: float) -> int:
    """Largest allowed sidecar for a track: 600 kB per 4 minutes, scaled linearly."""
    return int(CAP_BYTES_PER_4_MIN * max(float(duration_s), 0.0) / 240.0)


def build_strip(x, rate: int, n_bands: int = DEFAULT_BANDS, fps: float = DEFAULT_FPS, n_fft: int = N_FFT) -> dict:
    """The strip as ``{"status": "ok", "data": uint8 (frames, bands), "edges_hz", "fps", ...}``."""
    x = mono(x)
    if len(x) < MIN_SAMPLES:
        return {"status": "insufficient_audio", "reason": f"need at least {MIN_SAMPLES} samples, got {len(x)}"}
    grid = band_edges(rate, n_fft, n_bands)
    n_frames = int(len(x) / rate * fps) + 1
    centres = np.rint(np.arange(n_frames) * rate / fps).astype(np.int64)
    padded = np.pad(x, (n_fft // 2, n_fft // 2))
    out = np.empty((n_frames, n_bands), dtype=np.uint8)
    for i in range(0, n_frames, _CHUNK_FRAMES):
        idx = centres[i:i + _CHUNK_FRAMES, None] + np.arange(n_fft)[None, :]      # centre c -> padded[c : c + n_fft]
        db = to_dbfs(reduce_bands(frame_power(padded[idx], n_fft), grid["bin_edges"]))
        out[i:i + len(db)] = np.rint(np.clip((db - DB_MIN) / (DB_MAX - DB_MIN), 0.0, 1.0) * 255.0).astype(np.uint8)
    return {"status": "ok", "data": out, "fps": float(fps), "rate": int(rate), "n_fft": int(n_fft),
            "edges_hz": [round(float(f), 2) for f in grid["edges_hz"]], "duration_s": len(x) / rate}


def strip_to_json(strip: dict) -> dict:
    """Sidecar document. Raises ``ValueError`` if it would exceed the size cap for the track's length."""
    if strip.get("status") != "ok":
        raise ValueError("no strip to write: " + str(strip.get("reason", strip.get("status"))))
    data = strip["data"]
    doc = {"schema": STRIP_SCHEMA, "fps": strip["fps"], "frames": int(data.shape[0]), "bands": int(data.shape[1]),
           "edges_hz": strip["edges_hz"], "db_min": DB_MIN, "db_max": DB_MAX, "unit": "dBFS of sine peak",
           "encoding": "uint8 base64, row-major: frame 0 bands low..high, then frame 1; frame i is centred on i/fps s",
           "data": base64.b64encode(data.tobytes()).decode("ascii")}
    size = len(json.dumps(doc, separators=(",", ":")).encode("utf-8"))
    cap = size_cap_bytes(strip["duration_s"])
    if size > max(cap, 1):
        raise ValueError(f"spectrum strip is {size} bytes, over the cap of {cap} for {strip['duration_s']:.1f} s")
    return doc


def decode_strip(doc: dict) -> np.ndarray:
    return np.frombuffer(base64.b64decode(doc["data"]), dtype=np.uint8).reshape(doc["frames"], doc["bands"])


def level_db(byte_values) -> np.ndarray:
    """uint8 strip values back to dBFS."""
    return DB_MIN + np.asarray(byte_values, dtype=np.float64) / 255.0 * (DB_MAX - DB_MIN)


def record_block(doc: dict, file: str = SIDECAR) -> dict:
    """The ``spectrum`` block of analysis_record/1: a reference to the sidecar, not the data."""
    return {"file": file, "bands": doc["bands"], "fps": doc["fps"], "frames": doc["frames"],
            "db_min": doc["db_min"], "db_max": doc["db_max"], "encoding": "uint8 base64 (see file header)",
            "bytes": len(json.dumps(doc, separators=(",", ":")).encode("utf-8"))}


def build(ctx) -> dict:
    """Record block ``spectrum``: a reference to the sidecar ``spectrum.json`` that ``analyze`` wrote beside the
    record. Read directly (not through the cache list) so a track without one is ``not_run``, not a QA flag."""
    path = Path(ctx.track_dir) / SIDECAR
    if not path.is_file():
        return status_block("not_run", f"{SIDECAR} not found")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc.get("schema") != STRIP_SCHEMA:
            return status_block("failed", f"{SIDECAR} is not a {STRIP_SCHEMA} file")
        return record_block(doc, SIDECAR)
    except (OSError, ValueError, KeyError, TypeError):
        return status_block("failed", f"{SIDECAR} is malformed")
