"""Sonobolt audio splitter: a 3-stem model (rhythm, vocals, melody) cut from Mega53's trunk.

Design: docs/stems/OWN-3STEM-MODEL.md (branch claude/own3stem-design-20261203). Owner decisions, 3 Dec 2026: three
stems; rhythm = kick, snare, hi-hat, percussion AND the bass (bass guitar, 808); vocals; melody = mix - rhythm - vocals.
The licence question is the owner's (DJAI-332).

* ``SonoboltSplitter``: a BS-RoFormer (``bs_roformer/``) with Mega53's trunk and exactly two output heads, ``rhythm``
  and ``vocals``. Melody is the residual, so the three stems sum to the mix to float rounding. ``rhythm_parts > 1``
  builds the rhythm head as the sum of that many mask estimators (a mask sum is a linear mix of two estimates), so the
  head can start as drums + bass; it is still ONE output.
* ``surgery(mega53_ckpt, out)``: keeps the trunk, copies Mega53's ``drums`` (and optionally ``bass``) mask estimators
  into ``rhythm`` and its ``vocal`` estimator into ``vocals``, drops the other heads (about 95 % of the file), writes a
  checkpoint with a metadata block. Nothing is trained: the result is Mega53's own drums/vocal answers re-pointed, the
  state design step S1 checks. Real key names come from the vendored code (``mask_estimators.<i>.`` is the only
  per-head prefix) and the release config's instrument list; ``map_keys`` is tested on synthetic state dicts with that
  naming because the 1.37 GB file cannot be downloaded in CI.
* ``separate(path_or_array)``: chunked inference through ``stems_local``'s own ``augmented``/``overlap_add``,
  ``split_on_oom`` and time limit, float32 WAVs. ``legacy_layout`` maps the three stems to the drums/bass/other/vocals
  layout the web app and mixing engine read today.

What the app loses without a separate bass stem (grep, 3 Dec 2026): ``analyze.STEMS`` and ``analyze.py:245`` (harmonic =
vocals + other + bass), ``energy.py:235`` (``bass_rel_db``), ``mix/deck.py`` ``exit_stems_of`` / ``entry_bass_of``
(both return None without a ``bass`` stem), ``mix/render.py`` ``_stems_out`` (drums + bass leave together) and
``_bass_held`` (holds the incoming bass down; with a silent bass it is a no-op), ``chooser.py`` ``_kick_db`` (needs
``entry_bass``) and ``_stems_drop_db`` / ``_hold_of``. With ``bass_mode="empty"`` (the default is the approximate ``"lowpass"``) the drums stem carries the bass, so
"drums out" also removes the bass (as it did), but "bass held back under the incoming song" cannot happen and the
kick-vs-bass checks have nothing to read. ``"lowpass"`` restores a bass stem at about 150 Hz; it moves kick body and
808 sub into ``bass`` and leaves a bass guitar's upper harmonics in ``drums``, so it is approximate.

Checkpoint format (torch ``weights_only=True`` loadable): ``{"format": "sonobolt-splitter-1", "meta": {...},
"state_dict": {...}}``. ``meta`` holds name, version, parent, stage, heads, rhythm_parts, rhythm_sources, chunk, rate and
the full ``model`` kwargs (tuples stored as lists). Weights are stored fp16 by default (about 1/2 the size) and loaded as
float32. Implemented here; measured: nothing; listening accepted: no.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from . import SAMPLE_RATE, ModelError
from .audio_io import load as load_audio
from . import stems_local as L

RHYTHM_SOURCES = ("drums", "bass")     # owner: rhythm includes the bass (bass guitar / 808)
NAME = "Sonobolt audio splitter"
FORMAT = "sonobolt-splitter-1"
VERSION = "0.1.0"
PARENT = "Mega53 BS-RoFormer 53-stem v1.0.21 (MVSep / ZFTurbo, MIT)"
HEADS = ("rhythm", "vocals")
DEFAULT_CKPT_NAME = "sonobolt-audio-splitter.pt"
CHUNK = 441000      # Mega53's training chunk (10 s at 44.1 kHz)

# Mega53's 53 head names in the order of its config's ``training.instruments`` (tools/stemlab/models.json, read from
# mvsep_mega_model_bs_roformer_53_stems.yaml v1.0.21; ``target_instrument`` is null, so head i = this list's item i).
# The vocals head is called "vocal", not "vocals".
MEGA53_INSTRUMENTS = (
    "accordion", "acoustic-guitar", "back-vocal", "banjo", "bass", "bassoon", "bells", "bowed_strings", "brass",
    "cello", "clarinet", "congas", "digital-piano", "dobro", "double-bass", "drums", "electric-guitar", "flute",
    "french-horn", "glockenspiel", "guitar", "harmonica", "harp", "harpsichord", "hh", "keys", "kick", "lead-vocal",
    "mandolin", "marimba", "oboe", "organ", "percussion", "piano", "saxophone", "sitar", "snare", "strings", "synth",
    "tambourine", "timpani", "toms", "triangle", "trombone", "trumpet", "tuba", "ukulele", "viola", "violin", "vocal",
    "wind", "wind-chimes", "woodwind")
assert len(MEGA53_INSTRUMENTS) == 53


def _default_bands() -> tuple:
    from .bs_roformer.bs_roformer import DEFAULT_FREQS_PER_BANDS      # deferred: the model code imports torch
    return tuple(DEFAULT_FREQS_PER_BANDS)


def mega53_model_config() -> dict:
    """Mega53's trunk, from the design doc's reading of its yaml [R]: dim 256, depth 12, one time + one frequency
    transformer per depth, 62 bands (the library default), 8 heads x 64, n_fft 2048 / hop 512, stereo, mask estimator
    depth 2 / expansion 2. ``model_config_from_yaml`` overrides this with the real file when it is at hand."""
    return dict(dim=256, depth=12, stereo=True, time_transformer_depth=1, freq_transformer_depth=1,
                freqs_per_bands=_default_bands(), dim_head=64, heads=8, flash_attn=True, stft_n_fft=2048,
                stft_hop_length=512, stft_win_length=2048, mask_estimator_depth=2, mlp_expansion_factor=2)


def model_config_from_yaml(path) -> dict:
    """The ``model:`` section of a release yaml, without its ``num_stems`` (ours is set by ``rhythm_parts``)."""
    import yaml      # deferred: only needed to read a config

    class Loader(yaml.SafeLoader):
        pass
    Loader.add_constructor("tag:yaml.org,2002:python/tuple", lambda ld, n: tuple(ld.construct_sequence(n)))
    conf = yaml.load(Path(path).read_text(encoding="utf-8"), Loader=Loader)     # noqa: S506 -- SafeLoader subclass
    cfg = dict(conf["model"])
    cfg.pop("num_stems", None)
    return cfg


def _tupled(cfg: dict) -> dict:
    cfg = dict(cfg)
    for k in ("freqs_per_bands", "multi_stft_resolutions_window_sizes"):
        if cfg.get(k) is not None:
            cfg[k] = tuple(int(v) for v in cfg[k])
    return cfg


def _listed(cfg: dict) -> dict:
    return {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()}


# --------------------------------------------------------------------------- model
def build(model_cfg: dict, rhythm_parts: int = 1):
    """A ``SonoboltSplitter`` (random weights) from BSRoformer kwargs. Deferred class creation keeps torch optional."""
    return _splitter_class()(rhythm_parts=rhythm_parts, **_tupled(model_cfg))


_CLASS = None


def _splitter_class():
    global _CLASS
    if _CLASS is None:
        import torch      # deferred: torch is optional and heavy

        from .bs_roformer.bs_roformer import BSRoformer

        class SonoboltSplitter(BSRoformer):
            """BS-RoFormer trunk + ``rhythm_parts`` mask estimators summed into ``rhythm`` + one ``vocals`` estimator.
            ``forward(audio (b, 2, t)) -> (b, 2, 2, t)`` = (batch, [rhythm, vocals], channel, time). Melody is not an
            output: it is ``mix - rhythm - vocals``. State-dict keys are BSRoformer's own (``mask_estimators.0 ..
            rhythm_parts-1`` are rhythm, ``mask_estimators.<rhythm_parts>`` is vocals)."""

            def __init__(self, *, rhythm_parts: int = 1, **kw):
                kw.pop("num_stems", None)
                if rhythm_parts < 1:
                    raise ValueError("rhythm_parts must be at least 1")
                super().__init__(num_stems=rhythm_parts + 1, **kw)
                self.rhythm_parts = rhythm_parts

            def forward(self, raw_audio, target=None, **kw):     # noqa: D102
                parts = super().forward(raw_audio, **kw)          # (b, parts + 1, s, t)
                k = self.rhythm_parts
                return torch.stack([parts[:, :k].sum(dim=1), parts[:, k]], dim=1)

        _CLASS = SonoboltSplitter
    return _CLASS


# --------------------------------------------------------------------------- surgery
_HEAD = re.compile(r"^mask_estimators\.(\d+)\.(.*)$")
_WRAPPERS = ("module.", "model.")


def _unwrap(obj) -> dict:
    """A bare state dict from what ``torch.load`` returned: MSST files are bare, trainer files nest it."""
    if isinstance(obj, dict):
        for k in ("state_dict", "model_state_dict", "model"):
            if isinstance(obj.get(k), dict) and any(hasattr(v, "shape") for v in obj[k].values()):
                obj = obj[k]
                break
    if not isinstance(obj, dict) or not obj:
        raise ModelError("checkpoint holds no state dict")
    keys = list(obj)
    for p in _WRAPPERS:      # DataParallel / Lightning prefixes, only when every key has it
        if all(k.startswith(p) for k in keys):
            return {k[len(p):]: v for k, v in obj.items()}
    return obj


def map_keys(keys, rhythm_sources=RHYTHM_SOURCES, vocals_source="vocal", instruments=MEGA53_INSTRUMENTS) -> dict[str, str]:
    """``{new key: old key}`` for the splitter. Trunk keys keep their name; ``mask_estimators.<i>.*`` of each rhythm
    source becomes ``mask_estimators.0..n-1.*`` (in the order given) and the vocal source ``mask_estimators.<n>.*``;
    every other head is dropped. Raises ``ModelError`` for an unknown head name or a head with no keys."""
    names = list(instruments)
    wanted = [(s, names.index(s)) if s in names else None for s in (*rhythm_sources, vocals_source)]
    if None in wanted:
        bad = [s for s in (*rhythm_sources, vocals_source) if s not in names]
        raise ModelError(f"not a Mega53 head: {bad}")
    if not rhythm_sources or len(set(rhythm_sources)) != len(rhythm_sources) or vocals_source in rhythm_sources:
        raise ModelError("rhythm_sources must be distinct, non-empty and not include the vocals source")
    new_of = {idx: j for j, (_, idx) in enumerate(wanted)}
    out, found = {}, set()
    for k in keys:
        m = _HEAD.match(k)
        if not m:
            out[k] = k
            continue
        i = int(m.group(1))
        if i >= len(names):
            raise ModelError(f"head {i} is outside the {len(names)} heads of the config ({k})")
        if i in new_of:
            out[f"mask_estimators.{new_of[i]}.{m.group(2)}"] = k
            found.add(i)
    missing = [s for s, idx in wanted if idx not in found]
    if missing:
        raise ModelError(f"checkpoint has no weights for heads {missing}")
    return out


def surgery_state(state: dict, rhythm_sources=RHYTHM_SOURCES, vocals_source="vocal", dtype: str = "float16") -> dict:
    """The splitter's state dict from a Mega53 one (tensors cast to ``dtype``, a copy per kept head)."""
    import torch      # deferred: torch is optional and heavy

    state = _unwrap(state)
    mapping = map_keys(state, rhythm_sources, vocals_source)
    dt = {"float16": torch.float16, "float32": torch.float32, "bfloat16": torch.bfloat16}[dtype]
    return {new: state[old].detach().clone().to(dt) if state[old].is_floating_point() else state[old].detach().clone()
            for new, old in mapping.items()}


