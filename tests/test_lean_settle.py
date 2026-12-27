"""A song settled without the owner (DJAI-536): the chosen version against the runner-up, blind and in both orders, within
12 requests a song for DJ and reviewer together. Synthetic audio; fake ears and a fake client."""
# ruff: noqa: F811  (fixtures taken from the build tests)
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

from test_lean_groove_build import _run, song, stubs  # noqa: E402,F401
from test_lean_owner_gate import real_ear  # noqa: E402,F401
from test_lean_reviewer import BARS, RATE, _fault, _heard, _tone  # noqa: E402

from djai.lean import cli, decide, ear_audit, groove_build, reviewer, song_budget  # noqa: E402

A, B, C = _tone(220), _tone(330), _tone(440)


class Ear:
    """Judges by pitch: ``better`` ranks the recordings it prefers, ``faults`` and ``no`` are what it says of a pitch."""

    def __init__(self, better=(), faults=None, no=()):
        self.better, self.faults, self.no, self.sent, self.prompts = list(better), faults or {}, set(no), [], []

    def __call__(self, wav, prompt, read):
        self.sent.append(wav)
        self.prompts.append(prompt)
        pitches = [min((220, 330, 440), key=lambda f: abs(f - heard)) for heard in _heard(wav)]
        ranked = [f for f in self.better if f in pitches]
        faults = [_fault(**{"recording": n, **f}) for n, p in enumerate(pitches, 1) for f in self.faults.get(p, ())]
        return {"bars": ["1: drums"], "faults": faults, "better": 1 + pitches.index(ranked[0]) if ranked else 0,
                "paid": {str(n): "no" if p in self.no else "yes" for n, p in enumerate(pitches, 1)}}, 1


def _checks(failing=()):
    return lambda audio: {"failed": ["clicks"] if any(audio is f for f in failing) else [], "worst": 0.0}


def _settle(ear, *, runner=B, third=C, failing=(), **kw):
    asked = []

    def another():
        asked.append(1)
        return None if third is None else reviewer.Version(third, None, "third")

    out = reviewer.settle(reviewer.Version(A, None, "first"), None if runner is None else reviewer.Version(runner, None, "runner"),
                          another, ear, _checks(failing),
                          lambda v: reviewer.Case(v.audio, RATE, {"bpm": 120.0, "intro bars": 4}, BARS), **kw)
    json.dumps({**out, "version": out["version"].label})
    out["asked"] = len(asked)
    return out


def test_agreement_takes_two_requests_both_orders():
    ear = Ear(better=[220])
    out = _settle(ear)
    assert (out["end"], out["version"].label, len(ear.sent), out["asked"]) == ("ok", "first", 2, 0)
    assert _heard(ear.sent[0]) == pytest.approx(_heard(ear.sent[1])[::-1], abs=1.0)
    assert "paid event" in ear.prompts[0] and "runner" not in ear.prompts[0].lower()
    assert ear.prompts[0] == ear.prompts[1]                   # nothing in the words tells the two orders apart
    assert _settle(Ear())["end"] == "ok"                     # neither preferred: no dispute


def test_a_preferred_clean_runner_up_is_taken_without_another_request():
    ear = Ear(better=[330])
    out = _settle(ear)
    assert (out["end"], out["version"].label, len(ear.sent), out["asked"]) == ("ok", "runner", 2, 0)


@pytest.mark.parametrize("ear", [Ear(better=[440, 330], faults={330: [{}]}), Ear(faults={220: [{}], 330: [{}]}),
                                 Ear(no={220, 330})])
def test_a_dispute_with_no_clean_runner_up_builds_a_third(ear):
    ear.sent.clear()
    out = _settle(ear)
    assert (out["end"], out["version"].label, len(ear.sent), out["asked"]) == ("ok", "third", 4, 1)


def test_still_disputed_after_two_rounds_is_held_with_both_views():
    out = _settle(Ear(faults={220: [{}], 330: [{}], 440: [{}]}))
    assert (out["end"], len(out["rounds"])) == ("hold", 2)
    assert "first against runner" in out["why"] and "named in both orders" in out["why"]


def test_two_noes_to_the_chosen_one_are_a_dispute_and_noes_to_both_are_counted():
    assert _settle(Ear(no={220}))["version"].label == "runner"
    out = _settle(Ear(no={220, 330, 440}))
    assert out["end"] == "hold" and out["paid"] == {"orders": 4, "no_to_both": 4} and "paid event" in out["why"]


