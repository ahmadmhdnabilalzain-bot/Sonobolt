"""The reviewer (DJAI-527): blind to the DJ, under the measured checks, never alone enough to block. Synthetic audio and
fake ears; no network."""
from __future__ import annotations

import argparse
import io
import json
from dataclasses import asdict, fields
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("librosa")
sf = pytest.importorskip("soundfile")

from djai.lean import cli, decide, dj_mind, ear_audit, groove_build, knowledge, loudness, owner_gate, reviewer  # noqa: E402
from djai.lean.mix import deck as md  # noqa: E402

RATE = 22050
BARS = 4


def _tone(freq: float, gain: float = 0.3, seconds: float = 8.0) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    return (gain * np.sin(2 * np.pi * freq * t)).astype(np.float32)


OLD, NEW, OTHER = _tone(220), _tone(330), _tone(440)


def _case(audio=OLD, **kw) -> reviewer.Case:
    return reviewer.Case(audio, RATE, {"bpm": 120.0, "intro bars": 4}, BARS, **kw)


def _fault(bar=2, severity=4, symptom="loop_obvious", what="the repeat is obvious", **kw) -> dict:
    return {"bar": bar, "severity": severity, "symptom": symptom, "what": what, "entries": [], **kw}


def _heard(wav: bytes) -> list[float]:
    """The main frequency of each recording in what was sent, in order."""
    audio, rate = sf.read(io.BytesIO(wav), dtype="float32")
    quiet = np.abs(audio) < 1e-4
    parts, start = [], 0
    edges = np.flatnonzero(np.diff(quiet.astype(int)))
    for a, b in zip(edges, edges[1:]):
        if quiet[a + 1] and (b - a) > rate:          # the gap between the two
            parts, start = [audio[start:a]], b
    parts.append(audio[start:])
    out = []
    for p in parts:
        spectrum = np.abs(np.fft.rfft(p))
        out.append(float(np.fft.rfftfreq(len(p), 1 / rate)[spectrum.argmax()]))
    return out


class Ear:
    """Names ``faults`` of the old version and prefers the recording whose frequency is ``likes`` (None: neither)."""

    def __init__(self, faults=(), likes=None, per_order=None):
        self.faults, self.likes, self.per_order = list(faults), likes, per_order
        self.sent: list[bytes] = []
        self.prompts: list[str] = []

    def __call__(self, wav, prompt, read):
        self.sent.append(wav)
        self.prompts.append(prompt)
        parts = _heard(wav)
        answer = {"bars": ["1: drums"], "faults": [], "better": 0}
        if len(parts) == 1:
            answer["faults"] = self.faults
        elif self.per_order is not None:
            answer["better"] = self.per_order.pop(0)
        elif self.likes is not None:
            answer["better"] = 1 + int(np.argmin([abs(f - self.likes) for f in parts]))
        return answer, 1


def _checks(failed_for=()):
    """``failed_for``: ``(audio, names, worst)`` rows; every other version passes."""
    def run(audio):
        for known, names, worst in failed_for:
            if audio is known:
                return {"failed": list(names), "worst": worst}
        return {"failed": [], "worst": 0.0}
    return run


def _rebuilds(*versions):
    left = [reviewer.Version(v, None, f"v{i}") if isinstance(v, np.ndarray) else v for i, v in enumerate(versions, 1)]
    asked = []

    def rebuild(fault):
        asked.append(fault)
        return left.pop(0) if left else "nothing left"

    rebuild.asked = asked
    return rebuild


def _review(ear, rebuild=None, checks=None, **kw):
    kw.setdefault("hear_rebuilds", True)          # the rounds; report only has its own tests below
    out = reviewer.review(kw.pop("case", _case()), rebuild or _rebuilds(NEW, OTHER), ear, checks or _checks(), **kw)
    json.dumps({**out, "version": out["version"].label})
    return out


# --------------------------------------------------------------------------- blind
def test_the_case_has_no_field_for_the_djs_reasons_or_choice():
    assert [f.name for f in fields(reviewer.Case)] == ["audio", "rate", "facts", "bars", "styles", "stage", "against"]


def test_no_word_of_the_djs_reasons_reaches_him_and_they_are_recorded_after_his_first_verdict():
    reasons = {"reason": "XQZREASON the dj picked this window", "chosen": "XQZCHOICE"}
    ear = Ear([_fault()], likes=330)
    out = _review(ear, reasons=reasons)
    assert not any("XQZ" in p for p in ear.prompts)
    assert out["dj_reasons"] == reasons
    silent = _review(Ear(), reasons=None)
    assert "dj_reasons" not in silent


def test_the_brief_carries_what_to_listen_for_and_no_advice_on_what_to_do():
    prompt = reviewer.prompt_for(_case(), ["intro_vocal"])
    entries = reviewer.brief_entries(_case(), ["intro_vocal"])
    assert entries and len(entries) <= reviewer.ENTRY_LIMIT
    assert all(e.listen_for in prompt for e in entries)
    assert not any(e.do in prompt for e in knowledge.pool())
    assert all(f"- {s}: " in prompt for s in reviewer.CLIP_SYMPTOMS) and "set_flat" not in prompt


