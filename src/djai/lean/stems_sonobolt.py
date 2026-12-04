"""Sonobolt audio splitter: drums, bass, vocals and melody, cut from Mega53's trunk.

Design: docs/stems/OWN-3STEM-MODEL.md (branch claude/own3stem-design-20261203), amended by the owner on 3 Dec 2026:
"if you think its better to separate the 808 or bass guitar into a separate stem then do it". So the model outputs
four stems: ``drums`` (kick, snare, hi-hat, percussion), ``bass`` (808 / bass guitar), ``vocals`` and ``melody``
(= mix - drums - bass - vocals, the residual). ``rhythm`` = drums + bass is the derived 3-stem view for customers.
drums + bass + vocals + melody == mix to float32 rounding. The licence question is the owner's (DJAI-332).

* ``SonoboltSplitter``: a BS-RoFormer (``bs_roformer/``) with Mega53's trunk and one mask head per learned stem
  (default three: drums, bass, vocals).
* ``surgery(mega53_ckpt, out)``: keeps the trunk, copies Mega53's ``drums`` (head 15), ``bass`` (4) and ``vocal`` (49)
  mask estimators into heads 0, 1, 2, drops the other 50 (about 95 % of the file), writes a checkpoint with a metadata
  block. Nothing is trained: the result is Mega53's own drums/bass/vocal answers, the state design step S1 checks. Key
  names come from the vendored code (``mask_estimators.<i>.`` is the only per-head prefix) and the release config's
  instrument list; ``map_keys`` is tested on synthetic state dicts with that naming because the 1.37 GB file cannot be
  downloaded in CI.
* ``separate(path_or_array)``: chunked inference through ``stems_local``'s own ``augmented``/``overlap_add``,
  ``split_on_oom`` and time limit, float32 WAVs. ``legacy_layout`` maps the stems to the files the web app and mixing
  engine read (drums, bass, vocals, melody, other). Bass is a real stem, so the mixing engine loses nothing.

Checkpoint format (torch ``weights_only=True`` loadable): ``{"format": "sonobolt-splitter-1", "meta": {...},
"state_dict": {...}}``. ``meta`` holds name, version, parent, stage, heads (output names), sources (the Mega53 head each
started from), chunk, rate, dtype and the full ``model`` kwargs (tuples stored as lists). Weights are stored fp16 by
default and loaded as float32. Implemented here; measured: nothing; listening accepted: no.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from . import SAMPLE_RATE, ModelError
from .audio_io import load as load_audio
from . import stems_local as L

SOURCES = ("drums", "bass", "vocal")       # Mega53 heads each learned head starts from
HEADS = ("drums", "bass", "vocals")        # the model's outputs, in order ("vocal" in Mega53 is "vocals" here)
NAME = "Sonobolt audio splitter"
FORMAT = "sonobolt-splitter-1"
VERSION = "0.2.0"
PARENT = "Mega53 BS-RoFormer 53-stem v1.0.21 (MVSep / ZFTurbo, MIT)"
DEFAULT_CKPT_NAME = "sonobolt-audio-splitter.pt"
CHUNK = 441000      # Mega53's training chunk (10 s at 44.1 kHz)
STAGE = "S1: Mega53 trunk, heads re-pointed, untrained"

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
    """The ``model:`` section of a release yaml, without its ``num_stems`` (ours is the number of heads)."""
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


def head_names(sources) -> tuple[str, ...]:
    """Output names for Mega53 source heads: ``vocal`` becomes ``vocals``."""
    return tuple("vocals" if s == "vocal" else s for s in sources)


# --------------------------------------------------------------------------- model
def build(model_cfg: dict, n_heads: int = len(HEADS)):
    """A ``SonoboltSplitter`` (random weights) from BSRoformer kwargs with ``n_heads`` mask heads."""
    return _splitter_class()(n_heads=n_heads, **_tupled(model_cfg))


_CLASS = None


def _splitter_class():
    global _CLASS
    if _CLASS is None:
        from .bs_roformer.bs_roformer import BSRoformer      # deferred: the model code imports torch

        class SonoboltSplitter(BSRoformer):
            """BS-RoFormer trunk + ``n_heads`` mask estimators. ``forward(audio (b, 2, t)) -> (b, n_heads, 2, t)``:
            (batch, stem, channel, time) in the order of ``meta["heads"]``. Melody is not an output: it is the mix
            minus all heads. State-dict keys are BSRoformer's own (``mask_estimators.<j>.``)."""

            def __init__(self, *, n_heads: int = len(HEADS), **kw):
                kw.pop("num_stems", None)
                if n_heads < 1:
                    raise ValueError("n_heads must be at least 1")
                super().__init__(num_stems=n_heads, **kw)

            def forward(self, raw_audio, target=None, **kw):     # noqa: D102
                return super().forward(raw_audio, **kw)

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


