"""The deciding step uses the knowledge pool: ranking, the two-order comparison, the request cap, the safe ending and the
``--decide`` switch. Synthetic data and fakes; no network."""
from __future__ import annotations

import json
from dataclasses import dataclass

import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

from djai.lean import cli, decide, ear_audit, groove_build, knowledge  # noqa: E402


@dataclass(frozen=True)
class _Check:
    name: str
    judged: bool = True
    passed: bool = False
    advisory: bool = False


def _version(label, score=(0, 0, 0.0), checks=()):
    return {"label": label, "score": score, "checks": list(checks)}


def _refusal(*problems):
    found = problems or [(5, "cut_phrase", 5)]
    return decide.opinion({"play_it": False, "bars": ["1: drums"], "problems": [
        {"bar": bar, "what": kind, "severity": severity, "kind": kind} for bar, kind, severity in found]})


CAN = ["try_next_window", "straight_shape", "add_beat", "level_up"]


def _run(*, ranking=None, choices=(), versions=("b", "c"), heard=None, first=None, can=CAN, named=("intros.keep-the-music",), facts=None, plan=None, plays=False):
    """``decide`` with a scripted ranking and scripted choices; also returns what was asked."""
    asked = {"actions": [], "surveys": [], "plans": [], "questions": [], "pairs": [], "points": []}
    left, answers = [_version(v) for v in versions], list(choices)

    def make(action, current):
        asked["actions"].append(action)
        return left.pop(0) if left else None

    def rank(question):
        if question.endswith('JSON only: {"ids":["..."]}'):
            asked["surveys"].append(question)
            if named is None:
                raise decide.NotHeard("no credit")
            return {"ids": list(named)}, {"calls": 1}
        if question.endswith('"entries":["..."]}') and '"listen_for"' in question:
            asked["plans"].append(question)
            return plan or {}, {"calls": 1}
        asked["questions"].append(question)
        if ranking is None:
            raise decide.NotHeard("no credit")
        return ranking, {"calls": 1}

    def compare(one, two):
        asked["pairs"].append((one["label"], two["label"]))
        if (said := answers.pop(0)) is None:
            raise decide.NotHeard("timed out")
        return decide.Choice(said)

    def hear(version):
        asked["points"].append(version.get("listen_for"))
        return heard or (decide.opinion({"play_it": True, "problems": [], "bars": ["1"]}) if plays else _refusal())

    chosen, record = decide.decide(first or _version("a"), hear, make, offered=lambda v: can,
                                   rank=rank, compare=compare, facts=facts)
    json.dumps(record)
    return chosen, record, asked


def _ranking(*actions, entries=()):
    return {"ranking": [{"action": a, "reason": "why", "entries": list(entries)} for a in actions]}


def test_the_model_is_given_the_pool_text_for_what_was_heard_and_what_failed():
    first = _version("a", (3, 1, 0.1), [_Check("intro_vocal"), _Check("intro_level", passed=True), _Check("not_a_check")])
    _, record, asked = _run(ranking=_ranking("add_beat"), choices=["same"] * 4, first=first, named=())
    question, given = asked["questions"][0], record["knowledge"]["opened"]
    expected = knowledge.look_up("intro", {"cut_phrase", "intro_vocal"}, decide.MAX_ENTRIES)
    assert given == [e.id for e in expected] and knowledge.brief(expected) in question
    assert "intro_vocal" in question and all(f"- {a}:" in question for a in CAN if a not in decide.LEVEL)
    assert "- level_up:" not in question and "- clean_vocal:" not in question  # level is never the ear's; not possible now


def test_the_ranking_decides_the_order_and_keeps_only_what_is_known():
    known = knowledge.look_up("intro", {"cut_phrase"}, 1)[0].id
    said = {"ranking": [{"action": "make_it_better", "entries": [known]}, "words",
                        {"action": "add_beat", "reason": "thin", "entries": [known, "intro.made-up", 7]},
                        {"action": "add_beat"}, {"action": "straight_shape", "entries": "not a list"}]}
    chosen, record, asked = _run(ranking=said, choices=["2", "1"])
    assert asked["actions"] == ["add_beat"] and (chosen["label"], record["outcome"]) == ("b", "replaced")
    assert record["ranking"]["source"] == "knowledge"
    assert [(r["action"], r["entries"]) for r in record["ranking"]["ranked"]] == [("add_beat", [known]),
                                                                                  ("straight_shape", [])]