def test_the_question_does_not_say_which_recording_is_new_and_its_order_follows_from_the_audio():
    pair, swapped = _case(NEW, against=OLD), _case(OLD, against=NEW)
    assert reviewer.prompt_for(pair) == reviewer.prompt_for(swapped)
    for word in ("new version", "previous", "reference", "revised", "rebuilt"):
        assert word not in reviewer.prompt_for(pair).lower()
    positions = {reviewer._position(_case(_tone(200 + 7 * k), against=OLD)) for k in range(30)}
    assert positions == {1, 2}


def test_an_exam_gets_the_brief_without_the_owners_cases():
    case = _case()
    assert not any(e.cases for e in reviewer.brief_entries(case, with_cases=False))
    assert "\nCase: " not in reviewer.prompt_for(case, with_cases=False)


# --------------------------------------------------------------------------- level
def test_level_is_not_judged_by_ear():
    ear = Ear([_fault(what="the intro is much too quiet", symptom="uneven"), _fault(what="it is 4 dB louder", symptom="")])
    out = _review(ear)
    assert out["end"] == "ok" and len(out["level_claims"]) == 2 and not out["rounds"]
    assert "Do not judge loudness or level" in ear.prompts[0]
    assert not any(e.topic == "levels" for e in reviewer.brief_entries(_case(), ["intro_level"]))


def test_the_two_clips_of_a_pair_are_sent_at_one_loudness():
    a, b = reviewer.matched([_tone(330, 0.4), _tone(330, 0.05)], RATE)
    assert loudness._lufs(a, RATE) == pytest.approx(loudness._lufs(b, RATE), abs=0.2)
    wav = reviewer._wav(_case(_tone(220, 0.5), against=_tone(330, 0.05)), 1)
    audio, rate = sf.read(io.BytesIO(wav), dtype="float32")
    n = 8 * rate
    assert loudness._lufs(audio[:n], rate) == pytest.approx(loudness._lufs(audio[-n:], rate), abs=0.3)


def test_each_recording_is_cut_to_40_seconds():
    wav = reviewer._wav(_case(_tone(220, seconds=55.0)), 1)
    audio, rate = sf.read(io.BytesIO(wav))
    assert len(audio) / rate == pytest.approx(reviewer.MAX_CLIP_S, abs=0.01)


# --------------------------------------------------------------------------- what he says
def test_faults_are_checked_and_invented_ids_are_recorded():
    real = knowledge.pool()[0].id
    ear = Ear([_fault(entries=[real, "made.up"]), _fault(bar=99), _fault(bar=None), _fault(severity="bad"),
               _fault(bar=3, severity=9, symptom="no_such")])
    verdict = reviewer.first_verdict(_case(), ear)
    assert [(f.bar, f.severity, f.symptom) for f in verdict.faults] == [(3, 5, ""), (2, 4, "loop_obvious")]
    assert verdict.faults[1].entries == (real,) and verdict.invented == ("made.up",)
    assert _review(Ear([_fault(entries=["made.up"])]))["invented"] == ["made.up"]


def test_of_a_pair_only_the_faults_of_the_recording_under_review_count():
    case = _case(NEW, against=OLD)
    mine = reviewer._position(case)

    def ear(wav, prompt, read):
        return {"bars": ["1: x"], "better": mine, "faults": [_fault(bar=1, recording=mine),
                                                            _fault(bar=2, recording=3 - mine)]}, 1

    verdict = reviewer.first_verdict(case, ear)
    assert [f.bar for f in verdict.faults] == [1] and [f.bar for f in verdict.other_faults] == [2]
    assert verdict.better == "case"


@pytest.mark.parametrize("data", [{"faults": []}, {"bars": [], "faults": []}, {"bars": ["1: x"]}, "nonsense"])
def test_an_answer_without_a_word_on_what_plays_is_not_heard(data):
    with pytest.raises(reviewer.NotHeard):
        reviewer.first_verdict(_case(), lambda *a: (data, 1))


def test_the_real_ask_reads_the_chat_answer():
    text = 'Sure: {"bars":["1: drums"],"faults":[],"better":2}'
    assert reviewer._reader(True)({"choices": [{"message": {"content": text}}]})["better"] == 2
    with pytest.raises(ValueError):
        reviewer._reader(True)({"choices": [{"message": {"content": '{"bars":["1"],"faults":[]}'}}]})


# --------------------------------------------------------------------------- the table of ends
def test_checks_pass_and_nothing_serious_is_ok():
    rebuild = _rebuilds(NEW)
    out = _review(Ear([_fault(severity=2)]), rebuild)
    assert (out["end"], out["version"].label, out["requests"], rebuild.asked) == ("ok", "first", 1, [])


