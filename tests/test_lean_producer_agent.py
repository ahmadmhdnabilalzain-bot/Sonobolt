"""The producer's loop: what reaches him, what a turn costs him, what stays on disk, and that a stopped run goes on.

The model, the song, the renderer and the checks are stand-ins (the song is made up): this shows the loop, not that any remix is good.
"""
from __future__ import annotations

import copy
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

import numpy as np
import pytest
import soundfile as sf

from djai.lean import knowledge
from djai.lean.producer import mix, style_rules, agent, brief, score, sound_registry, working_order

RATE = 44100


class Line(NamedTuple):
    name: str
    state: str
    bar: float | None
    text: str


class Song:
    """A made-up song in the shape of ``Material``."""
    rate, bpm, bars, parts, key, cents = RATE, 100.0, 64, ["voice", "drums", "bass", "music"], "A minor", 0
    chords = [[1, "Am"], [5, "F"]]
    sections = [{"name": "verse", "from": 1, "to": 17}]
    words = []

    def __init__(self):
        note = [1, 1, 4, "A4", 0.8]
        self.tunes = {"hook": SimpleNamespace(bars=2, notes=[note], where=[9, 41], sure=0.7, **{"from": 9})}

    def facts(self):
        return {"bars": self.bars, "parts": self.parts, "tunes": list(self.tunes)}

    def text(self):
        return "SONG 07: 64 bars at 100 BPM, A minor. The hook is read at bar 9."

    def take(self, part, a, b, bpm, stretch=1, pitch=0):
        level = 0.5 if part == "voice" and a >= 8 else 0.001
        return np.full((int((b - a) * stretch * 4 * 60 / bpm * self.rate), 2), level, np.float32)


@pytest.fixture(autouse=True)
def sounds(monkeypatch):
    monkeypatch.setenv("DJAI_WITHOUT_SURGE", "1")       # the refusal where Surge XT is missing has tests of its own
    monkeypatch.setattr(style_rules, "faults", lambda s, m, line=None: [])      # the styles' rules have tests of their own
    if engineer := brief.optional("engineer"):          # its mends render the song: asked only where a test stands one in
        monkeypatch.delattr(engineer, "mend", raising=False)
    if checks := brief.optional("checks"):              # its early reading hears the song's takes: stood in where tested
        monkeypatch.delattr(checks, "from_score", raising=False)
    sound_registry.sounds()
    # ``remix`` is a stand-in of one kick, not a house remix: the style's own rules are asked in test_lean_producer_style_rules.py,
    # and here only where a test puts its own in their place
    monkeypatch.setattr(style_rules, "faults", lambda s, m, line=None: [])
    monkeypatch.setitem(sound_registry._SOUNDS, "test.kick", sound_registry.Sound(
        "test.kick", "drum", "kick", "a stand-in kick", lambda *a: None, "own synth"))


