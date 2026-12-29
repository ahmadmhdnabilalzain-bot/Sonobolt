"""Mega53 (BS-Roformer, 53 heads): one shared trunk, and only the mask heads the recipe reads (any number of them).

Weights are fetched by pinned URL and SHA-256 (``stems_local``), never committed. torch is imported only on load."""
from __future__ import annotations

import numpy as np

from .. import stems_local as L
from .recipes import DEFAULT, RECIPES

NAME = "mega"
OVERLAP = 2.0                                         # the config's num_overlap


class Separator:
    """Loaded once; ``heads(mix)`` -> {head name: (n, 2) float32} for a (n, 2) float32 song or window at 44.1 kHz."""

    def __init__(self, settings: dict | None = None, names: tuple | None = None, loader=None, recipe: str = DEFAULT):
        self.cfg = {**L.SETTINGS, **(settings or {})}
        self.recipe = RECIPES[recipe]
        self.names = tuple(names or self.recipe.heads)
        self.model = (loader or L.load_model)(NAME, self.cfg, heads=self.names)
        self.device = getattr(self.model, "device", "test")

    def heads(self, mix: np.ndarray, tick=lambda f: None) -> dict:
        x = np.ascontiguousarray(mix.T, dtype=np.float32)
        y = L.overlap_add(self.model, x, L.MODELS[NAME]["chunk"], OVERLAP, len(self.names), tick,
                          getattr(self.model, "batch", 1))
        return {k: y[i].T for i, k in enumerate(self.names)}
