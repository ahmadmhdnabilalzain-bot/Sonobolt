"""The wiring of the producer's tools: each is there, answers on a small song, takes all its neighbour takes, and what it
writes into a score is heard in the render. A plain merge of the builders' branches once dropped wiring with every test green.
The song is the delivery test's made song, read by the real material reader; the renderer is the real one."""
import inspect
import json
import re

import numpy as np
import pytest

pytest.importorskip("djai.lean.producer.render", reason="the wiring is heard through the material reader and the renderer")

from djai.lean.producer import agent, brief, material, render, score as score_rules
from test_lean_producer_delivery import made_song

BPM = 100.0

# the studio's tools and one call of each; a name missing from ``agent.TOOLS`` is a fault, not a skip
LOOKS = {"tune": {"name": "hook"}, "chords": {"from": 1, "to": 9}, "song": {"from": 1, "to": 3}, "words": {"from": 1, "to": 9},
         "sound": {"name": "bass.808"}, "drum": {"like": "kick.afro"}, "how": {"name": "build_up"}, "step": {"number": 1},
         "engineer": {}, "bass_line": {"from": 1, "to": 9}, "rhythm": {}, "knowledge": {"words": "kick and bass"}, "loops": {},
         "style": {"name": "club"}, "kick_choice": {}, "vocal_plan": {"bpm": 125, "plan": "A"}, "form": {}, "fit_instrument": {},
         "suits": {}}
WRITING = ("voice_chord", "chords_clip", "bass_follow", "arpeggio", "strum", "humanise", "fill", "drop_hits", "ghost_notes",
           "ratchet", "roll", "flam", "open_hats", "hat_tracks", "euclid", "half_time", "double_time", "transpose", "snap", "sung",
           "gaps", "answer", "clashes", "build_up", "section_turns", "drum_groove", "drum_feel", "drum_fill", "cross_rhythm")
# tool -> the neighbour's function it hands his arguments to
PASSED_ON = {"kick_choice": "kick_choice.tool", "form": "forms.tool", "vocal_plan": "voice_plan.tool", "loops": "voice_loops.tool",
             "fit_instrument": "instrument_fit.best", "suits": "styles.tool"}
NOT_HIS = {"most"}                                   # how many instruments are listed is the studio's choice


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    at = tmp_path_factory.mktemp("wiring") / "7"
    made_song(at)
    return at


@pytest.fixture(scope="module")
def song(folder):
    return material.load(folder)


def score(bars=16, **more):
    held = [[1, 1, 15, p, 0.6] for p in ("A3", "C4", "E4")]
    return {"bpm": BPM, "bars": bars, "key": "A minor",
            "sections": [{"name": "d", "kind": "drop", "from": 1, "to": bars + 1, "energy": 0.9}],
            "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": bars + 1}]},
                       {"name": "pad", "sound": "chords.supersaw", "level": -10, "play": [{"notes": held, "bars": 1, "from": 1, "to": bars + 1}]}],
            **more}


def power(x, rate, lo, hi):
    """The mean power of ``x`` between ``lo`` and ``hi`` Hz."""
    x = x.mean(1) if x.ndim > 1 else x
    spectrum = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / rate)
    return float(spectrum[(f >= lo) & (f < hi)].sum() / max(len(x), 1))


def test_every_tool_is_listed():
    assert not set(LOOKS) - set(agent.TOOLS), "tools missing from the agent"
    absent = [n for n in LOOKS if not agent._present(n)]
    assert not absent, "the module behind these tools is not there"
    manual = agent.tools_manual()
    assert not [n for n in LOOKS if f"- {n}:" not in manual]
    assert not [n for n in WRITING if f"- {n}(" not in manual]


@pytest.mark.parametrize("name", sorted(LOOKS))
def test_every_tool_answers(song, name):
    said = agent.look(song, [{"tool": name, "args": LOOKS[name]}])
    assert "could not:" not in said and len(said.splitlines()) > 1, said[:600]


@pytest.mark.parametrize("name", sorted(PASSED_ON))
def test_a_tool_takes_all_its_neighbour_takes(name):
    module, function = PASSED_ON[name].split(".")
    behind = inspect.signature(getattr(brief.optional(module), function)).parameters.values()
    wanted = {p.name for p in behind if p.kind not in (p.VAR_KEYWORD, p.VAR_POSITIONAL)} - {"material"} - NOT_HIS
    assert not wanted - set(inspect.signature(agent.TOOLS[name]).parameters), f"{name} drops what {PASSED_ON[name]} takes"


