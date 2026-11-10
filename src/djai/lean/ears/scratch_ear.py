"""A learned ear for scratching: the engine's PANNs Cnn14 AudioSet tagger (``tagger.Cnn14Inference``), class 215
"Scratching (performance technique)" (and 474 "Scratch"), scored on 1 s windows (DJAI-294).

It is a classifier trained on AudioSet clips, not the owner's ear. Its scores are uncalibrated probabilities of an
AudioSet label; the judge compares them with the scores the same model gives the reference recordings (R46,
``docs/scratch/RULEBOOK.md``). The weights stay outside Git (DJAI-037): ``DJAI_PANNS_DIR`` or ``models/panns-cnn14``.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np

SCRATCHING = 215          # "Scratching (performance technique)", /m/01hgjl
SCRATCH = 474             # "Scratch", /m/07qb_dv
TAGGER_SR = 32000
WINDOW_S, HOP_S = 1.0, 0.5


class ScratchEar:
    """``ear(audio, sr, t0, t1)`` -> per-window scores of the scratching classes over [t0, t1] (1 s windows, 0.5 s hop;
    a span shorter than 1 s is scored as the 1 s window centred on it)."""

    def __init__(self, root: str | Path | None = None, model=None):
        if model is None:
            from ..tagger import MODEL_ROOT, Cnn14Inference
            model = Cnn14Inference(Path(root or os.environ.get("DJAI_PANNS_DIR", MODEL_ROOT)))
            labels = model.labels
            if labels[SCRATCHING]["display_name"] != "Scratching (performance technique)":
                raise ValueError("AudioSet label order differs from the one R46 was calibrated on")
        self.model = model

    def windows(self, audio: np.ndarray, sr: int, t0: float, t1: float) -> list[tuple[float, float]]:
        n = len(audio) / sr
        if t1 - t0 < WINDOW_S:
            c = (t0 + t1) / 2
            a = min(max(0.0, c - WINDOW_S / 2), max(0.0, n - WINDOW_S))
            return [(a, a + WINDOW_S)]
        out, a = [], t0
        while a + WINDOW_S <= t1 + 1e-9:
            out.append((a, a + WINDOW_S))
            a += HOP_S
        return out

    def __call__(self, audio: np.ndarray, sr: int, t0: float, t1: float) -> dict:
        from scipy.signal import resample_poly
        x = np.asarray(audio, np.float64)
        x = x.mean(axis=1) if x.ndim == 2 else x
        rows = []
        for a, b in self.windows(x, sr, t0, t1):
            seg = x[int(a * sr):int(b * sr)]
            y = resample_poly(seg, TAGGER_SR, sr) if sr != TAGGER_SR else seg
            y = np.pad(y, (0, max(0, TAGGER_SR - len(y))))[:max(TAGGER_SR, len(y))]
            p = self.model(y.astype(np.float32))
            rows.append(dict(t0=round(a, 3), scratching=float(p[SCRATCHING]), scratch=float(p[SCRATCH])))
        s = np.array([r["scratching"] for r in rows])
        return dict(windows=rows, median=float(np.median(s)), max=float(s.max()), n=len(rows))
