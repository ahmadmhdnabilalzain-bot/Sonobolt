"""Collecting what the DJ misses (DJAI-573), with a stand-in for him: the songs are made, played and his wishes kept."""
from __future__ import annotations

import json

import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

from tools.booth import wishlist  # noqa: E402


def test_every_wish_is_collected_once_with_the_sets_that_asked(tmp_path):
    def stand_in(system, question):
        assert "THE BOOTH" in system
        score = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8}]}
        return json.dumps({"score": score, "decisions": [], "needs": ["a slip mode", "  "], "content": True})

    sets = {"one": ("a set", ((120, 0),)), "two": ("another", ((124, 5),))}
    found = wishlist.run(tmp_path, stand_in, sets, rounds=1, bars=16)
    assert found == {"a slip mode": ["one", "two"]}
    assert (tmp_path / "wishlist.txt").read_text() == "- a slip mode  [one, two]\n"


def test_no_model_named_is_refused():
    with pytest.raises(SystemExit):
        wishlist.main(["--out", "x", "--model", ""])