def make_meta(model_cfg: dict, rhythm_sources=RHYTHM_SOURCES, vocals_source="vocal", dtype="float16",
              stage="S1: Mega53 trunk, heads re-pointed, untrained") -> dict:
    return {"name": NAME, "version": VERSION, "parent": PARENT, "stage": stage, "heads": list(HEADS),
            "rhythm_parts": len(rhythm_sources), "rhythm_sources": list(rhythm_sources),
            "vocals_source": vocals_source, "chunk": CHUNK, "rate": SAMPLE_RATE, "dtype": dtype,
            "model": _listed(model_cfg)}


def save(state: dict, meta: dict, out_path) -> Path:
    import torch      # deferred: torch is optional and heavy

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".part")
    torch.save({"format": FORMAT, "meta": meta, "state_dict": state}, tmp)
    os.replace(tmp, out)
    return out


def save_checkpoint(model, meta: dict, path) -> Path:
    """Write a trained ``SonoboltSplitter`` as a splitter checkpoint (``best.pt`` / ``last.pt``) that ``load_splitter``
    reads. ``meta`` is the surgery's (``read_meta``) with ``stage`` etc. updated; ``rhythm_parts`` must match the model.
    Weights are saved in ``meta["dtype"]`` (default float32 for a training checkpoint: pass ``dtype`` in meta)."""
    parts = getattr(model, "rhythm_parts", None)
    if parts is None or int(meta.get("rhythm_parts", parts)) != parts:
        raise ModelError("meta['rhythm_parts'] does not match the model")
    import torch      # deferred: torch is optional and heavy
    dt = {"float16": torch.float16, "float32": torch.float32, "bfloat16": torch.bfloat16}[meta.get("dtype", "float32")]
    meta = {**meta, "dtype": meta.get("dtype", "float32")}
    state = {k: v.detach().cpu().to(dt) if v.is_floating_point() else v.detach().cpu() for k, v in model.state_dict().items()}
    return save(state, {k: v for k, v in meta.items() if k not in ("bytes", "key_counts")}, path)


