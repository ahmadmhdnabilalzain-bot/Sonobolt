"""draft: one whole score from the other tools' answers (DJAI-683). A stand-in song; the kick chooser renders audio, so it is a
stand-in too, and the builds and grooves are the real tools."""
import json
from types import SimpleNamespace

import pytest

from djai.lean.producer import agent, draft, score as scores, sound_registry, style_rules

FORM = "built drops"


def song(chords=True):
    """Singing from bar 9, a line every three bars, choruses at 25 and 73, a played hook at 5; a chord every bar."""
    places = [{"places": [[9 + 3 * k, 11.5 + 3 * k]], "text": ""} for k in range(30)]
    hook = SimpleNamespace(part="melody", bars=4, where=[5, 81], from_=5)
    sections = [{"name": "chorus 1", "kind": "chorus", "from": 25, "to": 33}, {"name": "chorus 2", "kind": "chorus", "from": 73, "to": 81}]
    phrases = [p["places"][0] for p in places]
    parts = ["voice", "music", "melody", "drums", "bass"]

    def kept(ranges):
        got = sum(any(x <= a + 0.5 and y >= b - 0.5 for x, y in ranges) for (a, b) in phrases)
        return {"lines": got / len(phrases)}

    return SimpleNamespace(
        bpm=124.0, bars=120, key="G minor", cents=0, maqam=None, parts=parts, words=[], tunes={"hook": hook, "riff": hook},
        chords=[[b, ("Gm", "Cm", "Eb", "F")[b % 4]] for b in range(1, 121)] if chords else [], sections=sections, phrases=phrases,
        lyrics={"lines": places}, loops=[], kept=kept, song=None,
        facts=lambda: {"bars": 120, "parts": parts, "tunes": ["hook", "riff"], "key": "G minor"})


def kick(key, chords, bpm, style, bass, line, material):
    return {"sound": "kick.house", "values": {"tune": 58.27}, "level": 0, "bass_level": 3.0, "note": "Bb", "faults": []}


def drafted(style="club", material=None, **more):
    return draft.draft(material or song(), style, FORM, kick=kick, **more)


def playable(score, material):
    """What the studio checks before it renders, without the bass it writes from audio."""
    return scores.check(agent.written_out({k: v for k, v in score.items() if k != "bass_line"}), material.facts())


def track(score, name):
    return next((t for t in score["tracks"] if t["name"] == name), None)


@pytest.mark.parametrize("style", ["club", "house"])
def test_the_draft_is_a_score_the_studio_can_play(style):
    got = drafted(style)
    assert playable(got["score"], song()) == []
    assert got["score"]["style"] == style and got["score"]["bass_line"] is True


def test_every_section_and_take_of_the_form_is_in_it():
    from djai.lean.producer import forms

    plan = forms.plan(FORM, song(), "full", 124)
    score = drafted()["score"]
    assert [(s["name"], s["from"], s["to"]) for s in score["sections"]] == [(s["name"], s["from"], s["to"]) for s in plan["sections"]]
    taken = {(p["take"][0], p["take"][1], p["at"]) for t in score["tracks"] for p in t["play"] if "take" in p}
    assert {(t["take"][0], t["take"][1], t["at"]) for s in plan["sections"] for t in s["takes"]} <= taken
    leading = [s for s in plan["sections"] if "lead" in s["plays"]]
    assert all(any(s["from"] <= p["at"] < s["to"] for s in leading) for p in track(score, "hook")["play"])


def test_every_track_and_the_master_name_the_tool_that_made_them():
    got = drafted()
    assert all(line["what"] and line["tool"] and line["answer"] for line in got["choices"])
    named = {name for line in got["choices"] for name in line.get("tracks", [])}
    assert {t["name"] for t in got["score"]["tracks"]} <= named
    assert {"tempo", "form", "kick", "bass", "master"} <= {line["what"] for line in got["choices"]}


def test_it_adds_no_level_swing_or_chain_of_its_own():
    score = drafted()["score"]
    for name in ("voice", "song under him", "hook", "chords"):
        made = track(score, name)
        assert made is None or not {"level", "swing", "pan", "sends", "duck"} & set(made), name
    assert track(score, "hook")["strip"] == style_rules.LIGHT_STRIP
    assert track(score, "kick")["sound"] == "kick.house" and track(score, "kick")["values"] == {"tune": 58.27}
    assert score["master"] == {"lufs": -8.5} and score["buses"] == {}


def test_a_family_name_that_is_no_sound_is_said_and_the_score_s_usual_one_written():
    got = drafted("house")
    assert all(t["sound"] in sound_registry.sounds() or t["sound"].startswith("chop.")
               for t in got["score"]["tracks"] if "sound" in t)
    assert any("clap" in x["what"] for x in got["not_known"])


