"""The score's fields together, two at a time and all at once (DJAI-560): each single field had its test, and a real score
still crashed on fades with a spinback. Synthetic songs: it renders, at the right length, with no broken number."""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import engine  # noqa: E402
from test_lean_booth_controls import BAR, RATE, _score, _tones  # noqa: E402

FIELDS = {
    "fades": {"fade_in_ms": 3000, "fade_out_ms": 4000, "fade_shape": "equal_power"},
    "loop": {"loop": 1},
    "roll": {"roll": {"at": 6, "beats": 4, "slice": 0.5}},
    "late_roll": {"roll": {"at": 8, "beats": 4, "slice": 1}},
    "gate": {"gate": {"at": 5, "beats": 16, "every": 1, "open": 0.5}},
    "brake": {"brake": {"at": 8, "beats": 4}},
    "spinback": {"spinback": {"at": 8, "beats": 4}},
    "early_brake": {"brake": {"at": 3, "beats": 2}},
    "spinup": {"spinup": {"beats": 4}},
    "reverse": {"reverse": True},
    "polarity": {"polarity": -1},
    "parts": {"moves": {"voice.echo": [[1, -6]], "drums": [[1, -3]]}},
}
CLASH = {frozenset(p) for p in (("brake", "spinback"), ("early_brake", "spinback"), ("early_brake", "brake"),
                                ("roll", "late_roll"), ("roll", "reverse"), ("late_roll", "reverse"))}


@pytest.fixture(scope="module")
def songs():
    return {"01": _tones()}


def _plays(names, songs, stops=False):
    play = {k: v for n in names for k, v in FIELDS[n].items()}
    score = _score(**play)
    if stops:
        score["stops"] = [[8.5, 9]]
    refused, _ = engine.sc.check(score, songs, RATE)
    assert not refused, refused
    out = engine.render(score, songs).audio
    assert len(out) == 8 * BAR and np.isfinite(out).all() and np.abs(out).max() <= 1.0
    return out


@pytest.mark.parametrize("pair", [p for p in combinations(FIELDS, 2) if frozenset(p) not in CLASH], ids="+".join)
def test_two_fields_together_render(songs, pair):
    _plays(pair, songs, stops="brake" in pair or "spinback" in pair)


@pytest.mark.parametrize("stopper", ["brake", "spinback"])
def test_everything_at_once_renders(songs, stopper):
    out = _plays(("fades", "loop", "late_roll" if stopper == "brake" else "roll", "gate", stopper, "spinup", "polarity",
                  "parts"), songs, stops=True)
    assert np.abs(out[2 * BAR:5 * BAR]).max() > 0.05


def test_a_brake_inside_the_spin_up_is_refused_in_words(songs):
    refused, _ = engine.sc.check(_score(spinup={"beats": 8}, brake={"at": 2, "beats": 2}), songs, RATE)
    assert refused and "spin-up is over" in refused[0]
