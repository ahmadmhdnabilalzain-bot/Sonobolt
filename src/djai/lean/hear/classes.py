"""What kinds of sound are playing: the local PANNs Cnn14 AudioSet tagger, grouped into DJ-friendly families.

The tagger is ``lean.tagger`` (CC-BY-4.0 weights, local, manifest-checked). When torch or the checkpoint is
absent every function here reports ``available() == (False, reason)`` and callers leave the class fields out and say
why. Nothing is downloaded.

Limits (also in ``METHODS``): Cnn14 hears up to 16 kHz at 32 kHz audio, its published mAP is 0.431 on AudioSet, the
scores are independent sigmoids (not probabilities that sum to one), and instrument labels inside a dense mix are
weak evidence. The 'present' thresholds below are first guesses, not calibrated on our songs.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np

from .. import tagger
from ..ears.common import resample
from .audio import Clip

TAG_RATE = 32000
MAX_WINDOW_S = 10.0
MIN_WINDOW_S = 1.0
PRESENT_AT = 0.25            # a family counts as present in a window at or above this score
VOCAL_AT = 0.30

# AudioSet display names per family. Names the loaded labels.csv does not have are ignored.
FAMILIES: dict[str, tuple[str, ...]] = {
    "vocals": ("Singing", "Male singing", "Female singing", "Child singing", "Choir", "Vocal music", "A capella",
               "Rapping", "Humming", "Chant", "Yodeling", "Beatboxing", "Synthetic singing"),
    "speech": ("Speech", "Male speech, man speaking", "Female speech, woman speaking", "Narration, monologue",
               "Conversation", "Shout", "Crowd", "Cheering"),
    "drums": ("Drum kit", "Drum", "Snare drum", "Bass drum", "Hi-hat", "Cymbal", "Drum machine", "Tom-tom",
              "Percussion", "Rimshot", "Drum roll"),
    "bass": ("Bass guitar", "Double bass", "Bass (instrument role)"),
    "guitar": ("Guitar", "Electric guitar", "Acoustic guitar", "Steel guitar, slide guitar",
               "Plucked string instrument", "Strum", "Banjo", "Mandolin", "Ukulele"),
    "keys": ("Piano", "Electric piano", "Keyboard (musical)", "Organ", "Electronic organ", "Hammond organ",
             "Harpsichord", "Accordion"),
    "synth": ("Synthesizer", "Sampler", "Sequencer", "Electronic music", "Theremin"),
    "strings": ("Violin, fiddle", "Cello", "String section", "Bowed string instrument", "Harp", "Orchestra"),
    "brass_wind": ("Brass instrument", "Trumpet", "Trombone", "French horn", "Saxophone", "Flute",
                   "Wind instrument, woodwind instrument", "Clarinet", "Harmonica", "Bagpipes"),
    "scratching": ("Scratching (performance technique)",),
}

METHODS = {
    "sound_classes": {
        "method": "PANNs Cnn14 AudioSet scores (527 sigmoids) on up to 6 evenly spaced 10 s windows of 32 kHz mono "
                  "audio; a family score is the highest member label's mean over windows; 'present' = score >= 0.25",
        "limits": "uncalibrated tags, published mAP 0.431; independent scores, not probabilities; hears up to 16 kHz; "
                  "instruments inside a dense mix are weak evidence; the present threshold is a first guess"},
    "vocals": {
        "method": "the 'vocals' family (singing, choir, rapping, humming ...) per window; fraction of windows at or "
                  "above 0.30",
        "limits": "Cnn14 has no measured vocal-recognition accuracy on our songs (see lean.tagger); a sung hook "
                  "buried in the mix, or processed vocal chops, can be missed or mislabelled as synth"},
}

_TAGGER = None


def panns_dir() -> Path:
    return Path(os.environ.get("DJAI_PANNS_DIR", tagger.MODEL_ROOT))


def available() -> tuple[bool, str | None]:
    """(True, None) when torch is importable and the checkpoint passes its manifest check, else (False, reason)."""
    try:
        import torch  # noqa: F401  deferred: heavy, only availability is probed here
    except ImportError:
        return False, "torch is not installed"
    try:
        manifest = tagger.installed_manifest(panns_dir())
    except (ValueError, OSError, KeyError):
        return False, "the PANNs Cnn14 files failed their manifest check"
    if manifest is None:
        return False, "the PANNs Cnn14 checkpoint is not installed (see docs/SETUP.md)"
    return True, None


def get_tagger(model=None):
    """The shared tagger instance (``model`` overrides it, for tests with a stand-in)."""
    global _TAGGER
    if model is not None:
        return model
    if _TAGGER is None:
        _TAGGER = tagger.Cnn14Inference(panns_dir())
    return _TAGGER


def reset() -> None:
    global _TAGGER
    _TAGGER = None


def family_members(labels: list[str]) -> dict[str, list[int]]:
    index = {name.lower(): i for i, name in enumerate(labels)}
    return {fam: [index[n.lower()] for n in names if n.lower() in index] for fam, names in FAMILIES.items()}


def window_spans(duration: float, n: int = 6) -> list[tuple[float, float]]:
    """Up to ``n`` evenly spaced windows of 10 s (the whole clip when it is shorter than 10 s)."""
    if duration <= MAX_WINDOW_S:
        return [(0.0, duration)]
    span = duration - MAX_WINDOW_S
    starts = np.linspace(0.1 * span, 0.9 * span, n) if duration > 3 * MAX_WINDOW_S else np.linspace(0, span, min(n, 3))
    return [(float(s), float(s) + MAX_WINDOW_S) for s in starts]


def tag_spans(clip: Clip, spans: list[tuple[float, float]], model=None) -> np.ndarray:
    """Cnn14 scores (n_spans, 527). A span shorter than 1 s is widened around its centre; longer than 10 s is cut."""
    tg = get_tagger(model)
    y = resample(clip.mono, clip.rate, TAG_RATE)
    rows = []
    for a, b in spans:
        mid = (a + b) / 2
        half = min(MAX_WINDOW_S, max(MIN_WINDOW_S, b - a)) / 2
        lo = int(max(0.0, mid - half) * TAG_RATE)
        hi = min(len(y), int((mid + half) * TAG_RATE))
        seg = y[lo:hi]
        if len(seg) < TAG_RATE:                       # a clip under one second: pad with its own reflection
            seg = np.pad(seg, (0, TAG_RATE - len(seg)), mode="wrap" if len(seg) else "constant")
        rows.append(np.asarray(tg(np.ascontiguousarray(seg, np.float32)), np.float64))
    return np.vstack(rows)


def tag_clip(clip: Clip, model=None, n: int = 6) -> dict:
    """Scores of up to ``n`` windows across the clip (cached on the clip)."""
    key = ("tags", id(model), n)
    if key not in clip.cache:
        spans = window_spans(clip.duration, n)
        scores = tag_spans(clip, spans, model)
        clip.cache[key] = {"spans": spans, "scores": scores}
    return clip.cache[key]


def summarise(scores: np.ndarray, labels: list[str], top: int = 8) -> dict:
    """Family scores and top labels from window scores (n, 527)."""
    mean = scores.mean(axis=0)
    members = family_members(labels)
    families = {}
    for fam, idx in members.items():
        if not idx:
            continue
        per_window = scores[:, idx].max(axis=1)
        families[fam] = {"score": round(float(mean[idx].max()), 3), "present": bool(mean[idx].max() >= PRESENT_AT),
                         "windows_present": int((per_window >= PRESENT_AT).sum()), "windows": int(len(per_window)),
                         "best_label": labels[idx[int(np.argmax(mean[idx]))]]}
    order = np.argsort(-mean)[:top]
    return {"families": families, "top_labels": [{"label": labels[i], "score": round(float(mean[i]), 3)} for i in order],
            "windows": int(len(scores))}


def vocal_curve(scores: np.ndarray, labels: list[str]) -> np.ndarray:
    idx = family_members(labels)["vocals"]
    return scores[:, idx].max(axis=1) if idx else np.zeros(len(scores))


def label_names(model=None) -> list[str]:
    return [row["display_name"] for row in get_tagger(model).labels]


class Cnn14Embedder(tagger.Cnn14Inference):
    """Cnn14 that also returns its 2048-number clip embedding (the layer before the AudioSet head).

    Same weights, same manifest check, same trunk as ``tagger.Cnn14Inference``; only the return value differs.
    """

    def embed(self, waveform) -> tuple[np.ndarray, np.ndarray]:
        import torch     # deferred: torch is optional and heavy
        import torch.nn.functional as f     # deferred: same reason
        s = self.state
        x = torch.as_tensor(waveform, dtype=torch.float32)
        if x.ndim != 1 or not 32000 <= x.numel() <= 32000 * 10 or not torch.isfinite(x).all():
            raise ValueError("Cnn14 expects finite mono audio between one and ten seconds.")
        with torch.inference_mode():
            x = f.pad(x.reshape(1, 1, -1), (512, 512), mode="reflect")
            real = f.conv1d(x, s["spectrogram_extractor.stft.conv_real.weight"], stride=320)
            imag = f.conv1d(x, s["spectrogram_extractor.stft.conv_imag.weight"], stride=320)
            power = (real.square() + imag.square()).transpose(1, 2).unsqueeze(1)
            x = 10 * torch.log10(torch.clamp(power @ s["logmel_extractor.melW"], min=1e-10))
            x = x.transpose(1, 3)
            x = f.batch_norm(x, s["bn0.running_mean"], s["bn0.running_var"], s["bn0.weight"], s["bn0.bias"],
                             training=False, eps=1e-5).transpose(1, 3)
            for i in range(1, 7):
                x = tagger.conv_block(x, s, f"conv_block{i}", 2 if i < 6 else 1)
            x = x.mean(dim=3)
            x = x.amax(dim=2) + x.mean(dim=2)
            emb = f.relu(f.linear(x, s["fc1.weight"], s["fc1.bias"]))
            scores = torch.sigmoid(f.linear(emb, s["fc_audioset.weight"], s["fc_audioset.bias"]))[0]
            return emb[0].numpy(), scores.numpy()


_EMBEDDER = None


def embed_clip(clip: Clip, n: int = 6, model=None) -> np.ndarray | None:
    """Mean Cnn14 embedding (2048,) over up to ``n`` windows, L2-normalised; None when the tagger is unavailable.

    ``model`` is any object with ``embed(waveform) -> (embedding, scores)`` (a stand-in in tests).
    """
    global _EMBEDDER
    if model is None:
        ok, _ = available()
        if not ok:
            return None
        if _EMBEDDER is None:
            _EMBEDDER = Cnn14Embedder(panns_dir())
        model = _EMBEDDER
    key = ("embed", id(model), n)
    if key not in clip.cache:
        y = resample(clip.mono, clip.rate, TAG_RATE)
        rows = []
        for a, b in window_spans(clip.duration, n):
            seg = y[int(a * TAG_RATE):int(b * TAG_RATE)]
            if len(seg) < TAG_RATE:
                seg = np.pad(seg, (0, TAG_RATE - len(seg)), mode="wrap" if len(seg) else "constant")
            rows.append(model.embed(np.ascontiguousarray(seg, np.float32))[0])
        v = np.mean(rows, axis=0)
        clip.cache[key] = v / max(float(np.linalg.norm(v)), 1e-12)
    return clip.cache[key]
