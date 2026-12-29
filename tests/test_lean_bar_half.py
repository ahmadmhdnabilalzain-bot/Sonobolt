"""Beat 1 or beat 3 by the rarer events: made signals, and the rules of the verdict."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean import bar_half, groove_build  # noqa: E402
from djai.lean.groove_types import Song  # noqa: E402

RATE, BEAT = 22050, 0.5


def test_returns_fills_and_crashes_fall_on_the_beat_they_happen():
    level = np.full(64, -12.0)
    level[14:16] = level[30:32] = -60.0
    assert list(bar_half._returns(level)) == [16, 32]
    hits = np.full(64, 1)
    hits[14:16] = hits[46:48] = 4
    hits[20] = 4                                                    # one busy beat is no fill
    assert list(bar_half._after_fills(hits)) == [16, 48]
    top = np.full(64, -40.0)
    top[24:27] = -20.0
    top[40] = -20.0                                                 # it does not ring on
    assert list(bar_half._crashes(top)) == [24]


def _events(**kinds) -> dict:
    return {k: kinds.get(k, [0, 0, 0, 0]) for k in bar_half.KINDS}


@pytest.mark.parametrize("found, beat", [
    (_events(lines=[8, 0, 2, 0], sections=[5, 0, 1, 0], first_hit=[1, 0, 0, 0]), 0),
    (_events(lines=[2, 0, 9, 0], returns=[0, 0, 4, 0], crashes=[1, 0, 6, 0]), 2),
    (_events(lines=[8, 0, 2, 0], sections=[5, 0, 1, 0]), None),                       # two kinds only
    (_events(lines=[8, 0, 2, 0], sections=[1, 0, 5, 0], fills=[4, 0, 0, 0]), None),   # two against one
    (_events(lines=[5, 0, 4, 0], sections=[2, 0, 1, 0], fills=[2, 0, 0, 0]), None)])  # none clear enough to vote
def test_the_verdict_needs_three_voting_kinds_and_two_more_for_one_half(found, beat):
    assert bar_half.judge(found, 0)[0] == beat and bar_half.judge(found, 2)[0] == beat


@pytest.mark.parametrize("choices, halves", [
    ({"kick_and_clap": 0, "voice": 0, "tracker": 0, "harmony": 2, "bass": 2}, (0, None)),     # split evenly
    ({"harmony": 0, "voice": 0, "tracker": 0, "bass": 2, "kick_and_clap": 0}, (0, 0)),        # one half leads
    ({"harmony": 1, "kick_and_clap": 0, "voice": 1, "tracker": 1}, None),                     # not half a bar apart
    ({"harmony": 0, "bass": 0, "voice": 0}, None)])
def test_only_a_split_between_the_halves_is_its_business(choices, halves):
    assert groove_build._halves(choices) == halves


def _song(choices: dict, known: bool = False) -> Song:
    stems = {k: np.zeros((RATE * 4, 2), np.float32) for k in ("drums", "bass", "vocals", "other")}
    one = {"shift_beats": 0, "margin": 0.02, "known": known, "first_choices": choices}
    return Song(stems["drums"], stems, 120.0, 0, 2, RATE, {"beat_one": one, "count_place": {}, "reasons": []})


SPLIT = {"kick_and_clap": 0, "voice": 0, "tracker": 0, "harmony": 2, "bass": 2}


def test_an_even_split_is_settled_by_the_events_and_never_against_the_majority(monkeypatch):
    third = _events(lines=[0, 0, 9, 0], sections=[0, 0, 4, 0], returns=[0, 0, 3, 0])
    monkeypatch.setattr(bar_half, "counts", lambda *a: third)
    one = groove_build._settled(_song(SPLIT)).report["beat_one"]
    assert (one["shift_beats"], one["known"]) == (2, True) and "rarer events" in one["settled_by"]
    led = {"harmony": 0, "voice": 0, "tracker": 0, "bass": 2, "kick_and_clap": 0}
    assert not groove_build._settled(_song(led)).report["beat_one"]["known"]
    sure = groove_build._settled(_song(SPLIT, known=True))
    assert "settled_by" not in sure.report["beat_one"] and sure.report["bar_half"]["counts"] == third


def test_the_counts_are_read_from_stems_on_our_count():
    n = int(RATE * BEAT)
    drums = np.zeros(n * 64, np.float32)
    rng = np.random.default_rng(3)
    for k in range(64):
        if k % 16 not in (14, 15):                                   # the drums stop before every fourth bar
            drums[k * n:k * n + 600] += (rng.standard_normal(600) * np.exp(-np.arange(600) / 120)).astype(np.float32) * 0.5
    stems = {k: np.stack([drums, drums], axis=1) if k == "drums" else np.zeros((len(drums), 2), np.float32)
             for k in ("drums", "bass", "vocals", "other")}
    found = bar_half.counts(stems, RATE, 0.0, BEAT)
    assert set(found) == set(bar_half.KINDS) and found["returns"][0] >= 3 and sum(found["returns"][1:]) == 0
    assert found["first_hit"] == [1, 0, 0, 0]
    later = bar_half.counts(stems, RATE, BEAT, BEAT)                # counted from one beat later
    assert later["returns"][3] == found["returns"][0]