def surgery(mega53_ckpt_path, out_path, *, rhythm_sources=RHYTHM_SOURCES, vocals_source="vocal", dtype="float16",
            yaml_path=None, model_cfg=None, verify=True, stage="S1: Mega53 trunk, heads re-pointed, untrained") -> dict:
    """Cut the Mega53 checkpoint down to the splitter and write it to ``out_path``; returns the metadata.
    The default ``rhythm_sources=("drums", "bass")`` starts rhythm as drums + bass (3 estimators, 63.4 M parameters,
    about 127 MB at fp16); ``("drums",)`` is the single-head variant (51.1 M, about 102 MB). ``yaml_path`` reads the trunk from the
    release yaml, else the config in the design doc is used. With ``verify`` the file is loaded back strictly into a
    freshly built model before it is committed."""
    import torch      # deferred: torch is optional and heavy

    cfg = model_cfg or (model_config_from_yaml(yaml_path) if yaml_path else mega53_model_config())
    try:
        raw = torch.load(mega53_ckpt_path, map_location="cpu", weights_only=True, mmap=True)
    except Exception as exc:
        raise ModelError(f"{mega53_ckpt_path}: would not load ({type(exc).__name__}: {exc})") from exc
    n_source = len(_unwrap(raw))
    state = surgery_state(raw, rhythm_sources, vocals_source, dtype)
    del raw
    meta = make_meta(cfg, rhythm_sources, vocals_source, dtype, stage)
    if verify:
        build(cfg, len(rhythm_sources)).load_state_dict({k: v.float() if v.is_floating_point() else v
                                                         for k, v in state.items()}, strict=True)
    save(state, meta, out_path)
    meta["bytes"] = Path(out_path).stat().st_size
    meta["key_counts"] = {"kept": len(state), "trunk": sum(not k.startswith("mask_estimators.") for k in state),
                          "head_keys": sum(k.startswith("mask_estimators.") for k in state),
                          "source_keys": n_source, "dropped": n_source - len(state)}
    return meta


