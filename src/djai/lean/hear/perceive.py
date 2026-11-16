"""Learned perception: what models trained on human listening say about a clip, window by window (DJAI-305).

``hear``'s other functions measure. This one asks two learned models, both local, both with weights that allow
commercial use, both manifest-checked and never downloaded at run time:

* **Audiobox Aesthetics** (Meta, CC-BY-4.0, model card ``facebook/audiobox-aesthetics``): a WavLM network trained on
  human ratings of speech, music and sound. Four axes on a 1-10 scale: production quality (PQ), production
  complexity (PC), content enjoyment (CE), content usefulness (CU).
* **PANNs Cnn14** (CC-BY-4.0, already used by ``classes``): a 2048-number embedding per window (how it "sounds"
  to a network trained on AudioSet) and scores for a few AudioSet classes chosen before any fitting (Music, Noise,
  Scratching, Distortion, Sine wave, ...).

It also takes the cheap ``hear`` measurements of each window (loudness, crest, spectral centre, eight band shares,
width, onset rate, the realness score) so that ``taste`` can weigh learned and measured evidence together.

Without torch or the weights every learned field is ``None`` and named under ``unavailable``; the measurements stay.
Nothing here is a probability. The models were not trained on DJ transitions or on the owner's taste: their scores
are evidence for ``taste``, which is fitted on his verdicts.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

from .. import tagger
from ..ears.common import resample
from . import classes, measure, models, realness
from . import timeline as tl
from .audio import Clip, load_clip
from .words import clock, join_words, r

WINDOW_S = 10.0                 # both models were built for 10 s windows
MIN_WINDOW_S = 1.0
AES_RATE = 16000
AXES = ("PQ", "PC", "CE", "CU")
AXIS_WORDS = {"PQ": "production quality", "PC": "production complexity", "CE": "enjoyment", "CU": "usefulness"}
AES_ASSETS = ("model.safetensors", "config.json")
AES_ROOT = Path(__file__).resolve().parents[4] / "models" / "audiobox-aesthetics"

# AudioSet classes read per window, fixed before fitting (sound kinds a DJ would call trash, plus plain "music").
CLASS_LABELS = ("Music", "Speech", "Scratching (performance technique)", "Electronic music", "Hip hop music",
                "Dance music", "Drum machine", "Synthesizer", "Sine wave", "Noise", "Static", "Distortion", "Echo",
                "Reverberation", "Silence", "Cacophony", "Beep, bleep", "Clicking")

# Measurement features: key -> (words, unit)
MEASURES = {
    "lufs": ("loudness", "LUFS"), "st_swing_lu": ("loudness swing inside the window (3 s short-term max minus min)", "LU"),
    "crest_db": ("crest factor", "dB"), "centre_oct": ("spectral centre", "log2 Hz"),
    "bandwidth_oct": ("bandwidth", "log2 Hz"), "side_to_mid_db": ("stereo width", "dB"),
    "onsets_log2": ("onset rate", "log2 per s"), "realness_z": ("code-made score of hear.realness", "z"),
    **{f"band_{name}": (f"{name.replace('_', ' ')} band share", "dB") for name, _, _ in measure.BANDS},
}

METHODS = {
    "aesthetics": {
        "method": "Audiobox Aesthetics (CC-BY-4.0) on each window of 16 kHz mono, zero-padded to 10 s with a mask as "
                  "its own inference does; four axes on its 1-10 scale",
        "limits": "trained on human ratings of general speech, music and sound, not DJ transitions and not the "
                  "owner's taste; earlier test here (5 Nov): it catches gross damage (clipping, low-pass) but did not "
                  "rank DJ transitions; a score, not a probability"},
    "embedding": {
        "method": "PANNs Cnn14 2048-number embedding per window (32 kHz mono); not printed, used by taste for "
                  "distances between windows",
        "limits": "an AudioSet network: it hears sound kinds, not musical quality; hears up to 16 kHz"},
    "classes": {
        "method": f"Cnn14 sigmoid scores for {len(CLASS_LABELS)} AudioSet classes fixed before fitting",
        "limits": "uncalibrated independent scores (published mAP 0.431); not probabilities"},
    "measures": {
        "method": "hear.measure on each window: ungated loudness, short-term swing, crest, spectral centre, "
                  "bandwidth, eight band shares, side-to-mid, onset rate; hear.realness fitted score",
        "limits": "a 10 s window holds a few bars: tempo and key are not read here"},
}

_AES = None
_CNN = None


# ----------------------------------------------------------------------------------------------- backends
def _extend_path() -> None:
    """``DJAI_EARS_PYLIB``: an extra import directory holding the Audiobox package (installed with --no-deps)."""
    extra = os.environ.get("DJAI_EARS_PYLIB")
    if extra and extra not in sys.path:
        sys.path.insert(0, extra)


def aes_dir() -> Path:
    return Path(os.environ.get("DJAI_AUDIOBOX_DIR", AES_ROOT))


def aesthetics_available() -> tuple[bool, str | None]:
    """(True, None) when torch, the Audiobox package and a verified weights folder are present, else the reason."""
    try:
        import torch  # noqa: F401  deferred: heavy, only availability is probed here
    except ImportError:
        return False, "torch is not installed"
    _extend_path()
    try:
        import audiobox_aesthetics  # noqa: F401  deferred: optional package
        import safetensors  # noqa: F401  deferred: optional package
    except ImportError:
        return False, "the audiobox_aesthetics and safetensors packages are not installed (see docs/hear/PERCEPTION.md)"
    try:
        models.verify_dir(aes_dir(), AES_ASSETS)
    except models.ModelMissing:
        return False, "the Audiobox Aesthetics weights are not installed (see docs/hear/PERCEPTION.md)"
    except models.ModelRefused as exc:
        return False, f"the Audiobox Aesthetics folder failed its manifest check: {exc}"
    return True, None


class AudioboxAesthetics:
    """The four Audiobox axes for 1 to 10 s of 16 kHz mono. Loads only from a manifest-checked local folder."""

    def __init__(self, root: Path | None = None):
        root = Path(root or aes_dir())
        self.manifest = models.verify_dir(root, AES_ASSETS)
        _extend_path()
        import torch  # deferred: torch is optional and heavy
        from audiobox_aesthetics.model.aes import AesMultiOutput  # deferred: optional package
        from safetensors.torch import load_file  # deferred: optional package
        cfg = json.loads((root / "config.json").read_text(encoding="utf-8"))
        self.transform = cfg["target_transform"]
        model = AesMultiOutput(**cfg)
        model.load_state_dict(load_file(str(root / "model.safetensors")), strict=True)
        model.eval()
        self.model = model
        self.torch = torch

    def __call__(self, y16: np.ndarray) -> dict:
        torch = self.torch
        y = np.asarray(y16, np.float32)[: int(WINDOW_S * AES_RATE)]
        n = len(y)
        if n < AES_RATE * MIN_WINDOW_S or not np.isfinite(y).all():
            raise ValueError("Audiobox expects finite mono audio between one and ten seconds.")
        full = int(WINDOW_S * AES_RATE)
        wav = torch.zeros((1, 1, full))
        wav[0, 0, :n] = torch.from_numpy(y)
        mask = torch.zeros((1, 1, full), dtype=torch.bool)
        mask[0, 0, :n] = True
        with torch.inference_mode():
            out = self.model({"wav": wav, "mask": mask})
        return {ax: float(out[ax].reshape(-1)[0]) * self.transform[ax]["std"] + self.transform[ax]["mean"]
                for ax in AXES}


def get_aesthetics(model=None):
    """The shared Audiobox instance (``model`` overrides it: any callable mono16k -> {axis: score})."""
    global _AES
    if model is not None:
        return model
    if _AES is None:
        _AES = AudioboxAesthetics()
    return _AES


def get_cnn(model=None):
    """The shared Cnn14 embedder (``model`` overrides it: any object with ``embed(mono32k) -> (emb, scores)`` and
    ``labels``, a list of {'display_name'} rows)."""
    global _CNN
    if model is not None:
        return model
    if _CNN is None:
        _CNN = classes.Cnn14Embedder(classes.panns_dir())
    return _CNN


def reset() -> None:
    global _AES, _CNN
    _AES = None
    _CNN = None


def availability(aes_model=None, cnn_model=None) -> dict:
    """{'aesthetics': (ok, why), 'cnn14': (ok, why)}; a supplied stand-in model counts as available."""
    aes = (True, None) if aes_model is not None else aesthetics_available()
    cnn = (True, None) if cnn_model is not None else classes.available()
    return {"aesthetics": aes, "cnn14": cnn}


# ----------------------------------------------------------------------------------------------- windows
def window_spans(duration: float, n: int | None = 6, hop: float | None = None,
                 start: float = 0.0, end: float | None = None) -> list[tuple[float, float]]:
    """10 s windows over [start, end]: every ``hop`` seconds when ``hop`` is given, else up to ``n`` evenly spaced.

    A span shorter than 10 s is one window over all of it (at least 1 s).
    """
    end = duration if end is None else min(end, duration)
    start = max(0.0, start)
    span = end - start
    if span <= WINDOW_S:
        a = max(0.0, min(start, end - MIN_WINDOW_S))
        return [(a, end)]
    if hop:
        starts = list(np.arange(start, end - WINDOW_S + 1e-6, hop))
        if end - WINDOW_S - starts[-1] > hop / 2:
            starts.append(end - WINDOW_S)
    else:
        k = max(1, min(int(n or 1), int(span // WINDOW_S) * 2))
        room = span - WINDOW_S
        # a long span skips its first and last tenth (intros and fade-outs), as hear.classes does
        lo, hi = (0.1, 0.9) if span > 3 * WINDOW_S else (0.0, 1.0)
        starts = list(start + np.linspace(lo * room, hi * room, k))
    return [(float(a), float(a) + WINDOW_S) for a in starts]


def _measures(part: Clip) -> dict:
    track = measure.loudness_track(part)
    lufs = track.over(0.0, part.duration)
    st = track.short_term()
    st = st[st > -70.0]
    lv = measure.levels(part)
    bal = measure.balance(part)
    stereo = measure.stereo(part)
    onsets = tl._onset_times(part)
    c, bw = bal["spectral_centre_hz"], bal["bandwidth_hz"]
    out = {"lufs": lufs, "st_swing_lu": float(st.max() - st.min()) if len(st) >= 2 else 0.0,
           "crest_db": lv["dynamics"]["crest_db"], "centre_oct": float(np.log2(c)) if c else None,
           "bandwidth_oct": float(np.log2(bw)) if bw else None,
           "side_to_mid_db": max(float(stereo["side_to_mid_db"]), -60.0),
           "onsets_log2": float(np.log2(max(len(onsets) / max(part.duration, 1e-3), 0.05)))}
    for b in bal["bands"]:
        out[f"band_{b['name']}"] = max(float(b["share_db"]), measure.EMPTY_SHARE_DB)
    try:
        z, _ = realness.score_features(realness.raw_features(part))
        out["realness_z"] = float(np.clip(z, -10.0, 10.0))
    except (ValueError, FloatingPointError):
        out["realness_z"] = None
    return out


def window_features(clip: Clip, span: tuple[float, float], *, aes=None, cnn=None, learned: bool = True) -> dict:
    """Everything ``taste`` reads from one window: aesthetics, Cnn14 embedding and classes, measurements.

    ``aes`` and ``cnn`` are loaded models (or stand-ins), or None when that model is unavailable.
    """
    a, b = span
    part = clip.part(a, b)
    row = {"start": float(a), "end": float(b), "aes": None, "emb": None, "classes": None,
           "measures": _measures(part)}
    if learned and aes is not None:
        row["aes"] = aes(part.at(AES_RATE))
    if learned and cnn is not None:
        y = part.at(classes.TAG_RATE)
        y = y[: int(WINDOW_S * classes.TAG_RATE)]
        if len(y) < classes.TAG_RATE:
            y = np.pad(y, (0, classes.TAG_RATE - len(y)), mode="wrap" if len(y) else "constant")
        emb, scores = cnn.embed(np.ascontiguousarray(y, np.float32))
        emb = np.asarray(emb, np.float64)
        row["emb"] = emb / max(float(np.linalg.norm(emb)), 1e-12)
        names = [x["display_name"] for x in cnn.labels]
        index = {n: i for i, n in enumerate(names)}
        sc = np.asarray(scores, np.float64)
        row["classes"] = {lab: float(sc[index[lab]]) for lab in CLASS_LABELS if lab in index}
        fam = classes.family_members(names).get("vocals") or []
        row["classes"]["vocals"] = float(sc[fam].max()) if fam else 0.0
    return row


def flat(row: dict) -> dict:
    """One window's features as named numbers (the names ``taste`` fits on). Missing parts are left out."""
    out = {}
    if row.get("aes"):
        out.update({f"aes_{k}": float(v) for k, v in row["aes"].items()})
    if row.get("classes"):
        out.update({f"cls_{k}": float(v) for k, v in row["classes"].items()})
    out.update({f"m_{k}": float(v) for k, v in row["measures"].items() if v is not None})
    return out


