"""Band grid for spectrum displays and the spectrogram strip.

The grid is a log/mel hybrid: band edges are evenly spaced on ``ln(1 + f / KNEE_HZ)``, which is nearly linear in
Hz below the knee (like mel) and logarithmic above it. Edges are then snapped to FFT bins taken from the real
sample rate, so every band owns at least one bin and the bands are contiguous. Bands per octave can be chosen
from a canvas width with ``bands_for_width``.

Everything is a heuristic display grid, not a psychoacoustic model.
"""
from __future__ import annotations

import numpy as np

KNEE_HZ = 700.0          # below this the spacing is close to linear, above it close to logarithmic
F_LO_HZ = 20.0
F_HI_HZ = 20000.0
MIN_PX_PER_BAND = 6      # a bar narrower than this is not readable


def bands_for_width(width_px: int, lo: int = 8, hi: int = 96) -> int:
    """Number of bands that fit a canvas of ``width_px`` pixels (clamped to ``lo..hi``)."""
    return int(min(hi, max(lo, int(width_px) // MIN_PX_PER_BAND)))


def _warp(f):
    return np.log1p(np.asarray(f, dtype=np.float64) / KNEE_HZ)


def _unwarp(w):
    return np.expm1(np.asarray(w, dtype=np.float64)) * KNEE_HZ


def band_edges(rate: int, n_fft: int, n_bands: int = 32, f_lo: float = F_LO_HZ, f_hi: float | None = None) -> dict:
    """Contiguous bin ranges for ``n_bands`` bands on a ``n_fft`` real FFT at ``rate``.

    Returns ``{"bin_edges": int array of n_bands + 1, "edges_hz": float array of n_bands + 1, "centres_hz",
    "bin_hz"}``. Band ``i`` holds bins ``bin_edges[i] <= k < bin_edges[i + 1]``. ``f_hi`` defaults to the lower of
    20 kHz and 98 % of Nyquist. Edges below Nyquist are the same in Hz at every rate (within one bin) when the
    same ``f_hi`` is passed. Raises ``ValueError`` if the FFT has too few bins for that many bands.
    """
    rate, n_fft, n_bands = int(rate), int(n_fft), int(n_bands)
    if rate <= 0 or n_fft < 16 or n_bands < 1:
        raise ValueError("rate, n_fft and n_bands must be positive (n_fft >= 16)")
    nyq = rate / 2.0
    hi = min(F_HI_HZ, 0.98 * nyq) if f_hi is None else float(f_hi)
    if not 0 < f_lo < hi <= nyq:
        raise ValueError(f"need 0 < f_lo < f_hi <= Nyquist, got {f_lo}, {hi}, {nyq}")
    bin_hz = rate / n_fft
    first = max(1, int(round(f_lo / bin_hz)))
    last = min(n_fft // 2, int(round(hi / bin_hz)))
    if last - first < n_bands:
        raise ValueError("too few FFT bins for that many bands; raise n_fft or lower n_bands")
    ideal = _unwarp(np.linspace(_warp(first * bin_hz), _warp(last * bin_hz), n_bands + 1)) / bin_hz
    edges = np.rint(ideal).astype(np.int64)
    edges[0], edges[-1] = first, last
    for i in range(1, n_bands + 1):                      # at least one bin per band, walking up
        edges[i] = max(edges[i], edges[i - 1] + 1)
    for i in range(n_bands - 1, -1, -1):                 # and walking back down from the top bin
        edges[i] = min(edges[i], edges[i + 1] - 1)
    hz = edges * bin_hz
    return {"bin_edges": edges, "edges_hz": hz, "centres_hz": np.sqrt(hz[:-1] * hz[1:]), "bin_hz": bin_hz}


def reduce_bands(power: np.ndarray, bin_edges: np.ndarray, mode: str = "sum") -> np.ndarray:
    """Reduce per-bin values (last axis) to per-band values. ``mode``: ``sum``, ``mean`` or ``max``."""
    fn = {"sum": np.sum, "mean": np.mean, "max": np.max}.get(mode)
    if fn is None:
        raise ValueError(f"unknown mode {mode!r}")
    power = np.asarray(power, dtype=np.float64)
    return np.stack([fn(power[..., a:b], axis=-1) for a, b in zip(bin_edges[:-1], bin_edges[1:])], axis=-1)
