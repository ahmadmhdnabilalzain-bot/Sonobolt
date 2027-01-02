"""Loops of the singer for drops and builds (``producer.voice_loops``), on made signals."""
from __future__ import annotations

import json
import shutil

import numpy as np
import pytest
from test_lean_producer_voice import R, song

from djai.lean.producer import score, voice, voice_loops

needs_rubberband = pytest.mark.skipif(not shutil.which("rubberband"), reason="the rubberband tool is not here")
BEAT = 0.5                                      # seconds at 120
HOOK = ((1, 1, 0.9, 262), (1, 2, 0.9, 294), (1, 3, 0.9, 330), (1, 4, 1.4, 392))        # one bar and a bit, sung three times
OTHER = ((0, 1, 0.9, 220), (0, 2.5, 2.2, 233))


def sung_song(more: tuple = ()):
    notes = [(bar + start - 1, beat, beats, hz) for start in (2, 8, 14) for bar, beat, beats, hz in HOOK]
    notes += [(5 + bar, beat, beats, hz) for bar, beat, beats, hz in OTHER] + [(11, 2, 1.1, 247), (11, 3.5, 1.0, 208)]
    return song(bpm=120, bars=18, notes=notes + list(more))


def test_the_repeated_line_ranks_first_and_every_line_is_cut_in_a_breath():
    s = sung_song()
    found = voice_loops.ranked(s, n=3)
    assert len(found) >= 3 and any(abs(found[0]["from"] - t) < 0.6 for t in (2, 8, 14))
    assert any("returns 2 more times" in w for w in found[0]["why"])
    quiet = voice.hush(voice._kept(s, "voice")[0], voice.PAUSE_DB)
    for f in found:
        for bar in (f["from"], f["to"]):
            at = int(s.at(bar) // 441)
            assert quiet[max(at - 2, 0):at + 2].all(), f                    # nothing is sung where it is cut
    assert all(a["score"] >= b["score"] - voice_loops.TIE for a, b in zip(found, found[1:]))


class Hook:
    where, bars = [2.0], 2


class Known:
    tunes = {"hook": Hook()}
    sections: list = []


@needs_rubberband
def test_every_shape_goes_into_a_score_as_it_is():
    s = sung_song(more=((17, 1, 2.5, 349),))                                   # a short line that starts on a beat
    line = voice_loops.ranked(s)[0]
    made = voice_loops.shapes(s, line, drop=17, material=Known())
    assert set(voice_loops.SHAPES) == set(made)
    call = made["call and answer"]["tracks"][0]["play"]
    assert call[0]["take"] == call[1]["take"] and call[1]["at"] - call[0]["at"] >= 2 * (call[0]["take"][1] - call[0]["take"][0]) - 1
    assert len(made["turn"]["tracks"][0]["play"]) == 1 and made["straight"]["tracks"][0]["play"][0]["take"][1] >= line["to"]
    names = []
    for name, part in made.items():
        tracks = part["tracks"] + ([voice_loops.lower(part["tracks"][0])] if part["tracks"][0].get("part") == "voice" else [])
        own = [{"name": "voice", "part": "voice", "play": [{"take": [1, 2], "at": 1}]}]      # the score's own singer beside it
        whole = {"bpm": 124, "bars": 48, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 49, "energy": 1}],
                 "chops": part["chops"], "tracks": own + tracks}
        assert score.check(whole, {"bars": s.bars, "parts": ["voice", "melody"], "tunes": ["hook"]}) == [], name
        assert all("sound" not in t or not t["sound"].startswith("lead.") for t in tracks)              # no synth answers
        names += [t["name"] for t in part["tracks"]]
    assert "voice" not in names
    answer = made["answered by the hook"]["tracks"][1]
    assert answer["part"] == "melody" and answer["play"][0]["take"] == [2.0, 4.0]
    first = made["whole then halved"]["tracks"][0]["play"]
    assert abs(first[0]["at"] - 17) < 0.6 and first[1]["at"] - first[0]["at"] >= 1
    build = made["build"]["tracks"][0]["play"][0]
    assert (build["from"], build["to"]) == (9, 17) and [sum(n[0] == k for n in build["notes"]) for k in (1, 3, 5, 7)] == [1, 2, 4, 8]


@needs_rubberband
def test_a_build_is_as_long_as_asked_and_the_second_one_differs():
    s = sung_song()
    line = voice_loops.ranked(s)[0]
    one, two = (voice_loops.shapes(s, line, drop=d, bars=8, variant=v)["build"] for d, v in ((17, 0), (33, 1)))
    assert one["tracks"][0]["name"] != two["tracks"][0]["name"] and set(one["chops"]) != set(two["chops"])
    a, b = (p["tracks"][0]["play"][0] for p in (one, two))
    assert a["bars"] == 8 and (a["from"], a["to"]) == (9, 17)
    assert [n[1:3] for n in a["notes"]] != [n[1:3] for n in b["notes"]]
    assert max(n[1] for n in b["notes"] if n[0] == 8) <= 12                   # the second stops a beat before the drop
    with pytest.raises(ValueError):
        voice_loops.shapes(s, line, drop=17, bars=5)


