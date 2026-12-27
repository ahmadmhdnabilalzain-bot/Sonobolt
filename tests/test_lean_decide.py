"""The deciding step: which version is delivered, what is tried, and what is written down. No audio, no network."""
import json

import pytest

from djai.lean import decide, knowledge


def _version(label, score=(0, 0, 0.0)):
    return {"label": label, "score": score}


def _says(plays, *problems):
    return decide.opinion({"play_it": plays, "bars": ["1: drums"], "problems": [
        {"bar": bar, "what": kind or "odd", "severity": severity, "kind": kind} for bar, kind, severity in problems]})


def _run(first, opinions, versions=()):
    """``decide`` with scripted opinions by label and versions in the order they are made; also returns the actions asked."""
    asked, left = [], list(versions)

    def hear(version):
        if (said := opinions[version["label"]]) is None:
            raise decide.NotHeard("no credit")
        return said

    def make(action, current):
        asked.append(action)
        return left.pop(0) if left else None

    return (*decide.decide(first, hear, make), asked)


def test_a_version_a_dj_would_play_stays_without_another_build():
    chosen, record, asked = _run(_version("a"), {"a": _says(True, (3, "dull", 2))})
    assert (chosen["label"], record["outcome"], asked) == ("a", "kept", [])


def test_a_refused_version_gives_way_to_one_that_would_be_played():
    chosen, record, asked = _run(_version("a"), {"a": _says(False, (5, "cut_phrase", 5)), "b": _says(True)}, [_version("b")])
    assert (chosen["label"], record["outcome"], asked) == ("b", "replaced", ["try_next_window"])
    assert "cut_phrase" in record["reason"] and record["steps"][0]["advice"]
    assert set(record["steps"][0]["advice"]) <= {e.id for e in knowledge.pool()}
    json.dumps(record)


def test_a_tie_keeps_what_the_code_prefers():
    no = _says(False, (5, "cut_phrase", 4))
    chosen, record, asked = _run(_version("a"), {"a": no, "b": no, "c": no}, [_version(x) for x in "bcd"])
    assert (chosen["label"], record["outcome"], len(asked)) == ("a", "undecided", decide.MAX_VERSIONS)


def test_a_version_that_fails_more_checks_is_never_heard_or_chosen():
    chosen, record, _ = _run(_version("a"), {"a": _says(False, (5, "cut_phrase", 4))}, [_version("b", (3, 1, 0.5))])
    assert chosen["label"] == "a" and record["steps"][1]["plays"] is None


@pytest.mark.parametrize("opinions, outcome", [({"a": None}, "not_heard"),
                                               ({"a": _says(False, (5, "dull", 4)), "b": None}, "undecided")])
def test_an_ear_that_does_not_answer_changes_nothing(opinions, outcome):
    chosen, record, _ = _run(_version("a"), opinions, [_version("b")])
    assert (chosen["label"], record["outcome"]) == ("a", outcome) and "no credit" in record["reason"]


def test_the_worst_problem_picks_the_action_and_another_passage_comes_last():
    assert decide.actions(_says(False, (2, "too_empty", 3), (4, "voice_leak", 5), (6, "harsh", 1))) == [
        "clean_vocal", "add_beat", "try_next_window"]
    assert decide.actions(_says(False)) == ["try_next_window"]


def test_an_answer_that_shows_no_listening_is_refused():
    def data(**answer):
        return {"choices": [{"message": {"content": "```json\n" + json.dumps(answer) + "\n```"}}]}
    assert decide.read_answer(data(bars=["1: drums"], problems=[], play_it=True))["play_it"]
    for bad in ({"bars": [], "problems": [], "play_it": True}, {"bars": ["1"], "problems": [], "play_it": "yes"},
                {"bars": ["1"], "play_it": False}):
        with pytest.raises(ValueError):
            decide.read_answer(data(**bad))


def test_an_unusable_problem_is_dropped_and_an_unknown_kind_is_left_blank():
    said = decide.opinion({"play_it": False, "bars": ["1"], "problems": [
        {"what": "no bar"}, "words", {"bar": 2, "severity": 9, "kind": "made up", "what": "x"}]})
    assert [(p.bar, p.severity, p.kind) for p in said.problems] == [(2, 5, "")]


def test_the_question_names_only_kinds_the_pool_knows():
    assert set(decide.KINDS) <= set(knowledge.SYMPTOMS)
    assert "8-bar intro at 100 BPM (each bar 2.40 s" in decide.question(100, 8)