# --------------------------------------------------------------------------- loading
def read_meta(path) -> dict:
    """The metadata block of a splitter checkpoint (loads the tensors lazily, ``mmap``)."""
    import torch      # deferred: torch is optional and heavy

    obj = torch.load(path, map_location="cpu", weights_only=True, mmap=True)
    if not isinstance(obj, dict) or obj.get("format") != FORMAT:
        raise ModelError(f"{path}: not a {FORMAT} checkpoint")
    return obj["meta"]


def resolve_device(settings: dict | None = None, log=lambda m: None) -> str:
    """``stems_local.pick_device``, but a requested accelerator torch cannot see falls back to the CPU (logged)
    instead of failing on the first tensor."""
    import torch      # deferred: torch is optional and heavy

    dev = L.pick_device(settings)
    if dev.startswith("cuda") and not torch.cuda.is_available():
        log(f"device {dev} not available; using cpu")
        return "cpu"
    if dev == "mps" and not (getattr(torch.backends, "mps", None) and torch.backends.mps.is_available()):
        log("device mps not available; using cpu")
        return "cpu"
    return dev


def load_splitter(path, settings: dict | None = None, log=lambda m: None) -> L.Model:
    """The checkpoint as a ``stems_local.Model``: chunks (b, 2, frames) -> (b, 2 heads, 2, frames); with
    ``.batch``, ``.device``, ``.chunk`` and ``.meta`` set like ``stems_local.load_model``."""
    cfg = {**L.SETTINGS, **(settings or {})}
    try:
        import torch      # deferred: torch is optional and heavy

        obj = torch.load(path, map_location="cpu", weights_only=True, mmap=True)
        if not isinstance(obj, dict) or obj.get("format") != FORMAT:
            raise ModelError(f"not a {FORMAT} checkpoint")
        meta = obj["meta"]
        model = build(meta["model"], int(meta["rhythm_parts"]))
        model.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in obj["state_dict"].items()},
                              strict=True)
        if cfg["threads"]:
            torch.set_num_threads(cfg["threads"])
        device = resolve_device(cfg, log)
        model.float().eval().to(device)
    except ModelError:
        raise
    except Exception as exc:
        raise ModelError(f"{Path(path).name}: would not load ({type(exc).__name__}: {exc})") from exc

    def forward(chunks: np.ndarray) -> np.ndarray:
        with torch.inference_mode():
            return model(torch.from_numpy(chunks).to(device)).cpu().numpy()

    def run(chunks: np.ndarray) -> np.ndarray:
        return L.split_on_oom(forward, chunks, torch.cuda.OutOfMemoryError, torch.cuda.empty_cache)
    run.batch = cfg["batch"] or (1 if device == "cpu" else L.GPU_BATCH)
    run.device, run.chunk, run.meta = device, int(meta.get("chunk", CHUNK)), meta
    return run