def test_a_new_version_preferred_in_both_orders_is_ok():
    ear = Ear([_fault()], likes=330)
    out = _review(ear)
    assert (out["end"], out["version"].label, out["requests"]) == ("ok", "v1", 3)
    assert out["version"].audio is NEW and out["rounds"][0]["preferred"] is True
    first, second = _heard(ear.sent[1]), _heard(ear.sent[2])
    assert first == pytest.approx(second[::-1], abs=1.0)


@pytest.mark.parametrize("per_order", [[0], [1, 1], [2, 2]])
def test_a_preference_in_one_order_only_changes_nothing(per_order):
    # [1, 1] and [2, 2]: the same slot both times, so at most one of the two orders can be for the new one
    out = _review(Ear([_fault()], per_order=per_order * 2), _rebuilds(NEW))
    assert (out["end"], out["version"].label) == ("ok_with_note", "first")
    assert out["rounds"][0]["preferred"] is False


def test_no_version_doing_better_ends_with_a_note_and_both_views():
    out = _review(Ear([_fault()], likes=None), _rebuilds("the dj keeps it: the verse starts there"))
    assert (out["end"], out["version"].label) == ("ok_with_note", "first")
    assert out["rounds"][0]["answers"][0]["reason"] == "the dj keeps it: the verse starts there"
    assert out["rounds"][0]["faults"][0]["what"] == "the repeat is obvious"


def test_the_version_with_the_better_checks_goes_out_and_a_tie_keeps_the_first():
    better = _review(Ear([_fault()]), _rebuilds(NEW), _checks([(OLD, ["grid_drift"], 3)]))
    assert (better["end"], better["version"].label) == ("ok_with_note", "v1")
    assert _review(Ear([_fault()]), _rebuilds(NEW))["version"].label == "first"


def test_a_version_that_fails_more_checks_is_not_sent():
    ear = Ear([_fault()], likes=330)
    out = _review(ear, _rebuilds(NEW), _checks([(NEW, ["clicks"], 2)]))
    assert (out["end"], out["version"].label, len(ear.sent)) == ("ok_with_note", "first", 1)


@pytest.mark.parametrize("ear", [Ear(), Ear([_fault()], likes=330), Ear([_fault()])])
def test_a_failed_hard_check_ends_in_hold_whatever_he_says(ear):
    failed = [(OLD, ["clicks"], 2), (NEW, ["clicks"], 2), (OTHER, ["clicks"], 2)]
    assert _review(ear, checks=_checks(failed))["end"] == "hold"


def test_checks_that_cannot_run_are_not_a_pass():
    def broken(audio):
        raise OSError("no")

    assert _review(Ear(), checks=broken)["end"] == "hold"


@pytest.mark.parametrize("ear", [Ear([_fault(severity=5)]), Ear([_fault(severity=5)] * 5, likes=220)])
def test_a_lone_opinion_never_ends_in_hold(ear):
    assert _review(ear)["end"] == "ok_with_note"


def test_at_most_two_rounds_and_six_requests():
    ear = Ear([_fault(bar=1), _fault(bar=2), _fault(bar=3)], likes=220)
    rebuild = _rebuilds(NEW, OTHER, _tone(550))
    out = _review(ear, rebuild)
    assert len(out["rounds"]) == reviewer.ROUNDS == 2 and len(rebuild.asked) == 2
    assert out["requests"] == len(ear.sent) <= reviewer.MAX_REQUESTS


def test_no_comparison_starts_without_room_for_both_orders():
    ear = Ear([_fault()], likes=330)
    out = _review(ear, limit=2)
    assert (len(ear.sent), out["version"].label, out["end"]) == (1, "first", "ok_with_note")
    assert "no room" in out["why"]


def test_a_claim_the_numbers_contradict_asks_for_no_rebuild():
    rebuild = _rebuilds(NEW)
    out = _review(Ear([_fault()]), rebuild, measure=lambda case, fault: False)
    assert (out["end"], rebuild.asked, len(out["disputed"])) == ("ok", [], 1)


def test_an_off_beat_claim_on_a_steady_click_is_disputed_by_the_numbers():
    rate, bpm = ear_audit.SAMPLE_RATE, 120.0
    beat = int(rate * 60 / bpm)
    rng = np.random.default_rng(1)
    burst = (rng.standard_normal(600) * np.exp(-np.arange(600) / 120)).astype(np.float32) * 0.5
    audio = np.zeros(beat * 32, np.float32)
    for k in range(32):
        audio[k * beat: k * beat + len(burst)] += burst
    case = reviewer.Case(audio, rate, {"bpm": bpm, "intro bars": 4}, 8)
    assert reviewer.intro_claim(case, reviewer.Fault(2, "beats land late", 4, "off_beat")) is False
    assert reviewer.intro_claim(case, reviewer.Fault(2, "dull", 4, "dull")) is None
    assert reviewer.intro_claim(case, reviewer.Fault(6, "late in the song part", 4, "off_beat")) is None


