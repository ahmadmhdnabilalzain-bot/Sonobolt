"""Local stem separation, no services: drums, vocals, melody (the mix minus both) and bass.

``separate(mix_path, out_dir, settings=None) -> dict``; everything tunable is in ``SETTINGS``.

* Default recipe ``cascade`` (9 Nov 2026, from docs/STEM-MODELS-RESEARCH.md on PR #204): vocals SYH Mel-Band
  Roformer Big v1 on the mix; drums BS-Roformer 4-stem (ep_17) on the mix minus those vocals; bass Mega53 on the mix.
  No model has a non-commercial licence; what each weights file's licence actually says is in third_party/. No
  averaging, genre routing, band mixing or post-models: the research measured each, and the judge marked them down or
  they gained nothing.
* ``recipe="sonobolt"`` (opt-in, not the default): the Sonobolt audio splitter, ``stems_sonobolt.py``: drums,
  a real ``bass`` stem, vocals; ``other`` is the melody and ``melody`` the old drums-and-vocals residual.
* ``recipe="launch"`` keeps the 4 Nov recipe for comparison: drums BS-Roformer 4-stem, vocals Mega53 blended with
  BS-Roformer 4-stem, bass Mega53.
* Weights come from pinned URLs, checked by SHA-256 and loaded with ``weights_only=True``.
* Clean-up moves energy between stems and never changes their sum: long stable partials that the melody also
  holds leave the drums (``tonal_cut``), and the run-up to each drum attack above 3 kHz leaves the drums
  (``deecho``). Melody is computed last as ``mix - drums - vocals``.

Measured with ``tools/qa/stembench`` and ``ears.stemcheck``; see docs/PROGRESS.md. Nobody has listened. The
weights' licence risk (MUSDB18-HQ training data, undisclosed Mega53 data) is the owner's: see
third_party/bs-roformer/NOTICE.md and third_party/syh-melband-big-v1/NOTICE.md. Bass is weak on songs with little
bass. Runs on the GPU when torch sees one (speed not measured: the test is deferred), else on the CPU at
CPU_MINUTES_PER_AUDIO_MINUTE.
"""
from __future__ import annotations

import os
import time
import urllib.request
from pathlib import Path
from typing import Callable

import numpy as np
import soundfile as sf
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.signal import butter, find_peaks, istft, sosfiltfilt, stft

from . import SAMPLE_RATE, ModelError
from .audio_io import load
from .filehash import sha256_file

RELEASE = "https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/"
SYH = "https://huggingface.co/SYH99999/MelBandRoformerBigSYHFTV1Fast/resolve/96f4ae8e3f690e51ef26b3bef84531c944f5341b/"
# Mega53's two hashes match GitHub's release digests. GitHub has no digest for the v1.0.12 files (API: null), so
# bsr4's two are what we downloaded on 4 Nov 2026 (a stranger's issue 254 upstream quotes the same ckpt hash).
MODELS = {
    "bsr4": {"heads": ("drums", "vocals"), "chunk": 485100,
             "ckpt": (RELEASE + "v1.0.12/model_bs_roformer_ep_17_sdr_9.6568.ckpt",
                      "3e9daecd70aaed5b5a0d1f861cc4d77eaa45afb3fc6301b1cf32c1be0f5868fb"),
             "yaml": (RELEASE + "v1.0.12/config_bs_roformer_384_8_2_485100.yaml",
                      "d8afb980318d0c08b9c2e24a7adc00d4f3150320c127a7e4de861800d1321939")},
    "mega": {"heads": ("vocal", "bass"), "chunk": 441000,
             "ckpt": (RELEASE + "v1.0.21/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt",
                      "c62820893bbf86d4e734f966bd142d9157cfc8bb8e79e9d8f9ea553f3ff3519f"),
             "yaml": (RELEASE + "v1.0.21/mvsep_mega_model_bs_roformer_53_stems.yaml",
                      "7e198062a251587088adb91215a4f44ab59e67bd62fcc805cf54d6e7dfc51103")},
    # The checkpoint's hash is Hugging Face's LFS oid. The config's is what we downloaded on 9 Nov 2026 from the same
    # pinned commit.
    "syh": {"arch": "mel", "heads": ("vocals",), "chunk": 485100,
            "ckpt": (SYH + "MelBandRoformerBigSYHFTV1.ckpt",
                     "e2327e3e81f19e67c307f8c830c54267c09ecb0e9c6ad2b40a80c310899c955f"),
            "yaml": (SYH + "config.yaml", "2e62059b2cca71f6ef6f71a8202e979acc8008593c1fc75035663d1c750a4b7b")},
}
# Model passes in order, each (model, the estimate taken out of the mix before it runs, or None); then the head that
# makes each stem. Vocals from several heads are their weighted sum.
RECIPES = {
    "cascade": {"passes": (("syh", None), ("bsr4", "syh.vocals"), ("mega", None)),
                "vocals": {"syh.vocals": 1.0}, "drums": "bsr4.drums", "bass": "mega.bass"},
    "launch": {"passes": (("bsr4", None), ("mega", None)),
               "vocals": {"mega.vocal": 0.75, "bsr4.vocals": 0.25}, "drums": "bsr4.drums", "bass": "mega.bass"},
}
SETTINGS = {
    "weights_dir": None,        # default DJAI_STEM_WEIGHTS, or ~/.cache/djai/stem_weights
    "threads": None,            # None: torch's own default, which follows OMP_NUM_THREADS
    "device": None,             # None: DJAI_STEM_DEVICE, else the GPU when torch sees one, else the CPU
    "batch": None,              # chunks at once. None: 1 on a CPU, GPU_BATCH on a GPU
    "overlap": 2.0,
    "tta": ((0, False, False),),   # (grid shift in samples, polarity flip, stereo swap), averaged. One run: a
    # second doubled the time for +0.1-0.2 dB SDR and no judge gain on the tuning songs
    "recipe": "cascade",        # a key of RECIPES; "launch" is the 4 Nov recipe, kept for comparison
    "tonal": {"beta": 2.0, "lo_hz": 250.0, "hi_hz": 2000.0, "frames": 31},   # None turns it off
    "deecho": {"hz": 3000.0, "pre_ms": 30.0, "atten_db": 12.0},              # None turns it off
    "bass": True,
    "band_rules": None,         # None: the recipe's default (cascade: off; sonobolt: "static"). Or "off" | "static" | "adaptive" | a list of rule ids; stems_bands.py, docs/stems/BANDPASS-STUDY.md
    "sonobolt_ckpt": None,      # recipe "sonobolt" only: the splitter checkpoint (else DJAI_SONOBOLT_CKPT, else weights_dir)
}

