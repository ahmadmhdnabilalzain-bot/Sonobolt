"""The model side of our stem splitter (``splitter_service``, ``splitter.mega``): the pinned Mega53 weights, loading,
chunked inference and the two drum clean-ups. Everything tunable is in ``SETTINGS``.

* Weights come from pinned URLs, checked by SHA-256 and loaded with ``weights_only=True``. What their licence says is in
  third_party/bs-roformer/NOTICE.md; that risk is the owner's.
* The clean-ups move energy and never add any: long stable partials that the melody also holds leave the drums
  (``tonal_cut``), and the run-up to each drum attack above 3 kHz leaves the drums (``deecho``).

``python -m djai.lean.stems_local --fetch`` downloads the weights. Nobody has listened. Runs on the GPU when torch sees
one, else on the CPU.
"""
from __future__ import annotations

import os
import urllib.request
from pathlib import Path
from typing import Callable

import numpy as np
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.signal import butter, find_peaks, istft, sosfiltfilt, stft

from . import ModelError
from .filehash import sha256_file

RELEASE = "https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/"
# Both hashes match GitHub's release digests. The release's own file name carries the model's upstream name.
MODELS = {
    "mega": {"heads": ("vocal", "bass"), "chunk": 441000,
             "ckpt": (RELEASE + "v1.0.21/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt",
                      "c62820893bbf86d4e734f966bd142d9157cfc8bb8e79e9d8f9ea553f3ff3519f"),
             "yaml": (RELEASE + "v1.0.21/mvsep_mega_model_bs_roformer_53_stems.yaml",
                      "7e198062a251587088adb91215a4f44ab59e67bd62fcc805cf54d6e7dfc51103")},
}
SETTINGS = {
    "weights_dir": None,        # default DJAI_STEM_WEIGHTS, or ~/.cache/djai/stem_weights
    "threads": None,            # None: torch's own default, which follows OMP_NUM_THREADS
    "device": None,             # None: DJAI_STEM_DEVICE, else the GPU when torch sees one, else the CPU
    "batch": None,              # chunks at once. None: 1 on a CPU, GPU_BATCH on a GPU
    "tonal": {"beta": 2.0, "lo_hz": 250.0, "hi_hz": 2000.0, "frames": 31},   # None turns it off
    "deecho": {"hz": 3000.0, "pre_ms": 30.0, "atten_db": 12.0},              # None turns it off
}

DOWNLOAD_TIMEOUT_S = 120.0      # no bytes for this long is a stalled download
GPU_BATCH = 4                   # not measured; a batch that does not fit is halved (split_on_oom)
# The server's time estimate on a CPU. 30 was estimated for the three-model recipe this splitter replaced; Mega53 alone
# has not been timed on a CPU, so it is kept as a ceiling. DJAI_STEM_CPU_RATE after measuring a server.
CPU_MINUTES_PER_AUDIO_MINUTE = 30.0
LIMIT_TIMES_RATE, LIMIT_FLOOR_S = 3.0, 600.0    # the hard limit on one song: see inference_limit_s

Model = Callable[[np.ndarray], np.ndarray]     # chunks (batch, 2, frames) -> stems (batch, heads, 2, frames)


# --------------------------------------------------------------------------- weights
def fetch(url: str, sha256: str, dest: Path) -> Path:
    """``dest`` holding exactly the pinned bytes, downloaded if absent. A stall or a wrong hash is an error and leaves
    nothing."""
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        try:
            with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_S) as r, open(part, "wb") as f:
                while block := r.read(1 << 22):
                    f.write(block)
        except OSError as exc:      # URLError and TimeoutError are OSErrors
            part.unlink(missing_ok=True)
            raise ModelError(f"{dest.name}: download failed or stalled for {DOWNLOAD_TIMEOUT_S:g} s ({exc})") from exc
        os.replace(part, dest)
    if sha256_file(dest) != sha256:
        dest.unlink()
        raise ModelError(f"{dest.name}: SHA-256 is not the pinned value; file removed")
    return dest