@pytest.mark.parametrize("answer", [None, {}, {"ranking": "add_beat"}, _ranking("clean_vocal"), []])
def test_no_answer_or_a_bad_one_falls_back_to_the_table(answer):
    _, record, asked = _run(ranking=answer, choices=["same"] * 4, heard=_refusal((2, "too_empty", 4)))
    assert record["ranking"]["source"] == "table" and record["ranking"]["why"]
    assert asked["actions"] == ["add_beat", "try_next_window"]


def test_a_ranking_is_worked_down_and_a_passage_comes_round_again():
    def failing(label):
        return _version(label, (3, 1, 0.1))               # never sent, so both versions are built
    for ranked, order in ((("try_next_window", "straight_shape"), ["try_next_window", "straight_shape"]),
                          (("straight_shape",), ["straight_shape", "try_next_window"])):
        made = []
        decide.decide(_version("a"), lambda v: _refusal(), lambda a, v: made.append(a) or failing(a),
                      offered=lambda v: CAN, rank=lambda q: (_ranking(*ranked), {}), compare=lambda *p: None)
        assert made == order


@pytest.mark.parametrize("sides, outcome", [(("2", "1"), "replaced"), (("2", "2"), "undecided"),
                                            (("1", "1"), "undecided"), (("same", "1"), "undecided"),
                                            (("1", "2"), "undecided")])
def test_only_the_same_answer_in_both_orders_replaces_the_first(sides, outcome):
    chosen, record, asked = _run(ranking=_ranking("add_beat"), choices=sides, versions=("b",))
    assert asked["pairs"] == [("a", "b"), ("b", "a")] and record["outcome"] == outcome
    assert chosen["label"] == ("b" if outcome == "replaced" else "a")


def test_a_comparison_that_is_not_heard_keeps_the_codes_choice():
    chosen, record, _ = _run(ranking=_ranking("add_beat"), choices=["2", None])
    assert (chosen["label"], record["outcome"]) == ("a", "undecided") and "timed out" in record["reason"]


def test_a_version_failing_more_checks_is_not_sent():
    asked = []
    chosen, _ = decide.decide(_version("a"), lambda v: _refusal(), lambda a, v: _version("b", (3, 1, 0.1)),
                              compare=lambda *pair: asked.append(pair))
    assert chosen["label"] == "a" and not asked


def test_the_answer_to_a_comparison_must_show_listening():
    def data(**answer):
        return {"choices": [{"message": {"content": json.dumps(answer)}}]}
    assert decide.choice(decide.read_choice(data(recording_1="drums", recording_2="bass", better=2))).better == "2"
    for bad in ({"recording_1": "drums", "recording_2": "bass", "better": "3"}, {"better": "1"},
                {"recording_1": "drums", "recording_2": "", "better": "same"}):
        with pytest.raises(ValueError):
            decide.read_choice(data(**bad))


def test_an_accepted_song_stays_within_the_smaller_cap():
    _, record, asked = _run(can=[decide.KICK, "add_beat"], choices=["same"] * 2, versions=("b",), plays=True)
    assert asked["actions"] == [decide.KICK] and record["outcome"] == "kept"


def test_every_action_offered_is_one_the_engine_plans():
    rebuild = object.__new__(groove_build.Rebuilder)
    rebuild.windows, seen = set(), []

    def plan(action, current):
        seen.append(action)
        rebuild.windows.add(action)                      # as planning a passage does
        return None if action == "add_beat" else (action,)

    rebuild.plan = plan
    assert rebuild.can({}) == [a for a in decide.DOES if a != "add_beat"] and rebuild.windows == set()
    assert seen == list(decide.DOES) == ["try_next_window", "retime", "clean_vocal", "straight_shape", "add_beat",
                                         "clear_kick", "thin_melody_more", "thin_melody_less", "level_up", "level_down"]


class _Reply:
    def __init__(self, code, content=None):
        self.status_code, self.headers, self.content = code, {}, content

    def json(self):
        return {"choices": [{"message": {"content": json.dumps(self.content)}}],
                "usage": {"prompt_tokens": 10, "total_tokens": 20}}


def _edit():
    import types

    import numpy as np
    return types.SimpleNamespace(audio=np.zeros((8000 * 30, 2), np.float32), rate=8000, beat0=0, bpm=120.0, intro_bars=8)


