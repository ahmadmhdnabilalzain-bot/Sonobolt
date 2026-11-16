"""A text-and-audio embedding model for ``hear``: LAION CLAP ``larger_clap_general`` run in plain numpy (DJAI-311).

Why this exists: text matching, calibrated descriptions, text search inside a recording and a learned realness head
all need one space in which a sentence and a sound can be compared. LAION's CLAP is that model. Its card licence is
apache-2.0 (read from ``huggingface.co/api/models/laion/larger_clap_general`` on 16 Nov 2026); the training audio is
not released, which is the same position as the Cnn14 tagger already in use.

The network is written here from its published architecture (a Swin audio transformer over a 64-band log-mel
spectrogram, a RoBERTa text encoder, a two-layer projection each) and reads the checkpoint straight from its
safetensors file, so it needs numpy and scipy only: no torch, no transformers, no network. The weights are not in the
repository (DJAI-037). ``DJAI_CLAP_DIR`` (default ``models/laion-larger-clap-general``) must hold ``model.safetensors``,
the tokenizer files, ``config.json``, ``preprocessor_config.json``, ``README.md`` and a ``manifest.json`` with the
licence, sizes and SHA-256 of each file; ``models.verify_dir`` refuses the folder otherwise. Pickled checkpoints are
never read. ``python -m djai.lean.hear.clap manifest DIR`` writes the manifest for a folder the owner installed.

Audio goes in as 10 s windows at 48 kHz: shorter audio is repeated to fill the window (not zero-padded), longer audio
is cut into at most six evenly spaced windows whose embeddings are averaged. The model's front end stops at 14 kHz.
Everything here is deterministic: no random crops.
"""
from __future__ import annotations

import json
import logging
import os
import re
import struct
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.special import erf

from . import models
from .audio import Clip

log = logging.getLogger(__name__)

MODEL_ROOT = Path(__file__).resolve().parents[4] / "models" / "laion-larger-clap-general"
ASSETS = ("model.safetensors", "config.json", "preprocessor_config.json", "vocab.json", "merges.txt", "README.md")
RATE = 48000
WINDOW_S = 10.0
MAX_WINDOWS = 6
N_FFT, HOP, N_MELS, FMIN, FMAX = 1024, 480, 64, 50.0, 14000.0
MAX_TOKENS = 77
EMBED_DIM = 512
REVISION = "16c8cc3"        # the Hub revision that holds the safetensors copy of larger_clap_general


def clap_dir() -> Path:
    return Path(os.environ.get("DJAI_CLAP_DIR", MODEL_ROOT))


def available() -> tuple[bool, str | None]:
    """(True, None) when the folder exists and passes its manifest check (a few seconds on first call), else (False, why)."""
    try:
        _verified(str(clap_dir()))
    except models.ModelMissing as exc:
        return False, f"the CLAP weights are not installed ({exc}); see docs/hear/PARITY.md"
    except models.ModelRefused as exc:
        return False, f"the CLAP weights failed their manifest check ({exc})"
    return True, None


@lru_cache(maxsize=4)
def _verified(root: str) -> dict:
    return models.verify_dir(root, ASSETS)