def feature_words(name: str) -> str:
    """Plain words for a flat feature name."""
    if name.startswith("aes_"):
        return f"learned {AXIS_WORDS.get(name[4:], name[4:])} (Audiobox)"
    if name.startswith("cls_"):
        return f"'{name[4:]}' sound (Cnn14)"
    if name.startswith("m_"):
        return MEASURES.get(name[2:], (name[2:], ""))[0]
    if name.startswith("j_"):
        from .taste import JOIN_WORDS          # deferred: taste imports this module
        return JOIN_WORDS.get(name, name)
    return name


# ----------------------------------------------------------------------------------------------- perceive
def perceive(src, *, start: float | None = None, end: float | None = None, rate: int | None = None,
             windows: int = 6, hop: float | None = None, names: bool = False, aes_model=None,
             cnn_model=None) -> dict:
    """What the learned ears say about a clip, per 10 s window and overall. Heuristic scores, not probabilities."""
    clip = load_clip(src, rate, start=start, end=end, names=names)
    avail = availability(aes_model, cnn_model)
    unavailable = [{"field": f, "why": why} for f, (ok, why) in
                   (("aesthetics", avail["aesthetics"]), ("embedding", avail["cnn14"]), ("classes", avail["cnn14"]))
                   if not ok]
    aes = get_aesthetics(aes_model) if avail["aesthetics"][0] else None
    cnn = get_cnn(cnn_model) if avail["cnn14"][0] else None
    spans = window_spans(clip.duration, windows, hop)
    rows = [window_features(clip, s, aes=aes, cnn=cnn) for s in spans]
    out_rows = []
    for row in rows:
        o = {"start": r(row["start"], 2), "end": r(row["end"], 2),
             "aesthetics": {k: r(v, 2) for k, v in row["aes"].items()} if row["aes"] else None,
             "classes": {k: r(v, 3) for k, v in row["classes"].items()} if row["classes"] else None,
             "measures": {k: r(v, 2) for k, v in row["measures"].items()}}
        out_rows.append(o)
    aesthetics = None
    if aes is not None:
        aesthetics = {}
        for ax in AXES:
            vals = np.array([row["aes"][ax] for row in rows])
            worst = int(np.argmin(vals))
            aesthetics[ax] = {"words": AXIS_WORDS[ax], "mean": r(vals.mean(), 2), "min": r(vals.min(), 2),
                              "max": r(vals.max(), 2), "lowest_window_start_s": r(rows[worst]["start"], 1)}
    similarity = None
    if cnn is not None and len(rows) > 1:
        e = np.vstack([row["emb"] for row in rows])
        sims = e @ e.T
        nxt = [float(sims[i, i + 1]) for i in range(len(rows) - 1)]
        k = int(np.argmin(nxt))
        similarity = {"neighbour_cosine_min": r(min(nxt), 3), "neighbour_cosine_mean": r(float(np.mean(nxt)), 3),
                      "biggest_change_at_s": r(rows[k + 1]["start"], 1),
                      "note": "cosine of Cnn14 embeddings of consecutive windows; a low value is a change of sound "
                              "kind (a new song, a break, a different instrument), not by itself a fault"}
    res = {"kind": "perceive", "source": {"name": clip.name, "duration_s": r(clip.duration, 2)},
           "label": "HEURISTIC: scores of learned models trained on other people's ratings and on AudioSet; not the "
                    "owner's ear and not probabilities",
           "models": _model_cards(aes is not None, cnn is not None),
           "aesthetics": aesthetics, "similarity": similarity, "windows": out_rows,
           "unavailable": unavailable, "methods": METHODS}
    res["summary"] = summary(res)
    return res