def map_keys(keys, sources=SOURCES, instruments=MEGA53_INSTRUMENTS) -> dict[str, str]:
    """``{new key: old key}`` for the splitter. Trunk keys keep their name; ``mask_estimators.<i>.*`` of Mega53's head
    ``sources[j]`` becomes ``mask_estimators.<j>.*``; every other head is dropped. Raises ``ModelError`` for an
    unknown or repeated head name or a head with no keys."""
    names = list(instruments)
    sources = tuple(sources)
    bad = [s for s in sources if s not in names]
    if bad:
        raise ModelError(f"not a Mega53 head: {bad}")
    if not sources or len(set(sources)) != len(sources):
        raise ModelError("sources must be distinct and non-empty")
    new_of = {names.index(s): j for j, s in enumerate(sources)}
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
    missing = [s for s in sources if names.index(s) not in found]
    if missing:
        raise ModelError(f"checkpoint has no weights for heads {missing}")
    return out


def surgery_state(state: dict, sources=SOURCES, dtype: str = "float16") -> dict:
    """The splitter's state dict from a Mega53 one (tensors cast to ``dtype``, a copy per kept head)."""
    import torch      # deferred: torch is optional and heavy

    state = _unwrap(state)
    mapping = map_keys(state, sources)
    dt = {"float16": torch.float16, "float32": torch.float32, "bfloat16": torch.bfloat16}[dtype]
    return {new: state[old].detach().clone().to(dt) if state[old].is_floating_point() else state[old].detach().clone()
            for new, old in mapping.items()}