def test_a_fault_or_preference_seen_in_one_order_only_is_a_note():
    ear, calls = Ear(), []

    def once(wav, prompt, read):
        answer, sent = ear(wav, prompt, read)
        calls.append(1)
        if len(calls) == 1:
            answer["faults"] = [_fault(recording=1 + [round(f, -1) for f in _heard(wav)].index(220))]
        return answer, sent

    out = _settle(once)
    assert (out["end"], out["version"].label) == ("ok_with_note", "first") and "one order only" in out["why"]


def test_a_claim_the_numbers_contradict_disputes_nothing():
    out = _settle(Ear(faults={220: [{}]}), measure=lambda case, fault: False)
    assert (out["end"], out["version"].label) == ("ok", "first")


@pytest.mark.parametrize("kw, end, asked", [
    (dict(runner=None), "ok", 1),                                # the DJ is asked once for another place
    (dict(failing=(B,)), "ok", 1),
    (dict(runner=None, third=None), "hold", 1),
    (dict(failing=(A, B, C)), "hold", 1)])
def test_one_passing_version_asks_once_then_holds(kw, end, asked):
    out = _settle(Ear(), **kw)
    assert (out["end"], out["asked"]) == (end, asked)
    if end == "hold":
        assert "nothing to compare" in out["why"] or "failed checks" in out["why"]


def test_a_song_that_was_not_heard_is_held():
    def deaf(*a):
        raise reviewer.NotHeard("no credit", 1)

    def silent_on_paid(wav, prompt, read):
        return {"bars": ["1"], "faults": [], "better": 0}, 1

    for ear in (deaf, silent_on_paid):
        out = _settle(ear)
        assert out["end"] == "hold" and out["why"].startswith("unsettled: not reviewed") and out["heard"] is False


def test_a_settled_hold_reaches_the_delivery_and_a_report_does_not():
    assert reviewer.delivery({"review": {"end": "hold", "why": "w", "blocks": True}}, "ok", None) == ("hold", "review: w")
    assert reviewer.delivery({"review": {"end": "hold", "why": "w"}}, "ok", None)[0] == "ok_with_note"


def test_the_budget_counts_requests_tokens_and_money_and_stops(monkeypatch):
    monkeypatch.setattr(ear_audit, "ask_gemini", lambda *a, **k: ({}, {"attempts": 1, "prompt_tokens": 1000, "total_tokens": 3000}))
    budget = song_budget.SongBudget(limit=3)
    for _ in range(2):
        budget.ask("dj", ear_audit.MODEL, None, "q", dict, reserve=1)
    with pytest.raises(ear_audit.EarUnavailable, match="budget"):
        budget.ask("dj", ear_audit.MODEL, None, "q", dict, reserve=1)
    budget.ask("reviewer", ear_audit.MODEL, None, "q", dict)
    account = budget.account()
    assert (account["requests"], account["by_role"], account["tokens"]) == (3, {"dj": 2, "reviewer": 1}, 9000)
    assert account["cost_usd"] == pytest.approx(3 * (1000 * 3.0 + 2000 * 15.0) / 1e6) and account["refused"] == ["dj"]


def test_a_spent_budget_holds_the_song():
    out = _settle(reviewer._metered(Ear(), song_budget.SongBudget(limit=1)))
    assert (out["end"], out["why"]) == ("hold", "budget")


# --------------------------------------------------------------------------- the whole build, with a fake client
class _Client:
    def __init__(self):
        self.bodies = []

    def __call__(self, url, json=None, **kw):
        self.bodies.append(json)
        text = json["messages"][0]["content"][0]["text"]
        if "Two recordings follow" in text:
            answer = {"recording_1": "a", "recording_2": "b", "better": "same"}
        else:
            answer = {"ids": [], "bars": ["1: drums"], "faults": [], "better": 0, "paid": {"1": "yes", "2": "yes"},
                      "play_it": False, "problems": [{"bar": 1, "what": "dull", "severity": 5}], "findings": [], "heard": "x"}
        body = {"choices": [{"message": {"content": __import__("json").dumps(answer)}}],
                "usage": {"prompt_tokens": 100, "total_tokens": 500}}
        return type("Reply", (), {"status_code": 200, "json": lambda self: body, "headers": {}})()


