"""The two mix shapes the customer can pick (low to high, high to low) order songs by energy AND BPM.

Profiles are the set-plan numbers (BPM, energy, key) of 40 analysed songs, no titles or audio
(tests/golden/set_profiles.json). They establish the behaviour of the planner on these sets: that the
BPM co-key (``BPM_SHAPE_WEIGHT``) does not cost neighbour gaps or the energy trend, and that the
customer's direction holds even when a tempo gap cannot be avoided, not that the order sounds good."""
from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np
import pytest
from scipy.stats import spearmanr

from djai.lean import setplan
from djai.lean.web.request_parse import SHAPE_TEXT, parse_request

PROFILES = [dict(p, title=p["id"]) for p in json.loads((Path(__file__).parent / "golden" / "set_profiles.json").read_text())]
OLD_BPM_WEIGHT = 0.4        # the weight before the change: tempo was only a secondary tie-breaker


def _sets() -> dict[str, list[dict]]:
    rng = random.Random(11)
    return {
        "wide8": rng.sample(PROFILES, 8),
        "mid8": rng.sample([p for p in PROFILES if 95 <= p["bpm"] <= 125], 8),
        "slow8": rng.sample([p for p in PROFILES if 82 <= p["bpm"] <= 101], 8),
    }


SETS = _sets()


def _plan(songs: list[dict], shape: str, weight: float) -> list[dict]:
    by = {p["id"]: p for p in songs}
    return [by[i] for i in setplan.plan_order(songs, energy_shape=shape, bpm_shape_weight=weight)["order"]]


# Eight songs in two tempo groups (97-100 and 117-120 BPM); one song ramps 103 to 111 BPM and is the only link
# between them, so high to low cannot avoid one gap over 10 BPM. It used to be planned low to high instead.
ONE_WAY_BRIDGE = ["19", "28", "21", "16", "13", "18", "23", "37"]


def _gaps(order: list[dict]) -> list[float]:
    return [setplan.pair_gap(a, b)[0] for a, b in zip(order, order[1:])]


def _trend(values: list[float], shape: str) -> float:
    """Spearman rank correlation of ``values`` with the position (build) or the reversed position (descend)."""
    n = len(values)
    rank = {i: r for r, i in enumerate(sorted(range(n), key=lambda i: values[i]))}
    pos = list(range(n)) if shape == "build" else list(range(n))[::-1]
    mu = (n - 1) / 2
    return (sum((rank[i] - mu) * (pos[i] - mu) for i in range(n)) / sum((i - mu) ** 2 for i in range(n)))


@pytest.fixture(scope="module")
def plans():
    """{(set, shape): (old order, new order)}: planned once for every test below."""
    return {(name, shape): (_plan(songs, shape, OLD_BPM_WEIGHT), _plan(songs, shape, setplan.BPM_SHAPE_WEIGHT))
            for name, songs in SETS.items() for shape in ("build", "descend")}


@pytest.mark.slow
@pytest.mark.parametrize("shape", ["build", "descend"])
@pytest.mark.parametrize("name", list(SETS))
def test_neighbour_bpm_gaps_are_not_worse_than_before(plans, name, shape):
    old, new = plans[(name, shape)]
    assert sorted(p["id"] for p in new) == sorted(p["id"] for p in SETS[name])        # every song is placed
    assert sum(g > 10 for g in _gaps(new)) <= sum(g > 10 for g in _gaps(old))
    assert sum(_gaps(new)) / (len(new) - 1) <= sum(_gaps(old)) / (len(old) - 1) + 1e-9   # mean |dBPM|


@pytest.mark.parametrize("shape", ["build", "descend"])
@pytest.mark.parametrize("name", list(SETS))
@pytest.mark.slow
def test_energy_follows_the_shape_and_is_not_worse_than_before(plans, name, shape):
    old, new = plans[(name, shape)]
    t_new = _trend([p["energy"] for p in new], shape)
    assert t_new >= 0.5, (name, shape, t_new)
    assert t_new >= _trend([p["energy"] for p in old], shape) - 0.1


@pytest.mark.parametrize("shape", ["build", "descend"])
def test_the_co_key_makes_tempo_follow_the_shape_on_a_mid_tempo_set(plans, shape):
    old, new = plans[("mid8", shape)]
    assert _trend([p["bpm"] for p in new], shape) > _trend([p["bpm"] for p in old], shape)
    assert _trend([p["bpm"] for p in new], shape) >= 0.8


