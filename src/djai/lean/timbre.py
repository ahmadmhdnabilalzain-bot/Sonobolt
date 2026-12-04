"""Timbre "sounds like": a song's mean Cnn14 embedding and the soft similarity term Mix ordering uses.

Method: the 2048-d fc1 vector of the PANNs Cnn14 tagger (``tagger.Cnn14Inference.embed``) is taken over windows
spread across the whole song (``genre.tag_windows``), averaged, then L2-normalised. Two songs' similarity is the
cosine of their vectors, rescaled so ``TIMBRE_FLOOR`` reads 0 and 1 reads 1 (fc1 outputs are non-negative, so raw
cosines of unlike songs are still high; the floor is a judgement, not fitted).

Limits: Cnn14 was trained to label AudioSet classes, not to compare songs. Implemented and unit-tested on synthetic
vectors; not measured on real songs (``tools/qa/similarity_eval.py`` is the measurement helper). The term is a soft
preference in the order search and never makes a join feasible or infeasible. A song with no embedding contributes
nothing, so ordering without embeddings is unchanged. The score is a ranking number, not a probability.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

TIMBRE_VERSION = 1
TIMBRE_FLOOR = 0.5          # cosine at or below this reads "unlike" (similarity 0); author's judgement
EMBEDDING_DIM = 2048


def mean_embedding(rows) -> list[float] | None:
    """L2-normalised mean of window embeddings; rows with non-finite values are skipped. None when nothing usable."""
    good = [np.asarray(r, float) for r in rows if r is not None and np.all(np.isfinite(r))]
    if not good or len({g.shape for g in good}) != 1 or good[0].ndim != 1:
        return None
    m = np.mean(good, axis=0)
    n = float(np.linalg.norm(m))
    if n <= 1e-12:
        return None
    return [round(float(v), 6) for v in m / n]


def cosine(a, b) -> float | None:
    """Cosine of two vectors; None when either is missing, empty, non-finite or the shapes differ."""
    if a is None or b is None:
        return None
    x, y = np.asarray(a, float), np.asarray(b, float)
    if x.ndim != 1 or x.shape != y.shape or not x.size or not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
        return None
    d = float(np.linalg.norm(x) * np.linalg.norm(y))
    return None if d <= 1e-12 else float(np.dot(x, y) / d)


def embedding_of(profile: dict) -> list[float] | None:
    """The stored embedding of a song profile (``profile["timbre"]["embedding"]``), or None."""
    t = profile.get("timbre")
    return t.get("embedding") if isinstance(t, dict) else None


def similarity(a: dict, b: dict) -> float | None:
    """0..1 timbre similarity of two song profiles, or None when either has no embedding."""
    c = cosine(embedding_of(a), embedding_of(b))
    if c is None:
        return None
    return max(0.0, min(1.0, (c - TIMBRE_FLOOR) / (1.0 - TIMBRE_FLOOR)))


def similarity_words(sim: float | None) -> str:
    """Plain wording for a similarity; fixed cut points, author's judgement."""
    if sim is None:
        return "unknown"
    return "similar" if sim >= 0.66 else "mixed" if sim >= 0.33 else "contrasting"


def _cache_path(track_dir: Path) -> Path:
    return track_dir / "timbre.json"


def load_cached(track_dir: str | Path, sha: str) -> dict | None:
    p = _cache_path(Path(track_dir))
    if not p.is_file():
        return None
    try:
        c = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    ok = (c.get("version") == TIMBRE_VERSION and c.get("source_sha256") == sha
          and isinstance(c.get("embedding"), list) and len(c["embedding"]) == EMBEDDING_DIM
          and all(isinstance(v, (int, float)) and math.isfinite(v) for v in c["embedding"]))
    return c if ok else None


def track_timbre(track_dir: str | Path, record: dict, *, force: bool = False) -> dict | None:
    """Cached ``timbre.json`` of an analysed song (``record`` is its analysis.json), computed once from the source
    audio with the local Cnn14 when installed. None when the tagger is not installed or the audio cannot be read."""
    from . import genre     # deferred: genre pulls in scipy and the ears
    track = Path(track_dir)
    sha = record["source"]["sha256"]
    if not force:
        hit = load_cached(track, sha)
        if hit:
            return hit
    if not genre.tagger_available():
        return None
    try:
        _, embeddings = genre.tag_windows(*genre._sound(track, record["source"]["path"]))
    except (OSError, ValueError, RuntimeError, KeyError):
        return None
    emb = mean_embedding(embeddings)
    if emb is None or len(emb) != EMBEDDING_DIM:
        return None
    out = {"version": TIMBRE_VERSION, "source_sha256": sha, "embedding": emb, "windows": len(embeddings),
           "method": "mean of Cnn14 fc1 (2048-d) over windows spread across the song, L2-normalised",
           "limits": "Cnn14 labels AudioSet classes, it was not trained to compare songs; not measured on real songs"}
    _cache_path(track).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out