@pytest.fixture
def client(monkeypatch):
    fake = _Client()
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "1")
    monkeypatch.setenv(ear_audit.KEY_ENV, "not-a-key")
    monkeypatch.setattr(ear_audit.requests, "post", fake)
    return fake


def test_dj_and_reviewer_share_twelve_requests_and_the_verify_step_adds_none(client, real_ear, song, tmp_path):
    rep = _run(song, tmp_path, decide=True, review=True, owner_heard=True, hear_rebuilds=True)
    account = rep["listening_budget"]
    assert 0 < account["requests"] == len(client.bodies) <= song_budget.LIMIT
    assert account["by_role"]["dj"] <= song_budget.LIMIT - song_budget.REVIEWER_RESERVE
    assert account["tokens"] == 500 * len(client.bodies) and account["cost_usd"] > 0
    assert rep["listening_total"]["verify_calls"] == 0 and rep["decided_by"] == "agent"
    assert "nobody has heard" not in (rep["reason"] or "") or not rep["review"]["heard"]
    line = groove_build.format_build(rep)
    assert ("chosen by the agent" in line or "HELD: " in line) and f"{account['requests']} of 12 requests" in line
    assert "accepted by the owner" not in json.dumps(rep, default=str) + line


def test_a_customer_or_report_build_is_not_settled(client, real_ear, song, tmp_path):
    rep = _run(song, tmp_path, decide=True, review=True, owner_heard=False, hear_rebuilds=False)
    assert client.bodies == [] or all(len(b["messages"][0]["content"]) == 1 for b in client.bodies)
    assert "decided_by" not in rep and not rep["review"].get("blocks")


@pytest.mark.parametrize("by", ["agent", None])
def test_the_line_of_a_build_never_says_the_owner_accepted_it(by):
    rep = {"song": "s", "status": "ok", "deliver": "ok", "decided_by": by, "output": {"name": "n"}, "bpm": 120,
           "intro_bars": 8, "source": "loop", "reason": None}
    line = groove_build.format_build(rep)
    assert "accepted" not in line and ("chosen by the agent" in line) is bool(by)
    held = groove_build.format_build({**rep, "decided_by": "agent", "deliver": "hold", "deliver_reason": "budget"})
    assert "HELD: budget" in held


@pytest.mark.parametrize("deliver, status", [("hold", cli.NEEDS_ATTENTION), ("ok", None)])
def test_an_intros_build_exits_2_when_a_song_is_held(monkeypatch, tmp_path, deliver, status):
    for name in ("REVIEW", "DECIDE", "OWNER_HEARD", "HEAR_REBUILDS"):
        monkeypatch.setattr(cli, name, False)
    monkeypatch.setattr(groove_build, "build_song", lambda *a, **kw: {"deliver": deliver})
    monkeypatch.setattr(groove_build, "format_build", lambda rep: "")
    args = ["intros", "build", "a.mp3", "b.mp3", "--engine", "groove", "--stems", str(tmp_path), "--out", str(tmp_path)]
    if status is None:
        assert cli.main(args) is None
    else:
        with pytest.raises(SystemExit) as stop:
            cli.main(args)
        assert stop.value.code == status


def test_the_deciding_step_hands_over_a_runner_up(stubs, song, tmp_path, monkeypatch):
    said = iter([(False, [{"bar": 2, "severity": 5, "kind": "cut_phrase", "what": "cut"}])])
    monkeypatch.setattr(groove_build, "hear_edit", lambda a: decide.opinion(
        dict(zip(("play_it", "problems"), next(said)), bars=["1: drums"])))
    monkeypatch.setattr(groove_build, "rank_actions", lambda q: (_ for _ in ()).throw(decide.NotHeard("no")))
    monkeypatch.setattr(groove_build, "compare_edits", lambda a, b: decide.Choice("2" if a["label"] == "first" else "1"))
    seen = {}
    real = reviewer.review_intro

    def spy(best, rebuild, rep, **kw):
        seen.update(best=best["label"], runner=rebuild.runner_up and rebuild.runner_up["label"])
        return real(best, rebuild, rep, ask=Ear(), **kw)

    monkeypatch.setattr(reviewer, "review_intro", spy)
    _run(song, tmp_path, decide=True, review=True, owner_heard=True, hear_rebuilds=True)
    assert seen["runner"] == "first" and seen["best"].startswith("decide1") and np.isfinite(len(seen["best"]))
