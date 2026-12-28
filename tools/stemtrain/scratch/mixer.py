"""Random mixes of clean parts. Item i is a deterministic function of (seed, start + i), so a resumed run continues the order.

Item = (mix (2, t), stems (4, 2, t) = drums, bass, vocals, melody, weight, mask (5,)) as own3's losses expect. Each target
may get up to ``layers`` clips (drums + darbuka, two melody instruments); a target is left silent with its ``p_absent``."""
from __future__ import annotations

import numpy as np
import soundfile as sf
import soxr
import torch
from torch.utils.data import Dataset

from . import effects as FX
from .manifest import TARGET_OF

RATE = 44100
P_ABSENT = (0.10, 0.12, 0.30, 0.05)          # drums, bass, vocals, melody
LEVEL_DB = (-18.0, -19.0, -18.0, -20.0)      # typical loudness of each target before the random gain
LAYERS = (2, 1, 2, 3)


def read_window(path: str, frames: int, rng: np.random.Generator, tries: int = 4) -> np.ndarray:
    """A random non-silent stereo window of ``frames`` at 44.1 kHz; short files are placed at a random offset."""
    info = sf.info(path)
    need = int(np.ceil(frames * info.samplerate / RATE))
    best, best_e = None, -1.0
    for _ in range(tries):
        a = int(rng.integers(0, max(1, info.frames - need + 1)))
        x, _ = sf.read(path, start=a, frames=need, dtype="float32", always_2d=True)
        x = x[:, :2] if x.shape[1] >= 2 else np.repeat(x, 2, axis=1)
        e = float(np.mean(x ** 2)) if len(x) else 0.0
        if e > best_e:
            best, best_e = x, e
        if e > 1e-6:
            break
    if info.samplerate != RATE:
        best = soxr.resample(best, info.samplerate, RATE).astype(np.float32)
    best = best[:frames]
    if len(best) < frames:
        at = int(rng.integers(0, frames - len(best) + 1))
        out = np.zeros((frames, 2), np.float32)
        out[at:at + len(best)] = best
        best = out
    return best


def read_full(path: str) -> np.ndarray:
    """A whole file as stereo float32 at 44.1 kHz."""
    x, rate = sf.read(path, dtype="float32", always_2d=True)
    x = x[:, :2] if x.shape[1] >= 2 else np.repeat(x, 2, axis=1)
    return soxr.resample(x, rate, RATE).astype(np.float32) if rate != RATE else x


class MixData(Dataset):
    def __init__(self, rows: list[dict], chunk: int, length: int, seed: int, start: int = 0, effects: bool = True,
                 gain_db: float = 6.0):
        self.chunk, self.length, self.seed, self.start, self.effects, self.gain_db = chunk, length, seed, start, effects, gain_db
        # pool[target][source] = files: sources are drawn evenly, so a large set does not drown a small one
        self.pool: list[dict[str, list[str]]] = [{}, {}, {}, {}]
        for r in rows:
            self.pool[TARGET_OF[r["category"]]].setdefault(r["source"], []).append(r["file"])
        if not any(self.pool):
            raise SystemExit("the manifest has no usable clips")

    def __len__(self) -> int:
        return self.length

    def _clip(self, rng, target: int) -> np.ndarray:
        sources = sorted(self.pool[target])
        files = self.pool[target][sources[int(rng.integers(len(sources)))]]
        return read_window(files[int(rng.integers(len(files)))], self.chunk, rng)

    def _target(self, rng, target: int) -> np.ndarray:
        n = 1 if LAYERS[target] == 1 else int(rng.integers(1, LAYERS[target] + 1))
        total = np.zeros((self.chunk, 2), np.float32)
        for _ in range(n):
            x = self._clip(rng, target)
            if self.effects:
                x = FX.stem_chain(rng, x)
            rms = float(np.sqrt(np.mean(x ** 2)))
            if rms > 1e-4:                                   # near-silence is not boosted
                x = x * (FX.db(LEVEL_DB[target] + rng.uniform(-self.gain_db, self.gain_db)) / rms)
            total += x
        return total

    def __getitem__(self, i: int):
        rng = np.random.default_rng((self.seed, self.start + i))
        present = [bool(self.pool[t]) and rng.random() >= P_ABSENT[t] for t in range(4)]
        if not any(present):
            present[next(t for t in range(4) if self.pool[t])] = True
        st = np.stack([self._target(rng, t) if present[t] else np.zeros((self.chunk, 2), np.float32) for t in range(4)])
        if rng.random() < 0.5:
            st = st[:, :, ::-1].copy()
        st = FX.bus(rng, st) if self.effects else st * min(1.0, 0.99 / (float(np.abs(st.sum(0)).max()) + 1e-9))
        st = np.ascontiguousarray(st.transpose(0, 2, 1)).astype(np.float32)
        return (torch.from_numpy(st.sum(0)), torch.from_numpy(st), torch.tensor(1.0), torch.ones(5))