@pytest.mark.parametrize("shape", ["build", "descend"])
def test_the_second_half_is_higher_for_low_to_high_and_lower_for_high_to_low(plans, shape):
    for name in SETS:
        e = [p["energy"] for p in plans[(name, shape)][1]]
        first, second = sum(e[:len(e) // 2]), sum(e[len(e) // 2:])
        assert (second > first) if shape == "build" else (first > second), (name, e)


def test_high_to_low_holds_its_direction_and_accepts_the_one_gap_it_cannot_avoid():
    songs = [p for p in PROFILES if p["id"] in ONE_WAY_BRIDGE]
    order = _plan(songs, "descend", setplan.BPM_SHAPE_WEIGHT)
    energy = [p["energy"] for p in order]
    assert _trend(energy, "descend") >= 0.5
    assert sum(energy[:4]) > sum(energy[4:])
    assert sum(g > 10 for g in _gaps(order)) == 1        # accepted, not traded for a rising order
    assert _trend([p["energy"] for p in _plan(songs, "build", setplan.BPM_SHAPE_WEIGHT)], "build") >= 0.5


@pytest.mark.parametrize("shape", ["build", "descend"])
def test_the_chosen_direction_holds_on_random_sets(shape):
    """Property sweep: whatever the tempo groups of a random set, the energy trend never runs against the choice.
    Energies inside the measurement noise count as ties, as in the planner."""
    rng = random.Random(2026)
    for _ in range(5):
        songs = rng.sample(PROFILES, rng.randint(6, 7))
        energy = [round(p["energy"] / setplan.ENERGY_NOISE) for p in _plan(songs, shape, setplan.BPM_SHAPE_WEIGHT)]
        trend = spearmanr(np.arange(len(energy)), energy).statistic * (1 if shape == "build" else -1)
        assert np.isnan(trend) or trend >= 0, ([p["id"] for p in songs], trend)


def test_the_planned_shape_is_the_requested_shape():
    songs = [p for p in PROFILES if p["id"] in ONE_WAY_BRIDGE]
    assert setplan.plan_order(songs, energy_shape="descend")["energy_shape"] == "descend"


# ---------------------------------------------------------------- the customer's two choices

@pytest.mark.parametrize("text,shape", [
    ("Low to high", "build"),
    ("Low to high: build the energy, end on a peak", "build"),
    ("High to low", "descend"),
    ("High to low: start strong, end calm", "descend"),
    ("", "build"),
    ("keep my order", "build"),                  # the other moves are gone: no parsing path leads to them
    ("peak in the middle", "build"),
    ("start high, end calm", "descend"),
    ("end with a peak", "build"),
    ("من الأعلى إلى الأدنى", "descend"),
    ("من الأعلى إلى الأدنى: ابدأ بقوة وانتهِ هادئاً", "descend"),     # the Arabic label of high to low
    ("ابدأ بقوة", "descend"),
    ("انتهِ هادئاً", "descend"),
    ("من الأدنى إلى الأعلى", "build"),
    ("من الأدنى إلى الأعلى: تصاعد في الطاقة وانتهِ بذروة", "build"),   # the Arabic label of low to high
    ("تصاعد", "build"),
    ("انتهِ بذروة", "build"),
    ("upbeat start, calm ending", "descend"),                          # energy words set the direction
    ("chill to energetic", "build"),
])
def test_request_text_gives_one_of_two_shapes(text, shape):
    r = parse_request(text, {})
    assert r["shape"] == shape and r["shape_text"] == SHAPE_TEXT[shape]
    assert "open_high" not in r and set(SHAPE_TEXT) == {"build", "descend"}


@pytest.mark.parametrize("text", ["start fast", "make it slower", "128 BPM please", "slow start, fast ending", "higher tempo"])
def test_tempo_words_never_set_the_direction_and_are_declined(text):
    r = parse_request(text, {})
    assert r["shape"] == "build" and r["shape_source"] == "default"
    assert any("sets the tempo" in w for w in r["warnings"])


def test_tempo_words_flag_the_note_for_the_page():
    assert parse_request("make it fast", {})["tempo_ours"] is True
    assert parse_request("low to high", {})["tempo_ours"] is False


def test_a_tempo_word_inside_a_matched_song_title_is_not_a_tempo_request():
    titles = {"01": "Slow Dancing in the Dark", "02": "Other"}
    assert parse_request("end with slow dancing in the dark", titles)["tempo_ours"] is False


def test_both_directions_in_one_request_keep_the_default_and_warn():
    r = parse_request("low to high but also high to low", {})
    assert r["shape"] == "build" and any("both" in w for w in r["warnings"])
