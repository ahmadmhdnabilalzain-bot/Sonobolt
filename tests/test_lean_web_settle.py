"""A mix the check would hold is mended and sent; nothing waits for a person (DJAI-658, 660, 661). The engine, the checker and the DJ are stand-ins."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import settle  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, critic_report, post, sign_in, wait_for  # noqa: E402

BAD = critic_report(3.0, "reject", [("beats", "flam", 140.0, 0.9)])          # 140 s: the second song has just come in
GOOD = critic_report(8.5, "pass")


class Engine(FakeEngine):
    """Takes the plain songs; ``verdict(plain, fade_all, render number)`` is the checker's report of the render."""

    def __init__(self, verdict, clash=lambda plain: [], fails=()):
        super().__init__(critique=lambda out: self.verdict(self.asked[-1][0], self.asked[-1][1], len(self.asked)))
        self.verdict, self.clash, self.fails, self.asked, self.paths = verdict, clash, fails, [], []

    def render(self, songs, work, out, version=None, plain=None, fade_all=False):
        self.asked.append((sorted(plain or {}), fade_all))
        self.paths.append([Path(p) for p in songs])
        if len(self.asked) in self.fails:
            raise RuntimeError("no memory")
        rep = super().render(songs, work, out)
        rep["vocal_clash"] = self.clash(plain or {})
        (out / "mix_report.json").write_text(json.dumps(rep))
        (out / "mix.mp3").write_bytes((out / "mix.mp3").read_bytes() + bytes([len(self.asked)]))
        return rep


def _send(tmp_path, engine, monkeypatch, *, ask=None, spent=lambda: 0.0, version=None, **kw):
    monkeypatch.setattr(settle, "dj_door", lambda: (ask, spent))
    app = create_app(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, **{"settle": True, **kw}), engine)
    client = TestClient(app)
    sign_in(client)
    with client:
        jid = post(client, THREE, **({"version": version} if version else {})).json()["id"]
        public = wait_for(client, jid, lambda j: j["status"] in ("done", "failed", "review"))
        manager = app.state.manager if hasattr(app.state, "manager") else app.state.jobs
        job = json.loads((manager.job_dir(jid) / "job.json").read_text())
        mix = manager.job_dir(jid) / "out" / "mix.mp3"
        return public, job, mix.read_bytes()[-1] if mix.is_file() else None


def test_off_by_default_and_then_held_as_before(tmp_path, monkeypatch):
    assert not Settings(data_dir=tmp_path).settle
    public, job, _ = _send(tmp_path, eng := Engine(lambda *a: BAD), monkeypatch, settle=False)
    assert public["status"] == "review" and job["review"]["held"] and "settled" not in job["review"] and len(eng.asked) == 1


def test_a_good_mix_is_not_touched(tmp_path, monkeypatch):
    public, job, _ = _send(tmp_path, eng := Engine(lambda *a: GOOD), monkeypatch)
    assert public["status"] == "done" and len(eng.asked) == 1 and "settled" not in job["review"]


def test_without_a_dj_the_named_song_plays_plainly_first(tmp_path, monkeypatch):
    public, job, last = _send(tmp_path, eng := Engine(lambda plain, *a: GOOD if plain else BAD), monkeypatch)
    [step] = job["review"]["settled"]["rounds"]
    assert public["status"] == "done" and eng.asked == [([], False), (["02"], False)] and last == 2
    assert (step["by"], step["plain"], step["outcome"]) == ("rule", ["02"], "better") and step["reasons"][0]["songs"] == ["02"]
    assert not job["review"]["held"] and job["review"]["settled"]["open"] == [] and [p["id"] for p in job["result"]["played_plain"]] == ["02"]


def test_nothing_helps_and_the_customer_still_gets_a_mix(tmp_path, monkeypatch):
    public, job, _ = _send(tmp_path, eng := Engine(lambda *a: BAD), monkeypatch)
    done = job["review"]["settled"]
    assert public["status"] == "done" and eng.asked[-1] == (["01", "02", "03"], True) and len(eng.asked) <= 1 + settle.ROUNDS
    assert done["open"] and "held" not in public.get("message", "") and public["quality"]["status"] == "checked"


def test_a_worse_render_never_replaces_the_one_before(tmp_path, monkeypatch):
    worse = critic_report(1.0, "reject", [("beats", "flam", 140.0, 0.9)])
    public, job, last = _send(tmp_path, eng := Engine(lambda plain, *a: worse if plain else BAD), monkeypatch)
    assert public["status"] == "done" and last == 1 and len(eng.asked) > 1 and job["review"]["score"] == 3.0
    assert job["result"]["played_plain"] == [] and job["review"]["settled"]["delivered_round"] == 0 and not any(s.get("plain") for s in job["songs"])


