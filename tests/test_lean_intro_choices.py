"""The intros one song offers and building a chosen one (DJAI-533): synthetic stubs, the default left alone."""
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import groove_build, groove_loop


@pytest.fixture
def built(monkeypatch):
    calls = []

    def build(song, **kw):
        calls.append(kw)
        return SimpleNamespace(report={"usable": True}, window_bar=4, window_bars=4, source="mix", entry_bar=3)

    beat = SimpleNamespace(reinforce=lambda groove, song: "with an added beat")
    monkeypatch.setattr(groove_build, "_module", lambda name: beat if name == "beat_layer" else SimpleNamespace(build=build))
    monkeypatch.setattr(groove_build, "_cleaned", lambda song, loop, trace: "clean")
    monkeypatch.setattr(groove_build, "_with_beat", lambda song, groove, trace, seed, swap=True: SimpleNamespace(source="mix", swap=swap))
    monkeypatch.setattr(groove_build, "_verse", lambda song: {})
    monkeypatch.setattr(groove_build, "_scene", lambda song: {})
    return calls


@pytest.mark.parametrize("beat, expected", [({}, "laid as chosen"), ({"beat": "none"}, "clean"),
                                            ({"beat": "added"}, "with an added beat")])
def test_a_choice_is_built_as_chosen_and_its_beat_as_asked(built, beat, expected):
    choice = {"tier": "d", "segments": [[4, 4, "mix"]] * 2, "melody": True, "chosen": True, **beat}
    groove, loop = groove_build.first_groove(SimpleNamespace(), 8, [], 0, choice)
    got = "laid as chosen" if getattr(groove, "swap", None) is False else groove
    assert got == expected and built == [{"n_bars": 8, "window": choice}] and loop is not None


def test_an_unknown_beat_choice_is_an_error_not_another_intro(built):
    with pytest.raises(ValueError):
        groove_build.first_groove(SimpleNamespace(), 8, [], 0, {"segments": [], "beat": "loud"})


def test_without_a_choice_the_engine_is_asked_as_before(built):
    groove, _ = groove_build.first_groove(SimpleNamespace(report={}), 8, [], 0)
    assert built == [{"n_bars": 8}] and groove.swap is True


def test_kick_beats_counts_the_beats_the_low_drum_strikes():
    rate, bar = 44100, 88200
    song = SimpleNamespace(rate=rate, bars=2, bar=bar, at=lambda b: b * bar)
    drums = np.zeros((2 * bar + rate, 2), np.float32)
    t = np.arange(int(.1 * rate)) / rate
    kick = (np.sin(2 * np.pi * 60 * t) * np.exp(-t / .03)).astype(np.float32)
    for beat in range(4):                                  # bar 0: every beat; bar 1: nothing
        drums[beat * bar // 4 + 10:][:len(kick)] += kick[:, None]
    assert groove_loop._kick_beats(drums, song) == [4, 0]


def test_the_entry_alternative_is_the_bar_that_puts_the_band_on_a_phrase():
    states = ["full"] * 3 + ["none"] * 10 + ["full"] * 8
    ph = SimpleNamespace(entry=3, states=states, f=SimpleNamespace(bars=len(states)),
                         present={"bass": np.array([False] * 13 + [True] * 8)},
                         song=SimpleNamespace(rate=1, report={}, at=lambda b: b * 2))
    assert [e["bar"] for e in groove_loop.entry_bars(ph)] == [4, 6]          # bars 3 and 5 inside, told from 1


def test_part_levels_are_fitted_on_the_built_bars():
    rate, bar = 8000, 16000
    rng = np.random.default_rng(1)
    layers = {k: rng.standard_normal((8 * bar, 2)).astype(np.float32) * .1 for k in ("drums", "bass", "other")}
    laid = SimpleNamespace(audio=sum(layers.values()), layers=layers, entry_bar=8, report={"reference_bars": [8]})
    built = layers["drums"] + 0.5 * layers["bass"]                          # the melody was taken out in finishing
    song = SimpleNamespace(rate=rate, bars=16, at=lambda b: b * bar,
                           stems={k: np.tile(v, (2, 1)) for k, v in zip(("drums", "bass", "other", "vocals"),
                                                                        [*layers.values(), layers["drums"]])})
    edit = SimpleNamespace(audio=built, beat0=0, rate=rate, bpm=120.0, intro_bars=8)
    rows, explained = groove_build.part_levels(song, laid, edit)
    assert [r["bar"] for r in rows] == list(range(1, 9)) and explained > 30
    assert abs(rows[0]["drums"]) < 0.5 and abs(rows[0]["bass"] + 6) < 0.5 and rows[0]["melody"] < -30


@pytest.mark.parametrize("kwargs, choice", [
    ({}, None),
    ({"beat": "added"}, {"tier": "o", "segments": [[0, 8, "lead"]], "melody": True, "chosen": True, "beat": "added"}),
    ({"entry_bar": 6}, {"tier": "o", "segments": [[0, 8, "lead"]], "melody": True, "chosen": True, "beat": "auto",
                        "entry_bar": 5}),
])
def test_build_choice_passes_the_listed_intro_on(monkeypatch, kwargs, choice):
    seen = {}
    monkeypatch.setattr(groove_build, "build_song", lambda a, b, c, **kw: seen.update(kw) or {})
    listing = [{"id": 0, "choice": None, "tier": "o", "segments": [[0, 8, "lead"]], "melody": "kept"}]
    groove_build.build_choice("s", "d", "o", listing, 0, **kwargs)
    assert seen["intro"] == choice
    with pytest.raises(ValueError):
        groove_build.build_choice("s", "d", "o", listing, 7)