def checkpoint_path(settings: dict | None = None) -> Path:
    cfg = {**L.SETTINGS, **(settings or {})}
    p = cfg.get("sonobolt_ckpt") or os.environ.get("DJAI_SONOBOLT_CKPT")
    return Path(p) if p else L._weights_dir(cfg) / DEFAULT_CKPT_NAME


# --------------------------------------------------------------------------- inference
def split_array(mix: np.ndarray, model: L.Model, settings: dict | None = None, *, chunk: int | None = None,
                started: float | None = None, progress=lambda f: None, log=lambda m: None) -> dict:
    """``mix`` (frames, 2) -> {"rhythm", "vocals", "melody"} each (frames, 2) float32, melody = mix - rhythm - vocals."""
    cfg = {**L.SETTINGS, **(settings or {})}
    started = time.perf_counter() if started is None else started
    chunk = chunk or getattr(model, "chunk", CHUNK)
    limit = L.inference_limit_s(len(mix) / SAMPLE_RATE, len(cfg["tta"]))

    def tick(f: float) -> None:
        if time.perf_counter() - started > limit:
            raise ModelError(f"inference passed its limit of {limit:.0f} s for {len(mix) / SAMPLE_RATE:.0f} s of audio")
        progress(0.95 * f)
    log(f"sonobolt: {len(cfg['tta'])} run(s) on {getattr(model, 'device', 'a test model')}")
    y = L.augmented(model, np.ascontiguousarray(mix.T), chunk, cfg["overlap"], len(HEADS), cfg["tta"], tick,
                    getattr(model, "batch", 1))
    rhythm, vocals = y[0].T.astype(np.float32), y[1].T.astype(np.float32)
    return {"rhythm": rhythm, "vocals": vocals, "melody": (mix - rhythm - vocals).astype(np.float32)}