def write_manifest(root: str | Path, revision: str = REVISION) -> dict:
    """Write ``manifest.json`` for a folder the owner installed (sizes and SHA-256 of every asset)."""
    from ..filehash import sha256_file
    root = Path(root)
    assets = {n: {"bytes": (root / n).stat().st_size, "sha256": sha256_file(root / n)} for n in ASSETS}
    manifest = {"id": "laion/larger_clap_general", "revision": revision, "licence": "apache-2.0", "commercial_use": True,
                "licence_source": "huggingface.co/api/models/laion/larger_clap_general cardData.license = apache-2.0; "
                                  "README front matter 'license: apache-2.0'",
                "note": "safetensors copy at the pinned revision; the pickle on main is not used",
                "assets": assets}
    (root / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return manifest


# ----------------------------------------------------------------------------------------------------- weights
def read_safetensors(path: str | Path) -> dict[str, np.ndarray]:
    """Every tensor of a safetensors file as a numpy array (float32 for floats). Reads the format directly."""
    path = Path(path)
    with path.open("rb") as fh:
        (n,) = struct.unpack("<Q", fh.read(8))
        if n > 50_000_000:
            raise models.ModelRefused("safetensors header is implausibly large")
        header = json.loads(fh.read(n))
        base = 8 + n
        out = {}
        for name, info in header.items():
            if name == "__metadata__" or info["dtype"] not in ("F32", "F16", "I64"):
                continue
            dt = {"F32": np.float32, "F16": np.float16, "I64": np.int64}[info["dtype"]]
            a, b = info["data_offsets"]
            fh.seek(base + a)
            arr = np.frombuffer(fh.read(b - a), dtype=dt).reshape(info["shape"])
            out[name] = arr.astype(np.float32) if dt == np.float16 else arr
    return out


# ----------------------------------------------------------------------------------------------------- tokenizer
@lru_cache(maxsize=1)
def _byte_map() -> dict[int, str]:
    keep = list(range(33, 127)) + list(range(161, 173)) + list(range(174, 256))
    chars, extra = list(keep), 0
    for b in range(256):
        if b not in keep:
            keep.append(b)
            chars.append(256 + extra)
            extra += 1
    return {b: chr(c) for b, c in zip(keep, chars)}


_PRE = re.compile(r"'s|'t|'re|'ve|'m|'ll|'d| ?[^\W\d_]+| ?\d+| ?(?:[^\s\w]|_)+|\s+(?!\S)|\s+")


class Tokenizer:
    """Byte-level BPE as RoBERTa uses it (vocab.json, merges.txt): ``<s>`` ... ``</s>``, at most ``MAX_TOKENS`` ids."""

    def __init__(self, root: Path):
        self.vocab = json.loads((root / "vocab.json").read_text(encoding="utf-8"))
        lines = (root / "merges.txt").read_text(encoding="utf-8").splitlines()
        self.ranks = {tuple(line.split(" ")): i for i, line in enumerate(lines[1:]) if line and " " in line}
        self.cache: dict[str, list[str]] = {}

    def _bpe(self, word: str) -> list[str]:
        if word in self.cache:
            return self.cache[word]
        parts = list(word)
        while len(parts) > 1:
            pairs = {(parts[i], parts[i + 1]) for i in range(len(parts) - 1)}
            best = min(pairs, key=lambda p: self.ranks.get(p, 1e18))
            if best not in self.ranks:
                break
            out, i = [], 0
            while i < len(parts):
                if i < len(parts) - 1 and (parts[i], parts[i + 1]) == best:
                    out.append(parts[i] + parts[i + 1])
                    i += 2
                else:
                    out.append(parts[i])
                    i += 1
            parts = out
        self.cache[word] = parts
        return parts

    def encode(self, text: str) -> list[int]:
        bm = _byte_map()
        ids = [0]
        for piece in _PRE.findall(text):
            mapped = "".join(bm[b] for b in piece.encode("utf-8"))
            ids += [self.vocab.get(t, 3) for t in self._bpe(mapped)]
        ids = ids[:MAX_TOKENS - 1] + [2]
        return ids


# ----------------------------------------------------------------------------------------------------- front end
@lru_cache(maxsize=1)
def _mel_filters() -> np.ndarray:
    import librosa
    return librosa.filters.mel(sr=RATE, n_fft=N_FFT, n_mels=N_MELS, fmin=FMIN, fmax=FMAX).astype(np.float64)


@lru_cache(maxsize=1)
def _window() -> np.ndarray:
    return 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)       # periodic Hann