def _weights_dir(settings: dict) -> Path:
    d = settings["weights_dir"] or os.environ.get("DJAI_STEM_WEIGHTS")
    return Path(d) if d else Path.home() / ".cache" / "djai" / "stem_weights"


def fetch_all(settings: dict | None = None) -> list[Path]:
    """Every pinned file, about 1.4 GB on the first call. ``python -m djai.lean.stems_local --fetch`` at setup;
    otherwise the first job pays for it."""
    root = _weights_dir({**SETTINGS, **(settings or {})})
    return [fetch(*spec[k], root / file_name(name, spec[k][0])) for name, spec in MODELS.items() for k in ("ckpt", "yaml")]


def file_name(model: str, url: str) -> str:
    """The URL's own name for a release asset; prefixed by the model elsewhere, where every repo has a config.yaml."""
    base = url.rsplit("/", 1)[1]
    return base if url.startswith(RELEASE) else f"{model}-{base}"


def pick_device(settings: dict | None = None) -> str:
    """``settings["device"]``, else ``DJAI_STEM_DEVICE``, else the GPU when torch sees one, else the CPU."""
    import torch     # deferred: torch is optional and heavy, only stem separation needs it
    wanted = (settings or {}).get("device") or os.environ.get("DJAI_STEM_DEVICE", "").strip()
    return wanted or ("cuda" if torch.cuda.is_available() else "cpu")


def seconds_needed(audio_s: float, settings: dict | None = None) -> float | None:
    """Wall time to separate this much audio on this server; None on a GPU, where nothing has been measured."""
    if pick_device(settings) != "cpu":
        return None
    return audio_s * _cpu_rate()


def _cpu_rate() -> float:
    return float(os.environ.get("DJAI_STEM_CPU_RATE") or CPU_MINUTES_PER_AUDIO_MINUTE)


def inference_limit_s(audio_s: float) -> float:
    """Hard limit on running the model for one song, on any device: three times the CPU rate, and never under ten
    minutes. So 90 minutes per audio minute by default. No GPU figure exists, so a GPU gets the same ceiling.
    ``splitter.mega`` checks it between batches; a chunk hung in native code never returns to that check, and the job
    stall guard (``DJAI_JOB_STALL_S``) restarts the process instead."""
    return max(LIMIT_FLOOR_S, audio_s * LIMIT_TIMES_RATE * _cpu_rate())


def split_on_oom(fn: Model, chunks: np.ndarray, oom=(), clear=lambda: None) -> np.ndarray:
    """``fn(chunks)``; when the GPU runs out of memory, half the batch at a time. One chunk too many is an error."""
    try:
        return fn(chunks)
    except oom as exc:
        clear()
        if len(chunks) == 1:
            raise ModelError(f"one chunk does not fit this GPU ({exc})") from exc
    half = len(chunks) // 2
    return np.concatenate([split_on_oom(fn, chunks[:half], oom, clear), split_on_oom(fn, chunks[half:], oom, clear)])


