import subprocess

import pytest

from djai.lean.analysis import metadata
from djai.lean.genre_fit import tag_prior as tp

FAMILIES = ["house", "techno", "edm", "hip_hop", "trap", "rnb", "pop", "rock", "metal", "reggaeton", "afrobeats",
            "amapiano", "arabic", "latin", "ballad", "dnb", "dubstep"]


@pytest.mark.parametrize("text,family", [
    ("(17)", "rock"), ("17", "rock"), ("(7)", "hip_hop"), ("(35)House", "house"), ("Hip-Hop/Rap", "hip_hop"),
    ("R&B/Soul", "rnb"), ("Electronica", "edm"), ("House; Deep", "house"), ("  HOUSE  ", "house"),
    ("Drum & Bass", "dnb"), ("Ｈｏｕｓｅ", "house"),                  # NFKC: full-width letters
    ("RAÏ", "arabic"), ("Reggaetón", "reggaeton"), ("(127)", "dnb"),
])
def test_table_driven(text, family):
    assert tp.normalise_genre_tag(text)["family"] == family


@pytest.mark.parametrize("text", ["", None, "   ", "Afro-Cuban Jazz", "Blues", "(1)", "(255)", "House-ish", "Podcast", "12345"])
def test_unknown_is_none(text):
    assert tp.normalise_genre_tag(text) is None


def test_exact_not_substring():
    assert tp.normalise_genre_tag("Rockabilly") is None
    assert tp.normalise_genre_tag("Housewives") is None


def test_multiple_candidates_keep_order():
    got = tp.normalise_genre_tag("Rock; Pop, Rock")
    assert got["candidates"] == ["rock", "pop"] and got["family"] == "rock"
    assert tp.weak_prior("Rock/Pop", FAMILIES) == {"rock": 0.5, "pop": 0.5}


def test_prior_filters_to_known_families():
    assert tp.weak_prior("Drum & Bass", ["house", "techno"]) == {}
    assert tp.weak_prior("Techno", ["house", "techno"]) == {"techno": 1.0}


def test_prior_is_never_an_override():
    scores = {"house": 0.9, "techno": 0.5}
    prior = {"techno": 1.0}
    assert tp.apply_prior(scores, prior) == scores                       # default weight 0
    out = tp.apply_prior(scores, prior, tp.MAX_WEIGHT)
    assert max(out, key=out.get) == "house"                              # a 0.4 gap beats the largest allowed weight
    with pytest.raises(ValueError, match="never an override"):
        tp.apply_prior(scores, prior, 0.5)
    with pytest.raises(ValueError):
        tp.apply_prior(scores, prior, -0.1)
    assert tp.MAX_WEIGHT < 0.15                                          # below the 'Probably' margin


def test_agreement_three_valued():
    assert tp.agreement("house", "house") is True
    assert tp.agreement("house", "techno") is False
    assert tp.agreement(None, "techno") is None


def test_alias_table_has_no_conflicts_and_known_families():
    t = tp.table()
    assert len(t["alias"]) > 100
    assert {"arabic", "amapiano", "reggaeton", "afrobeats"} <= set(t["alias"].values())
    assert len(t["sha256"]) == 64


def test_read_genre_tag_from_ffprobe(monkeypatch, tmp_path):
    out = '{"format": {"tags": {"GENRE": " Hip-Hop/Rap ", "TITLE": "x"}}}'
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=out))
    assert metadata.read_genre_tag(tmp_path / "a.mp3") == "Hip-Hop/Rap"
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout='{"format": {"tags": {"title": "x"}}}'))
    assert metadata.read_genre_tag(tmp_path / "a.mp3") is None


def test_read_genre_tag_never_raises(tmp_path):
    assert metadata.read_genre_tag(tmp_path / "missing.mp3") is None