def test_a_render_that_crashes_costs_nothing(tmp_path, monkeypatch):
    public, job, last = _send(tmp_path, Engine(lambda *a: BAD, fails=range(2, 20)), monkeypatch)
    assert public["status"] == "done" and last == 1 and "failed (RuntimeError)" in job["review"]["settled"]["rounds"][0]["outcome"]


def test_the_dj_decides_and_may_send_what_only_the_checker_dislikes(tmp_path, monkeypatch):
    asked = []

    def ask(label, rules, question, check):
        asked.append(question)
        return check({"heard": False, "send": True, "plain": [], "all_plain": False, "why": "a small flam nobody hears"})
    public, job, last = _send(tmp_path, eng := Engine(lambda *a: BAD), monkeypatch, ask=ask)
    assert public["status"] == "done" and len(eng.asked) == 1 and last == 1 and job["review"]["settled"]["rounds"][0]["by"] == "DJ"
    assert "song 2: the checker's beats listener: flam" in asked[0] and not any(name.split(".")[0] in asked[0] for name, _ in THREE)


def test_the_dj_names_songs_by_number(tmp_path, monkeypatch):
    def ask(label, rules, question, check):
        return check({"heard": False, "send": False, "plain": [3], "all_plain": False, "why": "the third is the cause"})
    _, job, _ = _send(tmp_path, eng := Engine(lambda plain, *a: GOOD if "03" in plain else BAD), monkeypatch, ask=ask)
    assert eng.asked[-1] == (["03"], False) and job["review"]["settled"]["rounds"][0]["plain"] == ["03"]


@pytest.mark.parametrize("how", ["crash", "out of form", "cap"])
def test_a_dj_who_fails_or_costs_too_much_is_replaced_by_the_rule(tmp_path, monkeypatch, how):
    calls = []

    def ask(label, rules, question, check):
        calls.append(1)
        if how == "crash":
            raise ConnectionError("no line")
        return check({"heard": True})
    public, job, _ = _send(tmp_path, Engine(lambda plain, *a: GOOD if plain else BAD), monkeypatch, ask=ask, spent=lambda: 9.0 if how == "cap" else 0.0)
    step = job["review"]["settled"]["rounds"][0]
    assert public["status"] == "done" and step["by"] == "rule" and bool(calls) == (how != "cap") and ("no usable answer" in step["why"]) == (how != "cap")
    assert job["review"]["settled"]["usd"] == (9.0 if how == "cap" else 0.0)


def test_two_voices_cannot_be_waved_through(tmp_path, monkeypatch):
    def ask(label, rules, question, check):
        assert "MUST BE MENDED" in question
        return check({"heard": False, "send": True, "plain": [], "all_plain": False, "why": "it is fine"})
    clash = lambda plain: [] if "03" in plain else [{"from": "02", "to": "03", "before_s": 9.0, "after_s": 9.0, "remedy": "none"}]  # noqa: E731
    public, job, _ = _send(tmp_path, eng := Engine(lambda *a: GOOD, clash=clash), monkeypatch, ask=ask)
    assert public["status"] == "done" and eng.asked[-1] == (["03"], False) and job["review"]["settled"]["rounds"][0]["by"] == "rule"


def test_a_note_of_the_checker_that_blocks_nothing_is_no_reason(tmp_path, monkeypatch):
    noted = {**GOOD, "findings": [{"critic": "transition", "code": "study", "time_s": 5.0, "severity": 0.5}]}
    clash = lambda plain: [] if "03" in plain else [{"from": "02", "to": "03", "before_s": 9.0, "after_s": 9.0, "remedy": "none"}]  # noqa: E731
    _, job, _ = _send(tmp_path, eng := Engine(lambda *a: noted, clash=clash), monkeypatch)
    assert eng.asked == [([], False), (["03"], False)] and job["review"]["settled"]["open"] == []


def test_a_check_that_does_not_run_is_run_again_and_holds_nothing(tmp_path, monkeypatch):
    def broken(*a):
        raise RuntimeError("no model")
    public, job, _ = _send(tmp_path, eng := Engine(broken), monkeypatch)
    assert public["status"] == "done" and len(eng.asked) == 1 and public["quality"]["status"] == "not_checked"
    assert job["review"]["settled"]["rounds"][0]["outcome"] == "still not checked"


