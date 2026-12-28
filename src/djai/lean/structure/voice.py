"""The voice part of a recording, for when no stems exist yet (DJAI-569).

**For testing only, never for a customer's song.** HDemucs (torchaudio's ``HDEMUCS_HIGH_MUSDB_PLUS``) as one ONNX
graph, pinned by commit and SHA-256. The code is MIT; the weights are not: their author states they are "provided only
for scientific purposes" (``third_party/hdemucs-musdb/NOTICE.md``), whatever the ONNX repository's card says. The
examiner's command (``answer``) uses it because it is fast, about four times real time on a CPU. The engine's path
(``folder``) reads the vocals its own separator wrote and never comes here.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from ..stems_local import fetch
from .acoustic import weights_dir

SEPARATION_RATE = 44100
_SEGMENT, _HOP = 441000, 396900                 # 10 s heard at a time, 1 s crossfaded into the next
_URL = ("https://huggingface.co/chartreuse-verte/HDemucs-High-Vocals-ONNX/resolve/"
        "bfe91fe1beb6a8c146197fe8106493a1d67f5d19/hdemucs-high-vocals.onnx")
_SHA = "806696c599cc58694e5251873b8db11c618288638e28bd0d81e039a0d65532fe"


def fetch_model(root: Path | None = None) -> Path:
    return fetch(_URL, _SHA, (root or weights_dir()) / "hdemucs-high-vocals.onnx")


def _network(model: Path, threads: int | None):
    """``(1, 2, _SEGMENT)`` normalized audio -> the voice; the transforms around the graph are torchaudio's own."""
    import onnxruntime as ort      # deferred: heavy
    import torch
    from torchaudio.models import hdemucs_high

    shell = hdemucs_high(sources=["vocals"])          # only for its spectrogram and its inverse
    options = ort.SessionOptions()
    if threads:
        options.intra_op_num_threads = threads
    session = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])

    def run(piece: np.ndarray) -> np.ndarray:
        wave = torch.from_numpy(piece[None])
        spectrum = shell._magnitude(shell._spec(wave)).numpy().astype(np.float32)
        time, freq = session.run(["time", "freq"], {"wave": piece[None], "spec": spectrum})
        f = torch.from_numpy(freq)
        parts = f.reshape(1, 2, 2, f.shape[2], f.shape[3]).permute(0, 1, 3, 4, 2).contiguous()
        return (torch.from_numpy(time) + shell._ispec(torch.view_as_complex(parts), _SEGMENT))[0].numpy()

    return run


def overlap_add(audio: np.ndarray, run) -> np.ndarray:
    """``run`` over ``(2, n)`` audio in crossfaded segments. ``run`` takes ``(2, _SEGMENT)`` and returns the same."""
    n = audio.shape[1]
    out, weight = np.zeros((2, n), np.float64), np.zeros(n)
    fade = np.linspace(0.0, 1.0, _SEGMENT - _HOP)
    for start in range(0, max(n, 1), _HOP):
        piece = audio[:, start:start + _SEGMENT]
        length = piece.shape[1]
        padded = np.zeros((2, _SEGMENT), np.float32)
        padded[:, :length] = piece
        window = np.ones(length)
        if start:
            window[:len(fade)] = fade[:length]
        out[:, start:start + length] += run(padded)[:, :length] * window
        weight[start:start + length] += window
        if start + _SEGMENT >= n:
            break
    return (out / np.maximum(weight, 1e-6)).astype(np.float32)


def separate_voice(audio: np.ndarray, root: Path | None = None, threads: int | None = None) -> np.ndarray:
    """``audio``: ``(2, n)`` or ``(n,)`` float at ``SEPARATION_RATE``. Returns the voice, mono."""
    x = np.atleast_2d(np.asarray(audio, np.float32))
    x = np.repeat(x, 2, axis=0) if len(x) == 1 else x[:2]
    mono = x.mean(axis=0)
    mean, spread = float(mono.mean()), float(mono.std()) + 1e-8
    voice = overlap_add((x - mean) / spread, _network(fetch_model(root), threads))
    return voice.mean(axis=0) * spread