def load_model(name: str, settings: dict, heads: tuple | None = None) -> Model:
    """The pinned BS-Roformer (Mega53) as a batch function on the chosen device, holding only some mask heads
    (``heads``: these instead of the spec's, by the config's names; the shared trunk is loaded and run once)."""
    spec, root = {**MODELS[name], **({"heads": tuple(heads)} if heads else {})}, _weights_dir(settings)
    ckpt, cfg = (fetch(*spec[k], root / file_name(name, spec[k][0])) for k in ("ckpt", "yaml"))
    try:
        import torch     # deferred: torch is optional and heavy, only loading a model needs it
        import yaml     # deferred: yaml is only needed to read the model config

        from .bs_roformer.bs_roformer import BSRoformer     # deferred: the model code imports torch

        class Loader(yaml.SafeLoader):
            pass
        Loader.add_constructor("tag:yaml.org,2002:python/tuple", lambda ld, n: tuple(ld.construct_sequence(n)))
        conf = yaml.load(cfg.read_text(encoding="utf-8"), Loader=Loader)     # noqa: S506 -- SafeLoader subclass
        target = conf["training"].get("target_instrument")      # a one-target model holds only that head
        names = [target] if target else list(conf["training"]["instruments"])
        keep = {f"mask_estimators.{names.index(h)}.": f"mask_estimators.{j}." for j, h in enumerate(spec["heads"])}
        state = {}
        for k, v in torch.load(ckpt, map_location="cpu", weights_only=True, mmap=True).items():
            if k.startswith("mask_estimators."):
                prefix = ".".join(k.split(".")[:2]) + "."
                if prefix in keep:
                    state[keep[prefix] + k[len(prefix):]] = v
            else:
                state[k] = v
        if settings["threads"]:
            torch.set_num_threads(settings["threads"])
        device = pick_device(settings)
        model = BSRoformer(**{**conf["model"], "num_stems": len(spec["heads"])})
        model.load_state_dict(state, strict=True, assign=True)
        model.float().eval().to(device)
    except Exception as exc:
        raise ModelError(f"{name}: would not load ({type(exc).__name__}: {exc})") from exc

    def forward(chunks: np.ndarray) -> np.ndarray:
        with torch.inference_mode():
            y = model(torch.from_numpy(chunks).to(device)).cpu().numpy()
        return y[:, None] if y.ndim == 3 else y         # one head comes back without its axis

    def run(chunks: np.ndarray) -> np.ndarray:
        return split_on_oom(forward, chunks, torch.cuda.OutOfMemoryError, torch.cuda.empty_cache)
    run.batch = settings["batch"] or (1 if device == "cpu" else GPU_BATCH)
    run.device = device
    return run