# --------------------------------------------------------------------------- fallbacks
def test_no_permission_to_send_is_not_reviewed_and_nothing_is_sent_or_rebuilt(monkeypatch):
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "0")
    monkeypatch.setattr(ear_audit.requests, "post", lambda *a, **k: pytest.fail("audio left"))
    rebuild = _rebuilds(NEW)
    out = _review(reviewer.ask_model, rebuild)
    assert (out["end"], out["requests"], rebuild.asked) == ("ok_with_note", 0, [])
    assert out["why"].startswith("not reviewed")


def test_production_sends_nothing_without_the_switch(monkeypatch):
    monkeypatch.delenv(ear_audit.SWITCH_ENV, raising=False)
    monkeypatch.setenv(ear_audit.PRODUCTION_ENV, "1")
    with pytest.raises(reviewer.NotHeard, match="production"):
        reviewer.ask_model(b"", "q", dict)


@pytest.mark.parametrize("fail", [reviewer.NotHeard("no credit", 1), ValueError("bad JSON"), RuntimeError("boom")])
def test_no_answer_is_not_reviewed_and_the_checks_decide_alone(fail):
    def ear(*a):
        raise fail

    assert _review(ear)["end"] == "ok_with_note"
    assert _review(ear)["why"].startswith("not reviewed")
    assert _review(ear, checks=_checks([(OLD, ["clicks"], 2)]))["end"] == "hold"


def test_a_new_version_nobody_heard_keeps_the_first():
    ear = Ear([_fault()])

    def once(wav, prompt, read):
        if ear.sent:
            raise reviewer.NotHeard("timed out", 1)
        return ear(wav, prompt, read)

    out = _review(once)
    assert (out["end"], out["version"].label, out["requests"]) == ("ok_with_note", "first", 2)
    assert "not heard" in out["why"]


def test_a_failed_rebuild_keeps_the_version_there_was():
    def rebuild(fault):
        raise RuntimeError("no window")

    out = _review(Ear([_fault()]), rebuild)
    assert (out["end"], out["version"].label) == ("ok_with_note", "first")
    assert "no window" in out["rounds"][0]["answers"][0]["reason"]


def test_the_model_is_a_setting(monkeypatch):
    monkeypatch.delenv(reviewer.MODEL_ENV, raising=False)
    assert reviewer.model() == ear_audit.MODEL == "gemini-4-neon"
    monkeypatch.setenv(reviewer.MODEL_ENV, "gemini-4-helium")
    seen = []
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "1")
    monkeypatch.setattr(ear_audit, "ask_gemini",
                        lambda model, *a, **k: seen.append((model, k["tries"])) or ({}, {"attempts": 1}))
    assert reviewer.ask_model(b"", "q", dict) == ({}, 1) and seen == [("gemini-4-helium", 1)]


# --------------------------------------------------------------------------- the build
def _attempt(label: str, freq: float, score=(0, 0, 0.0), checks=()):
    mono = _tone(freq, seconds=20.0)
    edit = SimpleNamespace(audio=np.stack([mono, mono], axis=1), bpm=120.0, beat0=0, intro_bars=4, rate=RATE, report={})
    return {"label": label, "edit": edit, "score": score, "checks": list(checks)}


class _Rebuilder:
    def __init__(self, *made):
        self.song = SimpleNamespace(report={"genre": "House", "language": "ar"})
        self.made, self.actions = list(made), []

    def plan(self, action, current):
        self.actions.append(action)
        return "planned" if self.made else None

    def build(self, label, planned, current):
        return {**self.made.pop(0), "label": label}


def test_the_build_gets_the_preferred_attempt_and_a_record():
    best, rebuild, rep = _attempt("first", 220), _Rebuilder(_attempt("b", 330)), {"trace": [], "decision": {"x": "XQZ"}}
    ear = Ear([_fault(symptom="voice_leak")], likes=330)
    chosen = reviewer.review_intro(best, rebuild, rep, ask=ear, hear_rebuilds=True)
    assert chosen["label"] == "review1_clean_vocal" == rep["review"]["version"]
    assert rebuild.actions == ["clean_vocal"] and rep["review"]["end"] == "ok"
    assert rep["review"]["dj_reasons"] == {"x": "XQZ"} and not any("XQZ" in p for p in ear.prompts)
    assert "vocals: Arabic" in ear.prompts[0] and "8 bars" in ear.prompts[0]
    assert rep["trace"][-1]["stage"] == "review"
    json.dumps(rep, default=str)


def test_the_build_keeps_its_attempt_when_the_reviewer_breaks():
    best, rep = _attempt("first", 220), {"trace": []}
    assert reviewer.review_intro(best, SimpleNamespace(song=None), rep, ask=Ear()) is best
    assert rep["review"]["why"].startswith("not reviewed")