def test_bass_line_true_is_played_and_kept_in_the_best_score(folder, tmp_path):
    """The run plays it, and best_score.json (which the delivery renders as it stands) holds the written tracks."""
    wish = score(bass_line=True)                                                   # with the singer: a score without is refused
    wish["tracks"].append({"name": "voice", "part": "voice", "play": [{"take": [1, 9], "at": 1}]})
    answer = json.dumps({"score": wish, "decisions": [{"what": "four on the floor", "because": "energy", "entries": []}],
                         "needs": [], "content": True})
    said = []

    def model(before, question):
        said.append(question)
        assert len(said) < 4, question[-1500:]
        return answer

    agent.make("remix it", folder, tmp_path / "out", model, order=False)
    best = json.loads((tmp_path / "out" / "best_score.json").read_text(encoding="utf-8"))
    added = {t["name"] for t in best["tracks"]} - {"kick", "pad", "voice"}
    assert added and "bass_line" not in best, said[-1][-1500:]
    mat = material.load(folder)
    heard = render.render(best, mat)
    bare = render.render({**best, "tracks": [t for t in best["tracks"] if t["name"] not in added]}, mat)
    beat = heard.rate * 60 / BPM
    gaps = np.concatenate([np.arange(int(k * beat + 0.4 * beat), int(k * beat + 0.95 * beat)) for k in range(16, 48)])
    assert power(heard.mix[gaps], heard.rate, 35, 120) > 2 * power(bare.mix[gaps], bare.rate, 35, 120)


def test_the_kick_the_tool_picks_is_the_kick_that_sounds(song):
    said = agent.look(song, [{"tool": "kick_choice", "args": {"key": "A minor", "bpm": BPM}}])
    sound, values = re.search(r'"sound": "([^"]+)", "values": (\{[^}]*\})', said).groups()
    picked = score()
    picked["tracks"][0].update(sound=sound, values=json.loads(values))
    assert not score_rules.check(picked, song.facts())
    heard = render.render(picked, song, bars=(1, 2))
    hit = heard.tracks["kick"][int(0.03 * heard.rate):int(0.45 * heard.rate)].mean(1)
    spectrum, f = np.abs(np.fft.rfft(hit, 1 << 17)), np.fft.rfftfreq(1 << 17, 1 / heard.rate)
    strongest = f[np.argmax(np.where((f > 30) & (f < 130), spectrum, 0))]
    assert strongest == pytest.approx(json.loads(values)["tune"], rel=0.08), f"{sound}: tuned to {values}, sounds at {strongest:.1f} Hz"


def test_a_build_up_rises_in_the_render(song):
    built = agent._writing().TOOLS["build_up"](from_bar=5, bars=8, key="A minor")     # a club build is 8 bars or more
    plain = score(bpm=125)
    with_it = {**plain, "tracks": [*plain["tracks"], *built["tracks"]], "fx": built["fx"], "chops": built["chops"]}
    assert not score_rules.check(with_it, song.facts())
    heard, bare = render.render(with_it, song), render.render(plain, song)

    def air(r, bar):
        return power(r.mix[r.at(bar):r.at(bar + 1)], r.rate, 2000, 12000)

    assert air(heard, 11) > 2 * air(heard, 5) and air(heard, 11) > 2 * air(bare, 11)


def test_a_vocal_plan_puts_the_singer_where_it_says(song):
    said = agent.look(song, [{"tool": "vocal_plan", "args": {"bpm": 125, "plan": "A"}}])
    plan = json.loads(said.split("\n", 1)[1])
    takes = [p for t in plan["tracks"] if t.get("part") == "voice" for p in t["play"] if "take" in p]
    assert takes, said[:600]
    whole = score(bars=plan["sections"][-1]["to"] - 1, bpm=125)
    whole.update(sections=plan["sections"], chops=plan["chops"], tracks=[*whole["tracks"], *plan["tracks"]])
    assert not score_rules.check(whole, song.facts())
    at = takes[0]["at"]
    sung = render.render(whole, song, bars=(int(at), int(at) + 4))
    voice = sung.tracks[plan["tracks"][0]["name"]]
    assert float(np.sqrt(np.mean(voice ** 2))) > 0.005