def test_the_requests_are_words_alone_or_two_clips_and_the_switch_holds(monkeypatch):
    sent, waits = [], []

    def post(url, json=None, **kw):
        sent.append(json["messages"][0]["content"])
        waits.append(kw["timeout"])
        return _Reply(200, {"ranking": []} if len(sent) == 1 else {"recording_1": "a", "recording_2": "b", "better": "same"})

    monkeypatch.setenv(ear_audit.SWITCH_ENV, "1")
    monkeypatch.setenv(ear_audit.KEY_ENV, "not-a-key")
    monkeypatch.setattr(ear_audit.requests, "post", post)
    assert groove_build.rank_actions("words")[1]["calls"] == 1
    assert groove_build.compare_edits({"edit": _edit()}, {"edit": _edit()}).better == "same"
    assert [[part["type"] for part in content] for content in sent] == [["text"], ["text", "input_audio", "input_audio"]]
    assert waits == [groove_build.WORDS_TIMEOUT_S, ear_audit.TIMEOUT_S]           # words over many entries are slow
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "0")
    with pytest.raises(decide.NotHeard, match="switched off"):
        groove_build.rank_actions("words")
    assert len(sent) == 2


@pytest.mark.parametrize("retried", [False, True])
def test_no_more_requests_than_the_cap_even_when_the_first_listen_is_retried(monkeypatch, retried):
    posts, failed = [], []
    heard = {"bars": ["1"], "problems": [{"bar": 1, "what": "cut", "severity": 5, "kind": "cut_phrase"}], "play_it": False}

    def post(url, json=None, **kw):
        posts.append(1)
        parts = json["messages"][0]["content"]
        if retried and len(parts) == 2 and not failed:            # the first listen fails once
            failed.append(1)
            return _Reply(500)
        if len(parts) == 2:
            return _Reply(200, heard)
        if len(parts) == 1:
            if '{"ids"' in parts[0]["text"]:
                return _Reply(200, {"ids": ["intros.keep-the-music"]})
            return _Reply(200, {"listen_for": ["a beat?"]} if '"listen_for"' in parts[0]["text"] else _ranking("add_beat"))
        return _Reply(200, {"recording_1": "a", "recording_2": "b", "better": "same"})

    monkeypatch.setenv(ear_audit.SWITCH_ENV, "1")
    monkeypatch.setenv(ear_audit.KEY_ENV, "not-a-key")
    monkeypatch.setattr(ear_audit.requests, "post", post)
    monkeypatch.setattr(ear_audit.time, "sleep", lambda s: None)
    first = {**_version("a"), "edit": _edit()}
    _, record = decide.decide(first, groove_build.hear_edit, lambda a, v: {**first, "label": a},
                              offered=lambda v: CAN, rank=groove_build.rank_actions, compare=groove_build.compare_edits)
    assert record["outcome"] == "undecided" and len(posts) <= decide.MAX_REFUSED == 9 and decide.MAX_REQUESTS == 7
    assert sum("sides" in s for s in record["steps"]) == 2


@pytest.mark.parametrize("status, reason, unmet, deliver", [
    ("ok", None, [], "ok"), ("ok_with_issues", "nobody has heard this file yet", [], "ok_with_note"),
    ("ok_with_issues", "a hole", ["a hole"], "hold"), ("refused", "no_stems", [], "hold")])
def test_the_safe_ending_is_one_field(status, reason, unmet, deliver):
    said, why = groove_build.deliverable(status, reason, unmet)
    assert said == deliver and (why is None) == (deliver == "ok")


def test_a_refused_build_is_held_and_says_nothing_of_it_without_the_flag(tmp_path):
    song = tmp_path / "one.wav"
    song.write_bytes(b"")
    rep = groove_build.build_song(song, tmp_path, tmp_path / "out", decide=True)
    assert rep["status"] == "refused" and rep["deliver"] == "hold" and rep["deliver_reason"] == rep["reason"]
    assert "deliver" not in groove_build.build_song(song, tmp_path, tmp_path / "out")


@pytest.mark.parametrize("extra, passed", [([], {}), (["--decide"], {"decide": True}), (["--owner-heard"], {"owner_heard": True}),
                                           (["--decide", "--owner-heard"], {"decide": True, "owner_heard": True})])
