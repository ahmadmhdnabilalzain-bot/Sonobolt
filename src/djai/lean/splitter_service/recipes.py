"""A recipe says which Mega53 heads to read and how they become the parts. Swapping recipes is one entry here.

``split(mix, heads, rate)`` -> {part: (n, 2) float32} for exactly ``parts``, never overlapping: they add up to ``mix``.
``measure`` heads are also written, apart, under ``measuring/`` (grid and kick readings). They are NOT parts: they
overlap the parts and each other and must never be mixed with them."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from . import cleaning as C


@dataclass(frozen=True)
class Recipe:
    name: str
    parts: tuple
    heads: tuple                  # the config's head names
    split: Callable
    measure: tuple = ()


THREE = ("beat_bass", "melody", "vocals")
RECIPES = {"mask3": Recipe("mask3", THREE, C.HEADS, C.three_parts, measure=("drums", "bass"))}
DEFAULT = "mask3"
