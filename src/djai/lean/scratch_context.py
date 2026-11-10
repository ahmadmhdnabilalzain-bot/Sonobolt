"""What the scratch gate needs from the engine's own analysis, so that the strict judge can check every blocking rule
instead of failing it for lack of input (docs/scratch/RULEBOOK.md, R3, R9, R11, R17 and the dry stem).

Demo and gate work only: scratches stay OFF in customer mixes, and nothing in the planner or renderer imports this.

* **Vocal activity** (R3): the engine's BS-Roformer 4-stem model (``stems_local``, ``bsr4``: its vocals head; the
  pinned weights) on the song, then the engine's own activity rule from ``mix.report.vocal_overlap``: 50 ms frames of the
  vocal stem above the song's 95th percentile minus 15 dB and above -45 dBFS. Short gaps (< 250 ms) are bridged and
  each interval is padded by 100 ms, so a breath between two sung words counts as sung. Limits: stem bleed and the
  threshold make this an estimate, not phonation truth (the engine says the same); the customer recipe takes vocals
  from SYH Mel-Band, whose weights are not in this session, so the bsr4 head is used alone.
* **B's key** (R17): ``setplan.estimate_key`` (chroma CQT x Krumhansl profiles). The engine runs it on the whole
  song's harmonic stems; here it runs on the whole song's mix (the fallback ``estimate_key`` itself offers) because the
  stems exist only for an excerpt (a CPU separates about 1 s of audio in 15 s), or on an excerpt's melody stem
  (mix - drums - vocals) when given stems. Its confidence is a correlation margin, not a probability. The scale handed to
  the judge is the natural major or minor scale of that key.
* **Dry stem**: the renderer's own ``parts["scratch"]`` at the clip's master gain (no sends), kept apart from the throw.
* **Mix history** (R9): a demo transition is the first in its mix, so the history is ``[]`` (known: no scratch before).
* **Source declaration** (R11): from the sound's manifest (licence named there), never guessed from a label.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE as SR

FRAME_S = 0.05            # mix.report.vocal_overlap: 50 ms frames
REL_DB = -15.0            # ... above the track's 95th percentile minus 15 dB
ABS_DB = -45.0            # ... and above -45 dBFS
BRIDGE_S = 0.25           # gaps shorter than this between sung frames are sung (a breath, a consonant)
PAD_S = 0.10              # each sung interval is widened by this on both sides
MAJOR = (0, 2, 4, 5, 7, 9, 11)
MINOR = (0, 2, 3, 5, 7, 8, 10)
PITCHES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


# ---------------------------------------------------------------- stems
def separate_excerpt(audio: np.ndarray, *, model=None, settings: dict | None = None) -> dict[str, np.ndarray]:
    """Drums and vocals of ``audio`` (n, 2) with the engine's pinned BS-Roformer 4-stem (``stems_local``, one run, the
    engine's overlap); melody = audio - drums - vocals. ``model``: a stand-in for tests (chunks -> (batch, 2, 2, frames))."""
    from . import stems_local as L
    cfg = {**L.SETTINGS, **(settings or {})}
    spec = L.MODELS["bsr4"]
    m = model if model is not None else L.load_model("bsr4", cfg)
    y = L.augmented(m, np.asarray(audio, np.float32).T, spec["chunk"], cfg["overlap"], len(spec["heads"]),
                    ((0, False, False),), batch=getattr(m, "batch", 1))
    heads = {h: y[j].T.astype(np.float64) for j, h in enumerate(spec["heads"])}
    x = np.asarray(audio, np.float64)
    return dict(drums=heads["drums"], vocals=heads["vocals"], melody=x - heads["drums"] - heads["vocals"])


def cached_stems(audio: np.ndarray, cache: Path, *, model=None, settings: dict | None = None) -> dict[str, np.ndarray]:
    """``separate_excerpt`` saved as ``cache`` (.npz, float32); a cache whose length differs is recomputed."""
    cache = Path(cache)
    if cache.exists():
        d = np.load(cache)
        if len(d["vocals"]) == len(audio):
            return {k: d[k].astype(np.float64) for k in ("drums", "vocals", "melody")}
    st = separate_excerpt(audio, model=model, settings=settings)
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez(cache, **{k: v.astype(np.float32) for k, v in st.items()})
    return st


# ---------------------------------------------------------------- vocal activity
def _frames_db(x: np.ndarray, sr: int, frame_s: float) -> np.ndarray:
    m = np.asarray(x, np.float64)
    m = m.mean(axis=1) if m.ndim == 2 else m
    w = int(frame_s * sr)
    k = len(m) // w
    if k == 0:
        return np.zeros(0)
    return 10 * np.log10(np.mean(m[:k * w].reshape(k, w) ** 2, axis=1) + 1e-12)


