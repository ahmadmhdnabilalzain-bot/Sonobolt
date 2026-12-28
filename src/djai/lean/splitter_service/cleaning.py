"""From the model's overlapping heads to four parts that add up to the song, and the one level rule.

The drums rule (written before any test of it on our songs): Mega53 has a ``drums`` and a ``percussion`` head, which
overlap, so they are never added. In every time-frequency bin the drums part takes whichever of the two is louder
there (both channels together). A hit that only one head hears (hand percussion on an Arabic song) is kept, a hit
both hear is counted once. Then the product's two drum clean-ups (``tonal_cut``, ``deecho``), which move energy to
melody. Melody is what is left, song - drums - bass - vocals, so the four add up by construction."""
from __future__ import annotations

import numpy as np
from scipy.signal import resample_poly

from .. import stems_local as L

PARTS = ("drums", "bass", "vocals", "melody")
CEILING_DBTP = -1.0


def louder_bin(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """(n, 2), (n, 2) -> (n, 2): per STFT bin the one of the two with more energy (never their sum)."""
    za, zb = L._stft(a), L._stft(b)
    z = np.where((np.abs(za) ** 2).sum(0) >= (np.abs(zb) ** 2).sum(0), za, zb)
    return L._istft(z, len(a))


def parts(mix: np.ndarray, heads: dict, rate: int, tonal: dict | None = L.SETTINGS["tonal"],
          deecho: dict | None = L.SETTINGS["deecho"]) -> dict:
    drums = louder_bin(heads["drums"], heads["percussion"])
    bass, vocals = heads["bass"], heads["vocal"]
    if tonal:
        drums = L.tonal_cut(drums, mix - drums - bass - vocals, rate, **tonal)
    if deecho:
        drums = L.deecho(drums, rate, **deecho)
    return {"drums": drums, "bass": bass, "vocals": vocals, "melody": mix - drums - bass - vocals}


def true_peak(x: np.ndarray, step: int = 1 << 20) -> float:
    """Largest absolute sample after 4x oversampling (linear, 1.0 = full scale)."""
    best = 0.0
    for i in range(0, len(x), step):
        block = x[max(0, i - 64):i + step + 64]
        best = max(best, float(np.abs(resample_poly(block, 4, 1, axis=0)).max()), float(np.abs(block).max()))
    return best


def common_gain(stems: dict, ceiling_dbtp: float = CEILING_DBTP) -> tuple[dict, float, float]:
    """(parts, gain in dB <= 0, loudest part's true peak in dBTP before it). One gain for ALL parts, so they still add
    up to the song at that gain; nothing is ever clipped."""
    peak = max(true_peak(v) for v in stems.values())
    ceiling = 10 ** (ceiling_dbtp / 20)
    gain = min(1.0, ceiling / peak) if peak > 0 else 1.0
    out = {k: (v * gain).astype(np.float32) for k, v in stems.items()} if gain < 1 else stems
    return out, float(20 * np.log10(gain)), float(20 * np.log10(max(peak, 1e-12)))