def remix(faults=(), unsure=(), name="a", bars=16):
    """A score that can be played. Its ``why`` names it and holds what the stand-in checks will find in it."""
    return {"style": "house", "bpm": 124, "bars": bars, "key": "A minor",
            "sections": [{"name": "drop", "kind": "drop", "from": 1, "to": bars + 1, "energy": 0.9}],
            "tracks": [{"name": "kick", "sound": "test.kick", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": bars + 1}]}],
            "why": {"name": name, "faults": [list(f) for f in faults], "unsure": [list(u) for u in unsure]}}


def label(s) -> str | None:
    return (s.get("why") or {}).get("name")


def hand_in(s, content=False, **more):
    return json.dumps({"score": s, "decisions": [{"what": "four on the floor", "because": "energy", "entries": []}], "needs": [], "content": content, **more})


class Studio:
    """Renders nothing and measures what the score says is wrong."""

    def __init__(self, song=None):
        self.song, self.rendered, self.checked = song or Song(), [], []

    def load(self, folder):
        return self.song

    def render(self, s, material, bars=None):
        self.rendered.append((label(s), bars))
        if label(s) == "broken":
            raise ValueError("no room for that track")
        return SimpleNamespace(rate=RATE, mix=np.zeros((RATE // 10, 2), np.float32), tracks={}, at=bars, report=["rendered " + str(label(s))])

    def check(self, rendered, s, material, only=None):
        self.checked.append(label(s))
        found = s.get("why") or {}
        return ([Line("low end", "fault", bar, text) for bar, text in found.get("faults", [])]
                + [Line("tune heard", "unsure", bar, text) for bar, text in found.get("unsure", [])] + [Line("length", "ok", None, "fine")])


class Model:
    """Answers from a list; keeps what it was given. An exception in the list is raised in its place."""

    def __init__(self, *answers, usd=0.0):
        self.left, self.asked, self.usd, self.spent = list(answers), [], usd, []

    def __call__(self, before, question):
        self.asked.append((before, question))
        said = self.left.pop(0)
        if isinstance(said, BaseException):
            raise said
        self.spent.append({"tokens_in": 10, "tokens_out": 5, "usd": self.usd})
        return said


def run(tmp_path, ask, studio=None, **kw):
    kw.setdefault("order", False)             # the owner's working order (plan first, fifty steps) has tests of its own
    return agent.make("remix it", tmp_path / "07", tmp_path / "out", ask, studio=studio or Studio(), **kw)


def test_a_whole_run_goes_from_a_broken_answer_to_a_signed_remix(tmp_path):
    studio = Studio()
    refused = remix(name="refused")
    del refused["sections"]
    model = Model(
        "I would start with the drums.",
        hand_in(refused),
        json.dumps({"rehearse": {"from": 5, "to": 9, "base": remix(name="base"), "ways": {"straight": {}, "other": {"why": {"name": "other"}, "bpm": 126}}}}),
        json.dumps({"tools": [{"tool": "tune", "args": {"name": "hook"}}]}),
        hand_in(remix([(9, "kick and bass pile up")], name="first")),
        hand_in(remix([(3, "harsh"), (9, "muddy"), (None, "too quiet")], name="worse")),
        hand_in(remix(name="signed"), content=True),
    )
    made = run(tmp_path, model, studio)

    assert made["done"] is True and made["best"] == 7
    assert [t["kind"] for t in made["turns"]] == ["unreadable", "refused", "rehearsal", "tools", "score", "score", "score"]
    assert [n for n, _ in studio.rendered] == ["base", "other", "first", "worse", "signed"]     # neither the broken nor the refused one
    assert ("base", (5, 9)) in studio.rendered and ("first", None) in studio.rendered
    questions = [q for _, q in model.asked]
    assert "not JSON" in questions[1] or "no JSON" in questions[1]
    assert "the sections end at bar 1" in questions[2]
    assert "REHEARSAL" in questions[3] and "straight" in questions[3] and "other" in questions[3]
    assert "A4" in questions[4]                                                                # the tune he asked to see
    assert "bar 9" in questions[5] and "kick and bass pile up" in questions[5]
    assert "turn 5 is still your best" in questions[6] and '"first"' in questions[6] and '"worse"' in questions[6]
    assert len({before for before, _ in model.asked}) == 1                                     # the cached part never changes
    assert (tmp_path / "out" / "turns" / "05" / "score.json").is_file()
    assert (tmp_path / "out" / "turns" / "05" / "mix.flac").is_file()
    assert json.loads((tmp_path / "out" / "best_score.json").read_text())["why"]["name"] == "signed"
    assert (tmp_path / "out" / "remix.flac").is_file()
    assert json.loads((tmp_path / "out" / "result.json").read_text())["done"] is True


def test_a_worse_later_turn_does_not_take_the_place_of_the_best(tmp_path):
    model = Model(hand_in(remix([(2, "one")], name="good")), hand_in(remix([(2, "one"), (3, "two")], name="bad")))
    made = run(tmp_path, model, turns=2)
    assert made["done"] is False and made["best"] == 1
    assert json.loads((tmp_path / "out" / "best_score.json").read_text())["why"]["name"] == "good"
    assert "last score" in model.asked[1][1]


def test_saying_content_over_a_fault_does_not_finish_until_he_stands_by_the_same_score(tmp_path):
    studio, s = Studio(), remix([(1, "clips")], name="kept")
    made = run(tmp_path, Model(hand_in(s, content=True), hand_in(s, content=True)), studio)
    assert made["done"] is False and "stands by" in made["stopped"]
    assert studio.rendered == [("kept", None)]                                                 # the same score is not played twice


def test_he_is_given_no_more_scores_than_he_has(tmp_path):
    model = Model(*[hand_in(remix([(1, "x")], name=str(k))) for k in range(5)])
    made = run(tmp_path, model, turns=3)
    assert len(model.asked) == 3 and "no score is left" in made["stopped"]


def test_answers_that_cannot_be_used_do_not_go_on_for_ever(tmp_path):
    model = Model(*["nonsense"] * 20)
    made = run(tmp_path, model)
    assert len(model.asked) == agent.MENDS and made["best"] is None and not made["done"]


def test_a_rehearsal_over_the_allowance_is_refused(tmp_path):
    wish = json.dumps({"rehearse": {"from": 1, "to": 3, "ways": {"a": remix()}}})
    model = Model(*[wish] * (agent.REHEARSALS + 1), hand_in(remix(), content=True))
    studio = Studio()
    made = run(tmp_path, model, studio)
    assert made["done"] and len(studio.rendered) == agent.REHEARSALS + 1
    assert "no rehearsal is left" in model.asked[-1][1]


def test_a_rehearsed_way_that_cannot_be_played_does_not_stop_the_others(tmp_path):
    wish = {"rehearse": {"from": 1, "to": 3, "base": remix(), "ways": {"bad": {"bpm": 999}, "crash": {"why": {"name": "broken"}}, "good": {"why": {"name": "good"}}}}}
    model = Model(json.dumps(wish), hand_in(remix(), content=True))
    run(tmp_path, model)
    asked = model.asked[1][1]
    assert "bpm is 60 to 180" in asked and "no room for that track" in asked and "good" in asked


def test_a_way_changes_only_what_it_names(tmp_path):
    base = remix()
    base["tracks"].append({"name": "hat", "sound": "test.kick", "play": []})
    way = agent.varied(base, {"bpm": 128, "tracks": [{"name": "hat", "remove": True}, {"name": "clap", "sound": "test.kick"},
                                                     {"name": "kick", "sound": "test.kick", "level": -3}]})
    assert way["bpm"] == 128 and way["bars"] == base["bars"]
    assert [t["name"] for t in way["tracks"]] == ["kick", "clap"] and way["tracks"][0]["level"] == -3
    assert [t["name"] for t in base["tracks"]] == ["kick", "hat"]


def test_the_renderers_refusal_is_said_to_him_and_costs_no_score(tmp_path):
    model = Model(hand_in(remix(name="broken")), hand_in(remix(name="fine"), content=True))
    made = run(tmp_path, model, turns=1)
    assert made["done"] and made["turns"][0]["kind"] == "refused"
    assert "no room for that track" in model.asked[1][1]
    assert "Traceback" in (tmp_path / "out" / "turns" / "01" / "error.txt").read_text()


def test_a_stopped_run_goes_on_where_it_stood(tmp_path):
    first = hand_in(remix([(1, "x")], name="one"))
    with pytest.raises(ConnectionError):
        run(tmp_path, Model(first, ConnectionError("the line went down")))
    studio, model = Studio(), Model(hand_in(remix(name="two"), content=True))
    made = run(tmp_path, model, studio)
    assert made["done"] and made["best"] == 2
    assert [n for n, _ in studio.rendered] == ["two"] and len(model.asked) == 1                # turn 1 neither asked nor played again
    assert '"one"' in model.asked[0][1]


def test_a_stop_while_playing_keeps_the_answer_that_was_paid_for(tmp_path):
    class Dies(Studio):
        def render(self, s, material, bars=None):
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run(tmp_path, Model(hand_in(remix(name="paid"), content=True), usd=1.5), Dies())
    model = Model()
    made = run(tmp_path, model)
    assert made["done"] and model.asked == [] and made["usd"] == 1.5


def test_a_finished_run_is_not_asked_anything_again(tmp_path):
    run(tmp_path, Model(hand_in(remix(), content=True)))
    again = Model()
    assert run(tmp_path, again)["done"] and again.asked == []


def test_another_task_or_model_does_not_carry_on_a_run(tmp_path):
    run(tmp_path, Model(hand_in(remix([(1, "x")]))), turns=1, model="m-1")
    with pytest.raises(ValueError, match="model"):
        run(tmp_path, Model(), model="m-2")


def test_the_cap_stops_the_run_before_the_call_that_would_pass_it(tmp_path):
    model = Model(*[hand_in(remix([(1, "x")], name=str(k))) for k in range(4)], usd=2.0)
    made = run(tmp_path, model, cap_usd=5.0)
    assert len(model.asked) == 2 and made["usd"] == 4.0 and "cap" in made["stopped"]
    assert made["best"] is not None


def test_a_call_that_fails_after_it_was_paid_is_counted(tmp_path):
    class Refuses(Model):
        def __call__(self, before, question):
            self.spent.append({"usd": 3.0})
            raise RuntimeError("cut off")

    with pytest.raises(RuntimeError):
        run(tmp_path, Refuses())
    assert run(tmp_path, Model(hand_in(remix(), content=True)))["usd"] == 3.0


def test_no_listener_judges_a_remix(tmp_path):
    ears = Judge()
    model = Model(hand_in(remix(name="one")), hand_in(remix(name="two"), content=True))
    made = run(tmp_path, model, hear=ears)
    assert made["done"] and ears.heard == [] and ears.gated == []             # not a score, not the run
    assert made["taste"]["verdict"] == "not judged" and json.loads((tmp_path / "out" / "result.json").read_text())["taste"] == made["taste"]
    assert not any(x["name"] == "heard" for t in made["turns"] for x in t["lines"])


def test_ears_that_fail_before_the_build_do_not_stop_the_run(tmp_path):
    class Deaf(Judge):
        def meet(self, material):
            raise RuntimeError("the listener did not answer")

        know = meet

    made = run(tmp_path, Model(hand_in(remix(), content=True)), hear=Deaf())
    assert made["done"] and not (tmp_path / "out" / "know.json").is_file()


@pytest.mark.parametrize("answer", ['```json\n{"score": {"bars": 1}}\n```', 'Here it is: {"score": {"bars": 1}} - done.'])
def test_json_in_a_wrapper_is_read(answer):
    assert agent.read(answer)["score"] == {"bars": 1}


@pytest.mark.parametrize("answer", ["", "{}", '{"score": []}', '{"tools": "tune"}', '{"rehearse": {"ways": {}}}', '{"score": {"bars": 1}', "[1, 2]"])
def test_an_answer_out_of_form_says_why(answer):
    with pytest.raises(agent.NoAnswer):
        agent.read(answer)


def test_the_studio_looks_at_a_stretch_of_the_song_and_the_chords():
    song = Song()
    seen = agent.look(song, [{"tool": "song", "args": {"from": 8, "to": 10}}, {"tool": "chords", "args": {"from": 1, "to": 9}}])
    assert "bar 8" in seen and "voice -6" in seen and "F" in seen


def test_a_tool_that_does_not_exist_or_gets_wrong_arguments_says_so():
    seen = agent.look(Song(), [{"tool": "magic"}, {"tool": "tune", "args": {"name": "nothing"}}, {"tool": "song", "args": {"bars": 3}}])
    assert "no tool 'magic'" in seen and "no tune 'nothing'" in seen and seen.count("could not") == 3


# ------------------------------------------------------------------------------------------------------------------------ the brief

def test_the_brief_holds_the_rules_the_manual_the_song_and_the_task_in_that_order():
    blocks = brief.blocks("remix it", Song(), protocol=agent.protocol())
    names = [n for n, _ in blocks]
    assert names.index("who you are") < names.index("how to think") < names.index("the answer") < names.index("the score") < names.index("the song")
    assert names[-1] == "your task"
    text = brief.text(blocks)
    for wanted in ("test.kick", score.manual()[:80], "SONG 07", "remix it", "voice", "recognised", '"rehearse"', "tools"):
        assert wanted in text


def test_the_size_of_every_block_is_stated():
    blocks = brief.blocks("remix it", Song(), protocol=agent.protocol())
    rows = brief.sizes(blocks)
    assert [r[0] for r in rows] == [n for n, _ in blocks]
    assert sum(r[2] for r in rows) == sum(brief.tokens(t) for _, t in blocks) and brief.tokens("abcdefg" * 100) == 350


def test_knowledge_is_more_at_the_planning_turn_than_while_revising(monkeypatch):
    entries = [SimpleNamespace(id=f"remix.e{k}", stages=("remix",), symptoms=("muddy",) if k == 70 else (), styles=(), basis="practice",
                               closed=False, setting="", topic="remix") for k in range(100)]
    monkeypatch.setattr(brief.knowledge, "pool", lambda: tuple(entries))
    monkeypatch.setattr(brief.knowledge, "brief", lambda found: " ".join(f"[{e.id}]" for e in found))
    monkeypatch.setattr(brief.knowledge, "STEPS", ())                       # the worked examples are counted apart
    planning, revising = brief.knowledge_text(), brief.knowledge_text(symptoms=("muddy",), revising=True)
    assert planning.count("[") == brief.PLANNING_ENTRIES and revising.count("[") == brief.REVISING_ENTRIES
    assert "[remix.e70]" in revising and revising.index("[remix.e70]") < revising.index("[remix.e0]")


def test_an_entry_for_another_style_is_not_given(monkeypatch):
    entries = [SimpleNamespace(id="remix.a", stages=("remix",), symptoms=(), styles=("amapiano",), basis="practice", topic="remix"),
               SimpleNamespace(id="remix.b", stages=("mix",), symptoms=(), styles=(), basis="practice", topic="remix")]
    monkeypatch.setattr(brief.knowledge, "pool", lambda: tuple(entries))
    monkeypatch.setattr(brief.knowledge, "brief", lambda found: " ".join(f"[{e.id}]" for e in found))
    assert "[remix.a]" not in brief.knowledge_text(styles=("house",)) and "[remix.b]" not in brief.knowledge_text()
    assert "[remix.a]" in brief.knowledge_text(styles=("amapiano",)) and "[remix.a]" in brief.knowledge_text()


def test_the_words_of_a_stretch_of_the_song_can_be_asked_for():
    song = Song()
    song.words = [{"from": 2.0, "to": 2.25, "word": "la"}, {"from": 20.0, "to": 20.25, "word": "lo"}]
    seen = agent.look(song, [{"tool": "words", "args": {"from": 1, "to": 5}}])
    assert '"la"' in seen and '"lo"' not in seen


# ------------------------------------------------------------------------------------------------------------- the command and the doors

@pytest.fixture
def command(monkeypatch, tmp_path):
    from djai.lean.producer import __main__ as cli

    studio = Studio()
    monkeypatch.setattr(agent, "load", studio.load)
    monkeypatch.setattr(agent, "studio", lambda: agent.Studio(studio.load, studio.render, studio.check))
    for name in ("DJAI_PRODUCER_MODEL", "DJAI_PRODUCER_VIA", "DJAI_PRODUCER_USD_PER_M", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(cli, "_studio_missing", lambda folder, style: [])        # this machine's sounds have a test of their own
    monkeypatch.setattr(agent, "_spawn", agent._work)                            # the stand-ins live in this process
    monkeypatch.setattr(cli.shutil, "which", lambda name: f"/usr/bin/{name}")
    song_files(tmp_path / "07")
    real = cli.brief.optional   # the ears' check before a run reads this machine and real song files: it has tests of its own
    monkeypatch.setattr(cli.brief, "optional", lambda name: None if name == "ready" else real(name))
    return cli


def song_files(folder, without=()):
    """A booth folder in name only: what the start gate looks for."""
    folder.mkdir(parents=True, exist_ok=True)
    from djai.lean.producer.__main__ import SONG_FILES

    for name in SONG_FILES:
        if name in without:
            (folder / name).unlink(missing_ok=True)
        else:
            (folder / name).write_bytes(b"")
    return folder


def test_plan_writes_the_brief_and_asks_nobody(command, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(agent, "studio", None)                   # reading the song is all it needs: no renderer, no checks
    assert command.main(["plan", str(tmp_path / "07"), "--out", str(tmp_path / "out")]) == 0
    said = capsys.readouterr().out
    assert "who you are" in said and "tokens" in said and "caching saves" in said and "$" in said
    assert "SONG 07" in (tmp_path / "out" / "brief.txt").read_text()
    assert (tmp_path / "out" / "question.txt").is_file() and not (tmp_path / "out" / "turns").exists()


def test_without_the_pinned_model_nothing_is_made(command, tmp_path, capsys):
    assert command.main(["make", str(tmp_path / "07"), "--out", str(tmp_path / "out")]) == 2
    assert "DJAI_PRODUCER_MODEL" in capsys.readouterr().err


def test_the_api_door_needs_its_key(command, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("DJAI_PRODUCER_MODEL", "the-pinned-one")
    monkeypatch.setenv("DJAI_PRODUCER_VIA", "api")
    assert command.main(["make", str(tmp_path / "07"), "--out", str(tmp_path / "out")]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_the_output_may_not_lie_in_the_public_checkout(command, capsys):
    inside = Path(__file__).resolve().parents[1] / "outputs" / "remix"
    assert command.main(["plan", "07", "--out", str(inside)]) == 2
    assert "checkout" in capsys.readouterr().err and not inside.exists()


def test_make_runs_the_turns_through_the_door_of_the_environment(command, tmp_path, monkeypatch, capsys, keys):
    monkeypatch.setattr(agent, "load", lambda folder: SungSong())
    studio = Studio(SungSong())
    monkeypatch.setattr(agent, "studio", lambda: agent.Studio(studio.load, studio.render, studio.check))
    model = Model(planned(), hand_in(remix_sung(), content=True, steps=all_steps()))
    monkeypatch.setenv("DJAI_PRODUCER_MODEL", "the-pinned-one")
    monkeypatch.setattr(command, "door", lambda name, prices: model)
    assert command.main(["make", str(tmp_path / "07"), "--out", str(tmp_path / "out"), "--turns", "2"]) == 0
    said = capsys.readouterr().out
    assert "signed" in said and "delivery" in said
    assert json.loads((tmp_path / "out" / "run.json").read_text())["model"] == "the-pinned-one"


def test_a_door_that_fails_stops_the_run_and_says_how_to_go_on(command, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DJAI_PRODUCER_MODEL", "the-pinned-one")
    monkeypatch.setattr(command, "door", lambda name, prices: Model(RuntimeError("not answered by the pinned model")))
    assert command.main(["make", str(tmp_path / "07"), "--out", str(tmp_path / "out")]) == 1
    err = capsys.readouterr().err
    assert "not answered by the pinned model" in err and "same command" in err


class Client:
    """A stand-in for the SDK's client: keeps what was sent, answers as told."""

    def __init__(self, model="the-pinned-one", stop="end_turn"):
        self.model, self.stop, self.sent, self.messages = model, stop, {}, self

    def __call__(self, **kw):
        return self

    def stream(self, **sent):
        self.sent = sent
        usage = SimpleNamespace(input_tokens=1000, output_tokens=2000, cache_creation_input_tokens=30000, cache_read_input_tokens=0)
        said = SimpleNamespace(model=self.model, stop_reason=self.stop, usage=usage,
                               content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text="{}")])

        class Stream:
            def __enter__(self):
                return SimpleNamespace(get_final_message=lambda: said)

            def __exit__(self, *a):
                return False

        return Stream()


def test_the_api_door_sends_the_brief_to_be_cached_and_counts_what_it_cost(command):
    client = Client()
    ask = command.ApiDoor("the-pinned-one", "key", (4.0, 20.0), make=client)
    assert ask("THE BRIEF", "THE QUESTION") == "{}"
    assert client.sent["model"] == "the-pinned-one" and client.sent["output_config"] == {"effort": "high"}
    assert client.sent["system"][0] == {"type": "text", "text": "THE BRIEF", "cache_control": {"type": "ephemeral", "ttl": "1h"}}
    assert "fallbacks" not in client.sent and "tools" not in client.sent
    assert ask.spent[0]["usd"] == pytest.approx((1000 * 4 + 30000 * 8 + 2000 * 20) / 1e6)


@pytest.mark.parametrize("client", [Client(model="another"), Client(stop="max_tokens"), Client(stop="refusal")])
def test_an_answer_by_another_model_or_cut_off_does_not_count_but_is_paid(command, client):
    ask = command.ApiDoor("the-pinned-one", "key", (4.0, 20.0), make=client)
    with pytest.raises(RuntimeError):
        ask("b", "q")
    assert ask.spent and ask.spent[0]["usd"] > 0


def test_the_money_of_a_remix_is_given_low_usual_and_high_for_3_5_and_8_calls_with_what_caching_saves(command):
    rows = command.estimate(45_000, 17_000, 10_000, (4.0, 20.0))
    assert [r["calls"] for r in rows] == [3, 5, 8]
    for r in rows:
        assert 0 < r["low"] < r["usual"] < r["high"] and r["saved"] > 0
    assert rows[0]["usual"] < rows[1]["usual"] < rows[2]["usual"] and rows[0]["saved"] < rows[2]["saved"]
    three = rows[0]      # cached once (twice the price), read twice (a tenth); the question: twice planning, once revising; 20k out a call
    assert three["usual"] == pytest.approx(((45_000 * 2.2 + 2 * 17_000 + 10_000) * 4 + 3 * 20_000 * 20) / 1e6, abs=0.005)
    assert three["saved"] == pytest.approx(45_000 * 0.8 * 4 / 1e6, abs=0.005)
    assert "assum" in command.money(rows, (4.0, 20.0)) and "caching saves" in command.money(rows, (4.0, 20.0))


def test_the_writing_tools_of_the_studio_are_called_by_name_and_are_in_the_protocol(monkeypatch):
    def euclid(hits: int, steps: int = 16):
        """Spreads hits over steps."""
        return "X" * hits + "." * (steps - hits)

    module = SimpleNamespace(TOOLS={"euclid": euclid}, SCALES={})
    monkeypatch.setattr(brief, "optional", lambda name: module if name == "pattern_tools" else None)
    assert "euclid(hits, steps?)" in agent.protocol() and "- tune:" in agent.protocol()
    seen = agent.look(Song(), [{"tool": "euclid", "args": {"hits": 3, "steps": 8}}, {"tool": "euclid", "args": {"beats": 2}}])
    assert '"XXX....."' in seen and seen.count("could not") == 1


@pytest.mark.parametrize("broken", [{"bars": 16, "sections": "drop"}, {"bars": 16, "tracks": [{"name": "k", "sound": "test.kick", "moves": 3}]},
                                    {"bars": 16, "chops": [1, 2]}])
def test_a_score_so_malformed_that_the_check_itself_fails_is_refused_not_a_crash(tmp_path, broken):
    model = Model(hand_in(broken), hand_in(remix(), content=True))
    made = run(tmp_path, model)
    assert made["done"] and made["turns"][0]["kind"] == "refused"


def test_braces_in_the_talk_around_the_answer_do_not_waste_it():
    assert agent.read('I use {style} here. {"note": 1} {"score": {"bars": 8}}')["score"] == {"bars": 8}


def test_decisions_out_of_form_do_not_stop_the_run(tmp_path):
    said = json.dumps({"score": remix(), "decisions": [{"what": "x", "entries": 5}, "no", {"entries": "ab"}], "content": True})
    made = run(tmp_path, Model(said))
    assert made["done"] and made["turns"][0]["unknown"] == []


def test_the_ears_are_not_called_once_the_cap_is_reached(tmp_path):
    ears = Judge()
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "spent.jsonl").write_text('{"who": "producer", "usd": 2.0}\n')
    run(tmp_path, Model(), hear=ears, cap_usd=2.0)
    assert ears.met == 0 and ears.knew == 0


def test_what_the_renderer_warns_of_reaches_him_as_not_passed(tmp_path):
    class Warns(Studio):
        def render(self, s, material, bars=None):
            rendered = super().render(s, material, bars)
            rendered.report = {"warnings": ["track 'kick' may be masked in bars 3-4"], "master": {"lufs": -9}}
            return rendered

    model = Model(hand_in(remix([(1, "x")])), hand_in(remix(name="two"), content=True))
    made = run(tmp_path, model, Warns())
    assert "UNSURE studio: track 'kick' may be masked in bars 3-4" in model.asked[1][1]
    assert made["done"]                                                          # a warning does not stand in the way of signing


def _desk():
    num = SimpleNamespace(low=0, high=2000, default=0, words="cut below this")
    choice = SimpleNamespace(options=(12, 24), default=12, words="dB an octave")
    data = SimpleNamespace(words="bell bands [[hz, db, q], ...]")
    return SimpleNamespace(
        KINDS={"eq": SimpleNamespace(words="parametric EQ: low cut and bells.", PARAMS={"highpass": num, "slope": choice, "bands": data, "key": data}),
               "duck": SimpleNamespace(words="under hits", PARAMS={})},
        NOT_IN_A_STRIP={"duck": "write the track's duck"}, STYLES=("house",),
        preset=lambda role, style: SimpleNamespace(set={"steps": [SimpleNamespace(kind="eq")] if role == "kick" else []}))


def test_devices_are_listed_one_line_each_with_the_usual_chain_when_a_score_can_ask_for_them(monkeypatch):
    monkeypatch.setattr(brief, "optional", lambda name: _desk() if name == "devices" else None)
    monkeypatch.setattr(brief.score, "__doc__", "a score with no way to ask for one")
    assert "THE DEVICES" not in brief.text(brief.blocks("t", Song(), protocol="p"))
    monkeypatch.setattr(brief.score, "__doc__", "``strip``: devices in order, see the devices")
    said = brief.text(brief.blocks("t", Song(), protocol="p"))
    assert "- eq (parametric EQ): highpass 0..2000 (0), slope 12|24 (12), bands [[hz, db, q], ...]" in said
    assert "- duck" not in said and "key" not in said.split("THE DEVICES")[1].split("\n")[1]
    assert "usual chain" in said and "kick eq" in said


def test_he_sees_how_each_track_stood_in_the_mix(tmp_path):
    class Desk(Studio):
        def render(self, s, material, bars=None):
            rendered = super().render(s, material, bars)
            rendered.report = {"master": {"lufs": -8.4, "asked_lufs": -8.0, "true_peak_dbtp": -1.0, "max_limiting_db": 8.0, "reached": True},
                               "tracks": {"kick": {"role": "kick", "loudness": -14.2, "peak_db": -3.1, "plays": "1-16", "level_db": 0},
                                          "pad": {"role": "chords", "loudness": None, "peak_db": None, "plays": ""}}}
            return rendered

    model = Model(hand_in(remix([(1, "x")])), hand_in(remix(name="two"), content=True))
    run(tmp_path, model, Desk())
    asked = model.asked[1][1]
    assert "kick (kick): -14.2 LUFS, peak -3.1 dB, bars 1-16" in asked
    assert "pad (chords): silent" in asked
    assert "master: -8.4 LUFS (asked -8), true peak -1 dB\n" in asked


def test_a_figure_the_master_report_does_not_give_is_left_out_not_shown_as_zero():
    assert agent.desk({"master": {"lufs": -9.6}}) == "master: -9.6 LUFS"


class Listener:
    """Ears in the shape the command binds them: ``hear``, ``meet``, ``compare`` and what they cost."""

    def __init__(self):
        self.spent, self.met, self.heard, self.compared = [], 0, [], []

    def __call__(self, rendered, s, material):
        self.heard.append(label(s))
        return [Line("drop hits", "ok", 1, "it does")]

    def meet(self, material):
        self.met += 1
        self.spent.append({"usd": 0.01})
        return "WHAT THE EARS SAY ABOUT THE ORIGINAL: a sung hook"

    def compare(self, a, b):
        self.compared.append((a.report, b.report))
        return "b in both orders (a lead from a listening model)"


def test_the_ears_hear_the_original_once_and_he_reads_it_with_the_song(tmp_path):
    ears = Listener()
    with pytest.raises(ConnectionError):
        run(tmp_path, Model(ConnectionError("down")), hear=ears)
    model = Model(hand_in(remix(), content=True))
    made = run(tmp_path, model, hear=ears)
    assert ears.met == 1 and "a sung hook" in model.asked[0][0] and made["usd"] == 0.01


def test_the_ways_of_a_rehearsal_are_not_ranked_by_the_listener(tmp_path):
    ears = Listener()
    wish = {"rehearse": {"from": 1, "to": 3, "base": remix(name="one"), "ways": {"plain": {}, "two": {"why": {"name": "two"}}}}}
    model = Model(json.dumps(wish), hand_in(remix(name="signed"), content=True))
    run(tmp_path, model, hear=ears)
    assert ears.compared == [] and ears.heard == [] and "BY EAR" not in model.asked[1][1] and 'WAY "two"' in model.asked[1][1]


def test_the_command_binds_the_ears_for_what_is_asked_before_the_build_and_counts_the_cost(command, tmp_path, monkeypatch):
    ears = SimpleNamespace(usd=0.0, cap_usd=3.0)

    def meet(material, ask):
        ask.usd += 0.02
        return "met"

    module = SimpleNamespace(from_environment=lambda folder, cap_usd: ears, meet=meet)
    taste = SimpleNamespace(know=lambda material, ask: {"text": "known"})
    monkeypatch.setattr(brief, "optional", lambda name: module if name == "hearing" else taste if name == "taste" else None)
    monkeypatch.setenv("DJAI_LISTENER", "qwen")
    bound = command._ears(tmp_path, 3.0)
    assert bound.meet(None) == "met" and bound.spent == [{"usd": 0.02}] and bound.know(None) == {"text": "known"}
    assert not hasattr(bound, "gate") and not hasattr(bound, "compare")


def test_hearing_asked_for_without_a_listener_is_said_not_ignored(command, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("DJAI_PRODUCER_MODEL", "the-pinned-one")
    monkeypatch.delenv("DJAI_LISTENER", raising=False)
    monkeypatch.setattr(command, "door", lambda name, prices: Model())
    assert command.main(["make", str(tmp_path / "07"), "--out", str(tmp_path / "out"), "--hear"]) == 2
    assert "DJAI_LISTENER" in capsys.readouterr().err


def test_an_example_score_of_the_style_that_fits_best_is_shown(monkeypatch):
    styles = SimpleNamespace(names=lambda: ["club", "house"], manual=lambda n: f"STYLE {n}", fits=lambda m: [("house", 0.9, "why"), ("club", 0.5, "why")])
    examples = SimpleNamespace(names=lambda: ["club", "house"], text=lambda n: f"EXAMPLE OF {n}")
    monkeypatch.setattr(brief, "optional", {"styles": styles, "examples": examples}.get)
    text = brief.text(brief.blocks("t", Song(), protocol="p"))
    assert "EXAMPLE OF house" in text and "EXAMPLE OF club" not in text and text.index("SONG 07") < text.index("EXAMPLE OF")
    assert "EXAMPLE OF club" in brief.text(brief.blocks("t", Song(), style="club", protocol="p"))


def test_the_worked_examples_of_a_remix_come_with_the_planning_turn_only(monkeypatch):
    entry = SimpleNamespace(id="remix.a", stages=("remix",), symptoms=(), styles=(), basis="practice", topic="remix")
    monkeypatch.setattr(brief.knowledge, "pool", lambda: (entry,))
    monkeypatch.setattr(brief.knowledge, "brief", lambda found: "THE ENTRY")
    monkeypatch.setattr(brief.knowledge, "STEPS", ("remix",))
    monkeypatch.setattr(brief.knowledge, "all_examples", lambda step: ["x"])
    monkeypatch.setattr(brief.knowledge, "lessons", lambda found: "A WORKED CASE")
    assert "A WORKED CASE" in brief.knowledge_text() and "A WORKED CASE" not in brief.knowledge_text(revising=True)


def test_neither_topic_of_the_pool_crowds_the_other_out(monkeypatch):
    def entry(topic, k, basis):
        return SimpleNamespace(id=f"{topic}.e{k:02d}", topic=topic, stages=("remix",), symptoms=(), styles=(), basis=basis)

    pool = [entry("production", k, "measured") for k in range(70)] + [entry("remix", k, "judgement") for k in range(70)]
    monkeypatch.setattr(brief.knowledge, "pool", lambda: tuple(pool))
    monkeypatch.setattr(brief.knowledge, "brief", lambda found: " ".join(f"[{e.id}]" for e in found))
    monkeypatch.setattr(brief.knowledge, "STEPS", ())
    text = brief.knowledge_text()
    assert text.count("[remix.") == text.count("[production.") == brief.PLANNING_ENTRIES // 2 and "[remix.e00]" in text


def test_some_example_score_is_shown_when_the_fitting_style_has_none(monkeypatch):
    styles = SimpleNamespace(names=lambda: ["club", "house"], manual=lambda n: "S", fits=lambda m: [("house", 0.9, "y"), ("club", 0.5, "y")])
    examples = SimpleNamespace(names=lambda: ["club"], text=lambda n: f"EXAMPLE OF {n}")
    monkeypatch.setattr(brief, "optional", {"styles": styles, "examples": examples}.get)
    assert "EXAMPLE OF club" in brief.text(brief.blocks("t", Song(), protocol="p"))


def test_what_the_checks_and_ears_did_not_pass_picks_the_knowledge_for_it():
    def line(name, state="fault"):
        return {"name": name, "state": state, "bar": None, "text": ""}

    assert agent._symptoms([line("drums_time"), line("pitch_clash"), line("sibilance"), line("muddy"), line("tension", "unsure"),
                            line("hook", "ok")]) == {"off_beat", "key_clash", "harsh", "muddy"}
    assert agent._symptoms([line("tension", "unsure"), line("energy_sections", "unsure")]) == {"dull", "energy_drop"}
    assert set(agent.SYMPTOM_OF.values()) <= set(knowledge.SYMPTOMS) | set(knowledge.CHECKS)


def test_the_long_list_of_recorded_hits_is_grouped_and_a_line_of_one_can_be_asked_for(monkeypatch):
    hits = SimpleNamespace(compact=lambda manual: "THE SOUNDS\n- grouped hits", line=lambda name: f"- {name.rstrip('*')} (drum): whole line")
    monkeypatch.setattr(brief, "optional", lambda name: hits if name == "sounds_hits" else None)
    assert "- grouped hits" in brief.text(brief.blocks("t", Song(), protocol="p"))
    assert "- sound:" in agent.protocol()
    assert "- hit.kick (drum): whole line" in agent.look(Song(), [{"tool": "sound", "args": {"name": "hit.kick*"}}])


def test_one_sounds_line_can_be_asked_for_without_the_hits_too(monkeypatch):
    monkeypatch.setattr(brief, "optional", lambda name: None)
    seen = agent.look(Song(), [{"tool": "sound", "args": {"name": "test.kick"}}, {"tool": "sound", "args": {"name": "no.such"}}])
    assert "- test.kick (drum" in seen and "there is no sound 'no.such'" in seen


def test_every_sound_a_style_file_names_is_in_the_studio():
    """A name the studio does not have is refused by score.check, so a producer who follows the style is turned away."""
    import tomllib

    def named(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "sound" and isinstance(value, str):
                    yield value
                elif key == "sounds" and isinstance(value, list):
                    yield from (v for v in value if isinstance(v, str))
                else:
                    yield from named(value)
        elif isinstance(node, list):
            for value in node:
                yield from named(value)

    have = set(sound_registry.sounds())
    families = {n.split(".")[0] for n in have}
    files = sorted(Path(agent.__file__).parent.glob("styles/*.toml"))
    missing = {f"{path.stem}: {name}" for path in files for name in named(tomllib.loads(path.read_text(encoding="utf-8")))
               if not (name in have if "." in name else name in families)}
    assert files and not missing, sorted(missing)


# ------------------------------------------------------------------------------------------------- one total, the ears' cap inside it

class Greedy(Client):
    """An API that writes as much as it is allowed, and finds nothing cached: the dearest a call can be."""

    def stream(self, **sent):
        self.sent = sent
        asked = sent["messages"][0]["content"]
        asked = asked if isinstance(asked, str) else "".join(part["text"] for part in asked)
        usage = SimpleNamespace(input_tokens=brief.tokens(asked), output_tokens=sent["max_tokens"],
                                cache_creation_input_tokens=brief.tokens(sent["system"][0]["text"]), cache_read_input_tokens=0)
        score_ = remix([(1, "x")], name=str(sent["max_tokens"]) + str(usage.input_tokens))
        said = SimpleNamespace(model=self.model, stop_reason="end_turn", usage=usage,
                               content=[SimpleNamespace(type="text", text=hand_in(score_))])

        class Stream:
            def __enter__(self):
                return SimpleNamespace(get_final_message=lambda: said)

            def __exit__(self, *a):
                return False

        return Stream()


def greedy_ears(monkeypatch, command):
    """Ears over the real spending ledger that ask until it refuses, 25 cents a request."""
    from djai.lean import listen_api, song_budget

    def from_environment(folder, cap_usd):
        return SimpleNamespace(cap_usd=cap_usd, usd=0.0, folder=folder, asked=0)

    def meet(material, ask):
        while True:
            ask.asked += 1
            try:
                ledger = song_budget.Ledger(ask.folder / "ears_spend.json", f"clip{ask.asked}", ask.cap_usd, ask.cap_usd)
                ledger.reserve(0.25)
            except listen_api.ListenerOff:
                return "NOT HEARD: the ears' cap is reached"

    module = SimpleNamespace(from_environment=from_environment, meet=meet)
    monkeypatch.setattr(brief, "optional", lambda name: module if name == "hearing" else None)
    monkeypatch.setenv("DJAI_LISTENER", "qwen")


@pytest.mark.parametrize("cap, ears_cap", [(5.0, 1.5), (2.0, 1.5), (1.0, 1.5), (3.0, 0.0), (0.4, 0.4)])
def test_the_thinking_and_the_ears_together_never_pass_the_total(command, tmp_path, monkeypatch, cap, ears_cap):
    greedy_ears(monkeypatch, command)
    out = tmp_path / "out"
    out.mkdir()
    ask = command.ApiDoor("the-pinned-one", "key", (4.0, 20.0), make=Greedy())
    made = agent.make("remix it", tmp_path / "07", out, ask, command._ears(out, ears_cap), cap_usd=cap, turns=9, studio=Studio(), order=False)
    ledger = out / "ears_spend.json"
    listened = json.loads(ledger.read_text())["run_usd"] if ledger.is_file() else 0.0
    assert made["usd"] <= cap + 1e-9 and listened <= ears_cap + 1e-9
    assert made["usd"] >= listened and "cap" in made["stopped"]
    if cap - ears_cap >= 2:                      # the ears are asked first now: what is theirs is gone before he thinks
        assert sum(t["kind"] == "score" for t in made["turns"]) >= 1          # the money is used, not only guarded


def test_a_call_near_the_cap_is_let_write_only_as_much_as_is_left(command):
    ask = command.ApiDoor("the-pinned-one", "key", (4.0, 20.0), make=Client())
    before, question = "b" * 40_000, "q" * 20_000                              # 20,000 and 10,000 tokens
    assert ask.afford(before, question, 10.0) and ask.max_tokens == command.MAX_TOKENS
    worst_in = (20_000 * 2 + 10_000) * 2.0 / 1.7 * 4 / 1e6
    assert ask.afford(before, question, worst_in + 0.30) and ask.max_tokens == pytest.approx(15_000, abs=2)
    assert not ask.afford(before, question, worst_in + 0.20)                   # under the least a score takes


def test_the_client_door_holds_its_output_to_the_same_limit(command, monkeypatch):
    from djai.lean.booth import dj

    seen = []

    def closed_book(model, used=None):
        def ask(before, question):
            seen.append(os.environ.get("CLAUDE_CODE_MAX_OUTPUT_TOKENS"))
            return "{}"
        return ask

    monkeypatch.setattr(dj, "closed_book", closed_book)
    monkeypatch.delenv("CLAUDE_CODE_MAX_OUTPUT_TOKENS", raising=False)
    ask = command.ClientDoor("the-pinned-one", (4.0, 20.0))
    assert ask.afford("b" * 700, "q" * 700, 5.0)
    ask("b", "q")
    assert seen == [str(command.MAX_TOKENS)] and "CLAUDE_CODE_MAX_OUTPUT_TOKENS" not in os.environ


def test_the_command_takes_one_total_of_5_and_150_of_it_for_the_ears(command, tmp_path, monkeypatch, capsys):
    got = {}
    monkeypatch.setenv("DJAI_PRODUCER_MODEL", "the-pinned-one")
    monkeypatch.setenv("DJAI_LISTENER", "qwen")                 # --hear: the gate wants a listener named
    monkeypatch.setattr(command, "door", lambda name, prices: "the door")
    monkeypatch.setattr(command, "_ears", lambda out, cap: got.setdefault("ears", cap))
    monkeypatch.setattr(agent, "make", lambda *a, **k: got.update(cap=k["cap_usd"]) or {"done": False, "stopped": "x", "turns": [], "usd": 0, "best": None})
    command.main(["make", str(tmp_path / "07"), "--out", str(tmp_path / "out"), "--hear"])
    assert got == {"ears": 1.5, "cap": 5.0}


def test_the_writing_tools_are_listed_short_and_one_is_given_in_full_when_asked(monkeypatch):
    def euclid(hits: int, steps: int = 16):
        """Spreads hits over steps. A long second sentence about how."""
        return "x"

    module = SimpleNamespace(TOOLS={"euclid": euclid}, SCALES={"minor": ()}, manual=lambda: "THE LONG MANUAL")
    monkeypatch.setattr(brief, "optional", lambda name: module if name == "pattern_tools" else None)
    said = agent.tools_manual()
    assert "- euclid(hits, steps?): Spreads hits over steps." in said and "second sentence" not in said and "LONG" not in said
    assert "minor" in said
    seen = agent.look(Song(), [{"tool": "how", "args": {"name": "euclid"}}])
    assert "second sentence" in seen and "16" in seen


def keys_part(chords=((1, "Am"), (3, "F")), **play):
    s = remix()
    s["chords"] = [list(c) for c in chords]
    s["tracks"].append({"name": "keys", "sound": "test.keys", "play": [{"comp": "..x...x.", "from": 1, "to": 5, "low": "C3", **play}]})
    return s


def test_chords_on_a_rhythm_are_one_play_written_out_for_the_studio_and_kept_short_for_him(tmp_path, keys):
    class Reads(Studio):
        def render(self, s, material, bars=None):
            self.played = s
            return super().render(s, material, bars)

    studio, model = Reads(), Model(hand_in(keys_part()), hand_in(remix(), content=True))
    run(tmp_path, model, studio, turns=1)
    play = studio.played["tracks"][1]["play"][0]
    assert "comp" not in play and len(play["notes"]) > 20 and play["from"] == 1
    assert '"comp": "..x...x."' not in (tmp_path / "out" / "best_score.json").read_text()
    assert json.loads((tmp_path / "out" / "turns" / "01" / "turn.json").read_text())["score"]["tracks"][1]["play"][0]["comp"] == "..x...x."
    assert "comp" in agent.protocol()


@pytest.mark.parametrize("wrong", [{"chords": ()}, {"rhythm": "x"}, {"comp": "..q."}])
def test_a_rhythm_that_cannot_be_written_out_is_said_back(tmp_path, keys, wrong):
    play = {k: v for k, v in wrong.items() if k != "chords"}
    model = Model(hand_in(keys_part(**({"chords": ()} if "chords" in wrong else {}), **play)), hand_in(remix(), content=True))
    made = run(tmp_path, model)
    assert made["turns"][0]["kind"] == "refused" and "comp" in made["turns"][0]["said"]


# ------------------------------------------------------------------------------------------------- a score somebody wrote

def test_play_renders_and_checks_a_hand_written_score_and_asks_nobody(command, tmp_path, capsys, keys):
    score_file = tmp_path / "score.json"
    score_file.write_text(json.dumps(keys_part()))
    assert command.main(["play", str(tmp_path / "07"), str(score_file), "--out", str(tmp_path / "out")]) == 0
    said = capsys.readouterr().out
    assert "All 1 measurement(s) passed" in said
    assert (tmp_path / "out" / "mix.flac").is_file() and "notes" in (tmp_path / "out" / "score.json").read_text()


def test_play_says_why_a_score_cannot_be_played(command, tmp_path, capsys):
    broken = remix()
    del broken["sections"]
    score_file = tmp_path / "score.json"
    score_file.write_text(json.dumps(broken))
    assert command.main(["play", str(tmp_path / "07"), str(score_file), "--out", str(tmp_path / "out")]) == 1
    assert "the sections end at bar 1" in capsys.readouterr().out


def test_the_pools_own_spelling_of_a_style_is_not_lost(monkeypatch):
    def entry(name, style):
        return SimpleNamespace(id=f"production.{name}", topic="production", stages=("remix",), symptoms=(), styles=(style,), basis="practice")

    monkeypatch.setattr(brief.knowledge, "pool", lambda: (entry("a", "afro house"), entry("m", "moombahton"), entry("t", "techno")))
    monkeypatch.setattr(brief.knowledge, "brief", lambda found: " ".join(f"[{e.id}]" for e in found))
    monkeypatch.setattr(brief.knowledge, "STEPS", ())
    assert "[production.a]" in brief.knowledge_text(styles=("afro_house",))
    assert "[production.m]" in brief.knowledge_text(styles=("reggaeton",))
    assert "[production.t]" not in brief.knowledge_text(styles=("afro_house",))


# ------------------------------------------------------------------------------------------- the owner's working order

class SungSong(Song):
    """The made-up song with four sung phrases: three distinct lines, the first sung twice."""
    phrases = [[2.0, 3.0], [6.0, 7.0], [10.0, 11.0], [14.0, 15.0]]
    words = [{"from": a + 0.1 * k, "to": a + 0.1 * k + 0.05, "word": w}
             for a, said in zip((2.0, 6.0, 10.0, 14.0), ("love me now", "love me now", "take the night", "dance till morning"))
             for k, w in enumerate(said.split())]


def all_steps(first=1, last=50, how="did"):
    return [[n, how, f"step {n}"] for n in range(first, last + 1)]


def planned(**change):
    plan = {"known_by": "the hook", "idea": "the hook on a flute", "tune": [41, 45], "loop": [2, 4],
            "form": "the club arrangement with a longer break", "builds": ["a roll that doubles", "a filtered loop of the singer"],
            "bass": "the song's own bass line under every drop and verse",
            "lines": [[1, 9], [2, 17], [3, 25]], "lead": ["own", "test.lead", "test.bell"],
            "lead_why": "the song's own family", **change}
    return json.dumps({"plan": plan})


def remix_sung(take=(1, 17), **more):
    s = remix(**more)
    s["bars"] = 16
    s["tracks"].append({"name": "voice", "part": "voice", "play": [{"take": list(take), "at": 1}]})
    return s


@pytest.fixture
def keys(monkeypatch):
    for name in ("test.keys", "test.lead", "test.bell"):
        monkeypatch.setitem(sound_registry._SOUNDS, name, sound_registry.Sound(
            name, "notes", "chords", "a stand-in instrument", lambda *a: None, "own synth"))


def ordered(tmp_path, *answers, **kw):
    studio, model = Studio(SungSong()), Model(*answers)
    return run(tmp_path, model, studio, order=True, **kw), model, studio


def test_the_plan_of_the_whole_song_comes_before_any_sound(tmp_path, keys):
    made, model, studio = ordered(tmp_path, hand_in(remix_sung(), content=True), planned(),
                                  hand_in(remix_sung(), content=True, steps=all_steps()))
    assert [t["kind"] for t in made["turns"]] == ["refused", "plan", "score"] and made["done"]
    assert "plan first" in model.asked[1][1] and len(studio.rendered) == 1
    assert "YOUR PLAN" in model.asked[2][1] and "the hook on a flute" in model.asked[2][1]
    before = model.asked[0][0]
    assert "THE WHOLE SONG FIRST" in before and "70 %" in before and "1. \"love me now\"" in before and "3. \"dance till morning\"" in before


@pytest.mark.parametrize("change, said", [
    ({"lines": [[1, 9], [2, "out: x"], [3, "out: y"]]}, "70 %"),
    ({"lines": [[1, 9], [2, 17]]}, "line 3"),
    ({"loop": [2, 5]}, "two bars"),
    ({"loop": [30, 32]}, "nobody sings"),
    ({"lead": ["own", "test.lead"]}, "three"),
    ({"lead": ["own", "test.lead", "no.such"]}, "no.such"),
    ({"lead": ["test.keys", "test.lead", "test.bell"]}, "its own recording"),
    ({"form": ""}, "form"),
    ({"bass": ""}, "bass"),
    ({"builds": ["one"]}, "two"),
    ({"builds": ["a clap roll", "A clap roll."]}, "differ"),
    ({"known_by": ""}, "known_by")])
def test_a_plan_that_breaks_the_hard_rules_is_said_back(tmp_path, keys, change, said):
    made, model, _ = ordered(tmp_path, planned(**change), planned(), hand_in(remix_sung(), content=True, steps=all_steps()))
    assert made["turns"][0]["kind"] == "refused" and said in model.asked[1][1]


def test_less_than_seventy_percent_of_the_lines_in_the_score_itself_is_a_fault(tmp_path, keys):
    made, model, _ = ordered(tmp_path, planned(), hand_in(remix_sung(take=(1, 5), name="short"), content=True, steps=all_steps()),
                             hand_in(remix_sung(name="whole"), content=True, steps=all_steps()))
    assert made["done"] and "lyrics_kept" in model.asked[2][1] and "1 of 3" in model.asked[2][1]


def test_every_step_is_accounted_for_and_only_changes_are_said_again(tmp_path, keys):
    made, model, _ = ordered(tmp_path, planned(), hand_in(remix_sung(name="a"), steps=all_steps(1, 10)),
                             hand_in(remix_sung(name="b"), content=True,
                                     steps=[[1, "ask", "who may release it?"], *all_steps(11, 50, "out")]))
    assert "steps 11, 12" in model.asked[2][1] and made["done"]
    assert [n for n, _ in made["ask"]] == [1, 4, 50]
    page = (tmp_path / "out" / "steps.md").read_text()
    assert "who may release it?" in page and page.count("\n| ") >= 50


def test_the_fifty_steps_are_fifty_short_lines_and_one_is_given_in_full_when_asked():
    said = brief.text(brief.blocks("t", Song(), protocol="p", order=True))
    block = said[said.index("THE FIFTY STEPS"):].split("\n\n")[0]
    assert "1. Confirm rights or scope" in block and "50. Check on real systems" in block and len(block) < 3000
    assert "official remix stems" not in block
    assert "official remix stems" in agent.look(Song(), [{"tool": "step", "args": {"number": 1}}])
    assert "THE FIFTY STEPS" not in brief.text(brief.blocks("t", Song(), protocol="p"))


def test_a_steps_line_is_its_number_name_and_state_and_the_rest_is_asked_for(tmp_path, monkeypatch):
    page = tmp_path / "steps.md"
    page.write_text("## 1. Prep\n| Step | What | Words | Knowledge | Tool | Check and test | State |\n|---|---|---|---|---|---|---|\n"
                    "| 9 | Warp | grid | remix.x | `voice.warp` | `voice_time` (test_a_late_voice) | partly: no test in a render |\n"
                    "| 1 | Confirm rights | stems | | | | a person's step: ask whose permission |\n| 7 | Set up | buses | | | | |\n")
    monkeypatch.setattr(working_order, "TABLE", page)
    said = working_order.block()
    assert "9. Warp [partly]" in said and "1. Confirm rights [a person's step]" in said and "7. Set up [not checked]" in said
    assert "voice.warp" not in said and "voice_time" not in said
    assert "voice.warp" in working_order.row(9) and "test_a_late_voice" in working_order.row(9)


def test_the_delivery_is_made_at_the_end_of_a_run_by_the_run(tmp_path, monkeypatch):
    called = []

    def make(out, folder):
        called.append((Path(out).name, Path(folder).name))
        return {"ok": True, "folder": str(Path(out) / "delivery"), "checks": []}

    real = brief.optional
    monkeypatch.setattr(brief, "optional", lambda name: SimpleNamespace(make=make) if name == "delivery" else real(name))
    made = run(tmp_path, Model(hand_in(remix(), content=True)))
    assert called == [("out", "07")] and made["delivery"]["ok"]
    assert json.loads((tmp_path / "out" / "run.json").read_text())["folder"] == str(tmp_path / "07")
    assert run(tmp_path, Model())["delivery"]["ok"] and len(called) == 1                  # not made again for the same best


def test_a_delivery_that_fails_or_is_absent_is_said_and_the_run_is_not_lost(tmp_path, monkeypatch):
    def make(out, folder):
        raise OSError("no room on the disk")

    real = brief.optional
    monkeypatch.setattr(brief, "optional", lambda name: SimpleNamespace(make=make) if name == "delivery" else real(name))
    made = run(tmp_path, Model(hand_in(remix(), content=True)))
    assert made["done"] and made["delivery"] == {"ok": False, "why": ["OSError: no room on the disk"]}
    monkeypatch.setattr(brief, "optional", lambda name: None if name == "delivery" else real(name))
    assert "not in this studio" in run(tmp_path, Model())["delivery"]["why"][0]


def test_a_song_with_no_tune_of_its_own_takes_three_instruments(tmp_path, keys):
    made, _, _ = ordered(tmp_path, planned(tune=None, lead=["test.keys", "test.lead", "test.bell"]),
                         hand_in(remix_sung(), content=True, steps=all_steps()))
    assert made["turns"][0]["kind"] == "plan" and made["done"]


def test_the_engineer_is_asked_by_trouble_word_or_stage():
    said = agent.look(Song(), [{"tool": "engineer", "args": {"trouble": "muddy"}}, {"tool": "engineer", "args": {"stage": "lowtime"}},
                               {"tool": "engineer"}])
    assert "muddy: causes" in said and "steps 20, 27" in said and "gain: Gain staging" in said and "harsh" in said


def test_the_songs_bass_line_is_given_as_notes_of_a_clip(monkeypatch):
    _stand_in(monkeypatch, bass_line=None)                     # where the bass part's own reader is not in the studio
    line = np.full(64 * 16, np.nan)
    line[:4] = 45.0
    read = []
    monkeypatch.setattr(style_rules, "bass_line", lambda m: read.append(1) or line)
    song = Song()
    said = agent.look(song, [{"tool": "bass_line", "args": {"from": 1, "to": 3}}, {"tool": "bass_line", "args": {"from": 3, "to": 5}}])
    assert '"A2"' in said and len(read) == 1                  # read from the audio once a run
    monkeypatch.setattr(style_rules, "bass_line", lambda m: None)
    assert "no bass" in agent.look(Song(), [{"tool": "bass_line", "args": {"from": 1, "to": 3}}])


def test_a_played_rhythm_is_written_out_as_tracks_and_without_a_name_they_are_listed(monkeypatch):
    _stand_in(monkeypatch, rhythm_choice=None)
    said = agent.look(Song(), [{"tool": "rhythm", "args": {"name": "maqsum", "at": 9, "bars": 4, "bpm": 124}}])
    assert '"hits"' in said and '"from": 9' in said and "darbuka" in said
    assert "PLAYED RHYTHMS" in agent.look(Song(), [{"tool": "rhythm"}])


def test_the_whole_pool_can_be_searched_by_words_by_step_and_by_name():
    every = knowledge.pool()
    last = [e for e in every if "remix" in e.stages][-1]
    said = agent.look(Song(), [{"tool": "knowledge", "args": {"id": last.id}}])
    assert last.id in said and last.do[:40] in said
    assert "production.kick-tune-to-the-key" in agent.look(Song(), [{"tool": "knowledge", "args": {"step": 20}}])
    said = agent.look(Song(), [{"tool": "knowledge", "args": {"words": "sidechain kick duck"}}])
    assert "duck" in said and said.count("\n") > 3
    assert "no entry" in agent.look(Song(), [{"tool": "knowledge", "args": {"words": "zzqqxx"}}])


def test_a_score_that_breaks_a_rule_of_the_style_comes_back_with_the_sentence_and_is_not_rendered(tmp_path, monkeypatch):
    monkeypatch.setattr(style_rules, "faults", lambda s, m, line=None: ["the drop's lead is not the song's hook"] if label(s) == "bad" else [])
    studio = Studio()
    model = Model(hand_in(remix(name="bad")), hand_in(remix(name="good"), content=True))
    made = run(tmp_path, model, studio)
    assert [t["kind"] for t in made["turns"]] == ["refused", "score"] and made["done"]
    assert "the drop's lead is not the song's hook" in model.asked[1][1] and [n for n, _ in studio.rendered] == ["good"]


def _too_loud(s, m, line=None):
    level = s["tracks"][0].get("level")
    return ["track 'kick' is only 3.5 dB under the recorded hook in bars 5 to 9 (write \"level\": -1.5)"] if level != -1.5 else []


def test_a_broken_rule_with_a_fixed_cure_is_repaired_played_and_told_and_costs_no_turn(tmp_path, monkeypatch):
    monkeypatch.setattr(style_rules, "faults", _too_loud)
    studio = Studio()
    model = Model(hand_in(remix([(1, "clips")], name="loud")), hand_in(remix([(1, "clips")], name="loud")), hand_in(remix(name="b"), content=True))
    made = run(tmp_path, model, studio)
    first = made["turns"][0]
    assert first["kind"] == "score" and first["score"]["tracks"][0]["level"] == -1.5
    assert studio.rendered[0] == ("loud", None) and made["turns"][1]["same_as"] == 1      # his own score again is the played one
    assert "the studio wrote level -1.5 on 'kick'" in model.asked[1][1]
    written = json.loads((tmp_path / "out" / "turns" / "01" / "score.json").read_text())
    assert written["tracks"][0]["level"] == -1.5


def test_what_needs_taste_still_goes_back_with_the_repairs_already_made(tmp_path, monkeypatch):
    monkeypatch.setattr(style_rules, "faults", lambda s, m, line=None: _too_loud(s, m) + (["the drop's lead is not the song's hook"] if label(s) == "bad" else []))
    studio = Studio()
    model = Model(hand_in(remix(name="bad")), hand_in(remix(name="good"), content=True))
    made = run(tmp_path, model, studio)
    assert [t["kind"] for t in made["turns"]] == ["refused", "score"] and made["turns"][0]["score"]["tracks"][0]["level"] == -1.5
    assert "not the song's hook" in model.asked[1][1] and "the studio wrote level -1.5 on 'kick'" in model.asked[1][1]
    assert "(write" not in model.asked[1][1]                                    # what was cured is not asked of him


def test_the_rules_have_an_allowance_of_their_own_and_the_run_ends_honestly_when_it_is_used_up(tmp_path, monkeypatch):
    monkeypatch.setattr(style_rules, "faults", lambda s, m, line=None: ["not kept"] if label(s).startswith("bad") else [])
    broken = ["no object here", "still none", "nor here"]                 # three unusable answers of the four borne
    studio = Studio()
    made = run(tmp_path, Model(*broken, *[hand_in(remix(name=f"bad{k}")) for k in range(3)], hand_in(remix(), content=True)), studio)
    assert made["done"] and len(studio.rendered) == 1                     # three rule refusals did not use up the other allowance
    studio = Studio()
    made = run(tmp_path / "again", Model(*[hand_in(remix(name=f"bad{k}")) for k in range(agent.RULE_REFUSALS)]), studio)
    assert not made["done"] and not studio.rendered and "rules" in made["stopped"] and made["best"] is None


def test_the_reference_desk_is_read_after_a_remix_is_played(tmp_path, monkeypatch):
    real = brief.optional
    desk = SimpleNamespace(report=lambda s, rendered: "reference: 1 passage; the bass is 4 dB under theirs")
    monkeypatch.setattr(brief, "optional", lambda name: desk if name == "reference" else None if name == "standards" else real(name))
    model = Model(hand_in(remix(name="a")), hand_in(remix(name="b"), content=True))
    run(tmp_path, model)
    assert "the bass is 4 dB under theirs" in model.asked[1][1]


def test_the_engineers_entries_for_what_was_found_come_with_the_next_turn(tmp_path):
    model = Model(hand_in(remix(name="a")), hand_in(remix(name="b"), content=True))
    studio = Studio()
    studio.check = lambda rendered, s, m, only=None: [Line("kick_bass", "fault", 9, "they pile up")] if label(s) == "a" else [Line("kick_bass", "ok", None, "")]
    run(tmp_path, model, studio)
    linked = [e for e, link in mix.manual()["links"].items() if "kick_bass" in link["checks"]]
    assert any(e in model.asked[1][1] for e in linked)


def test_the_person_is_asked_three_things_once_in_plain_words_and_the_run_goes_on(tmp_path, keys):
    made, model, _ = ordered(tmp_path, planned(), hand_in(remix_sung(), content=True, steps=all_steps()))
    assert made["done"] and [n for n, _ in made["ask"]] == [1, 4, 50]
    page = (tmp_path / "out" / "questions.md").read_text()
    assert "Whose permission" in page and "goes on" in page and page.count("\n- ") == 3
    assert "ask the person" not in model.asked[0][0].lower()          # the run asks, not the model


def test_what_the_person_has_already_said_is_not_asked_again_and_reaches_him(tmp_path, keys):
    made, model, _ = ordered(tmp_path, planned(), hand_in(remix_sung(), content=True, steps=all_steps()),
                             told={1: "my own song", 4: "official stems"})
    assert [n for n, _ in made["ask"]] == [50]
    assert "my own song" in model.asked[0][0] and "official stems" in model.asked[0][0]


def _stand_in(monkeypatch, **modules):
    real = brief.optional
    monkeypatch.setattr(brief, "optional", lambda name: modules[name] if name in modules else real(name))


def test_the_songs_loops_are_a_tool_when_the_voice_part_has_them(monkeypatch):
    def tool(material, line: int = 0, shape: str = "", drop: float = 33, bars: int = 8, variant: int = 0):
        return f"LINES FOR A DROP: line {line} {shape} at {drop}"

    _stand_in(monkeypatch, voice_loops=SimpleNamespace(tool=tool))
    assert "line 2 held word at 41" in agent.look(Song(), [{"tool": "loops", "args": {"line": 2, "shape": "held word", "drop": 41}}])
    assert "- loops:" in agent.tools_manual()
    _stand_in(monkeypatch, voice_loops=None)
    assert "- loops:" not in agent.tools_manual()
    assert "could not" in agent.look(Song(), [{"tool": "loops"}])


def test_without_a_name_the_rhythm_tool_chooses_for_the_song(monkeypatch):
    _stand_in(monkeypatch, rhythm_choice=SimpleNamespace(tool=lambda m, style="", origin="": f"RHYTHMS for this song ({style}, {origin})",
                                                         written_out=lambda s: s))
    assert "(club, egyptian)" in agent.look(Song(), [{"tool": "rhythm", "args": {"style": "club", "origin": "egyptian"}}])


def test_a_rhythm_track_of_a_score_is_written_out_before_it_is_checked(tmp_path, monkeypatch):
    def written_out(s):
        dum = {"name": "gulf dum", "sound": "test.kick", "play": [{"pattern": "X.......X.......", "from": 5, "to": 9}]}
        tracks = [dum if "rhythm" in t else t for t in s["tracks"]]
        return {**s, "tracks": tracks}

    _stand_in(monkeypatch, rhythm_choice=SimpleNamespace(written_out=written_out, tool=None))
    s = remix()
    s["tracks"].append({"name": "gulf", "rhythm": "khaliji", "play": [{"from": 5, "to": 9}]})
    run(tmp_path, Model(hand_in(s, content=True)))
    kept = json.loads((tmp_path / "out" / "turns" / "01" / "score.json").read_text())
    assert [t["name"] for t in kept["tracks"]][-1] == "gulf dum"


def test_only_the_two_styles_that_fit_best_are_given_in_full_and_another_is_asked_for(monkeypatch):
    def manual(name, variant=None):
        return f"STYLE {name}: the {name} one\nWORDS of {name}\nFULL DETAIL {name}"

    fake = SimpleNamespace(names=lambda: ["a", "b", "c"], manual=manual, fits=lambda m: [("c", 0.9, "x"), ("a", 0.5, "y"), ("b", 0.1, "z")])
    _stand_in(monkeypatch, styles=fake)
    said = brief.text(brief.blocks("t", Song(), protocol="p"))
    assert "FULL DETAIL c" in said and "FULL DETAIL a" in said and "FULL DETAIL b" not in said
    assert "STYLE b: the b one" in said and "WORDS of b" in said and '"style" tool' in said
    assert "FULL DETAIL b" in agent.look(Song(), [{"tool": "style", "args": {"name": "b"}}])
    assert "FULL DETAIL b" in brief.text(brief.blocks("t", Song(), protocol="p", style="b"))
    assert "could not" in agent.look(Song(), [{"tool": "style", "args": {"name": "zz"}}])


def test_a_style_asked_for_comes_whole_not_cut_off(monkeypatch):
    long = "STYLE a: long\n" + "x" * 15000 + " THE END"
    _stand_in(monkeypatch, styles=SimpleNamespace(names=lambda: ["a"], manual=lambda name, variant=None: long))
    said = agent.look(Song(), [{"tool": "style", "args": {"name": "a"}}])
    assert "THE END" in said and "cut off" not in said


def test_the_kick_is_chosen_by_a_tool_when_the_hits_part_has_one(monkeypatch):
    def tool(material, key=None, style="club", bpm=None, bass="bass.sub"):
        return f"KICK for {style} against {bass} in {key}"

    _stand_in(monkeypatch, kick_choice=SimpleNamespace(tool=tool))
    said = agent.look(Song(), [{"tool": "kick_choice", "args": {"style": "house", "bass": "bass.house"}}])
    assert "KICK for house against bass.house" in said and "- kick_choice:" in agent.tools_manual()
    _stand_in(monkeypatch, kick_choice=None)
    assert "- kick_choice:" not in agent.tools_manual()


def test_the_brief_says_the_hook_is_carried_the_hits_are_kept_and_in_what_order_to_work(keys):
    said = brief.text(brief.blocks("t", Song(), protocol="p", order=True))
    assert "an instrument carries" in said and "give up loudness, not the hits" in said
    assert "choose the kick and the bass together" in said


def test_the_studio_writes_the_bass_line_where_the_bass_part_has_one(monkeypatch):
    def written_out(s, material):
        return {**{k: v for k, v in s.items() if k != "bass_line"}, "tracks": [*s["tracks"], {"name": "low bass"}]}

    _stand_in(monkeypatch, bass_line=SimpleNamespace(written_out=written_out, tool=lambda m, **span: f"marks {span['from']} {span['to']}"))
    out = agent.written_out({"bass_line": True, "tracks": []}, Song())
    assert [t["name"] for t in out["tracks"]] == ["low bass"] and "bass_line" not in out
    assert '"bass_line": true' in agent.protocol() and "marks 1 3" in agent.look(Song(), [{"tool": "bass_line", "args": {"from": 1, "to": 3}}])
    _stand_in(monkeypatch, bass_line=None)
    assert '"bass_line": true' not in agent.protocol()


def test_the_vocal_plan_is_a_tool_when_the_voice_part_has_it(monkeypatch):
    _stand_in(monkeypatch, voice_plan=SimpleNamespace(tool=lambda m, bpm=0, plan="": f"PLAN {plan} at {bpm}"))
    assert "PLAN B at 126" in agent.look(Song(), [{"tool": "vocal_plan", "args": {"bpm": 126, "plan": "B"}}])
    _stand_in(monkeypatch, voice_plan=None)
    assert "- vocal_plan:" not in agent.tools_manual()


def test_the_desk_of_standards_speaks_in_place_of_the_examples_when_it_is_there(tmp_path, monkeypatch):
    _stand_in(monkeypatch, standards=SimpleNamespace(report=lambda s, r: "standards: the low end is over"),
              reference=SimpleNamespace(report=lambda s, r: "reference: examples only"))
    model = Model(hand_in(remix(name="a")), hand_in(remix(name="b"), content=True))
    run(tmp_path, model)
    assert "standards: the low end is over" in model.asked[1][1] and "reference: examples only" not in model.asked[1][1]


def test_the_engineer_can_be_asked_to_improve_the_last_score(tmp_path, monkeypatch):
    def improve(score, material):
        return {"score": {**score, "bpm": 126}, "notes": ["the tempo was raised"], "faults": ["loudness"], "weights": {}, "report": {},
                "rendered": object()}

    _stand_in(monkeypatch, engineer=SimpleNamespace(improve=improve))
    assert "- improve:" in agent.tools_manual()
    model = Model(hand_in(remix()), json.dumps({"tools": [{"tool": "improve"}]}), hand_in(remix(name="b"), content=True))
    run(tmp_path, model)
    said = model.asked[2][1]
    assert "the tempo was raised" in said and '"bpm": 126' in said and "loudness" in said
    first = Model(json.dumps({"tools": [{"tool": "improve"}]}), hand_in(remix(), content=True))
    run(tmp_path / "early", first)
    assert "no score has been played" in first.asked[1][1]


def test_an_example_that_names_a_sound_not_on_this_machine_says_so(monkeypatch):
    fake = SimpleNamespace(names=lambda: ["club"], text=lambda name: "AN EXAMPLE of a score",
                           example=lambda name: {"tracks": [{"sound": "zither.nowhere"}, {"sound": "test.kick"}]})
    _stand_in(monkeypatch, examples=fake)
    said = brief.text(brief.blocks("t", Song(), protocol="p"))
    assert "not on this machine" in said and "zither.nowhere" in said and "do not use: test.kick" not in said


def test_forms_and_the_instruments_that_fit_are_tools_when_their_parts_are_there(monkeypatch):
    _stand_in(monkeypatch, forms=SimpleNamespace(tool=lambda m, name="", length="", bpm=0: f"FORM {name or 'list'} {length}"),
              instrument_fit=SimpleNamespace(best=lambda m, originals=(), most=3: [{"sound": "reed.sax", "reason": "fits", "originals": list(originals)}]))
    said = agent.look(Song(), [{"tool": "form", "args": {"name": "b", "length": "radio"}}, {"tool": "fit_instrument", "args": {"originals": ["oud"]}}])
    assert "FORM b radio" in said and "reed.sax" in said and "oud" in said
    assert "- form:" in agent.tools_manual() and "- fit_instrument:" in agent.tools_manual()
    _stand_in(monkeypatch, forms=None, instrument_fit=None)
    assert "- form:" not in agent.tools_manual() and "- fit_instrument:" not in agent.tools_manual()
    _stand_in(monkeypatch, instrument_fit=SimpleNamespace(best=lambda m, originals=(), most=3: []))
    assert "no recorded instrument fits" in agent.look(Song(), [{"tool": "fit_instrument"}])


class Judge(Listener):
    """Ears that also know the song before the plan; ``gate`` is what the run must no longer call."""

    def __init__(self):
        super().__init__()
        self.gated, self.knew = [], 0

    def know(self, material):
        self.knew += 1
        self.spent.append({"usd": 0.01})
        return {"text": "THE ORIGINAL, HEARD PASSAGE BY PASSAGE: family khaleeji", "passages": [{"carrier": "oud"}]}

    def gate(self, out, folder, originals=()):
        self.gated.append(Path(out).name)
        return {"verdict": "passed"}


def _delivering(monkeypatch):
    called = []

    def make(out, folder):
        called.append(1)
        (Path(out) / "delivery").mkdir(exist_ok=True)
        return {"ok": True, "folder": str(Path(out) / "delivery")}

    _stand_in(monkeypatch, delivery=SimpleNamespace(make=make))
    return called


def test_the_song_is_heard_before_the_plan_and_neither_is_paid_twice(tmp_path):
    ears, model = Judge(), Model(hand_in(remix(), content=True))
    made = run(tmp_path, model, hear=ears)
    assert "HEARD PASSAGE BY PASSAGE" in model.asked[0][0] and "a sung hook" in model.asked[0][0]
    assert (ears.met, ears.knew) == (1, 1) and made["usd"] == 0.02
    run(tmp_path, Model(), hear=ears)
    assert (ears.met, ears.knew) == (1, 1)


def test_the_delivery_says_the_taste_was_not_judged(tmp_path, monkeypatch):
    called = _delivering(monkeypatch)
    made = run(tmp_path, Model(hand_in(remix(), content=True)))
    assert called and made["delivery"]["ok"] and "refusal" not in made
    assert (tmp_path / "out" / "delivery" / "TASTE.txt").read_text().startswith("taste: not judged")


def test_what_he_reads_claims_no_listeners_approval(keys):
    said = brief.text(brief.blocks("t", Song(), protocol=agent.protocol(order=True), order=True))
    for claim in ("listening model hear", "heard when the ears", "the ears or a person", "listen, revise", "BY EAR"):
        assert claim not in said
    assert "No listener judges" in said and "your own reasons and the measured checks" in said


def test_the_command_says_that_the_taste_was_not_judged(command, tmp_path, monkeypatch, capsys):
    def make(*a, **k):
        return {"done": True, "turns": [], "best": 1, "stopped": "signed", "usd": 0.1, "ask": [],
                "delivery": {"ok": True, "folder": "d"}, "taste": {"verdict": "not judged", "why": "no listener is trusted"}}

    monkeypatch.setattr(agent, "make", make)
    monkeypatch.setenv("DJAI_PRODUCER_MODEL", "the-pinned-one")
    monkeypatch.setattr(command, "door", lambda name, prices: Model())
    assert command.main(["make", str(tmp_path / "07"), "--out", str(tmp_path / "o")]) == 0
    assert "taste: not judged (no listener is trusted)" in capsys.readouterr().out


def test_the_kick_chooser_is_given_the_whole_bass_track(monkeypatch):
    got = []
    _stand_in(monkeypatch, kick_choice=SimpleNamespace(tool=lambda m, key=None, style="club", bpm=None, bass="bass.sub", line=None:
                                                       got.append(line) or "a kick"))
    agent.look(Song(), [{"tool": "kick_choice", "args": {"line": {"name": "bass", "sound": "bass.sub"}}}, {"tool": "kick_choice"}])
    assert got == [{"name": "bass", "sound": "bass.sub"}, None]



def test_the_styles_that_suit_the_song_are_a_tool_and_the_brief_says_another_needs_its_reason(monkeypatch):
    suits = SimpleNamespace(names=lambda: ["a"], manual=lambda name, variant=None: "STYLE a: the a one\nWORDS", fits=lambda m: [("a", 0.9, "x")],
                            tool=lambda m, mood="", hand_drums="": f"STYLES for this song ({mood}, {hand_drums})")
    _stand_in(monkeypatch, styles=suits)
    assert "(joyful, yes)" in agent.look(Song(), [{"tool": "suits", "args": {"mood": "joyful", "hand_drums": "yes"}}])
    assert "- suits:" in agent.tools_manual()
    said = brief.text(brief.blocks("t", Song(), protocol="p"))
    assert '"suits" tool' in said and 'needs a top-level "why"' in said
    del suits.tool
    assert "- suits:" not in agent.tools_manual() and '"suits" tool' not in brief.text(brief.blocks("t", Song(), protocol="p"))


def test_the_kick_and_loops_tools_hand_on_everything_their_neighbours_take(monkeypatch):
    got = {}
    _stand_in(monkeypatch,
              kick_choice=SimpleNamespace(tool=lambda m, key=None, style="club", bpm=None, bass="bass.sub", line=None, chords=None:
                                          got.update(chords=chords) or "a kick"),
              voice_loops=SimpleNamespace(tool=lambda m, line=0, shape="", drop=33, bars=8, variant=0:
                                          got.update(bars=bars, variant=variant) or "loops"))
    agent.look(Song(), [{"tool": "kick_choice", "args": {"chords": [[1, "Gm"]]}}, {"tool": "loops", "args": {"bars": 16, "variant": 1}}])
    assert got == {"chords": [[1, "Gm"]], "bars": 16, "variant": 1}


def test_the_brief_offers_instruments_for_the_sung_hook_once_and_only_where_the_song_has_no_figure(monkeypatch):
    found = {"candidates": [{"sound": "stand.in", "reason": "breathes like the singer", "octave": 1, "values": {"vibrato": 0.4},
                             "ornaments": "slides"}], "refused": [("stand.out", "cannot hold the long notes")]}
    fit = SimpleNamespace(facts=lambda m: None, sung=lambda m, originals=(): found)
    _stand_in(monkeypatch, instrument_fit=fit)
    blocks = brief.blocks("t", Song(), protocol="p")
    assert [name for name, body in blocks if "stand.in (" in body] == ["the hook on an instrument"]
    said = dict(blocks)["the hook on an instrument"]
    assert 'stand.in ("octave": 1, values {"vibrato": 0.4}): breathes like the singer; allows slides' in said
    assert "stand.out (cannot hold the long notes)" in said
    fit.facts = lambda m: {"figure": "there is one"}
    assert "the hook on an instrument" not in dict(brief.blocks("t", Song(), protocol="p"))
    fit.facts, found["candidates"] = (lambda m: None), []                                  # nothing fits: nothing is offered
    assert "the hook on an instrument" not in dict(brief.blocks("t", Song(), protocol="p"))
    for module in (SimpleNamespace(facts=lambda m: None), None):                           # not on the train yet; absent
        _stand_in(monkeypatch, instrument_fit=module)
        assert "the hook on an instrument" not in dict(brief.blocks("t", Song(), protocol="p"))


def test_the_brief_says_a_build_up_is_long_and_not_dry(keys):
    said = brief.text(brief.blocks("t", Song(), protocol="p", order=True))
    assert "Each build-up is 8 bars or more and never dry" in said


def test_the_brief_carries_todays_measures_of_a_finished_record(keys):
    said = brief.text(brief.blocks("t", Song(), protocol="p", order=True))
    for line in ("peak over average 9 dB or more", "attack 5 dB or more", "-9 LUFS in the loudest 8 bars", "under -11 is a warning",
                 "at least 5 dB down, before every drop", "at least 3 dB over its build", "clearly unlike the first",
                 "6 to 7 bars without the voice and then one hook line", "not law"):
        assert line in said
    assert "dB of attack lost" not in said


def test_a_run_is_refused_before_anything_is_asked_with_a_line_for_each_missing_thing(command, tmp_path, capsys, monkeypatch):
    def nobody(*a, **k):
        raise AssertionError("a paid door was made before the gate")

    monkeypatch.setattr(command, "door", nobody)
    monkeypatch.setattr(command, "_ears", nobody)
    monkeypatch.setattr(command, "_studio_missing", lambda folder, style: ["Surge XT is not installed: bash tools/ops/setup_surge.sh"])
    monkeypatch.setenv("DJAI_PRODUCER_VIA", "api")
    inside = Path(__file__).parent / "never_made"
    folder = song_files(tmp_path / "07", without=("words.json", "bass.npy"))
    assert command.main(["make", str(folder), "--out", str(inside), "--hear"]) == 2
    said = [x for x in capsys.readouterr().err.splitlines() if x.startswith("producer: missing: ")]
    for part in ("inside the checkout", "bass.npy, words.json", "djai.lean.booth.deck", "DJAI_PRODUCER_MODEL", "ANTHROPIC_API_KEY",
                 "DJAI_LISTENER", "setup_surge.sh"):
        assert sum(part in x for x in said) == 1, part
    assert len(said) == 6 and not inside.exists()


def test_the_gate_names_the_song_folder_and_the_command_the_client_door_needs(command, tmp_path, monkeypatch):
    monkeypatch.setattr(command.shutil, "which", lambda name: None)
    monkeypatch.setenv("DJAI_PRODUCER_MODEL", "the-pinned-one")
    said = command.missing(tmp_path / "nowhere", tmp_path / "out", "any", False)
    assert any("no song folder" in x for x in said) and any("claude command" in x for x in said) and len(said) == 2
    monkeypatch.setenv("DJAI_PRODUCER_VIA", "telephone")
    assert any("client or api" in x for x in command.missing(song_files(tmp_path / "07"), tmp_path / "out", "any", False))
    monkeypatch.setenv("DJAI_PRODUCER_VIA", "client")
    monkeypatch.setattr(command.shutil, "which", lambda name: "/usr/bin/claude")
    assert command.missing(tmp_path / "07", tmp_path / "out", "any", False) == []


def test_the_gate_asks_for_surge_and_the_packs_the_style_needs(monkeypatch, tmp_path):
    from djai.lean.producer import __main__ as cli

    def sound(name, ready):
        return sound_registry.Sound(name, "drum", "kick", "x", lambda *a: None, "own synth", ready=lambda: ready)

    for name, ready in (("kit.club_kick", False), ("kit.house_kick", False), ("test.there", True), ("test.away", False)):
        monkeypatch.setitem(sound_registry._SOUNDS, name, sound(name, ready))
    packs = {"kit.club_kick": "hits-a", "test.away": "hits-b", "kit.house_kick": "hits-never"}
    fake = SimpleNamespace(names=lambda: ["club"], example=lambda name: {"tracks": [{"sound": "test.there"}, {"sound": "test.away"}, {"sound": "no.such"}]})
    away = ["lead.made_away", "pad.made_away"]
    monkeypatch.setattr(sound_registry, "without_surge", lambda: away)
    monkeypatch.delenv("DJAI_WITHOUT_SURGE", raising=False)
    _stand_in(monkeypatch, examples=fake,
              credits=SimpleNamespace(sources=lambda name: [(SimpleNamespace(name=packs[name]), "f")] if name in packs else []))
    said = cli._studio_missing(tmp_path, "club")
    assert any("lead.made_away" in x and "bash tools/ops/setup_surge.sh, or DJAI_WITHOUT_SURGE=1" in x for x in said)
    assert any("python -m djai.lean.producer.packs fetch hits-a hits-b" in x and "hits-never" not in x for x in said) and len(said) == 2
    monkeypatch.setenv("DJAI_WITHOUT_SURGE", "1")
    for name in ("kit.club_kick", "test.away"):
        monkeypatch.setitem(sound_registry._SOUNDS, name, sound(name, True))
    assert cli._studio_missing(tmp_path, "club") == []


BREAKS = ["the door at the first call", "the door at the third call", "a kill while a score is rendered", "a kill while it is checked",
          "a kill while the delivery is made"]


@pytest.mark.parametrize("where", BREAKS)
def test_a_second_start_goes_on_from_the_last_finished_call_and_pays_nothing_twice(tmp_path, monkeypatch, where):
    answers = [hand_in(remix(name="one")), hand_in(remix(name="two")), hand_in(remix(name="three"), content=True)]
    delivered, killed = [], []

    def kill(at):
        if where == at and not killed:
            killed.append(1)
            raise KeyboardInterrupt                       # the process is stopped: nothing below catches it

    def make(out, folder):
        kill("a kill while the delivery is made")
        delivered.append(1)
        return {"ok": True, "folder": "d"}

    _stand_in(monkeypatch, delivery=SimpleNamespace(make=make))
    studio = Studio()
    rendered, checked = studio.render, studio.check

    def render(s, material, bars=None):
        if label(s) == "two":
            kill("a kill while a score is rendered")
        return rendered(s, material, bars=bars)

    def check(r, s, material, only=None):
        if label(s) == "two":
            kill("a kill while it is checked")
        return checked(r, s, material)

    studio.render, studio.check = render, check
    first = list(answers)
    if "door" in where:
        first.insert(0 if "first" in where else 2, ConnectionError("the line dropped"))
    model = Model(*first, usd=0.25)
    stops = (ConnectionError, KeyboardInterrupt)
    with pytest.raises(stops):
        run(tmp_path, model, studio)
    paid = len(model.spent)
    again = Model(*answers[paid:], usd=0.25)
    made = run(tmp_path, again, studio)
    assert made["done"] and delivered == [1]
    assert paid + len(again.spent) == 3 and made["usd"] == 0.75          # three answers, each paid for once
    assert [t["kind"] for t in made["turns"]] == ["score"] * 3


class Paid(Model):
    """A stand-in for a door that costs: it keeps ``spent``, as both real doors do (so does ``Model``)."""


def test_a_run_that_would_pay_refuses_at_its_very_start_when_surge_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(sound_registry, "without_surge", lambda: ["lead.made_away"])
    monkeypatch.delenv("DJAI_WITHOUT_SURGE", raising=False)
    studio, ears = Studio(), Listener()
    studio.load = lambda folder: pytest.fail("the song was read before the refusal")
    model = Model(hand_in(remix(), content=True))
    with pytest.raises(RuntimeError, match="lead.made_away.*setup_surge.sh.*DJAI_WITHOUT_SURGE=1"):
        run(tmp_path, model, studio, hear=ears)
    assert model.asked == [] and ears.met == 0
    monkeypatch.setenv("DJAI_WITHOUT_SURGE", "1")
    assert run(tmp_path, model, Studio(), hear=ears)["done"]
    monkeypatch.delenv("DJAI_WITHOUT_SURGE")
    free = iter([hand_in(remix(), content=True)])
    assert run(tmp_path / "free", lambda before, question: next(free))["done"]      # a door that costs nothing is let through


def _engineer(monkeypatch, mend):
    _stand_in(monkeypatch, engineer=SimpleNamespace(mend=mend, improve=lambda s, m: None))


def _mended(s, material, rounds=None):
    """``engineer.mend`` as a stand-in: a light one (drafts) and the full one (the kept score) each leave their name."""
    return {"score": {**s, "why": {"name": "finished" if rounds is None else "mended"}},
            "table": [{"mark": "limiter at most 5 dB", "before": "7", "after": "4", "asked": "5", "met": True}],
            "unmet": ["not met: loudness is -12 (asked -9); the moves a score can make did not get there"], "notes": ["the kick bus was clipped"],
            "report": "standards: after the engineer"}


def _kept(out) -> str:
    return label(json.loads((out / "best_score.json").read_text()))


def test_drafts_are_mended_lightly_and_only_the_kept_score_fully(tmp_path, monkeypatch):
    calls = []
    _engineer(monkeypatch, lambda s, m, rounds=None: calls.append((label(s), rounds)) or _mended(s, m, rounds))
    assert "- improve:" not in agent.tools_manual()
    studio, model = Studio(), Model(hand_in(remix(name="his")), hand_in(remix(name="his"), content=True))
    made = run(tmp_path, model, studio)
    assert calls == [("his", 2), ("mended", None)]              # at most three renders on a draft; the same score not twice
    assert [n for n, _ in studio.rendered] == ["mended", "finished"]         # the checks are read on the mended file only
    said = model.asked[1][1]
    assert "the kick bus was clipped" in said and "limiter at most 5 dB" in said and "not met: loudness is -12" in said
    assert "standards: after the engineer" in said and '"name":"mended"' in said
    out = tmp_path / "out"
    assert _kept(out) == "finished" and made["done"] and json.loads((out / "final" / "turn.json").read_text())["kept"] is True
    again = run(tmp_path, Model(), studio)
    assert calls[2:] == [] and again["done"] and _kept(out) == "finished"    # a second start mends nothing again


def test_a_draft_that_fails_a_check_needing_no_render_is_not_mended_until_it_is_the_one_kept(tmp_path, monkeypatch, keys):
    calls = []
    _engineer(monkeypatch, lambda s, m, rounds=None: calls.append(rounds) or _mended(s, m, rounds))
    made, _, _ = ordered(tmp_path, planned(), hand_in(remix_sung(take=(1, 5), name="short"), steps=all_steps()),
                         hand_in(remix_sung(name="whole"), content=True, steps=all_steps()))
    assert calls == [2, None]                                   # the draft that keeps too few lines got no light mend


def test_a_full_mend_that_makes_the_kept_score_worse_is_not_taken(tmp_path, monkeypatch):
    _engineer(monkeypatch, _mended)
    studio = Studio()
    studio.check = lambda r, s, m, only=None: [Line("loud", "fault" if label(s) == "finished" else "ok", None, "")]
    made = run(tmp_path, Model(hand_in(remix(name="his"), content=True)), studio)
    assert made["done"] and _kept(tmp_path / "out") == "mended"
    assert json.loads((tmp_path / "out" / "final" / "turn.json").read_text())["kept"] is False


def test_a_mend_that_breaks_or_breaks_a_rule_leaves_his_score_as_it_was(tmp_path, monkeypatch):
    def broken(s, m, rounds=None):
        raise RuntimeError("no drop to work on")

    _engineer(monkeypatch, broken)
    made = run(tmp_path, Model(hand_in(remix(name="his"), content=True)))
    assert made["done"] and _kept(tmp_path / "out") == "his"
    assert "no drop to work on" in made["turns"][0]["engineer"]
    _engineer(monkeypatch, _mended)
    monkeypatch.setattr(style_rules, "faults", lambda s, m, line=None: ["a rule"] if label(s) in ("mended", "finished") else [])
    studio = Studio()
    made = run(tmp_path / "rule", Model(hand_in(remix(name="his"), content=True)), studio)
    assert [n for n, _ in studio.rendered] == ["his"] and "a rule" in made["turns"][0]["engineer"]
    assert _kept(tmp_path / "rule" / "out") == "his"


def test_words_that_were_not_read_are_said_so_and_nothing_is_written_round_them(monkeypatch):
    class Unread(Song):
        not_read = {"words": "no transcription in the song's folder"}

        def words_between(self, a, b):
            return f"words: not read ({self.not_read['words']})"

    said = agent.look(Unread(), [{"tool": "words", "args": {"from": 1, "to": 9}}])
    assert "words: not read (no transcription" in said and "[]" not in said
    for name, args in (("sung", {"track": {}, "words": []}), ("gaps", {"sung": [], "from_bar": 1, "to_bar": 9}), ("answer", {"play": {}, "sung": []})):
        said = agent.look(Unread(), [{"tool": name, "args": args}])
        assert "could not:" in said and "words: not read" in said, name
    assert "words [from" in agent.look(Song(), [{"tool": "words", "args": {"from": 1, "to": 9}}])


def test_the_turns_audio_is_always_the_score_that_is_kept_also_when_the_engineers_version_fails_halfway(tmp_path, monkeypatch):
    _engineer(monkeypatch, _mended)
    studio = Studio()
    rendered, checked = studio.render, studio.check
    loud = {"mended": 0.5, "finished": 0.75}

    def render(s, material, bars=None):
        got = rendered(s, material, bars=bars)
        got.mix = np.full((64, 2), loud.get(label(s), 0.25), np.float32)
        return got

    def check(r, s, material, only=None):
        if label(s) in loud:
            raise RuntimeError("the checks fell over")
        return checked(r, s, material)

    studio.render, studio.check = render, check
    made = run(tmp_path, Model(hand_in(remix(name="his"), content=True)), studio)
    assert made["done"] and "the checks fell over" in made["turns"][0]["engineer"]
    for audio in (tmp_path / "out" / "turns" / "01" / "mix.flac", tmp_path / "out" / "remix.flac"):
        assert abs(float(sf.read(audio)[0].max()) - 0.25) < 0.01               # his, as the score that was kept
    studio.check = checked                                                      # and when his versions hold, they are the audio
    run(tmp_path / "holds", Model(hand_in(remix(name="his"), content=True)), studio)
    out = tmp_path / "holds" / "out"
    assert abs(float(sf.read(out / "turns" / "01" / "mix.flac")[0].max()) - 0.5) < 0.01
    assert abs(float(sf.read(out / "remix.flac")[0].max()) - 0.75) < 0.01 and _kept(out) == "finished"

def test_plan_prints_the_total_and_where_the_two_prices_come_from(command, tmp_path, capsys, monkeypatch):
    assert command.main(["plan", str(tmp_path / "07"), "--out", str(tmp_path / "out")]) == 0
    said = capsys.readouterr().out
    assert "TOTAL THINKING for one remix: about $" in said and "5 calls" in said
    assert "platform.claude.com/docs/en/about-claude/pricing" in said and "read 1 January 2027" in said
    monkeypatch.setenv("DJAI_PRODUCER_USD_PER_M", "2,10")
    assert command.main(["plan", str(tmp_path / "07"), "--out", str(tmp_path / "out2")]) == 0
    said = capsys.readouterr().out
    assert "DJAI_PRODUCER_USD_PER_M" in said and "about-claude/pricing" not in said


def test_the_builds_that_pass_on_this_song_and_a_first_draft_are_tools_when_their_parts_are_there(monkeypatch):
    got = {}
    _stand_in(monkeypatch,
              buildups_fit=SimpleNamespace(tool=lambda m, *a: got.update(builds=a) or "two builds that pass"),
              draft=SimpleNamespace(draft=lambda m, style, form=None, variant=None, bpm=None, seed=0:
                                    {"score": {"style": style, "bass_line": True}, "choices": [], "not_known": []},
                                    told=lambda d: "kick | kick_choice | chosen"))
    said = agent.look(Song(), [{"tool": "builds", "args": {"first": 33, "music_bar": 41, "second": 65, "style": "house"}},
                               {"tool": "draft", "args": {"style": "house", "bpm": 124}}])
    assert "two builds that pass" in said and got["builds"][:3] == (33, 41, 65) and got["builds"][6] == "house"
    assert '"bass_line": true' in said and "kick | kick_choice | chosen" in said
    assert "- builds:" in agent.tools_manual() and "- draft:" in agent.tools_manual()
    _stand_in(monkeypatch, buildups_fit=None, draft=None)
    assert "- builds:" not in agent.tools_manual() and "- draft:" not in agent.tools_manual()


def test_what_the_ears_agreed_on_is_left_on_the_song_for_the_choice_of_style(tmp_path, monkeypatch):
    class Agreed(Judge):
        def know(self, material):
            return {**super().know(material), "family": "khaleeji", "region": None}

    studio = Studio()
    seen = []
    studio.check = lambda r, s, m, only=None: seen.append((getattr(m, "family", None), getattr(m, "region", None))) or []
    run(tmp_path, Model(hand_in(remix(), content=True)), studio, hear=Agreed())
    assert seen == [("khaleeji", None)]


def test_a_full_mend_that_trades_one_fault_for_a_new_one_is_not_taken(tmp_path, monkeypatch):
    _engineer(monkeypatch, _mended)
    studio = Studio()
    studio.check = lambda r, s, m, only=None: [Line("voice_masked" if label(s) == "finished" else "energy_bright", "fault", None, "")]
    run(tmp_path, Model(*[hand_in(remix(name="his"), content=True)] * 3), studio)    # sent back, he stands by it
    assert _kept(tmp_path / "out") == "mended"
    assert json.loads((tmp_path / "out" / "final" / "turn.json").read_text())["kept"] is False


def test_the_client_door_writes_down_how_much_was_read_from_the_cache(command, monkeypatch):
    from djai.lean.booth import dj

    def closed(model, used=None):
        def ask(before, question):
            used({"usage": {"input_tokens": 2, "cache_creation_input_tokens": 700, "cache_read_input_tokens": 500, "output_tokens": 4},
                  "total_cost_usd": 0.01})
            return "ready"
        return ask

    monkeypatch.setattr(dj, "closed_book", closed)
    door = command.ClientDoor("the-pinned-one", (4.0, 20.0))
    assert door("b", "q") == "ready"
    assert door.spent == [{"tokens_in": 1202, "tokens_cached": 500, "tokens_out": 4, "usd": 0.01}]


def test_through_the_client_door_the_question_is_counted_at_the_price_of_writing_the_cache(command):
    plain, client = (command.estimate(45_000, 17_000, 10_000, (4.0, 20.0), asked=w) for w in (1.0, command.CACHE_WRITE))
    assert client[0]["usual"] - plain[0]["usual"] == pytest.approx((2 * 17_000 + 10_000) * 4 / 1e6, abs=0.01)


def test_a_doubled_take_is_written_out_before_anybody_reads_the_score(monkeypatch):
    from djai.lean.producer import doubling

    monkeypatch.setattr(doubling, "expand", lambda s: {**s, "tracks": [{k: v for k, v in t.items() if k != "double"} for t in s["tracks"]]
                                                       + [{"name": "a band"}]}, raising=False)
    out = agent.written_out({"tracks": [{"name": "a", "double": "band"}]})
    assert out["tracks"] == [{"name": "a"}, {"name": "a band"}]


def test_the_manual_offers_the_doubled_take_only_where_it_can_be_written_out(monkeypatch):
    from djai.lean.producer import doubling

    def manual():
        return dict(brief.blocks("t", Song(), protocol="p"))["the score"]

    monkeypatch.delattr(doubling, "expand", raising=False)
    assert '"double": "band"' not in manual()
    monkeypatch.setattr(doubling, "expand", lambda s: s, raising=False)
    assert '"double": "band"' in manual()


# --------------------------------------------------------------------------- neither version clean: back to him, nothing delivered

def _both_dirty(monkeypatch):
    """His "his" and its light mend fault "low end"; the full mend trades nothing away (the same fault stays). "sound" is clean."""
    def mend(s, m, rounds=None):
        if label(s) == "sound":
            return {"notes": []}
        return {"score": {**s, "why": {"name": "full" if rounds is None else "light", "faults": [[3, "muddy"]]}}, "table": [],
                "unmet": [], "notes": ["cut the low mids" if rounds == agent.DRAFT_ROUNDS else "widened the kick"], "report": ""}

    _engineer(monkeypatch, mend)
    return _delivers(monkeypatch)


def _delivers(monkeypatch) -> list:
    made, real = [], brief.optional

    def make(out, folder):
        made.append(label(json.loads((Path(out) / "best_score.json").read_text())))
        (Path(out) / "delivery").mkdir(exist_ok=True)
        return {"ok": True, "folder": str(out), "checks": []}

    monkeypatch.setattr(brief, "optional", lambda name: SimpleNamespace(make=make) if name == "delivery" else real(name))
    return made


def test_when_neither_mend_is_clean_he_is_sent_back_with_both_faults_and_what_each_mend_did(tmp_path, monkeypatch):
    delivered = _both_dirty(monkeypatch)
    model = Model(hand_in(remix(name="his"), content=True), hand_in(remix(name="his"), content=True),
                  hand_in(remix(name="sound"), content=True))
    made = run(tmp_path, model)
    said = model.asked[2][1]
    assert "NEITHER VERSION IS CLEAN" in said and said.count("muddy") >= 2
    assert "cut the low mids" in said and "widened the kick" in said
    assert made["done"] and delivered == ["sound"] and _kept(tmp_path / "out") == "sound"


def test_a_remix_with_no_clean_version_is_not_delivered_and_he_is_sent_back_only_once(tmp_path, monkeypatch):
    delivered = _both_dirty(monkeypatch)
    model = Model(*[hand_in(remix(name="his"), content=True)] * 3)
    made = run(tmp_path, model)
    assert len(model.asked) == 3 and delivered == [] and made["done"] is False
    assert not made["delivery"]["ok"] and "low end" in made["delivery"]["why"][0]
    again = run(tmp_path, Model())                                        # a second start asks nobody and says the same
    assert delivered == [] and not again["delivery"]["ok"] and again["stopped"] == made["stopped"]


def test_being_sent_back_gives_him_one_score_more_when_none_was_left(tmp_path, monkeypatch):
    delivered = _both_dirty(monkeypatch)
    model = Model(hand_in(remix(name="his")), hand_in(remix(name="sound"), content=True))
    made = run(tmp_path, model, turns=1)
    assert len(model.asked) == 2 and "LEFT: 1 score(s)" in model.asked[1][1] and delivered == ["sound"] and made["done"]


def test_a_stop_after_he_was_sent_back_asks_him_the_same_thing_again(tmp_path, monkeypatch):
    _both_dirty(monkeypatch)
    first = Model(hand_in(remix(name="his")), KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        run(tmp_path, first, turns=1)
    second = Model(hand_in(remix(name="sound"), content=True))
    assert run(tmp_path, second, turns=1)["done"] and second.asked[0][1] == first.asked[1][1]


@pytest.mark.parametrize(("via", "said"), [("client", "client door: for our own runs only"), ("api", "API door: the key in ANTHROPIC_API_KEY")])
def test_the_start_of_a_run_says_which_door_it_uses(command, monkeypatch, tmp_path, capsys, via, said):
    for name, value in (("DJAI_PRODUCER_MODEL", "the-pinned-one"), ("DJAI_PRODUCER_VIA", via), ("ANTHROPIC_API_KEY", "a-key")):
        monkeypatch.setenv(name, value)

    def stop(*a, **k):
        raise RuntimeError("enough")

    monkeypatch.setattr(agent, "make", stop)
    assert command.main(["make", str(tmp_path / "07"), "--out", str(tmp_path / "out")]) == 1
    assert said in capsys.readouterr().out


def _singing(monkeypatch, phrases):
    song = Song()
    song.phrases = phrases
    monkeypatch.setattr(agent, "load", lambda folder: song)
    monkeypatch.setenv("DJAI_PRODUCER_MODEL", "the-pinned-one")


def test_a_sung_song_whose_words_were_never_read_is_refused_with_the_command_that_reads_them(command, monkeypatch, tmp_path):
    _singing(monkeypatch, [[2.0, 3.0]])
    (said,) = command.missing(tmp_path / "07", tmp_path / "out", "house", False)
    assert "words" in said and "djai.lean.booth.deck" in said and "set language=" in said


@pytest.mark.parametrize(("name", "content", "phrases"), [
    ("words.json", "[]", []),                                                          # nobody sings
    ("words.json", '[{"from": 2, "to": 3, "word": "la"}]', [[2.0, 3.0]]),
    ("words.json", '{"approved": true, "words": [{"from": 2, "to": 3, "word": "la"}]}', [[2.0, 3.0]]),
    ("notes.json", '{"language": "Arabic"}', [[2.0, 3.0]])])
def test_a_song_without_singing_or_with_words_or_a_language_passes_the_start(command, monkeypatch, tmp_path, name, content, phrases):
    _singing(monkeypatch, phrases)
    (tmp_path / "07" / name).write_text(content)
    assert command.missing(tmp_path / "07", tmp_path / "out", "house", False) == []


def test_a_language_said_by_hand_is_on_the_material_the_choosers_read(tmp_path):
    (tmp_path / "07").mkdir()
    (tmp_path / "07" / "notes.json").write_text('{"language": "Arabic"}')
    studio = Studio()
    run(tmp_path, Model(hand_in(remix(), content=True)), studio)
    assert studio.song.language == "Arabic"


# --------------------------------------------------------------------------- before giving up: the faulty part is taken away

def _takes_away(monkeypatch, result: str | Exception = "cut", calls=None):
    """``_both_dirty`` with an engineer who can also take a part away: ``result`` names the score that gives."""
    delivered = _both_dirty(monkeypatch)
    engineer = brief.optional("engineer")

    def take_away(s, material, lines):
        (calls if calls is not None else []).append((label(s), [(x["name"], x["bar"]) for x in lines]))
        if isinstance(result, Exception):
            raise result
        faults = [] if result == "cut" else [[3, "muddy still"]]
        return {"score": {**s, "why": {"name": result, "faults": faults}}, "out": [{"track": "layer", "from": 3, "to": 7, "why": "low end"}]}

    _stand_in(monkeypatch, engineer=SimpleNamespace(mend=engineer.mend, improve=engineer.improve, take_away=take_away))
    return delivered


def _stands(tmp_path):
    return run(tmp_path, Model(*[hand_in(remix(name="his"), content=True)] * 3))


def test_when_he_cannot_clean_it_the_faulty_part_is_taken_away_and_named(tmp_path, monkeypatch):
    calls = []
    delivered = _takes_away(monkeypatch, calls=calls)
    made = _stands(tmp_path)
    assert delivered == ["cut"] and _kept(tmp_path / "out") == "cut" and made["delivery"]["ok"] and "faults" not in made
    assert made["left_out"] == [{"track": "layer", "from": 3, "to": 7, "why": "low end"}]
    assert calls == [("full", [("low end", 3)])]                     # only after he was sent back, on the version that was kept
    assert "layer, bars 3 to 7" in (tmp_path / "out" / "delivery" / "LEFT_OUT.txt").read_text()
    again = run(tmp_path, Model())
    assert len(calls) == 1 and again["left_out"] == made["left_out"] and _kept(tmp_path / "out") == "cut"


@pytest.mark.parametrize("result", ["still", RuntimeError("no such track")])
def test_when_taking_away_does_not_clean_it_the_customer_gets_one_sentence_and_we_get_everything(tmp_path, monkeypatch, result):
    delivered = _takes_away(monkeypatch, result)
    made = _stands(tmp_path)
    assert delivered == [] and "left_out" not in made and _kept(tmp_path / "out") != "still"
    assert made["customer"] == agent.NOT_MADE and made["customer"].count(".") == 1
    why = " ".join(made["delivery"]["why"])
    assert "low end, bar 3: muddy" in why and ("muddy still" in why if result == "still" else "RuntimeError" in why)


# --------------------------------------------------------------------------- one count of the kept lyrics (the forms' and the style's)

def _counts(monkeypatch, share):
    from djai.lean.producer import forms

    asked = []

    def kept_share(material, ranges):
        asked.append([list(r) for r in ranges])
        return share

    monkeypatch.setattr(forms, "kept_share", kept_share, raising=False)
    return asked


@pytest.mark.parametrize(("share", "state", "said"), [(0.9, "ok", "90%"), (0.5, "fault", "50%"), (None, "fault", "1 of 3")])
def test_the_lyrics_are_counted_the_way_the_forms_and_the_style_check_count_them(monkeypatch, share, state, said):
    asked = _counts(monkeypatch, share)
    (line,) = [x for x in working_order.found(remix_sung(take=(1, 5)), SungSong(), {}) if x["name"] == "lyrics_kept"]
    assert (line["state"], said in line["text"], asked[0]) == (state, True, [[1, 5]])
    assert working_order.kept_enough(remix_sung(take=(1, 5)), SungSong()) is (state == "ok")


def test_a_plan_is_held_to_the_same_count_over_the_places_of_the_lines_it_keeps(monkeypatch):
    asked = _counts(monkeypatch, 0.5)
    wrong = working_order.check_plan(json.loads(planned())["plan"], SungSong())
    assert any("50%" in x for x in wrong) and asked[-1] == [[2.0, 3.0], [6.0, 7.0], [10.0, 11.0], [14.0, 15.0]]


def test_what_the_engineer_cannot_mend_is_put_to_him_first_with_its_bars(tmp_path, monkeypatch):
    def mend(s, m, rounds=None):
        return {"score": s, "table": [], "unmet": ["x" * 9000], "notes": [],
                "next": [{"hand": "kick", "bars": [9, 17], "why": "the kick is thin in the drop"}, {"hand": "arrangement", "bars": None, "why": "no lift"}]}

    _engineer(monkeypatch, mend)
    model = Model(hand_in(remix(faults=[[3, "muddy"]]), content=True), hand_in(remix(faults=[[3, "muddy"]]), content=True),
                  hand_in(remix(), content=True))
    run(tmp_path, model)
    said = model.asked[2][1]
    assert said.count("kick, bars 9 to 17: the kick is thin in the drop") >= 2 and "arrangement: no lift" in said


def test_the_form_tool_passes_the_style_through_and_works_without_it(monkeypatch):
    asked = []
    _stand_in(monkeypatch, forms=SimpleNamespace(tool=lambda material, *a, **k: asked.append((a, k)) or "ok"))
    agent.look(Song(), [{"tool": "form", "args": {"style": "house"}}])
    agent.look(Song(), [{"tool": "form", "args": {"name": "built drops"}}])
    assert asked == [(("", "", 0), {"style": "house"}), (("built drops", "", 0), {})]
    assert "style" in agent._form.__doc__


# --------------------------------------------------------------------------- the drafted score is kept as his base

def _drafts(monkeypatch, result=None):
    def draft(material, style, **kw):
        if result:
            raise result
        base = remix(name="base")
        base["tracks"] = [*base["tracks"], {"name": "drafted tumbao", "sound": "test.kick", "role": "percussion",
                                            "play": [{"pattern": "x..x..x." * 2, "from": 1, "to": 9}]}]
        return {"score": base}

    _stand_in(monkeypatch, draft=SimpleNamespace(draft=draft, told=lambda got: "tempo: the style's"))


def _tools(*names, **more):
    return json.dumps({"tools": [{"tool": n, "args": {"style": "house"}} for n in names], **more})


def test_a_drafted_score_is_kept_as_the_base_and_handed_in_changed(tmp_path, monkeypatch):
    _drafts(monkeypatch)
    model = Model(_tools("draft"), json.dumps({"score": {"why": {"name": "mine"}}, "on_base": True, "content": True}))
    made = run(tmp_path, model)
    assert "DRAFT SCORE" in model.asked[1][1] and "on_base" in model.asked[1][1] and "on_base" in model.asked[0][0]
    played = json.loads((tmp_path / "out" / "best_score.json").read_text())
    assert made["done"] and label(played) == "mine" and "drafted tumbao" in [t["name"] for t in played["tracks"]]


def test_a_rehearsal_with_no_score_yet_starts_from_the_drafted_base(tmp_path, monkeypatch):
    _drafts(monkeypatch)
    wish = json.dumps({"rehearse": {"from": 1, "to": 9, "ways": {"one": {"why": {"name": "way"}}}}})
    studio = Studio()
    run(tmp_path, Model(_tools("draft"), wish, hand_in(remix(), content=True)), studio)
    assert ("way", (1, 9)) in studio.rendered


def test_a_change_with_no_base_is_said_back_and_a_draft_that_cannot_be_made_says_why(tmp_path, monkeypatch):
    _drafts(monkeypatch, ValueError("this song has no singing to lay a house under"))
    model = Model(_tools("draft"), json.dumps({"score": {}, "on_base": True}), hand_in(remix(), content=True))
    run(tmp_path, model)
    assert "could not: this song has no singing" in model.asked[1][1] and "no base score" in model.asked[2][1]


def test_a_score_he_stands_by_after_being_sent_back_is_not_mended_or_taken_apart_again(tmp_path, monkeypatch):
    full, calls = [], []

    def mend(s, m, rounds=None):
        full.extend([label(s)] if rounds is None else [])
        return {"score": {**s, "why": {"name": "mended", "faults": [[3, "muddy"]]}}, "table": [], "unmet": [], "notes": []}

    def take_away(s, material, lines):
        calls.append(1)
        return {"score": s, "out": []}

    _stand_in(monkeypatch, engineer=SimpleNamespace(mend=mend, improve=lambda s, m: None, take_away=take_away))
    run(tmp_path, Model(*[hand_in(remix(name="his", faults=[[3, "muddy"]]), content=True)] * 3))
    assert len(full) == 1 and len(calls) == 1


# --------------------------------------------------------------------------- what the score alone shows is said before any render

def _reads_scores(monkeypatch, said_of="thin"):
    """``checks.from_score``: a fault for a score of that name."""
    real = brief.optional("checks")

    def from_score(s, material):
        return [Line("builds", "fault", 49, "nothing grows in the build")] if label(s) == said_of else []

    _stand_in(monkeypatch, checks=SimpleNamespace(from_score=from_score, **{k: getattr(real, k) for k in ("check",) if real}))


def test_a_fault_the_score_alone_shows_is_said_back_before_anything_is_rendered(tmp_path, monkeypatch):
    _reads_scores(monkeypatch)
    model = Model(hand_in(remix(name="thin"), content=True), hand_in(remix(name="full"), content=True))
    studio = Studio()
    made = run(tmp_path, model, studio, turns=1)                 # it costs no score and none of the unusable answers
    assert "BEFORE ANY RENDER" in model.asked[1][1] and "bar 49" in model.asked[1][1] and "4 unusable" in model.asked[1][1]
    assert [name for name, _ in studio.rendered] == ["full"] and made["done"]


def test_he_is_read_back_twice_at_most_and_then_the_score_is_played(tmp_path, monkeypatch):
    _reads_scores(monkeypatch)
    studio = Studio()
    model = Model(*[hand_in(remix(name="thin"), content=True)] * 3)
    run(tmp_path, model, studio, turns=1)
    assert len(model.asked) == 3 and ("thin", None) in studio.rendered


# --------------------------------------------------------------------------- the heavy stages in processes of their own

def _apart(monkeypatch, fail=""):
    """``agent._spawn`` done here, the request and the answer passing through JSON as between two processes."""
    studio, stages = Studio(), []
    monkeypatch.setattr(agent, "studio", lambda: agent.Studio(studio.load, studio.render, studio.check))
    monkeypatch.setattr(agent, "load", studio.load)

    def spawn(request):
        stages.append(request["stage"])
        if request["stage"] == fail:
            raise RuntimeError(f"the {fail} stage was killed")
        return json.loads(agent._json(agent._work(json.loads(agent._json(request)))))

    monkeypatch.setattr(agent, "_spawn", spawn)
    return stages


def _answers():
    return Model(hand_in(remix(name="his"), content=True), hand_in(remix(name="his"), content=True))


def test_the_heavy_stages_run_apart_and_give_the_same_run(tmp_path, monkeypatch):
    stages = _apart(monkeypatch)
    _engineer(monkeypatch, _mended)
    delivered = _delivers(monkeypatch)
    made = {where: agent.make("remix it", tmp_path / "07", tmp_path / where, _answers(), order=False, apart=apart)
            for where, apart in (("together", False), ("apart", True))}
    assert set(stages) == {"vet", "play", "mend", "delivery"} and len(delivered) == 2
    for name in ("best_score.json", "turns/01/turn.json", "final/turn.json"):
        assert (tmp_path / "together" / name).read_text() == (tmp_path / "apart" / name).read_text(), name
    assert made["apart"]["done"] == made["together"]["done"] and (tmp_path / "apart" / "remix.flac").is_file()


def test_a_stage_that_dies_stops_the_run_and_the_next_start_asks_nothing_twice(tmp_path, monkeypatch):
    _apart(monkeypatch, fail="play")
    model = _answers()
    with pytest.raises(RuntimeError, match="play stage"):
        agent.make("remix it", tmp_path / "07", tmp_path / "out", model, order=False, apart=True)
    _apart(monkeypatch)
    assert len(model.asked) == 1
    agent.make("remix it", tmp_path / "07", tmp_path / "out", model, order=False, apart=True)
    assert len(model.asked) == 1 and (tmp_path / "out" / "remix.flac").is_file()


def test_the_command_has_a_stage_of_its_own_reading_and_writing_files(command, tmp_path, monkeypatch):
    studio = Studio()
    monkeypatch.setattr(agent, "studio", lambda: agent.Studio(studio.load, studio.render, studio.check))
    monkeypatch.setattr(agent, "load", studio.load)
    ask, got = tmp_path / "ask.json", tmp_path / "got.json"
    (tmp_path / "play").mkdir()
    ask.write_text(json.dumps({"stage": "play", "folder": str(tmp_path / "07"), "score": remix(), "into": str(tmp_path / "play"),
                               "audio": "mix", "bars": None, "broken": [], "attrs": {"language": "Arabic"}}))
    assert command.main(["stage", str(ask), str(got)]) == 0
    assert json.loads(got.read_text())["lines"] and (tmp_path / "play" / "mix.flac").is_file() and studio.song.language == "Arabic"


# --------------------------------------------------------------------------- a quiet lead is cured, never taken away; a tone fault names its part

def _quiet_lead(monkeypatch, cures):
    """His score and both mends leave the lead quiet; ``engineer.lead_cures`` gives ``cures`` as (what, the score's name)."""
    studio = Studio()
    studio.check = lambda r, s, m, only=None: ([] if label(s) == "loud" else [Line("lead_share", "fault", 1, "the lead stands -4 dB over the drums")])
    asked = []

    def lead_cures(s, material, lines):
        asked.append([x["name"] for x in lines])
        return [{"what": what, "score": {**s, "why": {"name": name}}} for what, name in cures]

    _stand_in(monkeypatch, engineer=SimpleNamespace(mend=lambda s, m, rounds=None: {"score": s, "notes": []}, improve=None,
                                                    lead_cures=lead_cures))
    return studio, asked


def test_a_quiet_lead_is_cured_in_the_given_order_and_the_first_clean_one_is_delivered(tmp_path, monkeypatch):
    studio, asked = _quiet_lead(monkeypatch, [("the lead lifted again", "still"), ("another instrument", "loud"), ("the singer looped", "x")])
    delivered = _delivers(monkeypatch)
    made = run(tmp_path, Model(*[hand_in(remix(name="his"), content=True)] * 3), studio)
    assert asked == [["lead_share"]] and delivered == ["loud"] and made["cured"] == "another instrument"
    assert "x" not in studio.checked and made["delivery"]["ok"]


def test_a_lead_no_cure_helps_is_not_delivered_and_says_what_was_tried(tmp_path, monkeypatch):
    studio, _ = _quiet_lead(monkeypatch, [("the lead lifted again", "still")])
    made = run(tmp_path, Model(*[hand_in(remix(name="his"), content=True)] * 3), studio)
    assert made["customer"] == agent.NOT_MADE and "the lead lifted again" in " ".join(made["delivery"]["why"])


def test_a_tone_fault_names_the_parts_that_fill_its_third_octave(tmp_path):
    rate, seconds = RATE, 2
    t = np.arange(rate * seconds) / rate

    def tone(hz):
        return np.stack([np.sin(2 * np.pi * hz * t)] * 2, axis=1).astype(np.float32)

    studio = Studio()
    studio.render = lambda s, m, bars=None: SimpleNamespace(rate=rate, mix=tone(1000), tracks={"pad": tone(1000), "bass": tone(80)},
                                                            at=lambda bar: 0 if bar <= 1 else rate * seconds, report=[])
    studio.check = lambda r, s, m, only=None: [Line("tone", "fault", 1, "drop: too little at 1000 Hz, -40 dB where releases hold -20")]
    model = Model(hand_in(remix()), hand_in(remix(name="b"), content=True))
    run(tmp_path, model, studio, turns=2)
    assert "1000 Hz is filled by pad 100 %" in model.asked[1][1]


def test_a_mend_that_crashes_apart_leaves_its_trace(monkeypatch, caplog):
    def mend(s, m, **kw):
        raise ValueError("operands could not be broadcast together")

    _stand_in(monkeypatch, engineer=SimpleNamespace(mend=mend))
    monkeypatch.setattr(agent, "load", lambda folder: Song())
    got = agent._work({"stage": "mend", "folder": "07", "score": remix()})
    assert "operands" in got["error"] and "Traceback" in caplog.text


def test_the_build_lengths_offered_are_the_voice_loops_own(monkeypatch):
    _stand_in(monkeypatch, voice_loops=SimpleNamespace(BUILDS=(8, 16), tool=lambda *a, **k: ""))
    (line,) = [x for x in agent.protocol().split("\n") if x.startswith("- loops:")]
    assert "8 or 16" in line and "4, 8" not in line and "{" not in line


@pytest.mark.parametrize(("hz", "said"), [(800, True), (300, True), (1000, True), (252, False), (10159, False)])
def test_a_drop_too_thin_between_300_and_1000_hz_is_called_a_missing_chord_part(tmp_path, hz, said):
    studio = Studio()
    studio.check = lambda r, s, m, only=None: [Line("tone", "fault", 1, f"drop: too little at {hz} Hz, -40 dB where releases hold -20")]
    model = Model(hand_in(remix()), hand_in(remix(name="b"), content=True))
    run(tmp_path, model, studio, turns=2)
    assert ("the drop has no body there: add or change the chord part" in model.asked[1][1]) is said


@pytest.mark.parametrize("apart", [False, True])
def test_the_full_mend_starts_from_the_measurement_of_the_kept_render(tmp_path, monkeypatch, apart):
    got = []

    def mend(s, m, rounds=None, first=None):
        got.append((rounds, first and first["score"]["why"]["name"]))
        return {"score": s, "notes": []}

    if apart:
        _apart(monkeypatch)
    _stand_in(monkeypatch, engineer=SimpleNamespace(mend=mend, improve=None,
                                                    measured=lambda s, m, rendered: {"score": s, "got": {"rate": rendered.rate}}))
    agent.make("remix it", tmp_path / "07", tmp_path / "out", _answers(), order=False, apart=apart,
               **({} if apart else {"studio": Studio()}))
    assert (None, "his") in got and all(first is None for rounds, first in got if rounds)


# --------------------------------------------------------------------------- killed in the middle: nothing paid or done twice

class _Killed(BaseException):
    """Stands for SIGKILL: nothing catches it."""


def test_a_run_killed_between_the_answer_and_its_cost_neither_asks_again_nor_loses_the_dollar(tmp_path, monkeypatch):
    real, died = agent._book, []

    def book(out, rows):
        if not died:
            died.append(1)
            raise _Killed()
        real(out, rows)

    monkeypatch.setattr(agent, "_book", book)
    model = Model(hand_in(remix(), content=True), usd=0.5)
    with pytest.raises(_Killed):
        run(tmp_path, model)
    made = run(tmp_path, model)
    assert len(model.asked) == 1 and made["usd"] == 0.5 and made["done"]
    assert run(tmp_path, model)["usd"] == 0.5


def test_a_torn_last_line_of_the_cost_account_does_not_stop_the_next_start(tmp_path):
    run(tmp_path, Model(hand_in(remix(), content=True), usd=0.5))
    with (tmp_path / "out" / "spent.jsonl").open("a") as ledger:
        ledger.write('{"who": "produ')
    assert agent.spent(tmp_path / "out") == 0.5


@pytest.mark.parametrize("dies_at", ["mended", "finished"])
def test_a_finished_mend_and_play_are_not_done_again_after_a_kill(tmp_path, monkeypatch, dies_at):
    mended, dies = [], [True]

    def mend(s, m, rounds=None):
        mended.append(rounds)
        return {"score": {**s, "why": {"name": "mended" if rounds else "finished"}}, "notes": []}

    _engineer(monkeypatch, mend)
    studio = Studio()
    render = studio.render

    def dying(s, m, bars=None):
        if label(s) == dies_at and dies and dies.pop():
            raise _Killed()
        return render(s, m, bars)

    studio.render = dying
    model = Model(*[hand_in(remix(name="his"), content=True)] * 3)
    with pytest.raises(_Killed):
        run(tmp_path, model, studio)
    made = run(tmp_path, model, studio)
    assert mended == [agent.DRAFT_ROUNDS, None] and made["done"] and _kept(tmp_path / "out") == "finished"
    assert studio.rendered.count(("mended", None)) == 1 and studio.rendered.count(("finished", None)) == 1
    assert len(model.asked) == 1


def test_a_run_killed_after_the_ears_answered_does_not_send_the_song_to_be_heard_again(tmp_path, monkeypatch):
    real, died = agent._book, []

    def book(out, rows):
        if rows[0]["who"] == "ears" and not died:
            died.append(1)
            raise _Killed()
        real(out, rows)

    monkeypatch.setattr(agent, "_book", book)
    heard = []

    class Ears:
        spent: list = []

        def meet(self, material):
            heard.append("meet")
            self.spent.append({"usd": 0.1})
            return "a calm sung song"

        def know(self, material):
            heard.append("know")
            self.spent.append({"usd": 0.2})
            return {"text": "passage by passage"}

    ears, model = Ears(), Model(hand_in(remix(), content=True))
    with pytest.raises(_Killed):
        run(tmp_path, model, hear=ears)
    run(tmp_path, model, hear=ears)
    assert sorted(heard) == ["know", "meet"]


def _ready(monkeypatch, gone=()):
    ran = []
    ready = SimpleNamespace(parser=lambda sub: sub.add_parser("ready").add_argument("folder"), run=lambda args: ran.append(args.folder) or 1,
                            stops=lambda args: list(gone))
    _stand_in(monkeypatch, ready=ready)
    return ran


def test_the_ready_check_of_the_ears_is_a_command_and_the_gate_of_make(command, tmp_path, capsys, monkeypatch):
    ran = _ready(monkeypatch, ["no grid: build the folder again"])
    assert command.main(["ready", "07"]) == 1 and ran == ["07"]
    assert command.main(["make", str(tmp_path / "07"), "--out", str(tmp_path / "out")]) == 2
    assert "producer: missing: no grid: build the folder again" in capsys.readouterr().err


def test_a_long_version_that_failed_is_said_for_the_person_who_hands_over(command, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("DJAI_PRODUCER_MODEL", "the-pinned-one")
    monkeypatch.setattr(agent, "make", lambda *a, **k: {"done": True, "stopped": "signed", "turns": [], "usd": 0.0, "best": 1,
                                                          "delivery": {"ok": True, "folder": "d", "extended": "failed: no room"}})
    assert command.main(["make", str(tmp_path / "07"), "--out", str(tmp_path / "out")]) == 0
    assert "The long version could not be made: no room The remix is delivered and complete" in capsys.readouterr().out


def test_a_rehearsal_asks_only_the_rows_checks_names_for_one_and_a_full_play_asks_all(tmp_path, monkeypatch):
    from djai.lean.producer import checks

    monkeypatch.setattr(checks, "REHEARSAL_ROWS", ("hook", "tone"), raising=False)
    studio, asked = Studio(), []
    checked = studio.check

    def check(rendered, s, material, only=None):
        asked.append((label(s), only))
        return checked(rendered, s, material)

    studio.check = check
    wish = json.dumps({"rehearse": {"from": 1, "to": 3, "base": remix(name="base"), "ways": {"plain": {}}}})
    run(tmp_path, Model(wish, hand_in(remix(name="final"), content=True)), studio=studio)
    assert ("base", ("hook", "tone")) in asked
    assert ("final", None) in asked


def _inside(monkeypatch):
    """``_apart`` that also says, while a stage runs, that it is not the parent's own process."""
    stages, inside = _apart(monkeypatch), []
    spawn = agent._spawn

    def marked(request):
        inside.append(request["stage"])
        try:
            return spawn(request)
        finally:
            inside.pop()

    monkeypatch.setattr(agent, "_spawn", marked)
    return stages, inside


def test_a_run_apart_keeps_the_heavy_reading_of_a_score_out_of_the_parent_and_does_it_once(tmp_path, monkeypatch):
    from djai.lean.producer import checks, style_rules

    stages, inside = _inside(monkeypatch)
    written, ruled, early = [], [], []

    def written_out(s, material):
        written.append(bool(inside))
        return {k: v for k, v in s.items() if k != "bass_line"}

    _stand_in(monkeypatch, bass_line=SimpleNamespace(written_out=written_out, tool=lambda m, **span: "marks"))
    monkeypatch.setattr(style_rules, "faults", lambda s, m, **k: ruled.append(bool(inside)) or [])
    monkeypatch.setattr(style_rules, "bass_line", lambda m: None)
    monkeypatch.setattr(checks, "from_score", lambda s, m: early.append(bool(inside)) or [], raising=False)
    score = {**remix(name="his"), "bass_line": True, "style": "house"}
    model = Model(hand_in(score, content=True), hand_in(score, content=True))
    agent.make("remix it", tmp_path / "07", tmp_path / "out", model, order=False, apart=True)
    assert written == [True] and ruled and all(ruled) and early and all(early)
    assert stages.index("vet") < stages.index("play")


def test_a_run_apart_uses_his_tools_in_a_process_of_their_own(tmp_path, monkeypatch):
    stages, inside = _inside(monkeypatch)
    used, real = [], agent.look
    monkeypatch.setattr(agent, "look", lambda material, wishes: used.append(bool(inside)) or real(material, wishes))
    model = Model(json.dumps({"tools": [{"tool": "tune", "args": {"name": "hook"}}]}), hand_in(remix(name="his"), content=True),
                  hand_in(remix(name="his"), content=True))
    agent.make("remix it", tmp_path / "07", tmp_path / "out", model, order=False, apart=True)
    assert used == [True] and "TOOL tune" in model.asked[1][1] and "tools" in stages


def test_a_person_is_asked_to_listen_only_where_there_is_something_to_deliver(tmp_path, keys):
    faulty = hand_in(remix_sung(name="bad", faults=[(9, "muddy")]), content=True, steps=all_steps())
    made, _, _ = ordered(tmp_path, planned(), faulty, faulty, faulty)
    assert not made["done"] and [n for n, _ in made["ask"]] == [1, 4]
    assert "before you use it" in working_order.QUESTIONS[50][0] and "does not wait" in working_order.QUESTIONS[50][1]


@pytest.mark.parametrize("style, wrote, kept", [("house", None, "the run's --style"), ("any", "me", None), ("club", "me", None)])
def test_a_style_the_run_asked_for_is_said_in_the_score_and_only_the_run_can_say_it(tmp_path, monkeypatch, style, wrote, kept):
    monkeypatch.setitem(score.KEYS, "the score", " ".join(dict.fromkeys([*score.KEYS["the score"].split(), "asked"])))
    his = {**remix(name="his"), **({"asked": wrote} if wrote else {})}          # the stand-in's scores are in "house"
    made = run(tmp_path, Model(hand_in(his, content=True), hand_in(his, content=True)), style=style)
    assert made["turns"][0]["score"].get("asked") == kept


@pytest.mark.parametrize("apart", [False, True])
def test_the_engineer_is_given_a_folder_for_his_finished_rounds_where_he_keeps_them(tmp_path, monkeypatch, apart):
    if apart:
        _apart(monkeypatch)
    given = []

    def mend(s, m, rounds=None, first=None, kept=None):
        given.append(kept)
        return {"score": s, "notes": []}

    _stand_in(monkeypatch, engineer=SimpleNamespace(mend=mend, improve=lambda s, m: None))
    agent.make("remix it", tmp_path / "07", tmp_path / "out", _answers(), studio=None if apart else Studio(), order=False, apart=apart)
    assert given and set(given) == {tmp_path / "out" / "done" / "rounds"}


def test_a_run_that_played_nothing_asks_nobody_to_listen(tmp_path, keys, monkeypatch):
    monkeypatch.setattr(style_rules, "faults", lambda s, m, line=None: ["the style is not kept"])
    wrong = hand_in(remix_sung(name="no"), content=True, steps=all_steps())
    made, _, _ = ordered(tmp_path, planned(), wrong, wrong, wrong, wrong, wrong, wrong)
    assert made["best"] is None and [n for n, _ in made["ask"]] == [1, 4]


# ---- no turn is paid for a formal field or for a whole score where a patch says it (the lead, 2 January) -----------------------

def test_steps_not_accounted_for_cost_no_turn_and_are_said_as_a_remark(tmp_path, keys):
    made, model, _ = ordered(tmp_path, planned(), hand_in(remix_sung(name="a"), content=True, steps=all_steps(1, 10)))
    assert made["done"] and len(model.asked) == 2
    steps = [x for x in made["turns"][-1]["lines"] if x["name"] == "steps"]
    assert steps[0]["state"] == "unsure" and "steps 11, 12" in steps[0]["text"] and "next answer" in steps[0]["text"]
    assert "not said" in (tmp_path / "out" / "steps.md").read_text()


def test_a_missing_why_is_filled_in_and_said_so_the_score_is_played(tmp_path):
    loud = remix(name="loud")
    loud["sections"] = [{"name": "chorus", "kind": "chorus", "from": 1, "to": 17, "energy": 0.8, "level": 0}]
    studio = Studio()
    made = run(tmp_path, Model(hand_in(loud, content=True)), studio)
    assert made["done"] and [t["kind"] for t in made["turns"]] == ["score"] and studio.rendered
    assert made["turns"][0]["score"]["sections"][0]["why"] == agent.NOT_SAID
    formal = [x for x in made["turns"][0]["lines"] if x["name"] == "formal"]
    assert formal and formal[0]["state"] == "unsure" and "chorus" in formal[0]["text"]


def test_a_patch_over_the_last_score_is_played_and_signs_it_without_writing_it_again(tmp_path):
    studio = Studio()
    first = remix([(9, "muddy")], name="first")
    patch = {"why": {"name": "second", "faults": [], "unsure": []}}
    model = Model(hand_in(first), json.dumps({"score": patch, "on_last": True}),
                  json.dumps({"score": {}, "on_last": True, "content": True}))
    made = run(tmp_path, model, studio)
    assert made["done"] and made["turns"][1]["score"] == agent.varied(first, patch)
    assert made["turns"][2]["score"] == made["turns"][1]["score"] and len(studio.rendered) == 2
    assert '"on_last"' in model.asked[0][0] and "on_last" in model.asked[1][1]


def test_a_patch_mends_a_score_that_could_not_be_played(tmp_path):
    studio = Studio()
    wrong = remix(name="wrong")
    del wrong["sections"]
    model = Model(hand_in(wrong), json.dumps({"score": {"sections": remix()["sections"]}, "on_last": True, "content": True}))
    made = run(tmp_path, model, studio)
    assert made["done"] and [t["kind"] for t in made["turns"]] == ["refused", "score"]
    assert made["turns"][1]["score"]["tracks"] == wrong["tracks"]


def test_a_patch_with_nothing_before_it_is_said_back(tmp_path):
    model = Model(json.dumps({"score": {"bpm": 120}, "on_last": True}), hand_in(remix(name="whole"), content=True))
    made = run(tmp_path, model)
    assert made["turns"][0]["kind"] == "unreadable" and "no score" in made["turns"][0]["said"] and made["done"]


# ---- a resumed run is judged by the rules there are now, not by what was kept of older ones (the lead, 2 January) -------------

def _refused_then_stopped(tmp_path, monkeypatch, then=()):
    """A run whose first score the style's rules of that day refused, stopped at the next question."""
    _apart(monkeypatch)
    monkeypatch.setattr(style_rules, "faults", lambda s, m, line=None: ["too loud by the old rules"])
    with pytest.raises(KeyboardInterrupt):
        agent.make("remix it", tmp_path / "07", tmp_path / "out", Model(hand_in(remix(name="his"), content=True), *then,
                                                                         KeyboardInterrupt()), order=False, apart=True)
    monkeypatch.setattr(style_rules, "faults", lambda s, m, line=None: [])          # mended since
    monkeypatch.setattr(agent, "_code", lambda: "newer code")


def test_a_refusal_that_no_longer_holds_is_judged_again_before_anything_is_paid(tmp_path, monkeypatch):
    _refused_then_stopped(tmp_path, monkeypatch)
    nobody = Model()
    made = agent.make("remix it", tmp_path / "07", tmp_path / "out", nobody, order=False, apart=True)
    assert nobody.asked == [] and made["done"] and [t["kind"] for t in made["turns"]] == ["score"]


def test_a_refusal_with_a_paid_answer_after_it_is_left_as_it_was(tmp_path, monkeypatch):
    _refused_then_stopped(tmp_path, monkeypatch)
    (tmp_path / "out" / "turns" / "02").mkdir(parents=True, exist_ok=True)
    (tmp_path / "out" / "turns" / "02" / "answer.txt").write_text(hand_in(remix(name="second"), content=True), encoding="utf-8")
    made = agent.make("remix it", tmp_path / "07", tmp_path / "out", Model(), order=False, apart=True)
    assert [t["kind"] for t in made["turns"]] == ["refused", "score"] and made["done"]


# ---- what is the same at every turn is cached, not sent again with each question (the lead, 2 January) -----------------------

def test_the_planning_knowledge_is_cached_with_the_brief_and_a_question_adds_only_what_bears_on_its_findings(tmp_path, monkeypatch):
    studio = Studio()
    model = Model(hand_in(remix([(9, "muddy")], name="first")), hand_in(remix(name="signed"), content=True))
    run(tmp_path, model, studio)
    (before, first), (_, second) = model.asked
    assert "WHAT THE PROFESSION KNOWS ABOUT REMIXING" in before and "WHAT THE PROFESSION KNOWS" not in first + second
    given = {e for e in re.findall(r"^\[([a-z_]+\.[a-z0-9_.-]+)\]", before, re.M)}
    again = {e for e in re.findall(r"^\[([a-z_]+\.[a-z0-9_.-]+)\]", second, re.M)}
    assert given and not given & again


# ---- the history once, changes appended, what changes last: one text for both doors, marked for the API's cache (the lead) ----

def test_the_first_score_is_written_once_and_every_later_one_as_what_it_changes(tmp_path):
    first = remix([(9, "muddy"), (3, "harsh")], name="first")
    model = Model(hand_in(first), json.dumps({"score": {"why": {"name": "second", "faults": [[9, "muddy"], [3, "harsh"]]}}, "on_last": True}),
                  json.dumps({"score": {"why": {"name": "third"}}, "on_last": True, "content": True}))
    run(tmp_path, model)
    second, third = model.asked[1][1], model.asked[2][1]
    whole = json.dumps(first, separators=(",", ":"))
    assert second.count(whole) == 1 and third.count(whole) == 1 and "TURN 1, whole:" in third
    assert "TURN 2, turn 1's with this laid over it:" in third and "lays your change over turn 2's" in third
    assert third.parts[:len(second.parts) - 1] == second.parts[:-1]                  # what was said is never said differently
    assert "".join(third.parts) == third and "LEFT:" in third.parts[-1] and "TURN 1" not in third.parts[-1]


def test_a_score_mostly_rewritten_is_written_whole_again(tmp_path):
    other = {**remix(name="other"), "bars": 16, "tracks": [{**remix()["tracks"][0], "name": "another kick"}]}
    model = Model(hand_in(remix([(9, "muddy")], name="first")), hand_in({**other, "why": {"name": "other", "faults": [[9, "m"], [3, "n"]]}}),
                  json.dumps({"score": {}, "on_last": True, "content": True}))
    run(tmp_path, model)
    assert "TURN 2, whole:" in model.asked[2][1]


def test_the_api_door_marks_the_history_for_its_cache_and_the_client_door_sends_the_same_text(command, monkeypatch):
    from djai.lean.booth import dj

    question = agent.Asked(("TURN 1, whole:\n{}\n\n", "TURN 2, whole:\n{}\n\n", "LEFT: 1"))
    client = Client()
    command.ApiDoor("the-pinned-one", "key", (4.0, 20.0), make=client)("the brief", question)
    sent = client.sent["messages"][0]["content"]
    assert "".join(x["text"] for x in sent) == question and [("cache_control" in x) for x in sent] == [False, True, False]
    heard = []
    monkeypatch.setattr(dj, "closed_book", lambda model, used=None: lambda before, q: heard.append(q) or "{}")
    command.ClientDoor("the-pinned-one", (4.0, 20.0))("the brief", question)
    assert heard == [question]


# ---- a refusal of pure form is repaired by code, never paid for with a turn (the lead, 2 January, turn 8 of song 66) ----------

def _form(score=None, **top):
    return json.dumps({**({"score": score} if score is not None else {}), **top})


STEPS = [[1, "did", "x"]]


@pytest.mark.parametrize("answer, score, top", [
    (_form({**remix(), "steps": STEPS, "content": True, "decisions": [], "needs": ["n"], "said": "x"}), remix(),
     {"steps": STEPS, "content": True, "needs": ["n"]}),                                                # fields inside the score
    (_form({"bpm": 120, "on_last": True}), {"bpm": 120}, {"on_last": True}),                            # the flag inside the patch
    (_form({"score": remix()}), remix(), {}),                                                            # wrapped twice
    (_form(json.dumps(remix())), remix(), {}),                                                           # as a string
    (json.dumps(remix()), remix(), {}),                                                                  # with no "score" round it
    ('{"score": {"bpm": 120,}, // the tempo\n "content": true,}', {"bpm": 120}, {"content": True}),      # commas and comments
    ('{"score": {"why": "a // b, ]"}, "content": "true", "on_last": "True"}', {"why": "a // b, ]"}, {"content": True, "on_last": True}),
    (_form(remix(), decisions=["a plain sentence"]), remix(), {"decisions": [{"what": "a plain sentence", "because": "", "entries": []}]}),
])
def test_an_answer_out_of_form_is_read_as_what_it_means(answer, score, top):
    got = agent.read(answer)
    assert got["score"] == score and {key: got[key] for key in top} == top


def test_a_rehearsal_and_tools_out_of_form_are_read_as_what_they_mean():
    got = agent.read(json.dumps({"rehearse": {"from": "5", "to": 9.0, "ways": [{"name": "a", "bpm": 120}, {"name": "b"}]},
                                 "tools": {"tool": "tune"}}))
    assert got["rehearse"] == {"from": 5, "to": 9, "ways": {"a": {"bpm": 120}, "b": {}}} and got["tools"] == [{"tool": "tune"}]


def _with(**section):
    s = remix(name="his")
    s["sections"] = [{**s["sections"][0], **section}]
    return s


@pytest.mark.parametrize("wrong, said", [
    (_with(energy="0.9", **{"from": "1", "to": "17"}), ""),                                              # numbers as strings
    ({**remix(name="his"), "bars": "16", "bpm": "124"}, ""),
    (_with(kind="Drop"), ""),                                                                            # a capital
    ({**remix(name="his"), "style": "House"}, ""),
    ({**remix(name="his"), "master": None}, ""),
    ({**remix(name="his"), "mood": "warm"}, "mood"),                                                     # a key of his own
    (_with(comment="the drop"), ""),                                                                     # prose beside a field
    ({**remix(name="his"), "tracks": {"kick": {k: v for k, v in remix()["tracks"][0].items() if k != "name"}}}, ""),
])
def test_a_score_out_of_form_is_played_and_costs_no_turn(tmp_path, wrong, said):
    studio = Studio()
    made = run(tmp_path, Model(hand_in(wrong, content=True)), studio)
    assert made["done"] and [t["kind"] for t in made["turns"]] == ["score"] and len(studio.rendered) == 1
    remarks = [x for x in made["turns"][0]["lines"] if x["name"] == "formal"]
    assert (said in remarks[0]["text"]) if said else not remarks


def test_the_paid_turn_of_song_66_would_have_been_played(tmp_path):
    studio = Studio()
    model = Model(hand_in(remix([(9, "muddy")], name="first")),
                  json.dumps({"score": {"why": {"name": "second"}, "steps": STEPS}, "on_last": True, "content": True}))
    made = run(tmp_path, model, studio)
    assert made["done"] and [t["kind"] for t in made["turns"]] == ["score", "score"]
    assert made["turns"][1]["steps"] == STEPS and "steps" not in made["turns"][1]["score"]


@pytest.mark.parametrize("change", [
    {"lead_why": ""}, {"tune": ["41", "45"]}, {"loop": ["2", "4"]}, {"lines": [["1", "9"], ["2", "17"], ["3", "25"]]},
    {"lead": ["test.lead", "own", "test.bell"]},
])
def test_a_plan_out_of_form_holds_without_a_turn(tmp_path, keys, change):
    made, model, _ = ordered(tmp_path, planned(**change), hand_in(remix_sung(name="a"), content=True, steps=all_steps()))
    assert [t["kind"] for t in made["turns"]] == ["plan", "score"] and made["done"]


def test_one_thing_where_a_list_is_written_and_a_track_with_no_name_are_mended():
    kick = remix()["tracks"][0]
    got = agent.answer_form.score({"tracks": [{**{k: v for k, v in kick.items() if k != "name"}, "play": kick["play"][0],
                                               "strip": {"kind": "eq"}}]})
    assert got["tracks"] == [{**kick, "name": "test.kick 1", "strip": [{"kind": "eq"}]}]
    assert agent.answer_form.plan({"lines": {"1": "9", "2": 17}, "tune": None}, "own")["lines"] == [[1, 9], [2, 17]]


@pytest.mark.parametrize("flag", ["on_last", "on_base"])
def test_a_whole_score_sent_as_a_patch_over_nothing_is_taken_whole(tmp_path, flag):
    studio = Studio()
    made = run(tmp_path, Model(json.dumps({"score": remix(name="whole"), flag: True, "content": True})), studio)
    assert made["done"] and [t["kind"] for t in made["turns"]] == ["score"] and len(studio.rendered) == 1


# ---- train 9: one fault is asked shortly, what the free steps found reaches him, a patch keeps his steps (the lead) ----------

def test_a_patch_without_steps_keeps_the_ones_he_gave_and_is_not_refused(tmp_path, keys):
    made, _, _ = ordered(tmp_path, planned(), hand_in(remix_sung(name="a", faults=[(9, "muddy")]), steps=all_steps()),
                         json.dumps({"score": {"why": {"name": "b"}}, "on_last": True, "content": True}))
    assert made["done"] and [t["kind"] for t in made["turns"]] == ["plan", "score", "score"]
    assert [x["state"] for x in made["turns"][-1]["lines"] if x["name"] == "steps"] == ["ok"]


def _two_faults():
    return hand_in(remix([(3, "muddy"), (9, "harsh")], name="rough"))


def _one_fault(bar=9):
    s = remix([(bar, f"old drums are in the take at bar {bar}")], name="first")
    s["tracks"] += [{"name": "near", "sound": "test.kick", "play": [{"pattern": "X...X...X...X...", "from": bar, "to": bar + 1}]},
                    {"name": "far", "sound": "test.kick", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 3}]}]
    return s


def test_one_fault_left_is_asked_shortly_with_only_the_parts_near_it(tmp_path):
    model = Model(_two_faults(), hand_in(_one_fault()), json.dumps({"score": {"why": {"name": "z"}}, "on_last": True, "content": True}))
    made = run(tmp_path, model)
    assert not model.asked[1][1].startswith("ONE FAULT")
    asked = model.asked[2][1]
    assert asked.startswith("ONE FAULT LEFT") and "change nothing else" in asked and "old drums are in the take at bar 9" in asked
    assert '"name":"near"' in asked and '"name":"far"' not in asked and "far" in asked and "LEFT:" in asked
    assert len(asked) < 2_000 and made["done"]


def test_a_short_question_that_did_not_cure_twice_goes_back_to_the_whole_one(tmp_path):
    same = json.dumps({"score": {"why": {"name": "again", "faults": [[9, "still at bar 9"]]}}, "on_last": True})
    model = Model(_two_faults(), hand_in(_one_fault()), same, same,
                  json.dumps({"score": {"why": {"name": "z"}}, "on_last": True, "content": True}))
    run(tmp_path, model, turns=5)
    assert model.asked[2][1].startswith("ONE FAULT LEFT") and model.asked[3][1].startswith("ONE FAULT LEFT")
    assert not model.asked[4][1].startswith("ONE FAULT LEFT")


def test_what_the_free_last_steps_found_reaches_him_when_the_run_goes_on(tmp_path, monkeypatch):
    def take_away(score, material, faults):
        return {"out": [], "score": score}

    _stand_in(monkeypatch, engineer=SimpleNamespace(mend=lambda s, m, rounds=None: {"score": s, "notes": []}, improve=None,
                                                    take_away=take_away))
    faulty = hand_in(remix([(9, "muddy"), (3, "harsh")], name="first"))
    run(tmp_path, Model(faulty, faulty), turns=1)                            # sent back once, then given up: the free steps
    model = Model(json.dumps({"score": {"why": {"name": "z"}}, "on_last": True, "content": True}))
    run(tmp_path, model, turns=3)
    assert "no part of it could be taken away" in model.asked[0][1]


def test_a_pad_is_laid_where_taking_a_part_away_left_the_singer_bare(tmp_path, monkeypatch):
    bare = ("bars 1 to 9: the singer has none of the song's own instruments under them (...). Write: add "
            '{"name": "song under him", "part": "music", "play": [{"take": [1, 9], "at": 1}]}')
    taken = remix(name="taken")
    taken["chords"] = [[1, "Am"]]
    monkeypatch.setattr(style_rules, "faults", lambda s, m, line=None: [bare] if label(s) == "taken" and len(s["tracks"]) == 1 else [])

    def take_away(score, material, faults):
        return {"out": [{"track": "x", "from": 1, "to": 9, "why": "old_drums"}], "score": copy.deepcopy(taken)}

    _stand_in(monkeypatch, engineer=SimpleNamespace(mend=lambda s, m, rounds=None: {"score": s, "notes": []}, improve=None,
                                                    take_away=take_away))
    studio = Studio()
    faulty = hand_in(remix([(9, "muddy"), (3, "harsh")], name="first"))
    run(tmp_path, Model(faulty, faulty), studio, turns=1)
    kept = json.loads((tmp_path / "out" / "taken" / "turn.json").read_text())
    assert kept["kept"] and [t["name"] for t in json.loads((tmp_path / "out" / "taken" / "score.json").read_text())["tracks"]][-1] == "pad under him"
    assert "pad" in kept["padded"][0]


# ---- old hits in a take are cut by the studio, free, after every score, before he is asked again (the lead, train 9) --------

def _old_hits(monkeypatch, cures):
    studio = Studio()
    studio.check = lambda r, s, m, only=None: ([] if label(s) == "cut" else [Line("old_drums", "fault", 9, "an old kick at bar 9")]
                                               + ([Line("tone", "fault", 1, "too little")] if label(s) == "two" else []))
    asked = []

    def hits(score, material, lines, rendered=None):
        asked.append([x["name"] for x in lines if x["state"] == "fault"])
        return cures

    _stand_in(monkeypatch, hits_out=SimpleNamespace(cures=hits))
    return studio, asked


@pytest.mark.parametrize("apart", [False, True])
def test_an_old_hit_cut_out_costs_no_turn(tmp_path, monkeypatch, apart):
    studio, asked = _old_hits(monkeypatch, [{"what": "1 hit in the song", "score": remix(name="cut")}])
    if apart:
        stages = _apart(monkeypatch)
        monkeypatch.setattr(agent, "studio", lambda: agent.Studio(studio.load, studio.render, studio.check))
    model = Model(hand_in(remix(name="his"), content=True))
    made = agent.make("remix it", tmp_path / "07", tmp_path / "out", model, order=False, studio=None if apart else studio, apart=apart)
    turn = made["turns"][0]
    assert made["done"] and len(model.asked) == 1 and turn["score"] == remix(name="cut") and turn["his"] == remix(name="his")
    assert "1 hit in the song" in turn["engineer"] and asked == [["old_drums"]]
    assert json.loads((tmp_path / "out" / "best_score.json").read_text())["why"]["name"] == "cut"
    assert not apart or "hits" in stages


def _covered(s):
    return any(t["name"].endswith("over old hits") for t in s["tracks"])


@pytest.mark.parametrize("apart", [False, True])
def test_where_no_cut_helps_a_new_hit_is_laid_on_the_old_one_at_no_turn(tmp_path, monkeypatch, apart):
    studio = Studio()
    studio.check = lambda r, s, m, only=None: [] if _covered(s) else [Line("old_drums", "fault", 9, "an old shaker at bar 9")]
    left = [{"track": "kick", "bar": 9.25, "db": -2, "hz": [5000]}]
    _stand_in(monkeypatch, hits_out=SimpleNamespace(cures=lambda s, m, lines, rendered=None: [], left=lambda s, m, rendered=None: left))
    if apart:
        stages = _apart(monkeypatch)
        monkeypatch.setattr(agent, "studio", lambda: agent.Studio(studio.load, studio.render, studio.check))
    model = Model(hand_in(remix(name="his"), content=True))
    made = agent.make("remix it", tmp_path / "07", tmp_path / "out", model, order=False, studio=None if apart else studio, apart=apart)
    turn = made["turns"][0]
    assert made["done"] and len(model.asked) == 1 and _covered(turn["score"]) and turn["his"] == remix(name="his")
    assert "1 new hit" in turn["engineer"] and (not apart or "hits_left" in stages)


def test_a_new_hit_that_does_not_hide_the_old_one_is_not_kept(tmp_path, monkeypatch):
    studio, asked = _old_hits(monkeypatch, [])
    studio.check = lambda r, s, m, only=None: [] if label(s) == "cut" else [Line("old_drums", "fault", 9, "still")]
    left = [{"track": "kick", "bar": 9.25, "db": -2, "hz": [5000]}]
    _stand_in(monkeypatch, hits_out=SimpleNamespace(cures=lambda s, m, lines, rendered=None: [], left=lambda s, m, rendered=None: left))
    model = Model(hand_in(remix(name="his")), hand_in(remix(name="cut"), content=True))
    made = run(tmp_path, model, studio)
    assert not _covered(made["turns"][0]["score"]) and "his" not in made["turns"][0] and len(model.asked) == 2


def test_a_cut_that_leaves_a_fault_of_a_new_kind_or_the_old_one_is_not_kept(tmp_path, monkeypatch):
    studio, asked = _old_hits(monkeypatch, [{"what": "nothing much", "score": remix(name="two")}])
    model = Model(hand_in(remix(name="his")), hand_in(remix(name="cut"), content=True))
    made = run(tmp_path, model, studio)
    assert made["turns"][0]["score"] == remix(name="his") and "his" not in made["turns"][0] and len(model.asked) == 2
    assert len(asked) == 3                                                  # it cuts again while a take is named, three times


def test_the_repair_is_a_stage_of_its_own_in_a_run_apart(tmp_path, monkeypatch):
    monkeypatch.setattr(style_rules, "faults", _too_loud)
    monkeypatch.setattr(agent, "load", lambda folder: Song())
    got = agent._work({"stage": "repair", "folder": str(tmp_path), "score": remix(name="a")})["got"]
    assert got[0]["tracks"][0]["level"] == -1.5 and got[1] == ["the studio wrote level -1.5 on 'kick'"]
