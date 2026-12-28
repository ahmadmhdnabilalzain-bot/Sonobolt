"""A recipe says which Mega53 heads to read and how they become the parts. Swapping recipes is one entry here.

``split(mix, heads, rate)`` -> {part: (n, 2) float32} for exactly ``parts``, never overlapping: they add up to ``mix``.
``measure`` heads are also written, apart, under ``measuring/`` (grid and kick readings). They are NOT parts: they
overlap the parts and each other and must never be mixed with them."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .. import stems_local as L
from . import cleaning as C


@dataclass(frozen=True)
class Recipe:
    name: str
    parts: tuple
    heads: tuple                  # the config's head names
    split: Callable
    measure: tuple = ()


BEAT = ("bass", "double-bass", "drums", "percussion", "kick", "snare", "hh", "toms", "congas", "tambourine", "timpani",
        "triangle", "wind-chimes")
PITCHED = ("accordion", "acoustic-guitar", "banjo", "bassoon", "bells", "bowed_strings", "brass", "cello", "clarinet",
           "digital-piano", "dobro", "electric-guitar", "flute", "french-horn", "glockenspiel", "guitar", "harmonica", "harp",
           "harpsichord", "keys", "mandolin", "marimba", "oboe", "organ", "piano", "saxophone", "sitar", "strings", "synth",
           "trombone", "trumpet", "tuba", "ukulele", "viola", "violin", "wind", "woodwind")


def _loudest(heads: dict, names: tuple) -> np.ndarray:
    """(freq, time): in each bin the energy of the loudest head of the group (heads overlap, so never their sum)."""
    best = None
    for n in names:
        e = (np.abs(L._stft(heads[n])) ** 2).sum(0).astype(np.float32)
        best = e if best is None else np.maximum(best, e, out=best)
    return best


def soft_split(mix: np.ndarray, heads: dict, rate: int) -> dict:
    """PROVISIONAL, until the recipes have been compared. Vocals are the vocal head. What is left is shared, bin by
    bin, between beat-and-bass and melody in proportion to the loudest beat head against the loudest pitched head."""
    vocals = heads["vocal"]
    beat, pitched = _loudest(heads, BEAT), _loudest(heads, PITCHED)
    share = beat / (beat + pitched + 1e-20)
    beat_bass = L._istft(L._stft(mix - vocals) * share[None], len(mix))
    return {"beat_bass": beat_bass, "melody": mix - beat_bass - vocals, "vocals": vocals}


def residual_three(mix: np.ndarray, heads: dict, rate: int) -> dict:
    """The four-part recipe folded into three: beat and bass together, melody what is left after it and the vocals."""
    four = C.four_parts(mix, heads, rate)
    return {"beat_bass": four["drums"] + four["bass"], "melody": four["melody"], "vocals": four["vocals"]}


def four_parts(mix: np.ndarray, heads: dict, rate: int) -> dict:
    """The earlier drums, bass, vocals, melody (the engine's command line still reads four)."""
    return C.four_parts(mix, heads, rate)


THREE = ("beat_bass", "melody", "vocals")
RECIPES = {
    "residual": Recipe("residual", THREE, ("drums", "percussion", "bass", "vocal"), residual_three, measure=("drums", "bass")),
    "softsplit": Recipe("softsplit", THREE, ("vocal", *BEAT, *PITCHED), soft_split, measure=("drums", "bass")),
    "four": Recipe("four", ("drums", "bass", "vocals", "melody"), ("drums", "percussion", "bass", "vocal"), four_parts),
}
DEFAULT = "residual"          # until the compared recipes name a winner: on one real excerpt it scored above softsplit
