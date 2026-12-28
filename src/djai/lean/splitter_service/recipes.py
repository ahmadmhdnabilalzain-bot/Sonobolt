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
MEASURE = ("drums", "bass")
PLAIN = ("vocal", "drums", "percussion", "bass")
RECIPES = {
    "residual": Recipe("residual", THREE, PLAIN, C.subtracted, MEASURE),
    "clean_hits": Recipe("clean_hits", THREE, C.HEADS, C.clean_hits, MEASURE),
    "clean_hits_floor": Recipe("clean_hits_floor", THREE, C.HEADS, C.clean_hits_floor, MEASURE),
    "high_passed": Recipe("high_passed", THREE, C.HEADS, C.high_passed, MEASURE),
    "clean_hits_gated": Recipe("clean_hits_gated", THREE, C.HEADS, C.clean_hits_gated, MEASURE),
}
DEFAULT = "residual"          # until the comparison on true parts and the owner's ears settle it
