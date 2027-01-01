"""The song's own sound inside a remix (DJAI-683): ``take`` is a span of one part at the remix's tempo.

``song``: the booth's song folder as ``booth.song.load`` reads it (one exact tempo, parts as arrays).
"""
from __future__ import annotations

import subprocess
import tempfile

import numpy as np
import soundfile as sf

RATE = 44100
PAD_S = 0.25            # heard beyond both ends, so that the stretcher has something to lean on
EDGE_S = 0.005          # a take never starts or stops with a step
PITCH = 5.0             # semitones either way
VOICES = ("voice", "lead", "backing")


def frames_of(a: float, b: float, bpm: float, stretch: float = 1.0, rate: int = RATE) -> int:
    """The length of a take: song bars ``a`` to ``b``, ``stretch`` remix bars per song bar, at ``bpm``."""
    return int(round((b - a) * stretch * 4 * 60.0 * rate / bpm))


def read_part(song, part: str, a: int, b: int) -> np.ndarray:
    """Frames [a, b) of one part of the song as ``(frames, 2)`` float32; silence outside the song."""
    played = all(name in song.audio for name in ("mix", "instrumental", "beat_bass"))
    name = {"voice": "voice" if played else "vocals", "music": "music" if played else "other", "melody": "other"}.get(part, part)
    if name not in ("voice", "music") and name not in song.audio:
        raise ValueError(f"song {song.no} has no part {part!r}")
    return np.asarray(song.read(name, a, b), np.float32)


def warp(x: np.ndarray, n_out: int, pitch: float = 0.0, keys: list[tuple[int, int]] | None = None, formant: bool = True,
         rate: int = RATE) -> np.ndarray:
    """``x`` made ``n_out`` frames long by Rubber Band's finer engine, moved ``pitch`` semitones with the formants kept.
    ``keys``: ``(source frame, target frame)`` pins in between. One pass, deterministic. Measured on test bursts: hits land
    within 4 ms of their place at tempo 0.68 to 1.36 and -3 to 5 semitones."""
    out = np.zeros((n_out, 2), np.float32)
    peak = float(np.abs(x).max(initial=0.0))
    if peak <= 1e-6 or n_out <= 0:
        return out
    if len(x) == n_out and not pitch and not keys:
        return x.astype(np.float32, copy=True)
    gain = np.float32(0.9 / peak)        # the engine loses the pitch of a quiet input (``stretch.rubberband_r3``)
    with tempfile.TemporaryDirectory() as folder:
        source, made = f"{folder}/in.wav", f"{folder}/out.wav"
        sf.write(source, x * gain, rate, subtype="FLOAT")
        command = ["rubberband", "-3", "-q", "--ignore-clipping", "--centre-focus", "-t", f"{n_out / len(x):.12f}", "-p", f"{pitch:.4f}"]
        if formant and pitch:
            command.append("-F")
        if keys:
            with open(f"{folder}/map.txt", "w", encoding="ascii") as f:
                f.writelines(f"{s} {t}\n" for s, t in keys)
            command += ["-M", f"{folder}/map.txt"]
        subprocess.run([*command, source, made], capture_output=True, check=True)
        y = sf.read(made, dtype="float32", always_2d=True)[0]
    out[:min(n_out, len(y))] = y[:n_out] / gain
    return out


def fade_edges(x: np.ndarray, into: int, out_of: int) -> np.ndarray:
    """``x`` with a raised-cosine fade of ``into`` frames at the start and ``out_of`` at the end, in place."""
    for n, part in ((min(into, len(x)), slice(None)), (min(out_of, len(x)), slice(None, None, -1))):
        if n > 0:
            view = x[part]
            view[:n] *= (0.5 - 0.5 * np.cos(np.pi * (np.arange(n) + 0.5) / n)).astype(np.float32)[:, None]
    return x


def take(song, part: str, a: float, b: float, bpm: float, stretch: float = 1.0, pitch: float = 0.0) -> np.ndarray:
    """Song bars ``a`` to ``b`` of one part at the remix's tempo: exactly ``frames_of(a, b, bpm, stretch)`` frames."""
    if not b > a or not bpm > 0 or stretch not in (0.5, 1, 2):
        raise ValueError(f"take needs a < b, a tempo and a stretch of 0.5, 1 or 2, not {a}, {b}, {bpm}, {stretch}")
    if not -PITCH <= pitch <= PITCH:
        raise ValueError(f"pitch is -{PITCH:g} to {PITCH:g} semitones, not {pitch}")
    n = frames_of(a, b, bpm, stretch)
    lo, hi = song.at(a), song.at(b)
    step = (hi - lo) / n                      # source frames per output frame
    pad = int(PAD_S * RATE)
    first, last = int(round(lo - pad * step)), int(round(hi + pad * step))
    source = read_part(song, part, first, last)
    whole = int(round(len(source) / step))
    made = warp(source, whole, pitch, formant=part in VOICES)
    start = int(round((lo - first) / step))
    out = np.zeros((n, 2), np.float32)
    got = made[start:start + n]
    out[:len(got)] = got
    return fade_edges(out, int(EDGE_S * RATE), int(EDGE_S * RATE))
