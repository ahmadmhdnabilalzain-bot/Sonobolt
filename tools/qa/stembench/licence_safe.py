"""The licence-safe test set for stems scoring, judge calibration and held-out comparisons (DJAI-212).

Only music whose licence allows commercial use (CC0, CC BY) is read. MUSDB18, DSD100, MedleyDB and MoisesDB are
research-only or non-commercial: every tool built on this module refuses them (``refuse_restricted``).

The audio lives outside Git (``$DJAI_LICENCE_SAFE``, default ``DJAI-lean/datasets/licence-safe``). Git holds only
``licence_safe_index.json``: per track the licence, attribution, the files with their sha256, and the role of each
file (drums, bass, vocals, melody). A track's reference mix is the **sum of its stems**: the authors' own masters
do not null against their stems (bus processing, different lengths), so a master is never used.

``licence_safe_build.py`` writes the index and the attribution notice from the downloaded packs.
"""
from __future__ import annotations

import hashlib
import json
import os
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

INDEX = Path(__file__).with_name("licence_safe_index.json")
DEFAULT_ROOT = Path(r"C:\Users\Opera\Projects\DJAI-lean\datasets\licence-safe")
RATE, ROLES = 44100, ("drums", "bass", "vocals", "melody")
COMMERCIAL_OK = ("CC0-1.0", "CC-BY-3.0", "CC-BY-4.0")
RESTRICTED = ("musdb", "dsd100", "medleydb", "moisesdb", "mixingsecrets", "cambridge-mt")


def refuse_restricted(*things) -> None:
    """Stop on any path or name that points at a research-only or non-commercial set (DJAI-212)."""
    for thing in things:
        squashed = str(thing).lower().replace("_", "").replace(" ", "")
        for bad in RESTRICTED:
            if bad in squashed:
                raise SystemExit(
                    f"refusing '{thing}': {bad.upper()} is research-only or non-commercial (DJAI-212). Use the licence-safe set: "
                    f"{INDEX.name}, docs/stems/LICENCE-SAFE-SET.md.")


def root_dir(arg: str | None = None) -> Path:
    root = Path(arg or os.environ.get("DJAI_LICENCE_SAFE") or DEFAULT_ROOT)
    refuse_restricted(root)
    return root


def load_index() -> list[dict]:
    tracks = json.loads(INDEX.read_text(encoding="utf-8"))["tracks"]
    for t in tracks:
        if t["licence_id"] not in COMMERCIAL_OK:
            raise SystemExit(f"{t['id']}: licence {t['licence_id']} does not allow commercial use")
    return tracks


def split_of(track_id: str) -> str:
    """Fixed before any number was computed: a third of the tracks (by the hash of the id) are the test split."""
    return "test" if int(hashlib.sha256(track_id.encode()).hexdigest(), 16) % 3 == 0 else "train"


def _read_stereo(path: Path, pan: str | None) -> np.ndarray:
    """One file as stereo float32 at 44.1 kHz; a mono file is centred, or hard-panned left or right."""
    x, rate = sf.read(str(path), dtype="float32", always_2d=True)
    if x.shape[1] == 1:
        silent = np.zeros_like(x)
        x = {"L": np.hstack((x, silent)), "R": np.hstack((silent, x))}.get(pan, np.hstack((x, x)))
    x = x[:, :2]
    if rate != RATE:
        g = gcd(rate, RATE)
        x = resample_poly(x, RATE // g, rate // g, axis=0).astype(np.float32)
    return x


def _padded_sum(a: np.ndarray | None, b: np.ndarray) -> np.ndarray:
    if a is None:
        return b
    n = max(len(a), len(b))
    return np.pad(a, ((0, n - len(a)), (0, 0))) + np.pad(b, ((0, n - len(b)), (0, 0)))


def read_track(entry: dict, root: Path) -> dict[str, np.ndarray]:
    """The track's stems (only the roles it has), stereo float32 at 44.1 kHz, zero-padded to the longest file."""
    stems: dict[str, np.ndarray] = {}
    for f in entry["files"]:
        stems[f["role"]] = _padded_sum(stems.get(f["role"]), _read_stereo(root / f["path"], f.get("pan")))
    n = max(len(v) for v in stems.values())
    return {k: np.pad(v, ((0, n - len(v)), (0, 0))).astype(np.float32) for k, v in stems.items()}


def windows(stems: dict, seconds: int = 30, step_s: int = 5, count: int = 3) -> list[int]:
    """Up to ``count`` non-overlapping window starts (samples, 5 s grid), best first: the start that maximises the
    quietest present stem's energy, so every present source plays."""
    width, step = seconds * RATE, step_s * RATE
    n = min(len(v) for v in stems.values())
    cum = {k: np.concatenate(([0.0], np.cumsum(np.sum(v[:n].astype(np.float64) ** 2, axis=1)))) for k, v in stems.items()}
    score = {a: min(cum[k][min(a + width, n)] - cum[k][a] for k in stems) for a in range(0, max(1, n - width + 1), step)}
    chosen: list[int] = []
    for a in sorted(score, key=lambda a: -score[a]):
        if score[a] > 0 and all(abs(a - b) >= width for b in chosen):
            chosen.append(a)
        if len(chosen) == count:
            break
    return chosen


def cut_dir(entry: dict, root: Path) -> Path | None:
    """Where ``licence_safe_fetch.py clips`` put this track's windows: ``ROOT/_clips/<id>`` or ``ROOT/<id>``."""
    for d in (Path(root) / "_clips" / entry["id"], Path(root) / entry["id"]):
        if (d / "clips.json").exists():
            return d
    return None


def clips(entry: dict, root: Path, count: int = 3, seconds: int = 30) -> list[dict]:
    """The track's best windows as dicts of stems. Pre-cut windows (24-bit FLAC, ``licence_safe_fetch.py clips``) are
    read when present for the same window length; otherwise the packs are read and cut here."""
    d = cut_dir(entry, root)
    if d is not None:
        meta = json.loads((d / "clips.json").read_text(encoding="utf-8"))
        if meta["seconds"] == seconds:
            return [{role: (sf.read(str(d / f"w{w['window']}_{role}.flac"), dtype="float32", always_2d=True)[0] * g)
                     .astype(np.float32) for role, g in w["gain"].items()} for w in meta["windows"][:count]]
    stems = read_track(entry, root)
    return [{k: v[a:a + seconds * RATE].copy() for k, v in stems.items()} for a in windows(stems, seconds, count=count)]