def test_a_review_can_add_a_note_and_never_a_hold():
    noted = {"review": {"end": "hold", "why": "w"}}
    assert reviewer.delivery(noted, "ok", None) == ("ok_with_note", "review: w")
    assert reviewer.delivery({"review": {"end": "ok"}}, "ok", None) == ("ok", None)
    assert reviewer.delivery(noted, "hold", "grid") == ("hold", "grid")


@pytest.mark.parametrize("on", [False, True])
def test_the_build_calls_the_reviewer_only_when_asked(monkeypatch, tmp_path, on):
    seen = {}
    monkeypatch.setattr(groove_build, "_build", lambda *a: seen.update(args=a))
    rep = groove_build.build_song(tmp_path / "s.wav", tmp_path, tmp_path, **({"review": True} if on else {}))
    assert seen["args"][-1] is on and ("deliver" in rep) is on


def test_the_review_flag_is_off_by_default_and_for_groove_builds_only(monkeypatch, tmp_path, capsys):
    built = []
    monkeypatch.setattr(cli, "REVIEW", False)            # ``main`` sets the module's switches: put them back afterwards
    monkeypatch.setattr(cli, "DECIDE", False)
    monkeypatch.setattr(groove_build, "build_song", lambda *a, **kw: built.append(kw) or {})
    monkeypatch.setattr(groove_build, "format_build", lambda rep: "")
    args = ["intros", "build", "a.mp3", "--engine", "groove", "--stems", str(tmp_path), "--out", str(tmp_path)]
    monkeypatch.setattr(cli, "REFERENCES", None)
    monkeypatch.setattr(cli, "OWNER_HEARD", False)
    monkeypatch.setattr(cli, "HEAR_REBUILDS", False)
    cli.main(args)
    with pytest.raises(SystemExit):
        cli.main([*args, "--review"])
    assert "owner-heard" in capsys.readouterr().err and len(built) == 1
    cli.main([*args, "--review", "--owner-heard"])
    assert "review" not in built[0] and built[1]["review"] == {"references": None} and built[1]["owner_heard"] is True
    assert "decide" not in built[1]
    cli.main(args)
    assert cli.REVIEW is False
    with pytest.raises(SystemExit):
        cli.main(["mix", "a.mp3", "b.mp3", "--work", str(tmp_path), "--out", str(tmp_path), "--review", "--owner-heard"])
    assert "--review" in capsys.readouterr().err


def test_the_decide_step_still_offers_the_actions_the_reviewer_uses():
    assert set(decide.ACTIONS.values()) | {decide.OTHER_PASSAGE} <= set(decide.DOES)


# --------------------------------------------------------------------------- the joins
def _find(code, severity=0.9, seam=0):
    return {"code": code, "severity": severity, "confidence": 1.0, "time_s": 10.0, "where": {"seam": seam}}


def _deck(name, bpm=120.0):
    return SimpleNamespace(name=name, bpm=bpm, info={})


def _mix(n=2, spent=0, mixer="regular"):
    """``n`` joins as ``dj_mind.think`` leaves them: decks, shapes, account."""
    decks = [_deck(f"d{i}") for i in range(n + 1)]
    rows = [{"chosen": "regular", "facts": {"gap_pct": 1.0, "entry_db": 0.5}} for _ in range(n)]
    notes = [{"choice": "regular", "why": "XQZDJ", "mixer_plays": {"technique": mixer, "bars": 8}} for _ in range(n)]
    return decks, [md.REGULAR] * n, {"joins": rows, "dj_mind": {"requests": spent, "joins": notes}}


class _Joins:
    """A renderer: the regular version of join ``k`` sounds at its own pitch, any other version higher."""

    def __init__(self, ratings=(5.0, 5.0), findings=()):
        self.ratings, self.findings, self.asked, self.made = ratings, findings, [], {}

    def __call__(self, a, b, shape, *, rate, overlap):
        k = int(a.name[1])
        self.asked.append((k, shape))
        first = shape == md.REGULAR
        audio = _tone((200 if first else 600) + 50 * k)
        return reviewer.Join(audio, tuple(self.findings) if first else (), self.ratings[k])


def _joins(mix, render, ear):
    decks, shapes, acct = mix
    before = json.dumps(acct)
    shapes, out = reviewer.review_joins(decks, shapes, acct, ask=ear, rate=RATE, render=render, hear_rebuilds=True)
    assert json.dumps(acct) == before                       # the caller's account is not changed in place
    json.dumps(out)
    return shapes, out


def test_the_worst_rated_join_is_heard_first_and_the_djs_reasons_stay_back():
    ear = Ear()
    _, acct = _joins(_mix(), _Joins(ratings=(8.0, 3.0)), ear)
    assert [e["join"] for e in acct["reviewer"]["joins"]] == [1, 0]
    assert acct["reviewer"]["requests"] == 2 and not any("XQZ" in p or "regular_whoosh" in p for p in ear.prompts)
    assert "a transition between songs" in ear.prompts[0]
    assert acct["reviewer"]["joins"][0]["dj_reasons"]["why"] == "XQZDJ"