def _model_cards(aes: bool, cnn: bool) -> list[dict]:
    out = []
    if aes:
        out.append({"model_card": "facebook/audiobox-aesthetics", "licence": "CC-BY-4.0",
                    "attribution": "Audiobox Aesthetics, Meta (arXiv:2502.05139)"})
    if cnn:
        out.append({"model_card": "PANNs Cnn14 (Zenodo 3987831)", "licence": "CC-BY-4.0",
                    "attribution": "PANNs, Kong et al. 2020"})
    return out


def summary(res: dict) -> str:
    parts = []
    a = res.get("aesthetics")
    if a:
        bits = [f"{v['words']} {v['mean']:.1f}" for v in a.values()]
        pq = a["PQ"]
        parts.append("Learned ears (Audiobox Aesthetics, 1-10, trained on general human ratings): " + join_words(bits)
                     + f". Lowest production quality {pq['min']:.1f} in the window from "
                     f"{clock(pq['lowest_window_start_s'])}.")
    else:
        parts.append("Learned aesthetics not available.")
    s = res.get("similarity")
    if s:
        parts.append(f"Sound kind changes most at {clock(s['biggest_change_at_s'])} (Cnn14 cosine "
                     f"{s['neighbour_cosine_min']:.2f} between neighbouring windows).")
    w = res["windows"]
    if w and w[0].get("classes"):
        mean_music = float(np.mean([x["classes"]["Music"] for x in w if "Music" in x["classes"]]))
        parts.append(f"AudioSet 'Music' score {mean_music:.2f} on average.")
    if res["unavailable"]:
        parts.append("Not available: " + join_words(sorted({u["field"] for u in res["unavailable"]})) + ".")
    parts.append("These are model scores, not the owner's ear.")
    return " ".join(parts)


# A handle for the CLI and API: Cnn14's checkpoint path, so the module can report it without loading torch.
CNN14_ROOT = tagger.MODEL_ROOT
_ = resample          # re-exported for the fitting tool (same resampler as classes)
