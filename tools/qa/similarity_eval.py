"""Offline evaluation of song embeddings: same-artist / same-album precision@k and tag-Jaccard@k.

Ready for a later real-song measurement; nothing here has been run on real songs. Pure numpy, no audio, no model.

Method
------
* Rows are L2-normalised and ranked by cosine. A query's own row is never a candidate.
* ``precision_at_k(emb, groups, k)``: for each query whose group (artist or album label) has at least one other
  member, the share of its top-k neighbours with the same label; averaged over those queries. ``chance_precision``
  gives the expected value for random neighbours so a result can be read against it.
* ``tag_jaccard_at_k(emb, tags, k, exclude_same=artists)``: mean Jaccard overlap between a query's tag set and each
  top-k neighbour's tag set. With ``exclude_same`` the neighbours that share the query's artist are removed from the
  candidates first (artist-disjoint: tag similarity cannot be bought by finding the same artist's other songs).
  ``chance_jaccard`` is the same mean for random pairs.
* ``artist_disjoint_split(artists, test_fraction, seed)`` splits row indices so no artist is on both sides; use it
  when anything is fitted (a projection, a threshold) so the test side never saw the artist.

Limits: precision@k is capped by the group size (an artist with 3 songs has at most 2 hits whatever k is), so the
report also gives ``best_possible``, the ceiling for the same queries; a small library gives noisy numbers; a same-artist match is a proxy for "sounds alike", not proof. Labels come from file
tags, which are often wrong or missing: rows with a missing label are skipped for that metric.

CLI: ``python tools/qa/similarity_eval.py data.json -k 5`` with ``{"embeddings": [[...]], "artists": [...],
"albums": [...], "tags": [[...]]}`` (``albums`` and ``tags`` optional). Prints a JSON report.
"""
from __future__ import annotations

import argparse
import json
import random
from collections.abc import Sequence

import numpy as np


def _unit(emb) -> np.ndarray:
    x = np.asarray(emb, float)
    if x.ndim != 2 or not x.shape[0]:
        raise ValueError("embeddings must be a non-empty 2-D array (rows = songs)")
    if not np.all(np.isfinite(x)):
        raise ValueError("embeddings contain non-finite values")
    n = np.linalg.norm(x, axis=1, keepdims=True)
    return x / np.where(n > 1e-12, n, 1.0)


def neighbours(emb, k: int, exclude=None) -> list[list[int]]:
    """Top-k row indices per row by cosine, never the row itself; ``exclude(i, j)`` True drops candidate j for query i."""
    u = _unit(emb)
    sim = u @ u.T
    out = []
    for i in range(len(u)):
        order = [j for j in np.argsort(-sim[i], kind="stable") if j != i and not (exclude and exclude(i, int(j)))]
        out.append([int(j) for j in order[:k]])
    return out


def precision_at_k(emb, labels: Sequence, k: int) -> dict:
    """Mean share of the top-k neighbours with the query's label (None labels skipped). Queries with no same-label
    partner cannot score a hit and are left out."""
    if k < 1:
        raise ValueError("k must be at least 1")
    nb = neighbours(emb, k)
    scores, capped = [], []
    for i, lab in enumerate(labels):
        if lab is None:
            continue
        partners = sum(1 for j, o in enumerate(labels) if j != i and o == lab)
        if not partners:
            continue
        hits = sum(1 for j in nb[i] if labels[j] == lab)
        scores.append(hits / len(nb[i]))
        capped.append(min(k, partners) / len(nb[i]))
    return {"k": k, "queries": len(scores),
            "precision": round(float(np.mean(scores)), 4) if scores else None,
            "best_possible": round(float(np.mean(capped)), 4) if capped else None,
            "chance": chance_precision(labels, k)}


def chance_precision(labels: Sequence, k: int) -> float | None:
    """Expected precision@k if neighbours were drawn at random from the other rows (same query set as above)."""
    vals = []
    n = len(labels)
    for i, lab in enumerate(labels):
        if lab is None:
            continue
        partners = sum(1 for j, o in enumerate(labels) if j != i and o == lab)
        if partners:
            vals.append(partners / (n - 1))
    return round(float(np.mean(vals)), 4) if vals else None


def jaccard(a, b) -> float:
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if (a | b) else 0.0


def tag_jaccard_at_k(emb, tags: Sequence, k: int, exclude_same: Sequence | None = None) -> dict:
    """Mean Jaccard of the query's tags with each top-k neighbour's tags. Rows with no tags are skipped as queries and
    as candidates. ``exclude_same`` (e.g. the artist per row) removes same-label candidates: the artist-disjoint reading."""
    if k < 1:
        raise ValueError("k must be at least 1")
    has = [bool(t) for t in tags]

    def drop(i, j):
        return not has[j] or (exclude_same is not None and exclude_same[i] is not None and exclude_same[i] == exclude_same[j])

    nb = neighbours(emb, k, exclude=drop)
    per = [float(np.mean([jaccard(tags[i], tags[j]) for j in nb[i]])) for i in range(len(tags)) if has[i] and nb[i]]
    pool = [(i, j) for i in range(len(tags)) for j in range(len(tags))
            if i != j and has[i] and has[j] and not (exclude_same is not None and exclude_same[i] is not None
                                                     and exclude_same[i] == exclude_same[j])]
    base = float(np.mean([jaccard(tags[i], tags[j]) for i, j in pool])) if pool else None
    return {"k": k, "queries": len(per), "jaccard": round(float(np.mean(per)), 4) if per else None,
            "chance": round(base, 4) if base is not None else None, "artist_disjoint": exclude_same is not None}


def artist_disjoint_split(artists: Sequence, test_fraction: float = 0.3, seed: int = 0) -> tuple[list[int], list[int]]:
    """(train, test) row indices with no artist on both sides; rows with a missing artist go to train."""
    if not 0.0 < test_fraction < 1.0:
        raise ValueError("test_fraction must be between 0 and 1")
    names = sorted({a for a in artists if a is not None}, key=str)
    random.Random(seed).shuffle(names)
    test_names = set(names[:max(1, round(len(names) * test_fraction))]) if names else set()
    test = [i for i, a in enumerate(artists) if a in test_names]
    train = [i for i, a in enumerate(artists) if a not in test_names]
    return train, test


def report(emb, artists, albums=None, tags=None, k: int = 5) -> dict:
    out = {"method": "cosine on L2-normalised rows; own row excluded; see module docstring",
           "limits": "proxy labels from file tags; small libraries are noisy; not a listening result",
           "songs": len(artists), "same_artist": precision_at_k(emb, list(artists), k)}
    if albums is not None:
        out["same_album"] = precision_at_k(emb, list(albums), k)
    if tags is not None:
        out["tag_jaccard"] = tag_jaccard_at_k(emb, tags, k)
        out["tag_jaccard_artist_disjoint"] = tag_jaccard_at_k(emb, tags, k, exclude_same=list(artists))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("data", help="JSON with embeddings, artists, optional albums and tags")
    ap.add_argument("-k", type=int, default=5)
    a = ap.parse_args()
    with open(a.data, encoding="utf-8") as f:
        d = json.load(f)
    print(json.dumps(report(d["embeddings"], d["artists"], d.get("albums"), d.get("tags"), a.k), indent=1))


if __name__ == "__main__":
    main()