def make_meta(model_cfg: dict, sources=SOURCES, dtype="float16", stage=STAGE) -> dict:
    return {"name": NAME, "version": VERSION, "parent": PARENT, "stage": stage, "heads": list(head_names(sources)),
            "sources": list(sources), "chunk": CHUNK, "rate": SAMPLE_RATE, "dtype": dtype,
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
    reads. ``meta`` is the surgery's (``read_meta``) with ``stage`` etc. updated; ``len(meta["heads"])`` must equal the
    model's heads. Weights are saved in ``meta["dtype"]`` (default float32, which suits a training checkpoint)."""
    if len(meta.get("heads", ())) != getattr(model, "num_stems", None):
        raise ModelError("meta['heads'] does not match the model's heads")
    import torch      # deferred: torch is optional and heavy
    dt = {"float16": torch.float16, "float32": torch.float32, "bfloat16": torch.bfloat16}[meta.get("dtype", "float32")]
    meta = {k: v for k, v in meta.items() if k not in ("bytes", "key_counts")}
    meta["dtype"] = meta.get("dtype", "float32")
    state = {k: v.detach().cpu().to(dt) if v.is_floating_point() else v.detach().cpu() for k, v in model.state_dict().items()}
    return save(state, meta, path)


def surgery(mega53_ckpt_path, out_path, *, sources=SOURCES, dtype="float16", yaml_path=None, model_cfg=None,
            verify=True, stage=STAGE) -> dict:
    """Cut the Mega53 checkpoint down to the splitter and write it to ``out_path``; returns the metadata plus ``bytes``
    and ``key_counts`` (neither is stored in the file). ``sources`` are the Mega53 heads the learned heads start from:
    the default drums, bass, vocal gives 3 heads, 63.4 M parameters (about 127 MB at fp16). ``yaml_path`` reads the trunk
    from the release yaml, else the config in the design doc is used. With ``verify`` the result is loaded back strictly
    into a freshly built model before it is committed."""
    import torch      # deferred: torch is optional and heavy

    cfg = model_cfg or (model_config_from_yaml(yaml_path) if yaml_path else mega53_model_config())
    try:
        raw = torch.load(mega53_ckpt_path, map_location="cpu", weights_only=True, mmap=True)
    except Exception as exc:
        raise ModelError(f"{mega53_ckpt_path}: would not load ({type(exc).__name__}: {exc})") from exc
    n_source = len(_unwrap(raw))
    state = surgery_state(raw, sources, dtype)
    del raw
    meta = make_meta(cfg, sources, dtype, stage)
    if verify:
        build(cfg, len(sources)).load_state_dict({k: v.float() if v.is_floating_point() else v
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
    """The checkpoint as a ``stems_local.Model``: chunks (b, 2, frames) -> (b, n heads, 2, frames); with
    ``.batch``, ``.device``, ``.chunk`` and ``.meta`` set like ``stems_local.load_model``."""
    cfg = {**L.SETTINGS, **(settings or {})}
    try:
        import torch      # deferred: torch is optional and heavy

        obj = torch.load(path, map_location="cpu", weights_only=True, mmap=True)
        if not isinstance(obj, dict) or obj.get("format") != FORMAT:
            raise ModelError(f"not a {FORMAT} checkpoint")
        meta = obj["meta"]
        model = build(meta["model"], len(meta["heads"]))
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
    """``mix`` (frames, 2) -> {"drums", "bass", "vocals", "melody", "rhythm"} each (frames, 2) float32, where
    melody = mix - drums - bass - vocals and rhythm = drums + bass. ``settings["band_rules"]`` None (the default) applies
    ``BAND_RULES_DEFAULT`` ("static"); "off" returns the raw model output."""
    cfg = {**L.SETTINGS, **(settings or {})}
    started = time.perf_counter() if started is None else started
    chunk = chunk or getattr(model, "chunk", CHUNK)
    names = tuple(getattr(model, "meta", {}).get("heads", HEADS))
    if sorted(names) != sorted(HEADS):
        raise ModelError(f"checkpoint heads {names} are not drums, bass, vocals")
    limit = L.inference_limit_s(len(mix) / SAMPLE_RATE, len(cfg["tta"]))

    def tick(f: float) -> None:
        if time.perf_counter() - started > limit:
            raise ModelError(f"inference passed its limit of {limit:.0f} s for {len(mix) / SAMPLE_RATE:.0f} s of audio")
        progress(0.95 * f)
    log(f"sonobolt: {len(cfg['tta'])} run(s) on {getattr(model, 'device', 'a test model')}")
    y = L.augmented(model, np.ascontiguousarray(mix.T), chunk, cfg["overlap"], len(names), cfg["tta"], tick,
                    getattr(model, "batch", 1))
    stems = {n: y[j].T.astype(np.float32) for j, n in enumerate(names)}
    stems["melody"] = (mix - stems["drums"] - stems["bass"] - stems["vocals"]).astype(np.float32)
    stems["rhythm"] = stems["drums"] + stems["bass"]
    band = (settings or {}).get("band_rules", cfg.get("band_rules"))
    return apply_band_rules(stems, {**cfg, "band_rules": BAND_RULES_DEFAULT if band is None else band})


BAND_RULES_DEFAULT = "static"      # the own model always applies the owner's band rules (3 Dec 2026); "off" must be asked for


def apply_band_rules(stems: dict, cfg: dict) -> dict:
    """``cfg["band_rules"]``: "off" (this function's default: the stems come back untouched; ``split_array`` defaults to "static"), "static" (D1, B1, V1, M1) or "adaptive"
    (static plus D2, B2, V3), or a list of rule ids. Energy an edge removes goes to a named stem, so the four stems
    still sum to the mix, except the vocal sub-80 Hz part (rule V1), which is thrown away: sum of the four stems = mix - that
    part (owner, 3 Dec 2026); rhythm is recomputed. docs/stems/BANDPASS-STUDY.md; implemented, not measured, not heard."""
    mode = cfg.get("band_rules", "off")
    if mode in (None, False, "off"):
        return stems
    from . import stems_bands as B      # deferred: scipy only, but nothing needs it while the rules are off
    rules, adaptive = (B.STATIC, B.ADAPTIVE) if mode == "adaptive" else (B.STATIC, ()) if mode == "static" else (tuple(mode), ())
    new, _ = B.apply_rules(stems, SAMPLE_RATE, rules, adaptive)
    return new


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
    """``src``: a path, or a (frames, 2) / (frames,) float array at 44.1 kHz. Returns ``{"drums", "bass", "vocals",
    "melody", "rhythm"}`` float32 arrays (frames, 2) plus ``"rate"``, ``"seconds"``, ``"wall_s"``; with ``out_dir`` also
    writes the five ``.wav`` files (float32) there and returns their paths under ``"paths"``. ``model_loader(path,
    settings)`` defaults to ``load_splitter``. drums + bass + vocals + melody == mix to float32 rounding."""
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


# --------------------------------------------------------------------------- the app's file layout
def legacy_layout(stems: dict) -> dict:
    """The files ``stems_local`` and the web app read: ``drums`` and ``bass`` (both real stems), ``vocals``, ``other``
    (the melody) and ``melody`` = other + bass, which is what ``stems_local.separate`` has always called melody (the mix
    minus drums and vocals) and what ``web.stems.local`` subtracts the bass from to get ``other``. So
    drums + vocals + melody == mix and drums + bass + vocals + other == mix."""
    drums, bass, vocals, other = (np.asarray(stems[k], np.float32) for k in ("drums", "bass", "vocals", "melody"))
    return {"drums": drums, "bass": bass, "vocals": vocals, "other": other, "melody": other + bass}


def separate_to_stems_local(mix: np.ndarray, out: Path, cfg: dict, started: float, model_loader, log, progress) -> dict:
    """The ``stems_local.separate(recipe="sonobolt")`` backend: the same files and keys as the cascade (drums, vocals,
    melody and, with ``bass``, bass), plus ``other`` and ``rhythm`` (drums + bass). See ``legacy_layout``."""
    path = checkpoint_path(cfg)
    if model_loader is L.load_model:
        model_loader = None     # stems_local's own default loads MSST weights by name: not ours
    model = (model_loader or load_splitter)(path, cfg)
    stems = split_array(mix, model, cfg, started=started, progress=progress, log=log)
    lay = legacy_layout(stems)
    files = {k: lay[k] for k in ("drums", "vocals", "melody", "other")} | {"rhythm": stems["rhythm"]}
    if cfg["bass"]:
        files["bass"] = lay["bass"]
    paths = write_wavs(files, out)
    progress(1.0)
    return {**paths, "rate": SAMPLE_RATE, "seconds": len(mix) / SAMPLE_RATE, "wall_s": time.perf_counter() - started,
            "model": NAME}


# --------------------------------------------------------------------------- the contract with eval and training
def load(ckpt, device: str | None = None, band_rules: str | list | None = None):
    """``f(mix) -> {"drums", "bass", "vocals", "melody", "rhythm"}``: ``mix`` is (frames, 2) float32 at 44.1 kHz (mono
    (frames,) is duplicated); the arrays come back (frames, 2) float32 and rhythm = drums + bass. ``device`` None follows
    ``stems_local``. ``band_rules`` None is the splitter's default, ``BAND_RULES_DEFAULT`` ("static", the owner's band rules,
    docs/stems/BANDPASS-STUDY.md): then drums + bass + vocals + melody == mix minus the vocals' sub-80 Hz part (thrown
    away by rule V1). ``"off"`` gives the raw model output, where the four sum to the mix to float rounding (use it for a
    baseline, e.g. ``tools/stemlab/bands_eval.py`` input)."""
    settings = {"device": device} if device else {}
    if band_rules is not None:
        settings["band_rules"] = band_rules
    model = load_splitter(ckpt, settings)

    def f(mix: np.ndarray) -> dict:
        return split_array(_as_stereo(mix), model, settings)
    f.device, f.meta = model.device, model.meta
    return f


def main(argv=None) -> int:
    import argparse
    import json
    ap = argparse.ArgumentParser(prog="python -m djai.lean.stems_sonobolt", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("surgery", help="cut a Mega53 checkpoint down to the splitter")
    sp.add_argument("--ckpt", required=True, help="Mega53 v1.0.21 checkpoint")
    sp.add_argument("--config", help="Mega53 yaml (model: section); default is the design doc's reading")
    sp.add_argument("--out", required=True)
    sp.add_argument("--report", help="write the metadata plus key-mapping counts as JSON here")
    sp.add_argument("--heads", default=",".join(SOURCES),
                    help="Mega53 heads the learned heads start from, in output order (default drums,bass,vocal)")
    sp.add_argument("--dtype", default="float16", choices=("float16", "float32", "bfloat16"))
    a = ap.parse_args(argv)
    meta = surgery(a.ckpt, a.out, sources=tuple(a.heads.split(",")), yaml_path=a.config, dtype=a.dtype)
    if a.report:
        Path(a.report).write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in meta.items() if k != "model"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