@needs_rubberband
def test_a_loop_keeps_the_remix_grid_and_the_tool_speaks():
    from djai.lean.producer.sound_registry import Event

    s = sung_song()
    sound = voice.chop(s, {"part": "voice", "from": 2, "beats": 4, "root": 60}, "loop", bpm=150)
    y = sound.make([Event(0, 10, 60, 1, 0)], R, sound.values())
    assert len(y) == int(round(4 * 60 * R / 150))

    class Material:
        song = s
        tunes: dict = {}
        sections: list = []

    said = voice_loops.tool(Material())
    assert said.startswith("Song bars count from 1") and "LINES FOR A DROP" in said and said.count("song bars") >= 3 and len(said) < 2600
    part = json.loads(voice_loops.tool(Material(), line=1, shape="build", drop=17))
    assert part["chops"]["loop_17"]["beats"] == 4
    with pytest.raises(ValueError):
        voice_loops.tool(Material(), line=1, shape="jazz")


@needs_rubberband
def test_the_words_are_shown_a_listener_only_counts_them_and_the_clips_are_made(tmp_path):
    import dataclasses
    import json as js

    words = [{"start": 2.1 + 0.5 * k, "end": 2.5 + 0.5 * k, "word": w} for k, w in enumerate("one two three four".split())]
    (tmp_path / "words.json").write_text(js.dumps(words))
    s = dataclasses.replace(sung_song(), folder=tmp_path)

    class Material:
        song = s
        tunes: dict = {}
        sections: list = []
        rate, bpm, bars, parts, folder = R, 120.0, 18, ["voice"], tmp_path
        cents, groove = 0, None

        def facts(self):
            return {"bars": 18, "parts": ["voice"], "tunes": []}

        def take(self, part, a, b, bpm, stretch=1, pitch=0):
            return voice.take(self.song, part, a, b, bpm, stretch, pitch)

    found = voice_loops.ranked(s, n=5)
    first = next(f for f in found if f["from"] < 2.5)
    assert first["words"] == "one two three four" and '"one two three four"' in voice_loops.tool(Material())
    order = [(f["from"], f["to"]) for f in found]
    counted = voice_loops.heard(s, [{"from": first["from"], "to": first["to"], "words": "One, too three four!"}])
    assert counted == [{"from": first["from"], "to": first["to"], "of": 4, "made_out": 3}]
    again = voice_loops.ranked(s, n=5)
    assert [(f["from"], f["to"]) for f in again] == order                      # it orders nothing
    assert "a listener made out 3 of its 4 words" in next(f for f in again if f["from"] < 2.5)["why"]
    got = voice_loops.listening(Material(), 124, n=2)
    assert len(got["lines"]) == 2 and len(got["voice"]) == 2 and "words" in got["question"]
    bar = 4 * 60 * R / 124
    assert all(abs(len(row[kind]) - 8 * bar) < 2 and 0.05 < np.abs(row[kind]).max() <= 1.0 for row in got["lines"] for kind in ("drop", "build"))
    for raw, new in got["voice"]:
        assert raw.shape == new.shape and abs(np.sqrt(np.mean(new ** 2)) / np.sqrt(np.mean(raw ** 2)) - 1) < 0.01


def test_near_equal_scores_give_way_to_the_hook_then_to_what_returns_most():
    s = sung_song()

    def line(at, score, hook=False, returns=0):
        return {"from": at, "to": at + 1.0, "score": score, "hook": hook, "returns": returns, "why": []}

    s.__dict__["_producer_lines"] = [line(1, 5.4), line(3, 5.29, hook=True), line(5, 5.2, returns=2), line(7, 4.0, hook=True)]
    found = voice_loops.ranked(s, n=4)
    assert [f["from"] for f in found] == [3, 5, 1, 7]
    assert "0.11 higher" in found[0]["why"][-1] and "hook or chorus" in found[0]["why"][-1]
    assert "returns more often" in found[1]["why"][-1]
    s.__dict__["_producer_lines"] = [line(1, 7.0), line(3, 5.29, hook=True)]              # clearly better: a verse line wins
    assert voice_loops.ranked(s, n=2)[0]["from"] == 1
    assert voice_loops._sentence([(1.0, 3.0)], 1.0, 3.0) == "a whole sentence" and "piece" in voice_loops._sentence([(1.0, 3.0)], 2.0, 3.0)
    assert "la la" not in voice_loops.table([dict(line(1, 5.0), words="la la")], words=False)