def test_a_section_without_bass_says_so_in_its_why():
    from djai.lean.producer import forms

    plan = {s["name"]: s for s in forms.plan(FORM, song(), "full", 124)["sections"]}
    for s in drafted()["score"]["sections"]:
        assert ("no bass" in s.get("why", "")) == ("bass" not in plan[s["name"]]["plays"]), s["name"]


def test_the_second_build_is_asked_to_differ_from_the_first():
    asked = []

    def build(from_bar, bars=8, style="club", key="A minor", seed=0, not_like=None, bass_line=False):
        asked.append((from_bar, not_like, bass_line))
        return {"kind": f"k{len(asked)}", "ingredients": [f"i{len(asked)}"], "tracks": [], "fx": []}

    got = drafted(build=build)
    assert [a[1] for a in asked] == [None, ["i1"]] and all(a[2] is True for a in asked)
    assert [x["answer"] for x in got["choices"] if x["what"].startswith("build")] == ["k1: i1", "k2: i2"]


def test_a_tool_that_gives_nothing_is_not_known_and_the_score_still_plays():
    def build(from_bar, bars=8, style="club", key="A minor", seed=0, not_like=None):
        raise ValueError("a club build is 8 bars or more")

    got = drafted(build=build)
    assert [x["why"] for x in got["not_known"] if x["what"].startswith("build")] == ["a club build is 8 bars or more"] * 2
    assert playable(got["score"], song()) == []
    bare = drafted(material=song(chords=False))
    assert any(x["what"] == "chords" for x in bare["not_known"]) and bare["score"]["chords"] == []


def test_a_bass_the_build_writes_itself_is_left_out_when_the_tool_cannot_be_told():
    def build(from_bar, bars=8, style="club", key="A minor", seed=0, not_like=None):
        return {"kind": "k", "ingredients": ["sub_drop"], "fx": [],
                "tracks": [{"name": f"b{from_bar} sub", "sound": "bass.808", "play": [{"pattern": "x...............", "from": from_bar, "to": from_bar + 1}]}]}

    got = drafted(build=build)
    assert not [t for t in got["score"]["tracks"] if t.get("sound") == "bass.808"]
    assert any("bass" in x["why"] for x in got["not_known"])


def test_the_doubling_of_the_hook_is_not_known_until_the_score_can_write_one():
    got = drafted()
    if "under" in scores.WAYS:
        assert any("under" in p for t in got["score"]["tracks"] for p in t["play"])
    else:
        assert any(x["what"] == "hook doubling" for x in got["not_known"])


def test_the_command_writes_the_score_and_its_choices(tmp_path, monkeypatch):
    monkeypatch.setattr(draft, "_load", lambda folder: song())
    monkeypatch.setattr(draft, "KICK", kick)
    out = tmp_path / "draft.json"
    assert draft.main([str(tmp_path), "--style", "club", "--form", FORM, "--out", str(out)]) == 0
    assert json.loads(out.read_text())["style"] == "club"
    said = (tmp_path / "draft.choices.txt").read_text()
    assert "kick" in said and "form" in said


def test_a_rhythm_that_does_not_fit_says_why(monkeypatch):
    material = song()
    material.rate, material.take = 44100, lambda part, a, b, bpm: None
    monkeypatch.setattr(draft.rhythm_choice, "read_beat", lambda drums, rate, bpm: "a beat")
    monkeypatch.setattr(draft.rhythm_choice, "propose", lambda *a: [])
    monkeypatch.setattr(draft.rhythm_choice, "why_none", lambda beat: "a western backbeat explains the drums as well")
    why = [x["why"] for x in drafted(material=material)["not_known"] if x["what"] == "regional rhythm"]
    assert why == ["a western backbeat explains the drums as well"]


def test_a_kick_chooser_that_refuses_the_bass_line_is_asked_without_it(monkeypatch):
    monkeypatch.setattr(draft.agent, "written_out", lambda score, material=None: {**score, "tracks": [{"name": "bass line", "role": "bass"}]})

    def refuses_lines(key, chords, bpm, style, bass, line, material):
        if line is not None:
            raise ValueError("bar 52 does not lie in bars 1 to 25")
        return kick(key, chords, bpm, style, bass, line, material)

    got = draft.draft(song(), "club", FORM, kick=refuses_lines)
    assert track(got["score"], "kick")["values"] == {"tune": 58.27}
    assert [x["why"] for x in got["not_known"] if x["what"] == "kick against the bass line"] == ["bar 52 does not lie in bars 1 to 25"]
