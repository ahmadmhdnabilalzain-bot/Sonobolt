"""The score's fields together, two at a time and all at once (DJAI-560): each single field had its test, and a real score
still crashed on fades with a spinback. Synthetic songs: it renders, at the right length, with no broken number."""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import check_score, engine  # noqa: E402
from test_lean_booth_controls import BAR, RATE, _kick, _level, _score, _tones  # noqa: E402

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
    "parts": {"moves": {"voice.echo": [[1, -6]], "beat": [[1, -3]]}},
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


def _shot_score(**shot):
    score = _score(moves={p: [[1, -60]] for p in ("voice", "music", "beat")})
    score["shots"] = [{"song": "01", "part": "voice", "from": 2, "beats": 1, "at": [3], **shot}]
    return score


def _pitch(x):
    mono = x.mean(1)
    return np.argmax(np.abs(np.fft.rfft(mono * np.hanning(len(mono))))) * RATE / len(mono)


def test_a_shot_plays_a_tune_from_one_note(songs):
    out = _render_shot(_shot_score(at=[3, 4, 5], key=[0, 7, 12]), songs)
    for bar, semitones in ((3, 0), (4, 7), (5, 12)):
        here = out[(bar - 1) * BAR + 2000:(bar - 1) * BAR + BAR // 4 - 2000]
        assert _pitch(here) == pytest.approx(1000 * 2 ** (semitones / 12), rel=0.02)


def _render_shot(score, songs):
    refused, _ = engine.sc.check(score, songs, RATE)
    assert not refused, refused
    return engine.render(score, songs, limit=False).audio


def test_a_shot_fitted_to_the_mix_lasts_its_beats_there_and_takes_filter_echo_and_fades_together(songs):
    score = _shot_score(beats=4, time="mix", key=3, lp=8000, hp=200, echo=-3, echo_beats=1, fade_in_ms=200, fade_out_ms=200)
    score["tempo"] = [[1, 132]]
    out = _render_shot(score, songs)
    bar = engine.sc.frame(engine.sc.tempo_map(score, RATE), 2)
    assert np.abs(out[2 * bar + bar // 2:2 * bar + bar // 2 + 500]).max() > 0.02          # still sounding half way
    assert 0 < np.abs(out[2 * bar:2 * bar + 500]).max() < 0.5 * np.abs(out[2 * bar + bar // 2:][:500]).max()
    assert np.abs(out[3 * bar + 1000:3 * bar + 3000]).max() > 0.005                       # its echo, a beat after its end
    assert len(out) == 8 * bar or abs(len(out) - 8 * bar) <= 8


@pytest.mark.parametrize("shot, words", [({"part": "drums"}, "no drums control"),
                                         ({"key": [1, 2]}, "one for each place"), ({"time": "half"}, "time is"),
                                         ({"lp": 30}, "lp from"), ({"echo_beats": 9}, "echo_beats is from")])
def test_a_shot_setting_that_cannot_be_played_is_refused_in_words(songs, shot, words):
    refused, _ = engine.sc.check(_shot_score(**shot), songs, RATE)
    assert refused and words in refused[0]


def _two(**second):
    score = _score(bars=8)
    score["plays"].append({"id": "b", "song": "01", "from": 1, "at": 3, "bars": 4, **second})
    score["plays"][0]["moves"] = {"level": [[1, -60]]}
    return score


def test_nudge_moves_the_whole_play_by_its_milliseconds_with_a_loop_and_a_brake(songs):
    spec = dict(loop=1, brake={"at": 6, "beats": 4}, fade_in_ms=200)
    plain, late = (_render_shot(_two(nudge_ms=ms, **spec), songs) for ms in (0, 30))
    n = int(0.030 * RATE)
    part = slice(3 * BAR, 4 * BAR)
    assert np.abs(late[part.start + n:part.stop + n] - plain[part]).max() < 0.02


def test_the_findings_give_the_kick_error_at_both_ends_of_an_overlap():
    from djai.lean.booth import check_score

    songs = {"01": _kick("01")}

    score = _score(bars=8)
    score["plays"].append({"id": "b", "song": "01", "from": 1, "at": 3, "bars": 4, "nudge_ms": 24})
    done = engine.render(score, songs)
    notes = [c for c in check_score.check_score(score, songs, done) if c.name == "kick_offset"]
    assert len(notes) == 1 and notes[0].advisory and "median +24 ms" in notes[0].why and "nudge the second by -24 ms" in notes[0].why


@pytest.mark.parametrize("of", ["kick", "voice"])
def test_a_play_ducks_under_anothers_kick_or_voice_and_comes_back(songs, of):
    score = _score(bars=8)
    score["plays"].append({"id": "b", "song": "01", "from": 1, "at": 3, "bars": 2,
                           "moves": {p: [[3, -60]] for p in ("music", "beat" if of == "voice" else "voice")}})
    first = {score["plays"][0]["id"]}                                    # the ducked play alone
    plain = engine.render(score, songs, only=first, limit=False).audio
    score["plays"][0].update(duck={"under": "b", "of": of, "depth_db": 12, "release_ms": 100}, loop=4, fade_out_ms=500)
    assert not engine.sc.check(score, songs, RATE)[0]
    out = engine.render(score, songs, only=first, limit=False).audio
    on_beat = slice(2 * BAR + 100, 2 * BAR + 2300)                                     # only the first play has a bass
    assert _level(out[on_beat], 55) < 0.4 * _level(plain[on_beat], 55)
    after = slice(6 * BAR, 6 * BAR + BAR // 2)
    assert _level(out[after], 55) > 0.9 * _level(plain[after], 55)


@pytest.mark.parametrize("duck, words", [({"under": "a", "of": "kick", "depth_db": 6}, "another play"),
                                         ({"under": "b", "of": "snare", "depth_db": 6}, "of is one of"),
                                         ({"under": "b", "of": "kick", "depth_db": 60}, "depth_db is")])
def test_a_duck_that_cannot_be_played_is_refused_in_words(songs, duck, words):
    score = _two()
    score["plays"][0]["duck"] = duck
    refused, _ = engine.sc.check(score, songs, RATE)
    assert refused and words in refused[0]


@pytest.mark.parametrize("kind", ["shot", "scratch"])
def test_the_music_makes_room_for_a_shot_or_a_scratch(songs, kind):
    thrown = {"shot": {"shots": [{"song": "01", "part": "voice", "from": 1, "beats": 4, "at": [3]}]},
              "scratch": {"scratches": [{"at": 3, "song": "01", "part": "music", "cue_bar": 2,
                                         "spec": {"beats": 4, "pattern": "chirp"}}]}}[kind]
    score = _score(bars=8)
    score.update(thrown)
    plain = engine.render(score, songs, only={score["plays"][0]["id"]}, limit=False).audio
    score["plays"][0]["duck"] = {"under": f"{kind} 1", "depth_db": 12, "release_ms": 100}
    out = engine.render(score, songs, only={score["plays"][0]["id"]}, limit=False).audio
    before, during, after = (slice(k * BAR, k * BAR + BAR // 2) for k in (1, 2, 5))
    assert _level(out[before], 55) == pytest.approx(_level(plain[before], 55), rel=0.02)
    assert _level(out[during], 55) < 0.5 * _level(plain[during], 55)
    assert _level(out[after], 55) > 0.9 * _level(plain[after], 55)
    check_score.check_score(score, songs, engine.render(score, songs))          # and the finished mix can be checked
    score["plays"][0]["duck"]["under"] = f"{kind} 2"
    refused, _ = engine.sc.check(score, songs, RATE)
    assert "a scratch or a shot of this score" in refused[0]
