"""Plain onset times from a drum stem, for the grid-vs-onset check. numpy and the standard library only.

Reads 16-bit PCM WAV (the stems are written that way for analysis; convert others first). A simple detector: log-energy
flux per 512-sample hop, half-wave rectified, adaptive threshold, 30 ms refractory; the time is the first strong sample in the detected frame. It is a *reference for a consistency
check*, not a labelled truth: a wrong onset detector and a wrong grid can agree. The same function is used for every song.
"""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np


def read_wav_mono(path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError(f"{Path(path).name}: only 16-bit PCM WAV is read here")
        sr, ch = w.getframerate(), w.getnchannels()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    return (raw.reshape(-1, ch).mean(axis=1) if ch > 1 else raw), sr


def drum_onsets(x: np.ndarray, sr: int, hop: int = 512, frame: int = 1024, refractory_s: float = 0.03) -> list[float]:
    n = 1 + max(0, (len(x) - frame) // hop)
    if n < 3:
        return []
    idx = np.arange(frame)[None, :] + hop * np.arange(n)[:, None]
    e = np.log1p(1000.0 * (x[idx] ** 2).mean(axis=1))
    flux = np.maximum(0.0, np.diff(e, prepend=e[0]))
    k = max(3, int(0.5 * sr / hop))
    pad = np.pad(flux, (k, k), mode="edge")
    local = np.convolve(pad, np.ones(2 * k + 1) / (2 * k + 1), mode="same")[k:-k]
    thr = local * 1.5 + 0.02 * flux.max()
    peaks = [i for i in range(1, n - 1) if flux[i] > thr[i] and flux[i] >= flux[i - 1] and flux[i] > flux[i + 1]]
    out: list[float] = []
    for i in peaks:
        seg = np.abs(x[i * hop:i * hop + frame])
        first = int(np.argmax(seg > 0.2 * seg.max())) if seg.max() > 0 else 0       # first strong sample inside the frame
        t = (i * hop + first) / sr
        if not out or t - out[-1] >= refractory_s:
            out.append(t)
    return out


def load_onsets(path) -> list[float]:
    """An onset file: .wav (detected here) or text/JSON with one time per line / a JSON list."""
    p = Path(path)
    if p.suffix.lower() == ".wav":
        x, sr = read_wav_mono(p)
        return drum_onsets(x, sr)
    txt = p.read_text(encoding="utf-8").strip()
    if txt.startswith("["):
        import json
        return sorted(float(v) for v in json.loads(txt))
    return sorted(float(ln.split()[0]) for ln in txt.splitlines() if ln.strip() and not ln.startswith("#"))