def test_a_preferred_version_of_a_join_takes_its_place_in_shapes_and_rows():
    ear = Ear([_fault(symptom="effect_too_loud", what="the riser covers the voice")], likes=600)
    shapes, acct = _joins(_mix(n=1), _Joins(ratings=(5.0,)), ear)
    assert shapes[0] == dj_mind.REGULAR_VERSIONS["regular_whoosh"]
    row = acct["joins"][0]
    assert (row["chosen"], row["variant"], row["rule"]) == ("regular", "regular_whoosh", "reviewer")
    assert acct["reviewer"]["joins"][0]["end"] == "ok"


def test_only_details_of_the_regular_transition_are_offered_and_none_where_the_mixer_cuts():
    decks, shapes, acct = _mix(n=1)
    args = (decks[0], decks[1], acct["joins"][0], acct["dj_mind"]["joins"][0], md.REGULAR, [])
    assert [n for n, _ in reviewer.join_candidates(*args)] == ["regular_whoosh", "regular_quiet_riser"]
    cut = _mix(n=1, mixer="tempo_cut")
    render = _Joins(ratings=(5.0,))
    shapes, acct = _joins(cut, render, Ear([_fault()], likes=600))
    assert shapes == [md.REGULAR] and len(render.asked) == 1
    assert "no other version" in acct["reviewer"]["joins"][0]["rounds"][0]["answers"][0]["reason"]


@pytest.mark.parametrize("spent, heard", [(30, 0), (29, 1)])
def test_the_joins_get_what_the_dj_left_of_the_mix_budget(spent, heard):
    ear = Ear([_fault()], likes=600)
    shapes, acct = _joins(_mix(spent=spent), _Joins(), ear)
    assert len(ear.sent) == acct["reviewer"]["requests"] == heard
    assert shapes == [md.REGULAR] * 2
    assert sum("budget" in e["why"] for e in acct["reviewer"]["joins"]) >= 1


def test_a_blocking_finding_holds_the_join_and_advice_alone_does_not():
    failing = _Joins(ratings=(5.0,), findings=[_find("double_bass")])
    shapes, acct = _joins(_mix(n=1, mixer="tempo_cut"), failing, Ear())
    assert acct["reviewer"]["joins"][0]["end"] == "hold"
    weak = _Joins(ratings=(5.0,), findings=[_find("transition_weak", 0.2)])
    assert _joins(_mix(n=1), weak, Ear())[1]["reviewer"]["joins"][0]["end"] == "ok"


def test_the_critics_dispute_a_claim_on_a_join_only_where_they_measure_and_ran():
    fault = reviewer.Fault(3, "two basses", 4, "bass_clash")
    audio = _tone(200)
    assert reviewer.join_claim(reviewer.Join(audio), fault) is False
    assert reviewer.join_claim(reviewer.Join(audio, (_find("double_bass"),)), fault) is True
    assert reviewer.join_claim(reviewer.Join(audio, failed_critics=("clash",)), fault) is None
    assert reviewer.join_claim(reviewer.Join(audio), reviewer.Fault(3, "dull", 4, "dull")) is None


def test_no_permission_to_send_renders_no_join(monkeypatch):
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "0")
    render = _Joins()
    shapes, acct = _joins(_mix(), render, reviewer.ask_model)
    assert render.asked == [] and shapes == [md.REGULAR] * 2 and acct["reviewer"]["why"].startswith("not reviewed")


def test_a_join_that_cannot_be_rendered_costs_no_other():
    good = _Joins()

    def render(a, b, shape, **kw):
        if a.name == "d0":
            raise RuntimeError("no stems")
        return good(a, b, shape, **kw)

    _, acct = _joins(_mix(), render, Ear())
    assert [(e["join"], e["requests"]) for e in acct["reviewer"]["joins"]] == [(0, 0), (1, 1)]
    assert reviewer.review_joins([], [], {}, ask=Ear())[1]["reviewer"]["why"].startswith("not reviewed")


def test_a_real_join_renders_and_is_checked_by_the_ears():
    from test_lean_dj_mind import _groove_pair

    a, b = _groove_pair(44100)
    join = reviewer.render_join(a, b, md.REGULAR)
    np.testing.assert_array_equal(join.audio, dj_mind.join_clip(a, b, md.REGULAR, rate=44100))
    assert join.rating is not None and all(f.get("where", {}).get("seam", 0) == 0 for f in join.findings)
    assert set(reviewer.join_checks(join)) == {"failed", "worst"}


@pytest.mark.parametrize("review_on", [False, True])
def test_the_mix_command_reviews_the_joins_after_the_dj_only_when_asked(monkeypatch, review_on):
    calls = []
    monkeypatch.setattr(dj_mind, "think", lambda decks, **kw: calls.append("think") or (decks, ["s"], {"joins": []}))
    monkeypatch.setattr(reviewer, "review_joins",
                        lambda decks, shapes, acct, **kw: calls.append(("review", kw["regular_only"])) or (shapes, acct))
    args = argparse.Namespace(style="groove", dj=True, review=review_on, songs=[], overlap=8)
    cli._choose_joins(args, [_deck("a"), _deck("b")], None)
    assert calls == ["think", ("review", True)] if review_on else calls == ["think"]


