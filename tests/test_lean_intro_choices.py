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