DOWNLOAD_TIMEOUT_S = 120.0      # no bytes for this long is a stalled download
GPU_BATCH = 4                   # not measured; a batch that does not fit is halved (split_on_oom)
# The launch recipe took 20 (song 06, 3:54 in 4683 s). The cascade's extra pass makes it 1.5 times that: chunk medians
# on 10 clips, 9 Nov 2026 (tools/qa/stems_heldout.py), not yet timed end to end. DJAI_STEM_CPU_RATE after measuring
# another server.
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
    """Every pinned file, about 3.4 GB on the first call. ``python -m djai.lean.stems_local --fetch`` at setup;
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


def inference_limit_s(audio_s: float, runs: int = 1) -> float:
    """Hard limit on loading and running the models for one song, on any device: three times the CPU rate for each
    run, and never under ten minutes. So 90 minutes per audio minute by default. No GPU figure exists, so a GPU gets the
    same ceiling. ``separate`` checks it between batches; a chunk hung in native code never returns to that check, and
    the job stall guard (``DJAI_JOB_STALL_S``) restarts the process instead."""
    return max(LIMIT_FLOOR_S, audio_s * LIMIT_TIMES_RATE * _cpu_rate() * runs)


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
    """The pinned BS-Roformer as a batch function on the chosen device, holding only the heads this module uses
    (``heads``: these instead, by the config's names; the shared trunk is loaded and run once)."""
    spec, root = {**MODELS[name], **({"heads": tuple(heads)} if heads else {})}, _weights_dir(settings)
    ckpt, cfg = (fetch(*spec[k], root / file_name(name, spec[k][0])) for k in ("ckpt", "yaml"))
    try:
        import torch     # deferred: torch is optional and heavy, only loading a model needs it
        import yaml     # deferred: yaml is only needed to read the model config

        from .bs_roformer.bs_roformer import BSRoformer     # deferred: the model code imports torch
        from .bs_roformer.mel_band_roformer import MelBandRoformer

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
        arch = MelBandRoformer if spec.get("arch") == "mel" else BSRoformer
        model = arch(**{**conf["model"], "num_stems": len(spec["heads"])})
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


def augmented(model: Model, x: np.ndarray, chunk: int, overlap: float, heads: int, runs, tick=lambda f: None, batch: int = 1) -> np.ndarray:
    """Average of runs at shifted grids, flipped polarity and swapped channels, each undone again."""
    total = np.zeros((heads, 2, x.shape[1]), np.float32)
    for r, (shift, flip, swap) in enumerate(runs):
        y = x[::-1].copy() if swap else x
        y = -y if flip else y
        if shift:
            y = np.pad(y, ((0, 0), (shift, 0)), mode="reflect")
        s = overlap_add(model, y, chunk, overlap, heads, lambda f, r=r: tick((r + f) / len(runs)), batch)[..., shift:]
        s = -s if flip else s
        total += s[:, ::-1] if swap else s
    return total / len(runs)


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


# --------------------------------------------------------------------------- the one function
def separate(mix_path, out_dir, settings: dict | None = None, *, model_loader=load_model, log=lambda m: None,
             progress=lambda f: None) -> dict:
    """Write drums, vocals, melody (and bass) as float WAVs in ``out_dir``. drums + vocals + melody == mix
    to float32 rounding, every stem exactly the mix's length, so sample alignment is the mix's own.
    Returns the paths, the rate, the seconds of audio and the wall time."""
    cfg = {**SETTINGS, **(settings or {})}
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    mix = load(mix_path, SAMPLE_RATE)       # the one step a bad file can fail: past it, a failure is ours
    try:
        return _separate(mix, out, cfg, started, model_loader, log, progress)
    except ModelError:
        raise
    except Exception as exc:
        raise ModelError(f"separation failed after the song was read ({type(exc).__name__}: {exc})") from exc


def _separate(mix: np.ndarray, out: Path, cfg: dict, started: float, model_loader, log, progress) -> dict:
    if cfg["recipe"] == "sonobolt":     # opt-in 3-stem model; the default stays "cascade" until it passes its gates
        from . import stems_sonobolt      # deferred: imports this module
        return stems_sonobolt.separate_to_stems_local(mix, out, cfg, started, model_loader, log, progress)
    recipe = RECIPES[cfg["recipe"]]
    wanted = {*recipe["vocals"], recipe["drums"], *([recipe["bass"]] if cfg["bass"] else [])}
    wanted |= {src for _, src in recipe["passes"] if src}
    passes = [(n, src) for n, src in recipe["passes"] if any(k.split(".")[0] == n for k in wanted)]
    done, est = 0, {}
    limit = inference_limit_s(len(mix) / SAMPLE_RATE, len(cfg["tta"]))

    def tick(f: float, d: int) -> None:
        if time.perf_counter() - started > limit:
            raise ModelError(f"inference passed its limit of {limit:.0f} s for {len(mix) / SAMPLE_RATE:.0f} s of audio")
        progress(0.9 * (d + f) / len(passes))
    for name, src in passes:
        spec = MODELS[name]
        model = model_loader(name, cfg)
        log(f"{name}{' on the mix minus ' + src if src else ''}: {len(cfg['tta'])} run(s) on "
            f"{getattr(model, 'device', 'a test model')}")
        x = (mix - est[src] if src else mix).T
        y = augmented(model, x, spec["chunk"], cfg["overlap"], len(spec["heads"]), cfg["tta"],
                      lambda f, d=done: tick(f, d), getattr(model, "batch", 1))
        est.update({f"{name}.{h}": y[j].T for j, h in enumerate(spec["heads"])})
        del model
        done += 1
        progress(0.9 * done / len(passes))
    drums = est[recipe["drums"]]
    vocals = sum(w * est[k] for k, w in recipe["vocals"].items())
    if cfg["tonal"]:
        drums = tonal_cut(drums, mix - drums - vocals, SAMPLE_RATE, **cfg["tonal"])
    if cfg["deecho"]:
        drums = deecho(drums, SAMPLE_RATE, **cfg["deecho"])
    stems = {"drums": drums, "vocals": vocals, "melody": mix - drums - vocals}
    if cfg["bass"]:
        stems["bass"] = est[recipe["bass"]]
        if cfg.get("band_rules", "off") not in (None, False, "off"):
            # 4-stem layout: other = mix - drums - bass - vocals; the legacy melody file stays other + bass
            from . import stems_sonobolt      # deferred: imports this module
            four = stems_sonobolt.apply_band_rules(
                {"drums": drums, "bass": stems["bass"], "vocals": vocals, "melody": mix - drums - stems["bass"] - vocals}, cfg)
            stems = {"drums": four["drums"], "vocals": four["vocals"], "bass": four["bass"], "other": four["melody"],
                     "melody": four["melody"] + four["bass"]}
    paths = {}
    for k, v in stems.items():
        tmp, paths[k] = out / f".{k}.tmp.wav", out / f"{k}.wav"
        sf.write(str(tmp), v.astype(np.float32), SAMPLE_RATE, subtype="FLOAT")
        os.replace(tmp, paths[k])
    progress(1.0)
    return {**paths, "rate": SAMPLE_RATE, "seconds": len(mix) / SAMPLE_RATE, "wall_s": time.perf_counter() - started}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(prog="python -m djai.lean.stems_local", description=__doc__.split("\n")[0])
    ap.add_argument("mix", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--fetch", action="store_true", help="download and verify the pinned weights, then exit")
    a = ap.parse_args()
    if a.fetch:
        for f in fetch_all():
            print(f)
    elif a.mix and a.out:
        print(separate(a.mix, a.out, log=print))
    else:
        ap.error("give MIX OUT, or --fetch")
