"""The interface this package needs from the embedding source, and nothing else.

Build M exposes the Cnn14 2048-d embedding, averaged over windows, from ``tagger.py``. This package does not import
``tagger`` (torch is optional and the checkpoint is not in CI). A caller supplies an ``EmbeddingSource``: given mono
audio and its sample rate it returns one vector per window, shape ``(n_windows, dim)``. Tests use synthetic vectors.
"""
from __future__ import annotations

from typing import Protocol

import numpy as np

EMBEDDING_DIM = 2048


class EmbeddingSource(Protocol):
    """``source(audio, rate) -> (n_windows, dim)`` window embeddings of one track, one decode."""

    def __call__(self, audio: np.ndarray, rate: int) -> np.ndarray: ...


def check_windows(windows: np.ndarray, dim: int | None = None) -> np.ndarray:
    """Validate and return a float64 ``(n_windows, dim)`` array: 2-D, non-empty, finite, ``dim`` columns when given.
    A 1-D vector (already averaged) is accepted as one window."""
    w = np.asarray(windows, float)
    if w.ndim == 1:
        w = w[None, :]
    if w.ndim != 2 or w.shape[0] == 0:
        raise ValueError(f"embedding windows must be (n_windows, dim), got shape {w.shape}")
    if dim is not None and w.shape[1] != dim:
        raise ValueError(f"embedding dimension {w.shape[1]} != expected {dim}")
    if not np.isfinite(w).all():
        raise ValueError("embedding contains NaN or inf")
    return w


def l2_normalise(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)
