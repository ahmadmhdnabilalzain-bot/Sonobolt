"""A song on a deck: remade to one exact tempo by ``one_tempo``, saved as arrays that are read only where they play."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np

from ..loudness import short_term_lufs
from ..setplan import estimate_key
from .kicks import low_loud

PARTS = {"drums": "drums", "bass": "bass", "voice": "vocals", "melody": "other"}      # his word: the engine's stem
BEATS = 4
LETTERS = " ".join(word[0].upper() for word in PARTS)      # column heads, in the order the numbers come in: never typed out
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
    record_key: str | None = None       # the whole song's key as the folder states it (Camelot)
    key_changes: tuple = ()             # ((song bar, Camelot), ...) for a song known to change key
    folder: Path | None = None          # where it was loaded from: what is measured once is kept there

    @cached_property
    def key(self) -> str | None:
        """The whole song's key: the folder's, else read on all of its bass and melody. A short passage reads wrong about
        half the time, the whole song nine times in ten (measured on real songs, 28 December 2026)."""
        if self.record_key:
            return self.record_key
        stems = {p: self.read(p, 0, len(self.audio[p])) for p in ("bass", "other")}
        return estimate_key(stems, self.rate).get("camelot")

    @cached_property
    def mode(self) -> dict:
        """Whether the song is in major or minor at all (``mode.of``): if not, its ``key`` means nothing."""
        from . import mode      # deferred: it reads songs itself

        return mode.kept(self.folder) if self.folder else mode.read(self)

    def key_at(self, bar: float) -> str | None:
        """The key at a song bar: that of the last known change at or before it, else the whole song's."""
        here = [code for start, code in self.key_changes if start <= bar + 1e-9]
        return here[-1] if here else self.key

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
    def kick_db(self) -> float:
        """The level of the song's strong kicks, over its whole drum part, before any gain (``kicks.low_loud``)."""
        return low_loud(self.read("drums", 0, len(self.audio["drums"])).mean(axis=1), self.rate)

    def kick_db_in(self, play: dict) -> float:
        """The same as ``play`` puts the song into the mix, before its moves."""
        return self.kick_db + self.trim_db + float(play.get("trim_db", 0))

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
    """``song.json`` {no, bpm, beat0, bars, scale} and mix, drums, bass, vocals, other as .npy. Also read when there:
    ``key`` {camelot} of the whole song, ``key_changes`` [{from_bar (from 1), camelot}] written for a song that changes key."""
    folder = Path(folder)
    d = json.loads((folder / "song.json").read_text())
    audio = {k: np.load(folder / f"{k}.npy", mmap_mode="r") for k in ("mix", *PARTS.values())}
    return DeckSong(d["no"], float(d["bpm"]), int(d["beat0"]), int(d["bars"]), audio, scale=float(d.get("scale", 1.0)),
                    fixed_trim=None if d.get("trim_db") is None else float(d["trim_db"]),
                    record_key=(d.get("key") or {}).get("camelot"),
                    key_changes=tuple(sorted((float(c["from_bar"]), str(c["camelot"])) for c in d.get("key_changes") or [])), folder=folder)
