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

import numpy as np

from ..analysis import section_features, section_finder

SWITCH = "DJAI_LYRICS_BORDERS"

Borders = Callable[[list[dict]], list[int]]       # words {start, end, word} -> bar numbers


def from_music() -> bool:
    return os.environ.get(SWITCH, "music").strip().lower() != "words"


def finder(mix: np.ndarray, rate: int, stems: Mapping[str, np.ndarray], edges: list[float]) -> Borders:
    """``mix`` and ``stems`` (vocals, drums, bass, other): mono at ``rate``; ``edges``: the bar lines in seconds."""
    def at(x: np.ndarray) -> np.ndarray:
        import librosa      # deferred: slow to import

        x = np.asarray(x, np.float32)
        return x if rate == section_features.RATE else librosa.resample(x, orig_sr=rate, target_sr=section_features.RATE)

    def borders(words: list[dict]) -> list[int]:
        found = section_finder.find(at(mix), section_features.RATE, edges, words or None,
                                    stems={k: at(v) for k, v in stems.items()})
        return sorted({int(np.argmin(np.abs(np.asarray(edges) - part["start_s"]))) for part in found})

    return borders