def test_with_every_technique_open_the_candidates_are_the_djs():
    from test_lean_dj_mind import facts

    a, b = _deck("a"), _deck("b")
    a.beats_per_bar, a.scratch_word, b.scratch_word = 4, None, None
    row = {"chosen": "long_blend", "facts": asdict(facts())}
    found = reviewer.join_candidates(a, b, row, {}, md.REGULAR, [], regular_only=False)
    names = [n for n, _ in found]
    assert "regular" not in names and len(names) > 1 and not set(names) & set(dj_mind.EXTRAS)
    assert all(s != md.REGULAR for _, s in found)


def test_a_fault_a_fix_did_not_cure_is_tried_once_more_in_the_second_round():
    ear = Ear([_fault()], likes=440)                     # the first fix (110) does not win, the second (440) does
    out = _review(ear, _rebuilds(_tone(110), OTHER))
    assert (out["end"], out["version"].label, len(out["rounds"])) == ("ok", "v2", 2)
    assert out["requests"] <= reviewer.MAX_REQUESTS


# --------------------------------------------------------------------------- the owner first (DJAI-476)
def test_without_the_owners_word_nothing_is_sent_or_rendered(monkeypatch):
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "1")
    monkeypatch.setattr(ear_audit.requests, "post", lambda *a, **k: pytest.fail("audio left"))
    best, rep = _attempt("first", 220), {"trace": []}
    assert reviewer.review_intro(best, _Rebuilder(), rep) is best
    assert owner_gate.WAITING in rep["review"]["why"] and rep["review"]["requests"] == 0
    render = _Joins()
    decks, shapes, acct = _mix()
    out = reviewer.review_joins(decks, shapes, acct, render=render)[1]["reviewer"]
    assert render.asked == [] and owner_gate.WAITING in out["why"]


# --------------------------------------------------------------------------- accepted references
def _references(folder, rows):
    lines = ["file,bpm,stage,intro_bars,style"]
    for name, freq, bpm, stage, style in rows:
        sf.write(folder / name, _tone(freq, seconds=20.0), RATE)
        lines.append(f"{name},{bpm},{stage},4,{style}")
    (folder / reviewer.REFERENCE_LIST).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return folder


def _freq(found) -> float:
    mono, rate = found
    return float(np.fft.rfftfreq(len(mono), 1 / rate)[np.abs(np.fft.rfft(mono)).argmax()])


def test_the_reference_is_of_the_same_tempo_class_and_style_when_there_is_one(tmp_path):
    folder = _references(tmp_path, [("fast.wav", 500, 160, "intro", "house"), ("near.wav", 600, 122, "intro", "pop"),
                                    ("kind.wav", 700, 126, "intro", "house"), ("join.wav", 800, 120, "mix", "house")])
    pick = lambda stage="intro", styles=("house",), **kw: _freq(reviewer.pick_reference(folder, stage, 120.0, styles, **kw))
    assert pick() == pytest.approx(700, abs=2)                     # the same class and style
    assert pick(styles=()) == pytest.approx(600, abs=2)            # no style known: the nearest tempo
    assert pick(exclude=[folder / "kind.wav"]) == pytest.approx(600, abs=2)
    assert pick("mix") == pytest.approx(800, abs=2)
    mono, rate = reviewer.pick_reference(folder, "intro", 120.0)
    assert len(mono) / rate == pytest.approx((4 + decide.SONG_BARS) * 240.0 / 122, abs=0.05)     # near.wav's own bars


def test_a_folder_inside_git_or_without_a_list_is_refused(tmp_path):
    (tmp_path / "r").mkdir()
    folder = _references(tmp_path / "r", [("a.wav", 300, 120, "intro", "")])
    assert reviewer.references_problem(folder) is None
    (tmp_path / ".git").mkdir()
    assert "Git" in reviewer.references_problem(folder)
    assert reviewer.pick_reference(folder, "intro", 120.0) is None
    assert reviewer.pick_reference(None, "intro", 120.0) is None
    assert "references.csv" in reviewer.references_problem("/")


def test_with_a_reference_the_first_verdict_is_a_comparison_and_without_one_it_says_so(tmp_path):
    folder = _references(tmp_path, [("a.wav", 700, 120, "intro", "")])
    for references, recordings, words in ((folder, 2, "compared with an accepted recording"), (None, 1, reviewer.SINGLE_FILE)):
        ear, rep = Ear(), {"trace": []}
        reviewer.review_intro(_attempt("first", 220), _Rebuilder(), rep, ask=ear, references=references)
        assert len(_heard(ear.sent[0])) == recordings
        assert rep["review"]["evidence"] == words
    assert reviewer.SINGLE_FILE in rep["review"]["why"]