def test_no_time_left_sends_what_there_is(tmp_path, monkeypatch):
    monkeypatch.setattr(settle, "SHARE_OF_AGE", 0.0)
    public, job, _ = _send(tmp_path, eng := Engine(lambda *a: BAD), monkeypatch)
    assert public["status"] == "done" and len(eng.asked) == 1 and job["review"]["settled"]["rounds"][0]["outcome"] == "not begun"


# --------------------------------------------------------------------------- a clean order
KINDS = {"01": "as it is", "02": "in places without its voice", "03": "without its voice"}


class Clean(Engine):
    def __init__(self, *a, missing=(), no_parts=(), **kw):
        super().__init__(*a, **kw)
        self.missing, self.no_parts, self.tries = missing, no_parts, []

    def separate(self, source, track_dir, duration_s, *, log, progress):
        sid = Path(track_dir).name
        self.tries.append(sid)
        if sid in self.no_parts and self.tries.count(sid) <= 2:           # a step is tried twice, then the song is given up at first
            raise RuntimeError("the splitter fell over")
        return super().separate(source, track_dir, duration_s, log=log, progress=progress)

    def clean_song(self, song, track_dir, target):
        if Path(track_dir).name in self.missing:
            raise ValueError("a separated part of this song is missing")
        Path(target).write_bytes(Path(song).read_bytes())
        return KINDS[Path(track_dir).name]


def test_a_clean_order_that_is_not_proven_clean_is_made_from_the_parts_and_says_so(tmp_path, monkeypatch):
    public, job, _ = _send(tmp_path, eng := Clean(lambda *a: GOOD), monkeypatch, version="clean")
    assert public["status"] == "done" and job["result"]["clean_status"] == "from_parts" and eng.asked[-1] == (["01", "02", "03"], True)
    assert all(p.parent.name == "clean" for p in eng.paths[-1]) and [s["clean"] for s in job["songs"]] == list(KINDS.values())
    assert "1 song(s) play some lines without the singing" in job["result"]["note"] and "1 song(s) play without their singing" in job["result"]["note"]


def test_a_song_without_parts_is_separated_once_more_for_a_clean_mix(tmp_path, monkeypatch):
    public, job, _ = _send(tmp_path, eng := Clean(lambda *a: GOOD, no_parts=("02",)), monkeypatch, version="clean")
    assert public["status"] == "done" and eng.tries.count("02") == 3 and sorted(p.stem for p in eng.paths[-1]) == ["01", "02", "03"]


def test_a_song_whose_words_cannot_be_taken_out_is_not_in_a_clean_mix(tmp_path, monkeypatch):
    public, job, _ = _send(tmp_path, eng := Clean(lambda *a: GOOD, missing=("02",)), monkeypatch, version="clean")
    assert public["status"] == "done" and [p.stem for p in eng.paths[-1]] == ["01", "03"]


def test_no_song_of_a_clean_mix_keeps_an_edit_whatever_else_is_wrong_with_the_mix(tmp_path, monkeypatch):
    """A first real render sent one song as its own edit, cut from the full voice, because another reason named only two songs."""
    clash = lambda plain: [] if "03" in plain else [{"from": "02", "to": "03", "before_s": 9.0, "after_s": 9.0, "remedy": "none"}]  # noqa: E731
    public, job, _ = _send(tmp_path, eng := Clean(lambda *a: BAD, clash=clash), monkeypatch, version="clean")
    assert public["status"] == "done" and all(asked == (["01", "02", "03"], True) for asked in eng.asked[1:]) and len(eng.asked) > 1


@pytest.mark.parametrize("engine", [lambda: Clean(lambda *a: GOOD, missing=("01", "02")), lambda: Engine(lambda *a: GOOD)])
def test_the_explicit_songs_are_never_sent_for_a_clean_order(tmp_path, monkeypatch, engine):
    public, job, _ = _send(tmp_path, engine(), monkeypatch, version="clean")
    assert public["status"] == "failed" and "clean version" in public["error"] and "Nothing is owed" in public["error"]


@pytest.mark.parametrize("on", [True, False])
def test_songs_that_cannot_be_separated_are_still_mixed_whole(tmp_path, monkeypatch, on):
    eng = Clean(lambda *a: GOOD, no_parts=("01", "02", "03"))
    eng.tries = _Never()
    public, job, _ = _send(tmp_path, eng, monkeypatch, settle=on)
    if on:
        assert public["status"] == "done" and eng.asked == [(["01", "02", "03"], True)]
    else:
        assert public["status"] == "failed"


class _Never(list):
    """Every try of the splitter counts as an early one: it never gets better."""

    def count(self, value):
        return 0