def vocal_intervals(vocals: np.ndarray, sr: int = SR, *, ref: np.ndarray | None = None, rel_db: float = REL_DB,
                    abs_db: float = ABS_DB, bridge_s: float = BRIDGE_S, pad_s: float = PAD_S) -> list[tuple[float, float]]:
    """Sung intervals (seconds from the start of ``vocals``) by the engine's activity rule (``mix.report.vocal_overlap``):
    50 ms frames above the 95th percentile of ``ref`` (default: ``vocals`` itself) minus 15 dB and above -45 dBFS; gaps
    under ``bridge_s`` bridged, each interval padded by ``pad_s``."""
    db = _frames_db(vocals, sr, FRAME_S)
    rdb = _frames_db(ref if ref is not None else vocals, sr, FRAME_S)
    live = rdb[rdb > -90]
    top = float(np.percentile(live, 95)) if live.size else -90.0
    on = (db > top + rel_db) & (db > abs_db)
    out: list[list[float]] = []
    for i in np.flatnonzero(on):
        t0, t1 = i * FRAME_S, (i + 1) * FRAME_S
        if out and t0 - out[-1][1] < bridge_s:
            out[-1][1] = t1
        else:
            out.append([t0, t1])
    dur = len(np.asarray(vocals)) / sr
    return [(round(float(max(0.0, a - pad_s)), 3), round(float(min(dur, b + pad_s)), 3)) for a, b in out]


def shift_intervals(iv, offset: float, lo: float, hi: float, scale: float = 1.0) -> list[tuple[float, float]]:
    """Intervals mapped by ``t * scale + offset`` and clipped to [lo, hi] (song time -> clip time; ``scale`` maps a
    time-stretch: 1 / tempo ratio)."""
    out = []
    for a, b in iv:
        a2, b2 = a * scale + offset, b * scale + offset
        a2, b2 = max(a2, lo), min(b2, hi)
        if b2 > a2:
            out.append((round(a2, 3), round(b2, 3)))
    return out


def sung_share(iv, t0: float, t1: float) -> float:
    """Share of [t0, t1] covered by the intervals."""
    if t1 <= t0:
        return 0.0
    return sum(max(0.0, min(b, t1) - max(a, t0)) for a, b in iv) / (t1 - t0)


def vocal_curve_16ths(iv, t0: float, step_s: float, steps: int) -> np.ndarray:
    """Per-16th 0..1 curve (share of each 16th that is sung), for ``scratch_phrase.compose(vocal=...)``."""
    return np.array([sung_share(iv, t0 + k * step_s, t0 + (k + 1) * step_s) for k in range(steps)])


# ---------------------------------------------------------------- key
def key_scale(stems_or_mix, sr: int = SR) -> dict:
    """B's key from ``setplan.estimate_key`` and its natural scale as pitch classes (C = 0)."""
    from .setplan import estimate_key
    st = stems_or_mix
    if isinstance(st, dict) and "melody" in st:
        y, on = st["melody"], "melody stem (mix - drums - vocals, bsr4)"
    else:
        y, on = st, "mix"
    k = estimate_key(y, sr)
    if not k.get("tonic"):
        return dict(key=None, pitch_classes=None, confidence=0.0, on=on, method=k.get("method"))
    t = PITCHES.index(k["tonic"])
    pcs = sorted((t + s) % 12 for s in (MAJOR if k["mode"] == "major" else MINOR))
    return dict(key=k["key"], camelot=k["camelot"], pitch_classes=pcs, confidence=k["confidence"],
                runner_up=k["runner_up"], on=on, method=k["method"])


# ---------------------------------------------------------------- sources
@dataclass(frozen=True)
class Declared:
    """A scratch sound and what its manifest says about it (R11 reads this, not a label)."""
    kind: str                    # song_stem | licensed_recording
    label: str
    licence: str | None = None   # for licensed_recording: as in the judge's allow-list
    song: str | None = None
    url: str | None = None
    sha256: str | None = None


def declared_from_manifest(manifest_json: Path, name: str) -> Declared:
    """The entry ``name`` of a sounds manifest (``MANIFEST-*.json`` beside the clips: kind, licence, url, sha256)."""
    rows = json.loads(Path(manifest_json).read_text())
    for r in rows["clips"]:
        if r["name"] == name:
            return Declared("licensed_recording", f"{r['name']} ({rows['collection']})", r["licence"], None,
                            r.get("url"), r.get("sha256"))
    raise KeyError(f"{name} is not in {manifest_json}")
