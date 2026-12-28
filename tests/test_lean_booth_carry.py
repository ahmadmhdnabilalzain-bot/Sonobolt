"""A change of song that goes thin and then jumps, as the one the owner refused, is named (DJAI-643, 644)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.booth import carry

RATE = 8000
SCORE = {"bars": 16, "tempo": [[1, 120]], "plays": []}


def _mix(levels: dict[int, float]) -> np.ndarray:
    """Twelve bars of a low and a middle tone; ``levels``: bar and dB."""
    t = np.arange(12 * 2 * RATE) / RATE
    x = 0.2 * (np.sin(2 * np.pi * 60 * t) + np.sin(2 * np.pi * 900 * t))
    for bar, db in levels.items():
        x[(bar - 1) * 2 * RATE:bar * 2 * RATE] *= 10 ** (db / 20)
    return x.astype(np.float32)


@pytest.mark.parametrize("levels, named", [({7: -3, 8: -3}, "bars 7 to 8"), ({}, None), ({7: -1.5, 8: -1.5}, None),
                                           ({k: -4 for k in range(7, 13)}, None), ({k: 3 for k in range(7, 13)}, None), ({2: -5}, None)],
                         ids=["thin, then a jump", "level", "a little", "quieter from there on", "louder from there on", "far from the change"])
def test_a_valley_at_the_change_is_named_and_a_step_is_not(levels, named):
    found = carry.problems(SCORE, _mix(levels), RATE, 1, 13, [7])
    assert (named in found[0] and "3 dB lower" in found[0]) if named else not found


def test_a_low_end_that_goes_missing_for_two_bars_is_named():
    x = _mix({})
    t = np.arange(4 * RATE) / RATE
    x[12 * RATE:16 * RATE] -= (0.2 * 0.7 * np.sin(2 * np.pi * 60 * t)).astype(np.float32)
    assert ["low end" in p for p in carry.problems(SCORE, x, RATE, 1, 13, [7])] == [True]


@pytest.mark.parametrize("said", [{"stops": [[7, 9]]}, {"meant": [{"what": "beat_away", "from": 7, "to": 9, "why": "x"}]}])
def test_what_the_score_declares_is_wanted(said):
    assert not carry.problems({**SCORE, **said}, _mix({7: -9, 8: -9}), RATE, 1, 13, [7])
    assert carry.problems({**SCORE, "stops": [[7, 8]]}, _mix({7: -9, 8: -9}), RATE, 1, 13, [7])           # only half of it declared


def test_a_passage_without_room_around_the_change_cannot_be_judged():
    assert "needs 2 bars before" in carry.problems(SCORE, _mix({}), RATE, 6, 13, [7])[0]
