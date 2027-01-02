"""The vocal plans (``producer.voice_plan``), on made signals."""
from __future__ import annotations

import json
import shutil

import numpy as np
import pytest
from test_lean_producer_voice import song

from djai.lean.producer import score, voice, voice_chain, voice_plan

needs_rubberband = pytest.mark.skipif(not shutil.which("rubberband"), reason="the rubberband tool is not here")
TUNES = {"a": (262, 294, 330), "b": (392, 349, 330), "c": (220, 247, 208), "d": (440, 466, 415)}


def sung_song():
    """Eight lines of a bar and a half at 120, two bars apart: a b a c d a b c."""
    notes = [(2 + 2 * k, 1 + 2 * i, 1.9, hz) for k, name in enumerate("abacdabc") for i, hz in enumerate(TUNES[name])]
    return song(bpm=120, bars=20, notes=notes)


class Material:
    def __init__(self):
        self.song = sung_song()
        self.tunes: dict = {}
        self.sections: list = []


def test_the_song_is_read_into_lines_and_a_repeat_counts_once():
    s = sung_song()
    lines = voice_plan.song_lines(s)
    assert [line["same_as"] for line in lines] == [None, None, 1, None, None, 1, 2, 4]
    assert voice_plan.share(s, [(1, 21)]) == 1.0
    once = [(lines[i]["from"], lines[i]["to"]) for i in (0, 1, 3, 4)]
    assert voice_plan.share(s, once) > 0.99                                       # each line once is all of it
    assert abs(voice_plan.share(s, once[:1]) - 0.25) < 0.03 and voice_plan.share(s, [(lines[2]["from"], lines[2]["to"])]) > 0.2


def test_the_reading_nearest_the_singers_speed_comes_first_and_says_what_happens():
    s = sung_song()
    assert voice_plan.readings(s, 128)[0]["stretch"] == 1 and "sung whole" in voice_plan.readings(s, 128)[0]["words"]
    assert voice_plan.readings(s, 175)[0]["stretch"] == 2                        # 175 against 120: half the words' speed, not 46 % fast
    assert "fast" in next(r for r in voice_plan.readings(s, 175) if r["stretch"] == 1)["words"]


@needs_rubberband
def test_every_plan_keeps_enough_in_order_and_goes_into_a_score():
    m = Material()
    made = voice_plan.plans(m, 124)
    assert [p["name"] for p in made][:2] == ["A", "B"]
    for p in made:
        assert p["share"] >= voice_plan.KEEP and voice_plan.check(p, m.song) == []
        for kind in ("build", "drop"):                                           # no loop is used twice for the same job
            loops = [s["loop"]["start"] for s in p["sections"] if s["kind"] == kind and s.get("loop")]
            assert len(loops) == len(set(loops))
        assert not any(s.get("loop") and s.get("lines") for s in p["sections"])
        kinds = [s["kind"] for s in p["sections"]]
        assert all(kinds[k - 1] == "build" for k, kind in enumerate(kinds) if kind == "drop")      # every drop has its build
        frag = voice_plan.fragments(m, p)
        whole = {"bpm": 124, "bars": p["sections"][-1]["to"] - 1, "sections": frag["sections"], "chops": frag["chops"], "tracks": frag["tracks"]}
        assert score.check(whole, {"bars": m.song.bars, "parts": ["voice"], "tunes": []}) == []
    assert made[0]["share"] > 0.99 and made[-1]["share"] <= made[0]["share"]
    assert all(p["bars"] * 240 / 124 <= voice_plan.RADIO_S for p in made[1:])


@needs_rubberband
def test_the_faults_of_a_plan_are_measured_on_the_rendered_voice():
    m = Material()
    m.rate, m.bpm, m.bars, m.parts = 44100, 120.0, 20, ["voice"]
    m.cents, m.groove = 0, None
    m.facts = lambda: {"bars": 20, "parts": ["voice"], "tunes": []}
    m.take = lambda part, a, b, bpm, stretch=1, pitch=0: voice.take(m.song, part, a, b, bpm, stretch, pitch)
    plan = voice_plan.plans(m, 124)[0]
    assert "strip" in voice_plan.fragments(m, plan)["tracks"][0]
    got = voice_plan.faults(m, plan, 124)
    assert got["takes"] >= 1 and got["clicks"] == 0 and got["words_cut"] == 0 and got["breaths_cut"] == 0
    assert got["placed_ms"] is not None and got["placed_ms"][1] < 10 and got["jump_db"] is None or got["jump_db"][1] < 6


