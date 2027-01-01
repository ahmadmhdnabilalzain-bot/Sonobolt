"""The map of the drums (DJAI-683): each sound placed by measured features, and "the same but shorter" answered from them."""
import numpy as np
import pytest

from djai.lean.producer import drum_map as D

RATE = 44100


def hit(hz=60.0, tau=0.1, noise=0.0, seconds=0.6, seed=0):
    t = np.arange(int(seconds * RATE)) / RATE
    x = np.sin(2 * np.pi * hz * t) * np.exp(-t / tau) + noise * np.random.default_rng(seed).standard_normal(len(t)) * np.exp(-t / tau)
    return np.stack((x, x), 1).astype(np.float32) * 0.5


def test_features_say_which_is_longer_heavier_brighter_and_noisier():
    base, longer, bright, noisy = (D.features(x, RATE) for x in (hit(), hit(tau=0.25), hit(hz=3000), hit(noise=0.5)))
    assert longer["length"] > 1.8 * base["length"]
    assert base["weight"] > bright["weight"] + 10 and bright["bright"] > base["bright"] + 3
    assert noisy["noise"] > base["noise"] + 6
    assert base["pitch"] == pytest.approx(60, rel=0.03) and noisy["length"] == pytest.approx(base["length"], rel=0.3)


def table():
    def row(role="kick", weight=-1.0, length=0.30, bright=7.0, noise=-40.0, punch=8.0, pitch=50.0):
        return {"role": role, "weight": weight, "length": length, "bright": bright, "noise": noise, "punch": punch, "pitch": pitch}

    return {"kit.a": row(), "k.short": row(length=0.15, punch=8.5), "k.short_dull": row(length=0.15, bright=5.0, weight=-3.0),
            "k.long": row(length=0.7), "k.hard": row(punch=12.0, length=0.29), "c.dark": row(role="snare", bright=8.0, length=0.15)}


def test_shorter_gives_the_nearest_of_those_that_are_shorter():
    names = [n for n, _ in D.nearest("kit.a", ["shorter"], table=table())]
    assert names == ["k.short", "k.short_dull"]


def test_two_wishes_ask_for_both_and_no_other_role_comes_in():
    assert [n for n, _ in D.nearest("kit.a", ["harder", "shorter"], table=table())] == []
    assert [n for n, _ in D.nearest("kit.a", ["harder"], table=table())] == ["k.hard"]
    assert "c.dark" not in [n for n, _ in D.nearest("kit.a", [], table=table(), n=9)]


def test_the_answer_is_words_with_the_same_sounds_own_knobs():
    said = D.find("kit.club_kick", ["shorter", "harder"])
    assert "kit.club_kick" in said and "length" in said and "drive" in said
    assert "no sound" in D.find("kit.nothing", []) and "shorter" in D.find("kit.club_kick", ["purple"])


def test_the_table_of_the_repository_places_every_kit_sound():
    from djai.lean.producer import sounds_kits

    rows = D.table()
    assert not [f"kit.{s}_{p}" for s in sounds_kits.K.KICKS for p in ("kick", "clap", "hat", "openhat", "shaker", "ride", "perc") if f"kit.{s}_{p}" not in rows]