def _as_stereo(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, np.float32)
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    if x.ndim != 2 or x.shape[1] != 2:
        raise ModelError(f"audio must be (frames, 2) or mono, got {x.shape}")
    return x


def write_wavs(stems: dict, out_dir, rate: int = SAMPLE_RATE) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {}
    for k, v in stems.items():
        tmp, paths[k] = out / f".{k}.tmp.wav", out / f"{k}.wav"
        sf.write(str(tmp), np.asarray(v, np.float32), rate, subtype="FLOAT")
        os.replace(tmp, paths[k])
    return paths


def separate(src, out_dir=None, settings: dict | None = None, *, model_loader=None, log=lambda m: None,
             progress=lambda f: None) -> dict:
    """``src``: a path, or a (frames, 2) / (frames,) float array at 44.1 kHz. Returns ``{"rhythm", "vocals", "melody"}``
    float32 arrays (frames, 2) plus ``"rate"``, ``"seconds"``, ``"wall_s"``; with ``out_dir`` also writes
    rhythm/vocals/melody ``.wav`` (float32) there and returns their paths under ``"paths"``. ``model_loader(path,
    settings)`` defaults to ``load_splitter``. rhythm + vocals + melody == mix to float32 rounding."""
    cfg = {**L.SETTINGS, **(settings or {})}
    started = time.perf_counter()
    mix = _as_stereo(load_audio(src, SAMPLE_RATE) if isinstance(src, (str, Path)) else src)
    try:
        model = (model_loader or load_splitter)(checkpoint_path(cfg), cfg)
        stems = split_array(mix, model, cfg, started=started, progress=progress, log=log)
        res = {**stems, "rate": SAMPLE_RATE, "seconds": len(mix) / SAMPLE_RATE}
        if out_dir is not None:
            res["paths"] = write_wavs(stems, out_dir)
        progress(1.0)
        res["wall_s"] = time.perf_counter() - started
        return res
    except ModelError:
        raise
    except Exception as exc:
        raise ModelError(f"separation failed after the song was read ({type(exc).__name__}: {exc})") from exc


# --------------------------------------------------------------------------- the app's four-stem layout
BASS_SPLIT_HZ = 150.0