def test_a_join_is_compared_with_a_reference_join(tmp_path):
    folder = _references(tmp_path, [("j.wav", 800, 120, "mix", "")])
    ear = Ear()
    decks, shapes, acct = _mix(n=1)
    out = reviewer.review_joins(decks, shapes, acct, ask=ear, rate=RATE, render=_Joins(ratings=(5.0,)), references=folder)[1]
    assert len(_heard(ear.sent[0])) == 2
    assert out["reviewer"]["joins"][0]["evidence"] == "compared with an accepted recording"


# --------------------------------------------------------------------------- report only (DJAI-476)
def test_the_gate():
    assert owner_gate.refusal(False) == owner_gate.refusal(False, new_audio=True, hear_rebuilds=True) == owner_gate.WAITING
    assert owner_gate.refusal(True) is None
    assert owner_gate.refusal(True, new_audio=True) == owner_gate.REPORT_ONLY
    assert owner_gate.refusal(True, new_audio=True, hear_rebuilds=True) is None


def test_report_only_sends_the_heard_build_once_and_nothing_new():
    ear, rebuild, case = Ear([_fault()], likes=330), _rebuilds(NEW), _case()
    out = reviewer.review(case, rebuild, ear, _checks(), propose=lambda f: f"another passage for bar {f.bar}")
    assert ear.sent == [reviewer._wav(case, reviewer._position(case))] and rebuild.asked == []
    assert (out["end"], out["version"].audio is OLD, out["requests"]) == ("ok_with_note", True, 1)
    assert owner_gate.REPORT_ONLY in out["why"] and out["first_verdict"]["faults"]
    assert out["rounds"][0]["answers"][0]["proposed"] == "another passage for bar 2"


@pytest.mark.parametrize("ear, checks, end", [(Ear(), (), "ok"), (Ear([_fault()]), [(OLD, ["clicks"], 2)], "hold")])
def test_report_only_still_ends_by_the_table(ear, checks, end):
    out = reviewer.review(_case(), _rebuilds(NEW), ear, _checks(checks))
    assert out["end"] == end and owner_gate.REPORT_ONLY in out["why"]


def test_a_build_is_report_only_unless_rebuilds_may_be_heard():
    best, rebuild, rep, ear = _attempt("first", 220), _Rebuilder(_attempt("b", 330)), {"trace": []}, Ear([_fault()], likes=330)
    assert reviewer.review_intro(best, rebuild, rep, ask=ear) is best
    assert len(ear.sent) == 1 and len(_heard(ear.sent[0])) == 1 and rebuild.actions == []
    assert owner_gate.REPORT_ONLY in rep["review"]["why"]
    assert rep["review"]["rounds"][0]["answers"][0]["proposed"] == decide.DOES[decide.OTHER_PASSAGE]


def test_a_version_the_deciding_step_put_in_place_is_new_audio():
    ear, rep = Ear(), {"trace": [], "decision": {"outcome": "replaced"}}
    reviewer.review_intro(_attempt("first", 220), _Rebuilder(), rep, ask=ear)
    assert ear.sent == [] and owner_gate.REPORT_ONLY in rep["review"]["why"]
    reviewer.review_intro(_attempt("first", 220), _Rebuilder(), rep, ask=ear, hear_rebuilds=True)
    assert len(ear.sent) == 1


def test_joins_are_report_only_unless_rebuilds_may_be_heard():
    ear, render = Ear([_fault()], likes=600), _Joins(ratings=(5.0,))
    decks, shapes, acct = _mix(n=1)
    shapes, out = reviewer.review_joins(decks, shapes, acct, ask=ear, rate=RATE, render=render)
    assert shapes == [md.REGULAR] and render.asked == [(0, md.REGULAR)] and len(ear.sent) == 1
    entry = out["reviewer"]["joins"][0]
    assert owner_gate.REPORT_ONLY in entry["why"]
    assert entry["rounds"][0]["answers"][0]["proposed"] == "regular_whoosh, regular_quiet_riser"


@pytest.mark.parametrize("flags, expected", [([], None), (["--hear-rebuilds"], True)])
def test_the_hear_rebuilds_flag_reaches_the_build_only_when_given(monkeypatch, tmp_path, flags, expected):
    built = []
    for name in ("REVIEW", "DECIDE", "HEAR_REBUILDS", "OWNER_HEARD"):
        monkeypatch.setattr(cli, name, False)
    monkeypatch.setattr(cli, "REFERENCES", None)
    monkeypatch.setattr(groove_build, "build_song", lambda *a, **kw: built.append(kw) or {})
    monkeypatch.setattr(groove_build, "format_build", lambda rep: "")
    args = ["intros", "build", "a.mp3", "--engine", "groove", "--stems", str(tmp_path), "--out", str(tmp_path), "--review"]
    cli.main([*args, "--owner-heard", *flags])
    assert built[0].get("hear_rebuilds") is expected
    with pytest.raises(SystemExit):
        cli.main([*args, *flags])
