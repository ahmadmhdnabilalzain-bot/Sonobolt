"""A song on a deck: remade to one exact tempo by ``one_tempo``, saved as arrays that are read only where they play."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np

from ..loudness import short_term_lufs

PARTS = {"drums": "drums", "bass": "bass", "voice": "vocals", "melody": "other"}      # his word: the engine's stem
BEATS = 4
LEVEL_LUFS = -13.0      # the full passages of every song are brought to this, so his 0 dB means the same on every deck


@dataclass(frozen=True)
class DeckSong:
    """``audio``: "mix" and the engine's stems, ``(frames, 2)``, float or int16 times ``scale``."""

    no: str
    bpm: float
    beat0: int
    bars: int
    audio: dict[str, np.ndarray]
    rate: int = 44100
    scale: float = 1.0
    fixed_trim: float | None = None     # a folder that is not a song (drum machine, sample bank) says its own gain

    def at(self, bar: float) -> float:
        """Frame of a place in the song, bars counted from 1. Not rounded."""
        return self.beat0 + (bar - 1) * BEATS * 60.0 * self.rate / self.bpm

    def read(self, part: str, a: int, b: int) -> np.ndarray:
        """Frames [a, b) as float32; silence outside the song."""
        x = self.audio[part]
        out = np.zeros((b - a, 2), np.float32)
        lo, hi = max(a, 0), min(b, len(x))
        if hi > lo:
            out[lo - a:hi - a] = np.asarray(x[lo:hi], np.float32) * self.scale
        return out

    @cached_property
    def trim_db(self) -> float:
        """Gain to ``LEVEL_LUFS``, read on the song's loud passages (80th percentile of 3 s windows), not on its quiet intro."""
        if self.fixed_trim is not None:      # drums alone must not be lifted to the loudness of a whole song
            return self.fixed_trim
        x = short_term_lufs(self.read("mix", 0, len(self.audio["mix"])), self.rate)
        x = np.asarray(x[1] if isinstance(x, tuple) else x, float)
        x = x[np.isfinite(x)]
        return float(np.clip(LEVEL_LUFS - np.percentile(x, 80), -12.0, 12.0)) if len(x) else 0.0


def load(folder: str | Path) -> DeckSong:
    """``song.json`` {no, bpm, beat0, bars, scale} and mix, drums, bass, vocals, other as .npy."""
    folder = Path(folder)
    d = json.loads((folder / "song.json").read_text())
    audio = {k: np.load(folder / f"{k}.npy", mmap_mode="r") for k in ("mix", *PARTS.values())}
    return DeckSong(d["no"], float(d["bpm"]), int(d["beat0"]), int(d["bars"]), audio, scale=float(d.get("scale", 1.0)),
                    fixed_trim=None if d.get("trim_db") is None else float(d["trim_db"]))
