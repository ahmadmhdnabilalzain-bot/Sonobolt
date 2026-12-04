"""The offline similarity evaluation helper (``tools/qa/similarity_eval.py``) on synthetic embeddings.

Establishes that the metrics compute what they say. No real songs were measured.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

_spec = importlib.util.spec_from_file_location("similarity_eval", Path(__file__).resolve().parents[1] / "tools" / "qa" / "similarity_eval.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)


def clusters(n_artists=4, per=3, dim=16, noise=0.05, seed=0):
    rng = np.random.default_rng(seed)
    centers = np.eye(dim)[:n_artists] * 1.0
    emb, artists = [], []
    for a in range(n_artists):
        for _ in range(per):
            emb.append(centers[a] + noise * rng.standard_normal(dim))
            artists.append(f"artist{a}")
    return np.array(emb), artists


def test_perfect_clusters_give_full_same_artist_precision_above_chance():
    emb, artists = clusters()
    r = ev.precision_at_k(emb, artists, 2)
    assert r["precision"] == 1.0 and r["best_possible"] == 1.0 and r["chance"] < 0.3 and r["queries"] == 12


def test_random_embeddings_sit_near_chance():
    rng = np.random.default_rng(1)
    emb = rng.standard_normal((120, 32))
    artists = [f"a{i % 40}" for i in range(120)]
    r = ev.precision_at_k(emb, artists, 3)
    assert r["precision"] < 0.15 and r["chance"] == pytest.approx(2 / 119, abs=1e-3)


def test_k_beyond_group_size_is_capped_in_best_possible():
    emb, artists = clusters(per=2)
    r = ev.precision_at_k(emb, artists, 4)
    assert r["best_possible"] == pytest.approx(0.25) and r["precision"] == pytest.approx(0.25)


def test_singletons_and_missing_labels_are_skipped():
    emb, _ = clusters(n_artists=3, per=2)
    labels = ["a", "a", "b", "b", None, "solo"]
    assert ev.precision_at_k(emb, labels, 1)["queries"] == 4
    with pytest.raises(ValueError):
        ev.precision_at_k(emb, labels, 0)


def test_tag_jaccard_artist_disjoint_removes_same_artist_neighbours():
    emb, artists = clusters(n_artists=4, per=3)
    tags = [["rock", "guitar"] if a in ("artist0", "artist1") else ["jazz", "piano"] for a in artists]
    plain = ev.tag_jaccard_at_k(emb, tags, 2)
    disjoint = ev.tag_jaccard_at_k(emb, tags, 2, exclude_same=artists)
    assert plain["jaccard"] == 1.0                                   # same-artist neighbours share tags
    assert disjoint["artist_disjoint"] and disjoint["jaccard"] < plain["jaccard"]
    assert 0.0 <= disjoint["chance"] <= 1.0
    assert ev.jaccard([], []) == 0.0 and ev.jaccard(["a"], ["a", "b"]) == 0.5


def test_artist_disjoint_split_shares_no_artist_and_is_repeatable():
    artists = [f"a{i % 10}" for i in range(50)] + [None, None]
    train, test = ev.artist_disjoint_split(artists, 0.3, seed=3)
    assert not ({artists[i] for i in train if artists[i]} & {artists[i] for i in test})
    assert sorted(train + test) == list(range(52)) and test
    assert ev.artist_disjoint_split(artists, 0.3, seed=3) == (train, test)
    with pytest.raises(ValueError):
        ev.artist_disjoint_split(artists, 1.5)


def test_bad_embeddings_are_refused_and_report_has_all_parts():
    with pytest.raises(ValueError):
        ev.neighbours([[1.0, float("nan")]], 1)
    emb, artists = clusters()
    rep = ev.report(emb, artists, albums=artists, tags=[["x"]] * len(artists), k=2)
    assert {"same_artist", "same_album", "tag_jaccard", "tag_jaccard_artist_disjoint", "limits"} <= set(rep)