def test_intros_passes_the_switch_on_only_when_asked(tmp_path, monkeypatch, extra, passed):
    seen = []
    monkeypatch.setattr(cli, "DECIDE", False)
    monkeypatch.setattr(groove_build, "build_song",
                        lambda s, stems, out, number=None, **kw: seen.append(kw) or {"song": s.name, "status": "refused",
                                                                                     "reason": "stub"})
    cli.main(["intros", "build", "one.mp3", "--stems", str(tmp_path), "--out", str(tmp_path), "--engine", "groove", *extra])
    assert seen == [passed]


@pytest.mark.parametrize("argv", [
    ["intros", "build", "one.mp3", "--stems", "s", "--out", "o", "--decide"],
    ["mix", "01.mp3", "--work", "w/tracks", "--out", "o", "--decide"]])
def test_the_switch_is_refused_without_the_groove_engine(monkeypatch, capsys, argv):
    monkeypatch.setattr(cli, "DECIDE", False)
    with pytest.raises(SystemExit):
        cli.main(argv)
    assert "--decide" in capsys.readouterr().err


@pytest.mark.parametrize("command", ["mix", "set"])
def test_mix_and_set_take_the_switch(command, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "DECIDE", False)
    with pytest.raises(SystemExit):
        cli.main([command, "--help"])
    assert "--decide" in capsys.readouterr().out


def test_a_mix_deck_is_built_with_the_switch_and_not_reused_across_it(tmp_path, monkeypatch):
    from djai.lean import groove_deck

    class Deck:
        def __init__(self, info):
            self.info = info

    saved, built = {}, []

    def build(path, stems, out, **kw):
        built.append(kw)
        saved.clear()
        return {"deck": "d", "status": "ok", "reason": None}

    monkeypatch.setattr(groove_build, "build_song", build)
    monkeypatch.setattr(groove_deck, "load", lambda folder: Deck(dict(saved)) if saved else None)
    monkeypatch.setattr(groove_deck, "annotate", lambda folder, **info: saved.update(info) or Deck(saved))
    rec = {"source": {"sha256": "x"}, "stems": {"paths": {"drums": str(tmp_path / "drums.wav")}}}
    for switch in (False, False, True, True, False):
        monkeypatch.setattr(cli, "DECIDE", switch)
        cli._groove_deck(tmp_path / "a.mp3", tmp_path, rec)
    assert built == [{"deck": True}, {"deck": True, "decide": True}, {"deck": True}]


def test_every_intro_entry_is_in_the_text_sent():
    _, record, asked = _run(ranking=_ranking("add_beat"), choices=["same"] * 4)
    every = [e.id for e in knowledge.pool() if "intro" in e.stages]
    assert all(f"[{i}]" in asked["surveys"][0] for i in every) and record["knowledge"]["offered"] == len(every)


def _missed_by_look_up():
    """An intro entry that no single symptom or check brings up."""
    seen = {e.id for s in [*knowledge.SYMPTOMS, *knowledge.CHECKS] for e in knowledge.look_up("intro", s, decide.MAX_ENTRIES)}
    return next(e for e in knowledge.pool() if "intro" in e.stages and e.id not in seen)


def test_an_entry_the_model_names_is_opened_though_look_up_would_miss_it():
    hidden = _missed_by_look_up()
    said = _ranking("add_beat", entries=[hidden.id, "intro.made-up"])
    _, record, asked = _run(ranking=said, named=[hidden.id, "intro.made-up", 3], choices=["same"] * 4)
    assert knowledge.brief([hidden]) in asked["plans"][0] and knowledge.brief([hidden]) in asked["questions"][0]
    read = record["knowledge"]
    assert read["named"] == [hidden.id, "intro.made-up"] and read["invented"] == ["intro.made-up"]
    assert hidden.id in read["opened"] and record["ranking"]["ranked"][0]["entries"] == [hidden.id]


def test_without_named_entries_the_symptoms_still_open_some():
    _, record, asked = _run(ranking=_ranking("add_beat"), named=None, choices=["same"] * 4)
    assert record["knowledge"]["why"] and record["knowledge"]["opened"] and record["ranking"]["source"] == "knowledge"
    assert record["plan"]["why"] and asked["points"] == [None]


def test_the_songs_facts_are_sent():
    _, _, asked = _run(ranking=_ranking("add_beat"), choices=["same"] * 4, facts={"tempo": "100 BPM"})
    assert "tempo: 100 BPM" in asked["surveys"][0] and "tempo: 100 BPM" in asked["questions"][0]