# --------------------------------------------------------------------------- inference
def overlap_add(model: Model, x: np.ndarray, chunk: int, overlap: float, heads: int, tick=lambda f: None, batch: int = 1) -> np.ndarray:
    """Chunked inference on (2, frames): reflect-padded ends, linear cross-fades (as ZFTurbo's ``demix``).
    ``tick(fraction)`` after each batch: a song takes long enough on a CPU that a silent run looks stalled."""
    n, step, fade = x.shape[1], int(chunk / overlap), chunk // 10
    border = chunk - step
    pad = border if n > 2 * border else 0
    if pad:
        x = np.pad(x, ((0, 0), (pad, pad)), mode="reflect")
    total = x.shape[1]
    out = np.zeros((heads, 2, total), np.float32)
    weight = np.zeros(total, np.float32)
    window = np.ones(chunk, np.float32)
    window[:fade] = np.linspace(0, 1, fade)
    window[-fade:] = np.linspace(1, 0, fade)
    starts = range(0, total, step)
    for b in range(0, len(starts), batch):
        group, parts = starts[b:b + batch], []
        for i in group:
            part = x[:, i:i + chunk]
            m = part.shape[1]
            parts.append(np.pad(part, ((0, 0), (0, chunk - m)), mode="reflect" if m > chunk // 2 + 1 else "constant")
                         if m < chunk else part)
        for i, y in zip(group, model(np.stack(parts))):
            m = min(chunk, total - i)
            w = window.copy()
            if i == 0:
                w[:fade] = 1
            if i + step >= total:
                w[-fade:] = 1
            out[..., i:i + m] += y[..., :m] * w[:m]
            weight[i:i + m] += w[:m]
        tick(min(1.0, (group[-1] + step) / total))
    out /= weight
    return out[..., pad:total - pad] if pad else out


# --------------------------------------------------------------------------- clean-up: moves energy, keeps the sum
def _stft(x: np.ndarray, nf: int = 4096):
    return np.stack([stft(x[:, c], nperseg=nf, noverlap=nf - nf // 4, boundary="zeros")[2] for c in range(2)])


def _istft(z, n: int, nf: int = 4096) -> np.ndarray:
    y = np.stack([istft(z[c], nperseg=nf, noverlap=nf - nf // 4, boundary=True)[1] for c in range(2)], 1)
    return np.pad(y, ((0, max(0, n - len(y))), (0, 0)))[:n].astype(np.float32)


def tonal_cut(drums: np.ndarray, melody: np.ndarray, rate: int, beta=2.0, lo_hz=250.0, hi_hz=2000.0, frames=31,
              window_s=30.0) -> np.ndarray:
    """Drums without partials stable for ``frames`` hops and also present in the melody estimate. The melody
    condition spares tuned drums, which have no twin there; 250-2000 Hz keeps kick bodies and cymbals out.

    Spectra exist for one ``window_s`` window at a time. Windows start on the STFT grid and overlap by all a kept
    sample can see (its frames, their ``frames`` median, those frames' width), so a window's result equals the
    whole song's to rounding and needs no cross-fade."""
    hop = 1024
    margin = (4 + frames // 2 + 1) * hop
    step = max(1, int(window_s * rate) // hop) * hop
    out = np.empty_like(drums, dtype=np.float32)
    for i in range(0, len(drums), step):
        a, b = max(0, i - margin), min(len(drums), i + step + margin)
        out[i:i + step] = _tonal_window(drums[a:b], melody[a:b], rate, beta, lo_hz, hi_hz, frames)[i - a:i - a + step]
    return out


def _tonal_window(drums: np.ndarray, melody: np.ndarray, rate: int, beta, lo_hz, hi_hz, frames) -> np.ndarray:
    z = _stft(drums)
    a = np.sqrt((np.abs(z) ** 2).sum(0))
    h = median_filter(a, size=(1, frames), mode="nearest")
    p = median_filter(a, size=(9, 1), mode="nearest")
    tonal = h ** 2 / (h ** 2 + (beta * p) ** 2 + 1e-20)
    tonal *= np.clip(np.sqrt((np.abs(_stft(melody)) ** 2).sum(0)) / (a + 1e-12), 0, 1)
    fr = np.fft.rfftfreq(4096, 1 / rate)
    tonal[(fr < lo_hz) | (fr > hi_hz)] = 0
    return _istft((1 - tonal)[None] * z, len(drums))


def attacks(mono: np.ndarray, rate: int, rel=0.05, gap_s=0.06) -> np.ndarray:
    """Attack positions: peaks in the rise of a 5 ms energy envelope (1 ms hop)."""
    hop, w = rate // 1000, rate // 200
    if len(mono) < 4 * w:
        return np.zeros(0, int)
    c = np.concatenate(([0.0], np.cumsum(np.square(mono, dtype=np.float64))))
    i = np.arange(0, len(mono) - w, hop)
    e = (c[i + w] - c[i]) / w
    rise = np.maximum(e[5:] - e[:-5], 0.0)
    ref = np.percentile(rise, 99.8)
    return i[find_peaks(rise, height=rel * ref, distance=int(gap_s * 1000))[0]] + w if ref > 1e-10 else np.zeros(0, int)


def deecho(drums: np.ndarray, rate: int, hz=3000.0, pre_ms=30.0, atten_db=12.0, margin_ms=2.0) -> np.ndarray:
    """Above ``hz``, duck the run-up to each attack back to the level before it, by at most ``atten_db``. Only
    time before an attack changes, so decays stay whole."""
    high = sosfiltfilt(butter(2, hz, "hp", fs=rate, output="sos"), drums, axis=0).astype(np.float32)
    env = np.sqrt(np.maximum(uniform_filter1d((high ** 2).mean(1), int(0.003 * rate)), 0.0))
    gain = np.ones(len(drums), np.float32)
    a, m, floor = int(pre_ms * rate / 1000), int(margin_ms * rate / 1000), 10 ** (-atten_db / 20)
    for t in attacks(high.mean(1), rate):
        if t - 2 * a >= 0:
            base = env[t - 2 * a:t - a].mean() + 1e-12
            gain[t - a:t - m] = np.minimum(gain[t - a:t - m], np.clip(base / (env[t - a:t - m] + 1e-12), floor, 1.0))
    return drums - high + high * uniform_filter1d(gain, int(0.002 * rate), mode="nearest")[:, None]


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(prog="python -m djai.lean.stems_local", description=__doc__.split("\n")[0])
    ap.add_argument("--fetch", action="store_true", required=True, help="download and verify the pinned weights")
    ap.parse_args()
    for f in fetch_all():
        print(f)