def test_a_short_piece_starts_on_the_beat_or_stays_out():
    s = song(bpm=120, bars=8, notes=[(2, 1, 1.5, 262), (4, 2.5, 1.5, 294)])          # on beat 1; on the "and" of beat 2
    assert voice_loops.on_beat(s, 1.75, 2.75) and not voice_loops.on_beat(s, 4.0, 5.0) and not voice_loops.on_beat(s, 6, 7)
    assert all(voice_loops.on_beat(s, p["from"], p["to"]) and p["from"] < 3 for p in voice_loops.pieces(s, {"from": 4.0, "to": 5.0}))


def test_no_build_under_eight_bars_is_offered():
    assert min(voice_loops.BUILDS) >= 8
    s = sung_song()
    line = voice_loops.ranked(s)[0]
    with pytest.raises(ValueError):
        voice_loops.shapes(s, line, drop=17, bars=4)
    build = voice_loops.shapes(s, line, drop=17)["build"]["tracks"][0]["play"][0]
    assert build["to"] - build["from"] >= 8 and build["bars"] >= 8



def test_every_place_of_the_hook_is_ranked_cleanest_first_with_its_fade(monkeypatch):
    from types import SimpleNamespace

    from djai.lean.producer import take_clean

    s = song(bpm=120, bars=16, notes=[(2, 4, 2.0, 262), (3, 3, 1.2, 294), (4, 1, 1.8, 262),            # sung across bar 3
                                      (7, 1, 1.6, 262), (7, 3, 0.9, 294), (8, 1, 1.6, 262),            # silent round its cuts
                                      (10, 4, 1.06, 220), (11, 1.06, 1.8, 330), (12, 1, 1.8, 262)])    # the vowel before runs 30 ms on
    drums = {}
    monkeypatch.setattr(take_clean, "take_drums",
                        lambda m, part, a, b, hz=None: {"state": drums.get(a, "ok"), "share": 0.0, "quiet_share": 0.0})
    material = SimpleNamespace(song=s, hook_places=lambda use: [(3.0, 5.0), (7.0, 9.0), (11.0, 13.0)])
    got = voice_loops.hook_order(material)
    assert {(p["from"], p["to"]) for p in got} >= {(7.0, 9.0), (7.0, 8.0), (8.0, 9.0), (3.0, 5.0), (3.0, 4.0), (11.0, 12.0)}
    whole = {p["from"]: p for p in got if p["whole"]}
    order = [p["from"] for p in got if p["whole"]]
    assert order == [7.0, 11.0, 3.0]
    assert whole[7.0]["start"] == "silent" and whole[7.0]["end"] == "gap" and whole[7.0]["fade"] == [0.0, 0.0]
    assert whole[11.0]["start"] == "faded" and 0.02 < whole[11.0]["fade"][0] <= voice_loops.ON_BEAT
    assert whole[3.0]["start"] == "through"
    drums[7.0] = drums[8.0] = "fault"                                  # old drums go last, however clean its cuts
    again = voice_loops.hook_order(material)
    assert [p["from"] for p in again if p["whole"]] == [11.0, 3.0, 7.0] and again[-1]["drums"] == "fault"


def test_a_bar_with_next_to_no_singing_is_ranked_after_the_sung_ones(monkeypatch):
    from types import SimpleNamespace

    from djai.lean.producer import take_clean

    s = song(bpm=120, bars=8, notes=[(3, 1, 0.4, 262),                                              # a blip in a silent bar
                                      (5, 1, 0.9, 262), (5, 2, 0.9, 294), (5, 3, 0.9, 330)])         # a sung one
    monkeypatch.setattr(take_clean, "take_drums", lambda *a, **k: {"state": "ok", "share": 0.0, "quiet_share": 0.0})
    got = voice_loops.hook_order(SimpleNamespace(song=s, hook_places=lambda use: [(3.0, 4.0), (5.0, 6.0)]))
    assert [(p["from"], p["sung"] < voice_loops.SUNG_LEAST) for p in got] == [(5.0, False), (3.0, True)]


def test_every_place_of_the_hook_comes_with_the_pauses_round_it(monkeypatch):
    from types import SimpleNamespace

    from djai.lean.producer import take_clean

    s = song(bpm=120, bars=10, notes=[(3, 3, 2.9, 262), (4, 3, 0.8, 294), (7, 1, 0.8, 262)])      # bar 3 beat 3 into bar 4
    monkeypatch.setattr(take_clean, "take_drums", lambda *a, **k: {"state": "ok", "share": 0.0, "quiet_share": 0.0})
    piece = voice_loops.hook_order(SimpleNamespace(song=s, hook_places=lambda use: [(4.0, 5.0)]))[0]
    assert piece["end"] == "gap" and piece["start"] == "through"
    before, after = piece["pause"]                                 # where a longer take may begin and end in silence
    assert before < 3.5 and after >= 5.0 and {before, after} <= set(voice.cut_points(s))
    assert voice.cut_clean(s, before, after)
