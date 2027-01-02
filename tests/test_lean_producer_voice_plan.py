"""The vocal plans (``producer.voice_plan``), on made signals."""
from __future__ import annotations

import json
import shutil

import pytest
from test_lean_producer_voice import song

from djai.lean.producer import score, voice_plan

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
    assert [p["name"] for p in made] == ["A", "B", "C"]
    for p in made:
        assert p["share"] >= voice_plan.KEEP and voice_plan.check(p, m.song) == []
        builds = [s["loop"]["start"] for s in p["sections"] if s["kind"] == "build"]
        assert len(builds) == 2 and builds[0] != builds[1]
        frag = voice_plan.fragments(m, p)
        whole = {"bpm": 124, "bars": p["sections"][-1]["to"] - 1, "sections": frag["sections"], "chops": frag["chops"], "tracks": frag["tracks"]}
        assert score.check(whole, {"bars": m.song.bars, "parts": ["voice"], "tunes": []}) == []
    assert made[0]["share"] > 0.99 and made[2]["share"] <= made[0]["share"]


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