def repeat_pad(x: np.ndarray, n: int = int(WINDOW_S * RATE)) -> np.ndarray:
    """Fill one window: repeat the audio as often as it fits, then zeros for the rest (cut when longer)."""
    x = np.asarray(x, np.float64)
    if len(x) >= n:
        return x[:n]
    if len(x) == 0:
        return np.zeros(n)
    x = np.tile(x, n // len(x))
    return np.pad(x, (0, n - len(x)))


def log_mel(x: np.ndarray) -> np.ndarray:
    """(frames, 64) log-mel in dB of a 10 s, 48 kHz mono window (centred frames, reflect padding)."""
    pad = N_FFT // 2
    xp = np.pad(x, (pad, pad), mode="reflect")
    n = 1 + (len(xp) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(n)[:, None]
    spec = np.abs(np.fft.rfft(xp[idx] * _window(), axis=1)) ** 2
    mel = np.maximum(spec @ _mel_filters().T, 1e-10)
    return 10.0 * np.log10(mel)


def _cubic_time(x: np.ndarray, out_len: int) -> np.ndarray:
    """Bicubic interpolation of ``x`` (time, mel) along time to ``out_len`` points with aligned corners (A = -0.75)."""
    n = len(x)
    if n == out_len:
        return x
    a = -0.75
    src = np.arange(out_len) * (n - 1) / (out_len - 1)
    i0 = np.floor(src).astype(int)
    t = (src - i0)[:, None]

    def near(u):
        return ((a + 2) * u - (a + 3)) * u * u + 1

    def far(u):
        return ((a * u - 5 * a) * u + 8 * a) * u - 4 * a

    w = [far(t + 1), near(t), near(1 - t), far(2 - t)]
    out = 0
    for k, wk in zip((-1, 0, 1, 2), w):
        out = out + wk * x[np.clip(i0 + k, 0, n - 1)]
    return out


# ----------------------------------------------------------------------------------------------------- network
def _ln(x, w, b, eps):
    mu = x.mean(-1, keepdims=True)
    var = ((x - mu) ** 2).mean(-1, keepdims=True)
    return (x - mu) / np.sqrt(var + eps) * w + b


def _gelu(x):
    return 0.5 * x * (1.0 + erf(x * 0.7071067811865476))


def _softmax(x):
    x = x - x.max(-1, keepdims=True)
    e = np.exp(x)
    return e / e.sum(-1, keepdims=True)


def _lin(x, p, name, bias=True):
    y = x @ p[name + ".weight"].T
    return y + p[name + ".bias"] if bias else y


@lru_cache(maxsize=8)
def _rel_index(w: int) -> np.ndarray:
    ys, xs = np.meshgrid(np.arange(w), np.arange(w), indexing="ij")
    c = np.stack([ys.ravel(), xs.ravel()])
    d = (c[:, :, None] - c[:, None, :]).transpose(1, 2, 0)
    d[:, :, 0] += w - 1
    d[:, :, 1] += w - 1
    d[:, :, 0] *= 2 * w - 1
    return d.sum(-1)


def _shift_mask(h: int, w: int, win: int, shift: int) -> np.ndarray:
    hr = (np.arange(h) >= h - win).astype(int) + (np.arange(h) >= h - shift).astype(int)
    wr = (np.arange(w) >= w - win).astype(int) + (np.arange(w) >= w - shift).astype(int)
    img = (hr[:, None] * 3 + wr[None, :]).astype(np.float32)
    wins = _partition(img[None, :, :, None], win).reshape(-1, win * win)
    diff = wins[:, None, :] - wins[:, :, None]
    return np.where(diff != 0, -100.0, 0.0).astype(np.float32)


def _partition(x, win):
    b, h, w, c = x.shape
    x = x.reshape(b, h // win, win, w // win, win, c).transpose(0, 1, 3, 2, 4, 5)
    return x.reshape(-1, win, win, c)


def _reverse(x, win, h, w):
    c = x.shape[-1]
    x = x.reshape(-1, h // win, w // win, win, win, c).transpose(0, 1, 3, 2, 4, 5)
    return x.reshape(-1, h, w, c)


class Clap:
    """The loaded network. Build with ``Clap.load()``; ``embed_text`` and ``embed_windows`` return L2-normalised rows."""

    name = "clap:laion/larger_clap_general"
    licence = "apache-2.0"

    def __init__(self, params: dict[str, np.ndarray], tok: Tokenizer, manifest: dict):
        self.p, self.tok, self.manifest = params, tok, manifest
        self.logit_scale = float(np.exp(params["logit_scale_a"]))
        self._text_cache: dict[str, np.ndarray] = {}

    @classmethod
    def load(cls, root: str | Path | None = None) -> "Clap":
        root = Path(root) if root else clap_dir()
        manifest = _verified(str(root))
        cfg = json.loads((root / "config.json").read_text(encoding="utf-8"))
        if cfg.get("audio_config", {}).get("depths") != [2, 2, 12, 2] or cfg.get("model_type") != "clap":
            raise models.ModelRefused("config.json is not larger_clap_general")
        params = read_safetensors(root / "model.safetensors")
        log.info("CLAP loaded: %d tensors", len(params))
        return cls(params, Tokenizer(root), manifest)

    # ---------------------------------------------------------------- text
    def _text_ids(self, texts: list[str]):
        ids = [self.tok.encode(t) for t in texts]
        n = max(len(i) for i in ids)
        arr = np.full((len(ids), n), 1, np.int64)
        for k, i in enumerate(ids):
            arr[k, :len(i)] = i
        return arr, arr != 1

    def _text_batch(self, texts: list[str]) -> np.ndarray:
        p, pre = self.p, "text_model."
        ids, keep = self._text_ids(texts)
        pos = (np.cumsum(keep, axis=1) * keep + 1).astype(np.int64)
        x = (p[pre + "embeddings.word_embeddings.weight"][ids] + p[pre + "embeddings.position_embeddings.weight"][pos]
             + p[pre + "embeddings.token_type_embeddings.weight"][0])
        x = _ln(x, p[pre + "embeddings.LayerNorm.weight"], p[pre + "embeddings.LayerNorm.bias"], 1e-12)
        add = np.where(keep, 0.0, -1e9).astype(np.float32)[:, None, None, :]
        heads, d = 12, 64
        for i in range(12):
            q = f"{pre}encoder.layer.{i}."
            b, n, _ = x.shape

            def split(t):
                return t.reshape(b, n, heads, d).transpose(0, 2, 1, 3)

            qh, kh, vh = (split(_lin(x, p, q + f"attention.self.{k}")) for k in ("query", "key", "value"))
            att = _softmax(qh @ kh.transpose(0, 1, 3, 2) / np.sqrt(d) + add)
            ctx = (att @ vh).transpose(0, 2, 1, 3).reshape(b, n, 768)
            x = _ln(_lin(ctx, p, q + "attention.output.dense") + x, p[q + "attention.output.LayerNorm.weight"],
                    p[q + "attention.output.LayerNorm.bias"], 1e-12)
            h = _gelu(_lin(x, p, q + "intermediate.dense"))
            x = _ln(_lin(h, p, q + "output.dense") + x, p[q + "output.LayerNorm.weight"],
                    p[q + "output.LayerNorm.bias"], 1e-12)
        pooled = np.tanh(_lin(x[:, 0], p, pre + "pooler.dense"))
        return _project(pooled, p, "text_projection")

    def embed_text(self, texts: list[str]) -> np.ndarray:
        """L2-normalised (n, 512) float64 rows, one per text (cached per text)."""
        todo = [t for t in dict.fromkeys(texts) if t not in self._text_cache]
        todo.sort(key=lambda t: len(t))
        for i in range(0, len(todo), 16):
            chunk = todo[i:i + 16]
            for t, row in zip(chunk, self._text_batch(chunk)):
                self._text_cache[t] = row
        return np.vstack([self._text_cache[t] for t in texts]).astype(np.float64)

    # ---------------------------------------------------------------- audio
    def features(self, x48: np.ndarray) -> np.ndarray:
        """(1024, 64) batch-normalised, time-interpolated log-mel of one window of 48 kHz mono audio."""
        p = self.p
        m = log_mel(repeat_pad(x48))
        pre = "audio_model.audio_encoder.batch_norm."
        m = (m - p[pre + "running_mean"]) / np.sqrt(p[pre + "running_var"] + 1e-5) * p[pre + "weight"] + p[pre + "bias"]
        return _cubic_time(m, 1024).astype(np.float32)

    def _audio_window(self, mel: np.ndarray) -> np.ndarray:
        p, pre = self.p, "audio_model.audio_encoder."
        img = mel.reshape(4, 256, 64).transpose(0, 2, 1).reshape(256, 256)       # four time slabs stacked along frequency
        patches = img.reshape(64, 4, 64, 4).transpose(0, 2, 1, 3).reshape(4096, 16)
        x = patches @ p[pre + "patch_embed.proj.weight"].reshape(128, 16).T + p[pre + "patch_embed.proj.bias"]
        x = _ln(x, p[pre + "patch_embed.norm.weight"], p[pre + "patch_embed.norm.bias"], 1e-5)[None]
        res, dim = 64, 128
        for stage, depth in enumerate((2, 2, 12, 2)):
            heads = (4, 8, 16, 32)[stage]
            for blk in range(depth):
                shift = 0 if (blk % 2 == 0 or res <= 8) else 4
                x = self._swin_block(x, f"{pre}layers.{stage}.blocks.{blk}.", res, dim, heads, shift)
            if stage < 3:
                x = self._merge(x, f"{pre}layers.{stage}.downsample.", res, dim)
                res, dim = res // 2, dim * 2
        x = _ln(x, p[pre + "norm.weight"], p[pre + "norm.bias"], 1e-5)
        return x[0].mean(0)

    def _swin_block(self, x, q, res, dim, heads, shift):
        p, win = self.p, 8
        short = x
        h = _ln(x, p[q + "layernorm_before.weight"], p[q + "layernorm_before.bias"], 1e-5).reshape(1, res, res, dim)
        if shift:
            h = np.roll(h, (-shift, -shift), axis=(1, 2))
        w = _partition(h, win).reshape(-1, win * win, dim)
        nw, d = len(w), dim // heads

        def split(t):
            return t.reshape(nw, win * win, heads, d).transpose(0, 2, 1, 3)

        qh, kh, vh = (split(_lin(w, p, q + f"attention.self.{k}")) for k in ("query", "key", "value"))
        bias = p[q + "attention.self.relative_position_bias_table"][_rel_index(win).ravel()]
        bias = bias.reshape(win * win, win * win, heads).transpose(2, 0, 1)
        sc = qh @ kh.transpose(0, 1, 3, 2) / np.sqrt(d) + bias[None]
        if shift:
            sc = sc + _shift_mask(res, res, win, shift)[:, None]
        ctx = (_softmax(sc) @ vh).transpose(0, 2, 1, 3).reshape(nw, win * win, dim)
        out = _lin(ctx, p, q + "attention.output.dense")
        out = _reverse(out.reshape(-1, win, win, dim), win, res, res)
        if shift:
            out = np.roll(out, (shift, shift), axis=(1, 2))
        x = short + out.reshape(1, res * res, dim)
        h = _ln(x, p[q + "layernorm_after.weight"], p[q + "layernorm_after.bias"], 1e-5)
        return x + _lin(_gelu(_lin(h, p, q + "intermediate.dense")), p, q + "output.dense")

    def _merge(self, x, q, res, dim):
        p = self.p
        g = x.reshape(1, res, res, dim)
        parts = [g[:, r::2, c::2, :] for c in range(2) for r in range(2)]
        m = np.concatenate(parts, axis=-1).reshape(1, -1, 4 * dim)
        m = _ln(m, p[q + "norm.weight"], p[q + "norm.bias"], 1e-5)
        return m @ p[q + "reduction.weight"].T

    def embed_arrays(self, arrays: list[np.ndarray]) -> np.ndarray:
        """L2-normalised (n, 512) rows for 48 kHz mono arrays of at most one window each (longer ones are cut)."""
        rows = []
        for a in arrays:
            pooled = self._audio_window(self.features(a))
            rows.append(_project(pooled[None], self.p, "audio_projection")[0])
        return np.vstack(rows).astype(np.float64)


def _project(x, p, name):
    h = np.maximum(x @ p[name + ".linear1.weight"].T + p[name + ".linear1.bias"], 0)
    h = h @ p[name + ".linear2.weight"].T + p[name + ".linear2.bias"]
    return h / np.maximum(np.linalg.norm(h, axis=-1, keepdims=True), 1e-12)


# ----------------------------------------------------------------------------------------------------- windows
def window_spans(duration: float, n: int = MAX_WINDOWS) -> list[tuple[float, float]]:
    """One window for audio up to 10 s; else up to ``n`` evenly spaced 10 s windows covering it."""
    if duration <= WINDOW_S:
        return [(0.0, duration)]
    k = min(n, max(1, int(np.ceil(duration / WINDOW_S))))
    starts = np.linspace(0.0, duration - WINDOW_S, k)
    return [(float(s), float(s + WINDOW_S)) for s in starts]


_MODEL: Clap | None = None


def get_model() -> Clap:
    global _MODEL
    if _MODEL is None:
        _MODEL = Clap.load()
    return _MODEL


def reset() -> None:
    global _MODEL
    _MODEL = None
    _verified.cache_clear()


class ClapBackend:
    """``models.TextAudioBackend`` over the numpy model (embeddings per clip: mean of its windows, normalised)."""

    name = Clap.name
    licence = Clap.licence

    def __init__(self, model: Clap | None = None):
        self.model = model or get_model()

    def embed_text(self, texts: list[str]) -> np.ndarray:
        return self.model.embed_text(texts)

    def window_embeddings(self, clip: Clip, spans=None) -> tuple[np.ndarray, list[tuple[float, float]]]:
        """Per-window embeddings of a clip (cached on the clip) and their spans in seconds."""
        spans = spans or window_spans(clip.duration)
        key = ("clap", tuple((round(a, 3), round(b, 3)) for a, b in spans))
        if key not in clip.cache:
            x = clip.at(RATE)
            arrays = [x[int(a * RATE):int(b * RATE)] for a, b in spans]
            clip.cache[key] = self.model.embed_arrays(arrays)
        return clip.cache[key], spans

    def embed_clip(self, clip: Clip) -> np.ndarray:
        w, _ = self.window_embeddings(clip)
        m = w.mean(axis=0)
        return m / max(np.linalg.norm(m), 1e-12)

    def embed_audio(self, clips: list[Clip]) -> np.ndarray:
        return np.vstack([self.embed_clip(c) for c in clips])


def get_backend() -> ClapBackend:
    return ClapBackend()


models.register_backend("clap", get_backend)


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Write manifest.json for an installed CLAP folder.")
    ap.add_argument("op", choices=["manifest"])
    ap.add_argument("dir")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    write_manifest(a.dir)
    log.info("manifest written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