@dataclass(frozen=True)
class _Level(_Check):
    value: float = 0.0


@pytest.mark.parametrize("checks, step", [([_Level("intro_level", value=-3.0)], "level_up"),
                                          ([_Level("intro_bass", value=4.0)], "level_down"),
                                          ([_Level("intro_level", value=-3.0, passed=True)], None),
                                          ([_Level("intro_steady", value=5.0)], None)])
def test_a_level_step_comes_from_a_failed_level_check_only(checks, step):
    assert decide.measured_level(_version("a", checks=checks)) == step


@pytest.mark.parametrize("after, taken", [(_version("b"), True), (_version("b", (3, 1, 0.5)), False),
                                          (_version("b", (1, 1, 0.1), [_Level("clicks")]), False)])
def test_a_level_step_is_judged_by_the_checks_and_never_by_ear(after, taken):
    first = _version("a", (3, 1, 0.5), [_Level("intro_level", value=-3.0)])
    heard = []

    def hear(version):
        heard.append(version["label"])
        return decide.opinion({"play_it": True, "problems": [], "bars": ["1"]})

    chosen, record = decide.decide(first, hear, lambda action, version: after if action == "level_up" else None,
                                   compare=lambda *a: pytest.fail("level was put to the ear"))
    assert heard == [chosen["label"]] == ["b" if taken else "a"] and record["level"]["taken"] == taken
    assert record["outcome"] == ("replaced" if taken else "kept")


def test_the_two_clips_are_sent_equally_loud(monkeypatch):
    import base64
    import io

    import numpy as np
    import soundfile as sf

    sent = []

    def post(url, json=None, **kw):
        sent.extend(part["input_audio"]["data"] for part in json["messages"][0]["content"][1:])
        return _Reply(200, {"recording_1": "a", "recording_2": "b", "better": "same"})

    def edit(level):
        made = _edit()
        made.audio = np.tile((level * np.sin(np.arange(len(made.audio)) * 0.7)).astype(np.float32)[:, None], 2)
        return {"edit": made}

    monkeypatch.setenv(ear_audit.SWITCH_ENV, "1")
    monkeypatch.setenv(ear_audit.KEY_ENV, "not-a-key")
    monkeypatch.setattr(ear_audit.requests, "post", post)
    groove_build.compare_edits(edit(0.1), edit(0.4))
    levels = [float(np.sqrt(np.mean(sf.read(io.BytesIO(base64.b64decode(c)))[0] ** 2))) for c in sent]
    assert levels[0] == pytest.approx(levels[1], rel=0.02) and levels[0] == pytest.approx(0.1 / 2 ** 0.5, rel=0.02)


def test_the_pool_is_read_and_planned_from_before_the_first_listen_even_of_an_accepted_song():
    known = "intros.keep-the-music"
    plan = {"needs": "a beat", "listen_for": ["is there a pulse?", 7, "x" * 500], "risks": ["thin"],
            "entries": [known, "intro.made-up"]}
    _, record, asked = _run(plan=plan, plays=True)
    assert record["outcome"] == "kept" and record["knowledge"]["opened"] == [known] and record["knowledge"]["offered"] > 100
    assert asked["points"] == [["is there a pulse?", "x" * 200]] and record["plan"]["entries"] == [known]
    assert len(asked["surveys"]) == len(asked["plans"]) == 1 and not asked["questions"]
    assert "Heard" not in asked["surveys"][0]


def test_the_listening_points_are_questions_and_would_play_stays_an_equal_answer():
    plain, pointed = decide.question(100, 8), decide.question(100, 8, ["is there a pulse?"])
    assert pointed.startswith(plain) and "- is there a pulse?" in pointed and "not a fault" in pointed
    assert '"play_it": true is as good an answer' in pointed


@pytest.mark.parametrize("sides, plays, chosen", [(("2", "1"), True, "b"), (("same", "1"), True, "a"),
                                                  (("2", "1"), False, "b")])
def test_a_masked_kick_is_compared_after_the_plan_whatever_the_verdict(sides, plays, chosen):
    version, record, asked = _run(can=[decide.KICK], choices=sides, versions=("b",), plays=plays, ranking=None)
    assert version["label"] == chosen and asked["actions"] == [decide.KICK] and asked["pairs"] == [("a", "b"), ("b", "a")]
