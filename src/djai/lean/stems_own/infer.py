"""Inference: writes ``drums, bass, other, vocals`` WAVs, the files ``analyze.separate`` reads. CPU or GPU.

    python -m djai.lean.stems_own.infer SONG OUT_DIR [--weights FILE]

The song is cut into overlapping chunks, and each is separated and crossfaded. Crossfade weights sum to one and each
chunk's stems sum to that chunk, so the stems sum to the song. Finished audio goes straight to disk: memory holds the
song and one chunk, whatever the length. Files appear only when all four are complete, so a killed job leaves no half set.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

from ..audio_io import load
from . import SAMPLE_RATE, STEMS, OwnStemsError
from .data import _sha256
from .model import ModelConfig, Separator

CHUNK_S = 11.0                     # as trained


def load_weights(path: str | Path | None = None, device: str | None = None) -> Separator:
    """Only weights this project trained: ``train.export_weights`` writes the record checked here."""
    path = path or os.environ.get("DJAI_OWN_STEM_WEIGHTS")
    if not path or not Path(path).exists():
        raise OwnStemsError(f"own stem weights not found ({path!r}); set DJAI_OWN_STEM_WEIGHTS. None have been trained yet")
    ck = torch.load(path, map_location="cpu", weights_only=True)
    prov = ck.get("provenance") if isinstance(ck, dict) else None
    if not (prov and prov.get("trained_from_scratch") and prov.get("manifest_sha256")):
        raise OwnStemsError(f"{path}: no record that we trained these from scratch; refused")
    model = Separator(ModelConfig.from_dict(ck["model"]))
    model.load_state_dict(ck["state"])
    return model.to(torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))).eval()


@torch.no_grad()
def separate_array(model: Separator, mix: np.ndarray, sink: Callable[[np.ndarray], None], chunk_s: float = CHUNK_S,
                   progress: Callable[[float], None] = lambda f: None) -> None:
    """mix: L, 2. ``sink`` receives K, n, 2 arrays in order, together exactly L frames."""
    L = len(mix)
    n = int(chunk_s * SAMPLE_RATE) & ~1
    hop = n // 2
    fade = np.concatenate((np.arange(hop), np.arange(hop, 0, -1))).astype(np.float32) / hop   # sums to one at 50% overlap
    dev = next(model.parameters()).device
    tail, done, start = None, 0, 0
    while done < L:
        at = start - hop                          # the song sits after half a chunk of silence, and silence pads its end
        chunk = np.zeros((n, 2), np.float32)
        lo, hi = max(at, 0), min(at + n, L)
        if hi > lo:
            chunk[lo - at:hi - at] = mix[lo:hi]
        x = torch.from_numpy(chunk.T.copy())[None].to(dev)
        y = model(x)[0].cpu().numpy().transpose(0, 2, 1) * fade[None, :, None]   # K, n, 2
        if tail is not None:                      # the first half-chunk is padding, so it is never written
            ready = (tail + y[:, :hop])[:, :L - done]
            sink(ready)
            done += ready.shape[1]
            progress(done / L)
        tail = y[:, hop:]
        start += hop


def separate(source: str | Path, out_dir: str | Path, *, weights: str | Path | None = None, device: str | None = None,
             log: Callable[[str], None] = print, progress: Callable[[float], None] = lambda f: None) -> dict[str, Path]:
    """Safe to call twice: a finished set from the same weights is left alone. Other weights make it again. Returns the four paths."""
    out = Path(out_dir)
    paths = {s: out / f"{s}.wav" for s in STEMS}
    model = load_weights(weights, device)
    made_by = _sha256(str(weights or os.environ["DJAI_OWN_STEM_WEIGHTS"]))
    record = out / "weights.sha256"
    if all(p.exists() for p in paths.values()) and record.exists() and record.read_text() == made_by:
        return paths
    mix = load(source, SAMPLE_RATE)
    if not len(mix):
        raise OwnStemsError(f"{source}: no audio")
    out.mkdir(parents=True, exist_ok=True)
    log(f"own separator on {len(mix) / SAMPLE_RATE:.0f} s of audio ({next(model.parameters()).device})")
    temps = {s: p.with_suffix(".part") for s, p in paths.items()}
    files = {}
    done = False
    try:
        for s in STEMS:
            files[s] = sf.SoundFile(str(temps[s]), "w", SAMPLE_RATE, 2, "FLOAT", format="WAV")

        def sink(y: np.ndarray) -> None:
            for k, s in enumerate(STEMS):
                files[s].write(y[k])
        separate_array(model, mix, sink, progress=progress)
        done = True
    finally:
        for f in files.values():
            f.close()
        if not done:
            for t in temps.values():
                t.unlink(missing_ok=True)
    record.unlink(missing_ok=True)       # a kill inside the next loop must not read as a finished set
    for s in STEMS:
        os.replace(temps[s], paths[s])
    record.write_text(made_by)
    return paths


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source")
    ap.add_argument("out")
    ap.add_argument("--weights")
    ap.add_argument("--device")
    a = ap.parse_args(argv)
    separate(a.source, a.out, weights=a.weights, device=a.device)
    return 0


if __name__ == "__main__":
    sys.exit(main())
