"""The set planner keeps the rules it is given and says the ones it cannot (SONOBOLT-VS-PRO: set builder)."""
from __future__ import annotations

import itertools
import random

import pytest

from djai.lean.booth import setbuild
from djai.lean.booth.setbuild import Rules


def row(no, bpm, camelot, energy, labels=()):
    return {"no": no, "bpm": bpm, "camelot": camelot, "notes": {"energy": energy, "labels": list(labels)}, "heard": {}}


CHAIN = [row("01", 92, "8A", 2), row("02", 95, "8A", 3), row("03", 98, "9A", 4, ["crate"]), row("04", 101, "9A", 5, ["crate"]),
         row("05", 104, "10A", 6, ["crate"]), row("06", 108, "10A", 7), row("07", 112, "11A", 8), row("08", 116, "11A", 9)]


def test_the_one_order_that_keeps_every_rule_is_found_in_any_listing():
    for seed in range(3):
        rows = CHAIN[:]
        random.Random(seed).shuffle(rows)
        got = setbuild.plan(rows, Rules(tempo_step=4, key_steps=1, energy="rise"))
        assert got["order"] == [r["no"] for r in CHAIN] and got["broken"] == [] and "rules broken: none" in got["text"]


def test_for_a_small_crate_nothing_breaks_fewer_rules():
    rng = random.Random(7)
    rows = [row(f"{k:02d}", rng.choice([90, 96, 100, 110, 128]), f"{rng.randint(1, 12)}A", rng.randint(1, 10)) for k in range(6)]
    rules = Rules(tempo_step=5, key_steps=1)
    best = min(sum(len(j["broken"]) for j in setbuild.joins(list(p), rules)) for p in itertools.permutations(rows))
    got = setbuild.plan(rows, rules)
    assert sum(len(j["broken"]) for j in got["joins"]) == best and len(got["broken"]) <= best


def test_the_shape_the_crate_the_count_and_the_first_song():
    free = [row(f"{k:02d}", 100, "8A", e) for k, e in enumerate((5, 1, 9, 3, 7, 2, 8, 4), 1)]
    energy = {r["no"]: r["notes"]["energy"] for r in free}
    rise = [energy[n] for n in setbuild.plan(free, Rules(energy="rise"))["order"]]
    assert rise == sorted(rise)
    peak = [energy[n] for n in setbuild.plan(free, Rules(energy="peak"))["order"]]
    top = peak.index(max(peak))
    assert top >= 4 and peak[:top + 1] == sorted(peak[:top + 1]) and peak[top:] == sorted(peak[top:], reverse=True)
    assert setbuild.plan(CHAIN, Rules(label="Crate"))["order"] == ["03", "04", "05"]
    got = setbuild.plan(CHAIN, Rules(), count=3, first="05")
    assert got["order"][0] == "05" and len(got["order"]) == 3


def test_what_cannot_be_kept_or_is_not_known_is_said():
    rows = [row("01", 90, "1A", None), row("02", 150, None, None), row("03", 90, "7B", None)]
    got = setbuild.plan(rows, Rules())
    assert any("tempo steps" in b or "keys" in b for b in got["broken"])
    assert "song 02: no key" in got["unknown"] and "song 01: no energy" in got["unknown"]
    for bad in ({"energy": "up"}, {"tempo_step": 40}):
        with pytest.raises(ValueError):
            Rules(**bad)
    with pytest.raises(ValueError, match="2 to"):
        setbuild.plan(rows[:1], Rules())


def test_half_and_double_time_are_no_step():
    assert setbuild.joins([row("01", 70, "8A", 1), row("02", 140, "8A", 1)], Rules())[0]["tempo_step"] == 0