def legacy_layout(stems: dict, rate: int = SAMPLE_RATE, bass_mode: str = "lowpass", split_hz: float = BASS_SPLIT_HZ) -> dict:
    """Map rhythm/vocals/melody to the drums/bass/vocals/melody layout of ``stems_local`` and the web app, keeping
    drums + vocals + melody == mix (so ``web.stems.local``'s ``other = melody - bass`` still works). Returns arrays
    ``drums``, ``bass``, ``vocals``, ``melody`` (``melody`` includes ``bass``, like the cascade's) and ``approximate``.

    * ``"lowpass"`` (default, so deck/chooser features keep a bass input): bass = rhythm below ``split_hz`` (zero-phase 4th-order Butterworth), drums = the rest. APPROXIMATE:
      kick body and 808 sub move into ``bass`` and a bass guitar's harmonics stay in ``drums``.
    * ``"empty"``: drums = rhythm (it holds the bass too), bass = silence. Honest: there is no bass stem."""
    rhythm, vocals, melody = (np.asarray(stems[k], np.float32) for k in ("rhythm", "vocals", "melody"))
    if bass_mode == "empty":
        bass = np.zeros_like(rhythm)
    elif bass_mode == "lowpass":
        sos = butter(4, split_hz, btype="low", fs=rate, output="sos")
        bass = sosfiltfilt(sos, rhythm, axis=0).astype(np.float32)
    else:
        raise ValueError(f"bass_mode {bass_mode!r}: 'empty' or 'lowpass'")
    return {"drums": rhythm - bass, "bass": bass, "vocals": vocals, "melody": melody + bass,
            "approximate": bass_mode != "empty"}


def separate_to_stems_local(mix: np.ndarray, out: Path, cfg: dict, started: float, model_loader, log, progress) -> dict:
    """The ``stems_local.separate(recipe="sonobolt")`` backend: the same files and keys as the cascade (drums, vocals,
    melody and, with ``bass``, bass), plus ``rhythm.wav``. See ``legacy_layout`` for what drums/bass/melody mean."""
    path = checkpoint_path(cfg)
    if model_loader is L.load_model:
        model_loader = None     # stems_local's own default loads MSST weights by name: not ours
    model = (model_loader or load_splitter)(path, cfg)
    stems = split_array(mix, model, cfg, started=started, progress=progress, log=log)
    lay = legacy_layout(stems, SAMPLE_RATE, cfg.get("sonobolt_bass", "lowpass"))
    files = {"drums": lay["drums"], "vocals": lay["vocals"], "melody": lay["melody"], "rhythm": stems["rhythm"]}
    if cfg["bass"]:
        files["bass"] = lay["bass"]
    paths = write_wavs(files, out)
    progress(1.0)
    return {**paths, "rate": SAMPLE_RATE, "seconds": len(mix) / SAMPLE_RATE, "wall_s": time.perf_counter() - started,
            "model": NAME, "bass_approximate": lay["approximate"]}


# --------------------------------------------------------------------------- coordinator contract (PR #326)
def load(ckpt, device: str | None = None):
    """``f(mix) -> {"rhythm", "vocals", "melody"}``: ``mix`` is (frames, 2) float32 at 44.1 kHz (mono (frames,) is
    duplicated); the arrays come back (frames, 2) float32 and sum to ``mix``. ``device`` None follows ``stems_local``."""
    settings = {"device": device} if device else {}
    model = load_splitter(ckpt, settings)

    def f(mix: np.ndarray) -> dict:
        return split_array(_as_stereo(mix), model, settings)
    f.device, f.meta = model.device, model.meta
    return f


def _main(argv=None) -> int:
    import argparse
    import json
    ap = argparse.ArgumentParser(prog="python -m djai.lean.stems_sonobolt", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("surgery", help="cut a Mega53 checkpoint down to the splitter")
    sp.add_argument("--ckpt", required=True, help="Mega53 v1.0.21 checkpoint")
    sp.add_argument("--config", help="Mega53 yaml (model: section); default is the design doc's reading")
    sp.add_argument("--out", required=True)
    sp.add_argument("--report", help="write the metadata plus key-mapping counts as JSON here")
    sp.add_argument("--rhythm-sources", default=",".join(RHYTHM_SOURCES), help="Mega53 heads summed into rhythm")
    sp.add_argument("--vocals-source", default="vocal")
    sp.add_argument("--dtype", default="float16", choices=("float16", "float32", "bfloat16"))
    a = ap.parse_args(argv)
    meta = surgery(a.ckpt, a.out, rhythm_sources=tuple(a.rhythm_sources.split(",")), vocals_source=a.vocals_source,
                   yaml_path=a.config, dtype=a.dtype)
    if a.report:
        Path(a.report).write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in meta.items() if k != "model"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
