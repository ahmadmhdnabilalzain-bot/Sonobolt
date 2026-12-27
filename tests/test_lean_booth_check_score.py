"""The check of a booth score: a clean render of two synthetic songs passes, and faults written into the SCORE are caught."""
from __future__ import annotations

import pytest

pytest.importorskip("scipy")

from test_lean_booth import _song  # noqa: E402

from djai.lean.booth import check_score, engine  # noqa: E402

A = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8, "moves": {"bass": [[7, 0], [7, -60]], "voice": [[5, 0], [5, -60]]}}
B = {"id": "b", "song": "02", "from": 1, "at": 5, "bars": 8,
     "moves": {"bass": [[5, -60], [7, -60], [7, 0]], "voice": [[5, -60], [9, -60], [9, 0]]}}


@pytest.fixture(scope="module")
def songs():
    return {"01": _song(bars=16), "02": _song("02", 126.0, bars=16, tone=440.0)}


def _run(songs, cache, a=None, b=None, **score):
    made = {"bars": 12, "tempo": [[1, 122]], "plays": [{**A, **(a or {})}, {**B, **(b or {})}], **score}
    rendered = engine.render(made, songs, cache=cache)
    return made, rendered, {c.name: c for c in check_score.check_score(made, songs, rendered, cache=cache)}


@pytest.fixture(scope="module")
def cache(tmp_path_factory):
    return tmp_path_factory.mktemp("cache")


def test_the_clean_score_passes_every_check(songs, cache):
    score, rendered, found = _run(songs, cache)
    assert [(c.name, c.why) for c in found.values() if not (c.passed and c.judged)] == []
    plan, channels = check_score.plan_of(score, songs, rendered)
    assert sorted(channels) == ["1", "2"] and plan["joins"] == [{"from_bar": 5, "to_bar": 9}]


@pytest.mark.parametrize("a, b, name", [
    (None, {"moves": {"voice": [[5, -60], [9, -60], [9, 0]]}}, "two_basses"),
    ({"moves": {"bass": [[7, 0], [7, -60]]}}, {"moves": {"bass": [[5, -60], [7, -60], [7, 0]]}}, "two_voices"),
    (None, {"from": 1.0625}, "bar_phase")])
def test_a_fault_written_into_the_score_is_caught(songs, cache, a, b, name):
    got = _run(songs, cache, a, b)[2][name]
    assert got.judged and not got.passed


def test_a_play_that_never_sounds_with_another_shares_its_channel(songs, cache):
    score, rendered, _ = _run(songs, cache)
    third = {"id": "c", "song": "01", "from": 1, "at": 14, "bars": 4}
    plan, _ = check_score.plan_of({**score, "plays": [*score["plays"], third]}, songs, rendered)
    assert plan["decks"][2]["channel"] == "1"
