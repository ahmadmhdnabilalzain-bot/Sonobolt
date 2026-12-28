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


def phrased(sections=(), bars=48, comes_in=14):
    states = ["full"] * 3 + ["none"] * (comes_in - 3) + ["full"] * (bars - comes_in)
    return SimpleNamespace(entry=3, states=states, f=SimpleNamespace(bars=bars),
                           present={"bass": np.array([k >= comes_in for k in range(bars)])},
                           song=SimpleNamespace(rate=1, report={"song_map": {"sections": list(sections)}},
                                                at=lambda b: b * 2))


def test_every_phrase_bar_of_the_band_is_offered_after_the_engines_in_the_first_third():
    # the band comes in on bar 15: bars 3, 7, 11 and 15 are on its phrases, the first third ends at bar 17
    assert [e["bar"] for e in groove_loop.entry_bars(phrased())] == [4, 3, 7, 11, 15]


def test_the_first_chorus_ends_the_entry_bars():
    chorus = [{"label": "chorus", "start_bar": 8}]
    assert [e["bar"] for e in groove_loop.entry_bars(phrased(chorus))] == [4, 3, 7, 11, 15]      # before the band: no end
    chorus = [{"label": "chorus", "start_bar": 8}, {"label": "chorus", "start_bar": 10}]
    assert [e["bar"] for e in groove_loop.entry_bars(phrased(chorus, comes_in=6))] == [4, 3, 7]


def test_without_a_band_only_the_engines_entry_is_offered():
    assert [e["bar"] for e in groove_loop.entry_bars(phrased(comes_in=48))] == [4]


def test_an_entry_bar_alone_builds_the_engines_intro_in_front_of_it(built):
    groove_build.first_groove(SimpleNamespace(report={}), 8, [], 0, {"entry_bar": 6})
    assert built == [{"n_bars": 8, "entry_bar": 6}]


def test_an_entry_is_usable_only_when_no_judged_check_fails(monkeypatch):
    check = lambda name, passed, judged=True, advisory=False: SimpleNamespace(
        name=name, passed=passed, judged=judged, advisory=advisory, why=f"{name} why")
    checks = [check("clicks", True), check("switch_timing", False, judged=False), check("loudness", False, advisory=True),
              check("lyric_before_entry", False, judged=False, advisory=True)]       # nothing sung: does not apply
    seen = []
    monkeypatch.setattr(groove_build, "best_edit",
                        lambda song, trace, **kw: seen.append(kw["intro"]) or ({"checks": checks, "sung": (True, None)}, [], None))
    got = groove_build.entry_facts(None, 7, None)
    assert seen == [{"entry_bar": 6}]
    assert got == {"usable": True, "failed": [], "not_judged": ["switch_timing"],
                   "reasons": ["not clean: nothing failed, but these checks were not judged: switch_timing"]}
    checks.append(check("intro_phrase", False))
    assert groove_build.entry_facts(None, 7, None)["reasons"] == ["intro_phrase: intro_phrase why"]
    assert not groove_build.entry_facts(None, 7, {"checks": checks[-1:], "sung": (True, None)})["usable"]

    lyric = check("lyric_before_entry", True)
    sung = {"checks": [checks[0], lyric], "sung": (True, 6.0)}
    monkeypatch.setattr(groove_build, "best_edit", lambda song, trace, **kw: (sung, [], None))
    assert groove_build.entry_facts(None, 7, None, engine_bar=8)["usable"]
    late = groove_build.entry_facts(None, 11, None, engine_bar=7)          # no lyric check ran: still refused
    assert late["failed"] == ["singing_started"] and "from bar 7" in late["reasons"][0]
    sung["sung"] = (True, None)                                            # an instrumental: any phrase bar may do
    assert groove_build.entry_facts(None, 11, None, engine_bar=7)["usable"]

    for unheard in ((True, 6.0), (False, None)):                           # no lyric check among them
        got = groove_build.usability({"checks": checks[:1], "sung": unheard})
        assert not got["usable"] and got["not_judged"] == ["lyric_before_entry"]
        assert got["reasons"] == [groove_build.NO_LYRIC_CHECK] and got["failed"] == []

    def broken(*a, **k):
        raise RuntimeError("no phrase fits")
    monkeypatch.setattr(groove_build, "best_edit", broken)
    assert groove_build.entry_facts(None, 7, None)["failed"] == ["not_built"]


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
    ({"entry_bar": 6}, {"entry_bar": 5}),
    ({"entry_bar": 6, "beat": "none"}, {"tier": "o", "segments": [[0, 8, "lead"]], "melody": True, "chosen": True,
                                        "beat": "none", "entry_bar": 5}),
])
def test_build_choice_passes_the_listed_intro_on(monkeypatch, kwargs, choice):
    seen = {}
    monkeypatch.setattr(groove_build, "build_song", lambda a, b, c, **kw: seen.update(kw) or {})
    listing = [{"id": 0, "choice": None, "tier": "o", "segments": [[0, 8, "lead"]], "melody": "kept"}]
    groove_build.build_choice("s", "d", "o", listing, 0, **kwargs)
    assert seen["intro"] == choice
    with pytest.raises(ValueError):
        groove_build.build_choice("s", "d", "o", listing, 7)

