"""Timbre similarity term in Mix ordering: synthetic vectors only (no model, no audio).

These establish that the term is wired in, soft, and absent without embeddings. They say nothing about
whether Cnn14 embeddings track what people hear as similar (not measured on real songs).
"""
import json
import math

import numpy as np
import pytest

from djai.lean import setplan as sp
from djai.lean import timbre
from djai.lean.reason import setlogic as sl
from djai.lean.setplan import plan_order, transition_score

DIM = timbre.EMBEDDING_DIM


def vec(*hot, dim=DIM, noise=0.0, seed=0):
    v = np.zeros(dim)
    for h in hot:
        v[h] += 1.0
    v = v + noise * np.random.default_rng(seed).random(dim) * (v.max() or 1.0)
    return (v / np.linalg.norm(v)).tolist()


def S(i, bpm=120.0, energy=0.5, emb=None, **kw):
    p = {"id": i, "title": i, "bpm": bpm, "energy": energy, **kw}
    if emb is not None:
        p["timbre"] = {"embedding": emb}
    return p


def test_mean_embedding_is_unit_length_and_skips_bad_rows():
    m = timbre.mean_embedding([vec(1), vec(2), [float("nan")] * DIM, None])
    assert math.isclose(float(np.linalg.norm(m)), 1.0, abs_tol=1e-4)
    assert timbre.mean_embedding([]) is None
    assert timbre.mean_embedding([[0.0] * 8]) is None


def test_similarity_is_none_without_embeddings_and_scaled_with_them():
    a, b = S("a", emb=vec(1)), S("b", emb=vec(1))
    assert timbre.similarity(S("a"), b) is None
    assert timbre.similarity(a, S("b", emb=[1.0, 0.0])) is None          # shape mismatch
    assert timbre.similarity(a, b) == pytest.approx(1.0, abs=1e-4)
    assert timbre.similarity(a, S("c", emb=vec(7))) < 0.2
    assert timbre.similarity_words(None) == "unknown"
    assert timbre.similarity_words(0.9) == "similar" and timbre.similarity_words(0.1) == "contrasting"


def test_transition_score_prefers_the_similar_partner_all_else_equal():
    a = S("a", emb=vec(1, 2))
    like = S("like", emb=vec(1, 2, noise=0.02))
    unlike = S("unlike", emb=vec(40, 41))
    s_like, s_unlike = transition_score(a, like), transition_score(a, unlike)
    assert s_like["score"] > s_unlike["score"]
    assert s_like["parts"]["timbre"] > s_unlike["parts"]["timbre"]
    assert s_like["feasible"] and s_unlike["feasible"]


def test_no_embedding_leaves_transition_score_unchanged():
    base = transition_score(S("a"), S("b", 122.0, 0.55))
    assert "timbre" not in base["parts"]
    one_sided = transition_score(S("a", emb=vec(1)), S("b", 122.0, 0.55))
    assert one_sided["score"] == base["score"] and "timbre" not in one_sided["parts"]


def test_timbre_never_makes_an_infeasible_join_feasible():
    a, b = S("a", 100, emb=vec(1)), S("b", 140, emb=vec(1))
    assert transition_score(a, b)["feasible"] is False
    assert transition_score(a, b)["score"] == -math.inf


def test_pair_cost_is_lower_for_the_similar_pair_and_unchanged_without_embeddings():
    cfg = {"max_drop": sp.MAX_ENERGY_DROP, "max_jump": sp.MAX_ENERGY_JUMP}
    a, like, unlike = S("a", emb=vec(1)), S("l", emb=vec(1, noise=0.01)), S("u", emb=vec(50))
    assert sl.pair_cost(a, like, 1, dict(cfg)) < sl.pair_cost(a, unlike, 1, dict(cfg))
    plain = sl.pair_cost(S("a"), S("l"), 1, dict(cfg))
    assert sl.pair_cost(S("a"), S("l", emb=vec(1)), 1, dict(cfg)) == plain
    assert sl.pair_cost(a, like, 1, dict(cfg)) == pytest.approx(plain - sl.TIMBRE_BONUS * timbre.similarity(a, like))


@pytest.mark.parametrize("swap", [False, True])
def test_the_order_puts_the_similar_song_next_when_everything_else_ties(swap):
    x, y = vec(3, 4), vec(60, 61)
    songs = [S("a", emb=x), S("b", emb=y if not swap else x), S("c", emb=x if not swap else y)]
    got = plan_order(songs, energy_shape="build", start="a")["order"]
    assert got == (["a", "c", "b"] if not swap else ["a", "b", "c"])


def test_ordering_without_embeddings_matches_the_baseline():
    songs = [S("a", 100, 0.2), S("b", 104, 0.4), S("c", 108, 0.6), S("d", 112, 0.8)]
    plain = plan_order(songs, energy_shape="build")["order"]
    with_none = plan_order([{**s, "timbre": None} for s in songs], energy_shape="build")["order"]
    assert plain == with_none == ["a", "b", "c", "d"]


def test_explain_names_the_timbre_term_only_when_both_songs_have_it():
    songs = [S("a", emb=vec(1)), S("b", emb=vec(1, noise=0.01)), S("c")]
    plan = plan_order(songs, energy_shape="build", start="a")
    named = {p["to"]: [t["name"] for t in p["terms"]] for p in plan["reasons"]["pairs"]}
    assert "timbre" in named.get("b", []) and "timbre" not in named.get("c", [])
    assert "timbre" in plan["reasons"]["rules"]


def test_cache_round_trip_rejects_stale_hash_and_bad_shape(tmp_path):
    e = vec(5)
    good = {"version": timbre.TIMBRE_VERSION, "source_sha256": "abc", "embedding": e}
    (tmp_path / "timbre.json").write_text(json.dumps(good))
    assert timbre.load_cached(tmp_path, "abc")["embedding"] == e
    assert timbre.load_cached(tmp_path, "other") is None
    (tmp_path / "timbre.json").write_text(json.dumps({**good, "embedding": e[:10]}))
    assert timbre.load_cached(tmp_path, "abc") is None
    (tmp_path / "timbre.json").write_text("{not json")
    assert timbre.load_cached(tmp_path, "abc") is None
