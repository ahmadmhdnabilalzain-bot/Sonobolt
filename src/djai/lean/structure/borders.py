"""Where the parts of a song begin in the music (DJAI-569): the repository's own section finder, asked for its
boundaries only.

``analysis.section_finder`` weighs, at every bar line, changes in harmony, colour and level, which stems come and go,
pauses and returns in the sung lines, and phrases of 4 and 8 bars; its weights were fitted on the owner's songs
(``docs/research/SECTIONS-OWN.md``: boundaries passed the mark on 14 held-out songs, names did not, so its names are
not used). ``DJAI_LYRICS_BORDERS=words`` turns it off: borders then fall where the words do.
"""
from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass

import numpy as np

from ..analysis import section_features, section_finder, section_witnesses

SWITCH = "DJAI_LYRICS_BORDERS"



@dataclass(frozen=True)
class Music:
    """What the music says: the bar numbers where parts begin, and for every bar its level and how much it is sung."""

    borders: tuple[int, ...]
    level_db: tuple[float, ...] = ()
    voice: tuple[float, ...] = ()


Borders = Callable[[list[dict]], Music]       # words {start, end, word} -> what the music says


def from_music() -> bool:
    return os.environ.get(SWITCH, "music").strip().lower() != "words"


def finder(mix: np.ndarray, rate: int, stems: Mapping[str, np.ndarray], edges: list[float]) -> Borders:
    """``mix`` and ``stems`` (vocals, drums, bass, other): mono at ``rate``; ``edges``: the bar lines in seconds."""
    def at(x: np.ndarray) -> np.ndarray:
        import librosa      # deferred: slow to import

        x = np.asarray(x, np.float32)
        return x if rate == section_features.RATE else librosa.resample(x, orig_sr=rate, target_sr=section_features.RATE)

    def borders(words: list[dict]) -> Music:
        heard = {k: at(v) for k, v in stems.items()}
        bars = section_features.closed_bars(edges, len(mix) / rate)
        if len(bars) < 3:
            return Music(())
        feat = section_features.measure(at(mix), section_features.RATE, bars, stems=heard)
        found = section_finder.label(feat, bars, words or None)
        voice = section_witnesses.presence(feat).get("voice", np.zeros(len(bars) - 1))
        return Music(tuple(sorted({int(np.argmin(np.abs(np.asarray(edges) - part["start_s"]))) for part in found})),
                     tuple(float(x) for x in feat["mix_db"]), tuple(float(x) for x in voice))

    return borders
