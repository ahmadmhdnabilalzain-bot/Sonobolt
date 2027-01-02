"""Which instruments are offered for a song's instrumental tune: facts in, at most three out, or none. Made songs only."""
import dataclasses
import types

import pytest

from djai.lean.producer import instrument_fit as fit
from djai.lean.producer import sound_registry


@pytest.fixture(autouse=True)
def all_here(monkeypatch):
    every = {name: dataclasses.replace(s, ready=lambda: True) for name, s in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: every)
    return every


def song(pitches, steps=(1, 3, 5, 7, 9, 11, 13, 15), bpm=120.0, maqam=None, part="melody", state="sure"):
    raw = [[1, s, 2, p, 0.8] for s, p in zip(steps, pitches)]
    return types.SimpleNamespace(bpm=bpm, maqam=maqam, figure={"part": part, "bars": 1, "raw": raw, "take": [9, 10], "state": state})


MAQAM = ["G4", "A4", "B4-50", "C5", "B4-50", "A4", "G4", "F4"]
PLAIN = ["C4", "E4", "G4", "C5", "G4", "E4", "D4", "C4"]


def test_a_tune_with_quarter_tones_goes_to_instruments_that_can_give_them(all_here):
    found = fit.best(song(MAQAM))
    assert found and len(found) <= 3 and found[0]["sound"] == "zither.qanun"
    assert not {f["sound"] for f in found} & {"piano.house", "guitar.nylon", "mallet.marimba", "mallet.balafon"}
    for f in found:
        sound = all_here[f["sound"]]
        assert sound.low <= 65 + 12 * f["octave"] and 72 + 12 * f["octave"] <= sound.high
        assert f["play"] == {"under": "melody", "song": [9, 10], "octave": f["octave"]} and "quarter tones" in f["reason"]
        assert f["values"] in ({}, {"ornament": 0.0, "loose": 0.0})


def test_a_plain_tune_and_what_the_original_plays():
    plain = [f["sound"] for f in fit.best(song(PLAIN))]
    assert "zither.qanun" not in plain and {"guitar.nylon", "piano.house"} <= set(plain)
    heard = fit.best(song(PLAIN), originals=["solo violin", "drums"])
    assert heard[0]["sound"].startswith("strings.violin") and "family" in heard[0]["reason"]


def test_nothing_is_offered_where_nothing_fits_and_never_for_a_sung_line():
    assert fit.best(song(MAQAM, part="voice")) == []                                   # the singer's line stays the singer's
    assert fit.best(song(MAQAM, part="bass")) == []
    assert fit.best(types.SimpleNamespace(bpm=120.0, maqam=None, figure=None)) == []
    assert fit.best(song(["C1", "C7"] * 4)) == []                                      # wider than any of them reaches
    assert fit.octave_for(40, 45, 60, 90) == 2 and fit.octave_for(40, 100, 60, 90) is None


def test_an_instrument_whose_recordings_are_away_is_not_offered(monkeypatch, all_here):
    every = dict(all_here) | {"zither.qanun": dataclasses.replace(all_here["zither.qanun"], ready=lambda: False)}
    monkeypatch.setattr(sound_registry, "sounds", lambda: every)
    assert "zither.qanun" not in {f["sound"] for f in fit.best(song(MAQAM))}