def test_a_plan_under_seventy_percent_is_refused_with_a_sentence():
    m = Material()
    thin = {"sections": [{"kind": "verse", "from": 1, "to": 9, "lines": [1, 2]}]}
    said = voice_plan.check(thin, m.song)
    assert len(said) == 1 and "keeps 50%" in said[0] and "at least 70%" in said[0]
    assert "out of their order" in voice_plan.check({"sections": [{"kind": "verse", "from": 1, "to": 17, "lines": [4, 1, 2, 5]}]}, m.song)[0]


@needs_rubberband
def test_the_agents_tool_says_the_plans_and_gives_one():
    m = Material()
    said = voice_plan.tool(m, bpm=124)
    assert "PLAN A" in said and "keeps 100%" in said and len(said) < 6000
    assert json.loads(voice_plan.tool(m, bpm=124, plan="b"))["tracks"][0]["part"] == "voice"
    with pytest.raises(ValueError):
        voice_plan.tool(m)


def test_the_chorus_is_sung_on_a_drop_and_a_form_is_told_which_lines_go():
    m = Material()
    lines = voice_plan.song_lines(m.song)
    m.sections = [{"kind": "chorus", "from": lines[1]["from"], "to": lines[1]["to"]}]
    full = voice_plan.plans(m, 124)[0]
    drop = next(s for s in full["sections"] if s["kind"] == "drop")
    assert 2 in drop["lines"] and "loop" not in drop                           # line 2 is the chorus
    assert full["hook_in_first_drop"]
    assert [no for s in full["sections"] for no in s.get("lines", [])] == [1, 2, 4, 5]      # the song's order
    every = voice_plan.choose(m, 64, 124)
    assert every["lines"] == [1, 2, 4, 5] and every["left_out"] == [] and every["share"] == 1.0
    few = voice_plan.choose(m, 7, 124)
    assert len(few["lines"]) == 3 and few["share"] >= voice_plan.KEEP and few["bars"] < every["bars"]
    none = voice_plan.choose(m, 1, 124)
    assert none["share"] >= voice_plan.KEEP and none["bars"] > 1                 # never under the owner's share


def test_lines_of_a_section_are_brought_within_three_db_and_a_too_weak_line_does_not_lead():
    assert voice_plan._gain(-20, -20) == 0 and voice_plan._gain(-9, -20) == -9.8 and voice_plan._gain(-24, -20) == 2.8
    assert voice_plan._gain(-40, -20) == voice_plan.UP_DB                                # never more than 6 dB up
    notes = [(2 + 2 * k, 1 + 2 * i, 1.9, hz) for k, name in enumerate("abcd") for i, hz in enumerate(TUNES[name])]
    s = song(bpm=120, bars=12, notes=notes)
    x = s.audio["vocals"]
    for name, factor, bar in (("quiet", 0.3, 4), ("weak", 0.08, 8)):
        x[int(s.at(bar)):int(s.at(bar + 2))] *= factor
    s.audio["mix"] = s.audio["instrumental"] + x if "instrumental" in s.audio else x
    lines = voice_plan.song_lines(s)
    assert len(lines) == 4 and [r["no"] for r in voice_plan._leads(lines)] == [1, 2, 3]
    takes = voice_plan._level_takes(s, [[{"take": [lines[0]["from"], lines[2]["to"]], "at": 9 + lines[0]["from"] - 2}]], lines)
    whole = [voice.take(s, "voice", *t["take"], 120) * np.float32(10 ** (t.get("gain", 0) / 20)) for t in takes]
    out, ends = voice_chain.dry(np.concatenate(whole)), np.cumsum([len(x) for x in whole])
    levels = [voice_plan._sung_db(out[end - len(x):end]) for end, x in zip(ends, whole)]
    assert len(takes) > 1 and max(levels) - min(levels) <= voice_plan.SPREAD_DB + 0.2
    assert all(abs((t["at"] - t["take"][0]) - (takes[0]["at"] - takes[0]["take"][0])) < 0.002 for t in takes)   # its place in the bar
    weak: set = set()
    voice_plan._level_takes(s, [[{"take": [lines[0]["from"], lines[3]["to"]], "at": 9}]], lines, weak=weak)
    assert weak == {4}                                                          # 22 dB under: no gain of 6 makes it lead


def test_the_shift_of_a_rendered_syllable_is_read_to_a_millisecond():
    rng = np.random.default_rng(1)
    source = np.zeros((44100, 2), np.float32)
    source[8820:17640] = (rng.standard_normal((8820, 1)) * np.linspace(1, 0.1, 8820)[:, None]).astype(np.float32)
    late = np.concatenate((np.zeros((882, 2), np.float32), source))
    assert abs(voice_plan._shift(source, source, 8820, 1.0)) <= 45 and abs(voice_plan._shift(source, late, 8820, 1.0) - 882) <= 45
    slower = np.repeat(source, 2, axis=0)
    assert abs(voice_plan._shift(source, slower, 8820, 2.0)) <= 90

