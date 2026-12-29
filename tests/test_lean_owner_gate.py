"""Nothing newly made reaches a listening model without ``--hear-rebuilds``, and nothing at all without ``--owner-heard``
(DJAI-476). The real code up to the connection; ``requests.post`` is a fake that counts the requests carrying audio."""
# ruff: noqa: F811  (fixtures taken from the build tests)
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("librosa")
sf = pytest.importorskip("soundfile")

from test_lean_dj_mind import _groove_pair  # noqa: E402
import intro_fakes  # noqa: E402
from test_lean_groove_build import _run, song, stubs  # noqa: E402,F401  (fixtures: a song and fake build stages)

from djai.lean import cli, dj_mind, ear_audit, owner_gate, reviewer  # noqa: E402

CLOSED = {"owner_heard": False, "hear_rebuilds": False}


class _Client:
    """``requests.post``: every request kept, every answer a polite refusal to judge."""

    def __init__(self):
        self.bodies = []

    def __call__(self, url, json=None, **kw):
        self.bodies.append(json)
        content = json["messages"][0]["content"]
        text = content[0]["text"]
        if '"ids"' in text:
            answer = {"ids": []}
        else:
            answer = {"heard": "drums", "findings": [], "bars": ["1: drums"], "faults": [], "better": 0, "version1": "a",
                      "version2": "b", "play_it": False, "problems": [{"bar": 1, "what": "dull", "severity": 5}]}
        body = {"choices": [{"message": {"content": __import__("json").dumps(answer)}}], "usage": {}}
        return type("Reply", (), {"status_code": 200, "json": lambda self: body, "headers": {}})()

    @property
    def with_audio(self) -> int:
        return sum(any(part["type"] == "input_audio" for part in b["messages"][0]["content"]) for b in self.bodies)


@pytest.fixture
def real_ear(stubs, monkeypatch):
    """The build's fake stages, with the real listening module: only the connection is faked."""
    import sys

    import djai.lean

    monkeypatch.setitem(sys.modules, "djai.lean.ear_audit", ear_audit)
    monkeypatch.setattr(djai.lean, "ear_audit", ear_audit)


@pytest.fixture
def client(monkeypatch):
    fake = _Client()
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "1")
    monkeypatch.setenv(ear_audit.KEY_ENV, "not-a-key")
    monkeypatch.setattr(ear_audit.requests, "post", fake)
    return fake


@pytest.mark.parametrize("kw", [{}, {"decide": True}, {"review": True}, {"decide": True, "review": True}])
def test_a_build_without_the_flags_sends_no_audio(client, listener, real_ear, song, tmp_path, kw):
    rep = _run(song, tmp_path, **CLOSED, **intro_fakes.CAPS, **kw)
    assert rep["status"] != "refused", rep["reason"]
    assert client.with_audio == 0 and listener.calls == []
    assert rep["heard"] == "not_heard" and owner_gate.WAITING in rep["reason"]
    assert rep["listening_total"]["verify_calls"] == 0


def test_the_hear_rebuilds_flag_alone_opens_nothing(client, listener, real_ear, song, tmp_path):
    _run(song, tmp_path, owner_heard=False, hear_rebuilds=True, decide=True, review=True, **intro_fakes.CAPS)
    assert client.with_audio == 0 and listener.calls == []


def test_with_the_owners_word_only_the_build_he_heard_goes_out(client, listener, real_ear, song, tmp_path):
    _run(song, tmp_path, owner_heard=True, hear_rebuilds=False, decide=True, review=True, **intro_fakes.CAPS)
    assert listener.calls and client.bodies == []
    for _, prompt in listener.calls:            # never two recordings of versions side by side
        assert "Only one file can be attached" not in prompt


def test_the_join_step_without_the_flags_sends_words_only_and_says_so(client):
    a, b = _groove_pair(44100)
    for flags in (CLOSED, {"owner_heard": True, "hear_rebuilds": False}):
        decks, shapes, acct = dj_mind.think([a, b], rate=44100, tracks=None, **flags)
        assert client.with_audio == 0 and acct["dj_mind"]["not_heard"]
        assert "not by ear" in json.dumps(acct["dj_mind"]["joins"])
    assert client.bodies                        # the pool was still read, in words
    assert dj_mind.think([a, b], rate=44100, tracks=None)[2]["dj_mind"]["not_heard"] == owner_gate.WAITING


def test_the_join_step_compares_by_ear_only_with_both(client):
    a, b = _groove_pair(44100)
    dj_mind.think([a, b], rate=44100, tracks=None, owner_heard=True, hear_rebuilds=True)
    assert client.with_audio >= 2


@pytest.fixture
def listener(monkeypatch):
    return intro_fakes.install(monkeypatch)


@pytest.mark.parametrize("extra", [[], ["--owner-heard"]])
def test_the_commands_hand_the_switches_on_closed_by_default(client, monkeypatch, tmp_path, extra):
    from djai.lean import groove_build

    for name in ("REVIEW", "DECIDE", "OWNER_HEARD", "HEAR_REBUILDS"):
        monkeypatch.setattr(cli, name, False)
    built = []
    monkeypatch.setattr(groove_build, "build_song", lambda *a, **kw: built.append(kw) or {})
    monkeypatch.setattr(groove_build, "format_build", lambda rep: "")
    args = ["intros", "build", "a.mp3", "--engine", "groove", "--stems", str(tmp_path), "--out", str(tmp_path), *extra]
    cli.main(args)
    assert built[0]["listen"] is False and not {"owner_heard", "hear_rebuilds", "decide"} & set(built[0])
    for flag in ("--review", "--decide"):       # building asks no model
        with pytest.raises(SystemExit):
            cli.main([*args, flag])
    assert client.bodies == []


def test_the_review_of_a_join_without_the_flags_renders_and_sends_nothing(client):
    a, b = _groove_pair(44100)
    acct = {"joins": [{"chosen": "regular", "facts": {}}]}
    out = reviewer.review_joins([a, replace(b)], [dj_mind.md.REGULAR], acct)[1]
    assert client.bodies == [] and owner_gate.WAITING in out["reviewer"]["why"]
    assert np.isfinite(out["reviewer"]["requests"])
