"""The DJ-approves path (DJAI-655): a few MB a song, one verdict, three versions at most, verse 1's pick-up left alone.
Fake build stages and a fake listener: nothing is sent."""
# ruff: noqa: F811  (fixtures taken from the build tests)
from __future__ import annotations

import json
import shutil
import sys

import numpy as np
import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

import intro_fakes  # noqa: E402
from test_lean_groove_build import BPM, RATE, _run, song, stubs  # noqa: E402,F401
from test_lean_owner_gate import real_ear  # noqa: E402,F401

from djai.lean import (audio_io, cli, ear_audit, groove_build, intro_approve, intro_ear, intro_state, song_budget,  # noqa: E402
                       written)
from djai.lean.groove_types import STEMS, Edit, Groove, Song  # noqa: E402

CAPS = intro_fakes.CAPS
_PATCH: pytest.MonkeyPatch


@pytest.fixture(autouse=True)
def _patch(monkeypatch):
    global _PATCH
    _PATCH = monkeypatch


def _listener(monkeypatch, problems=(), plays=True):
    """A fake listener naming ``problems`` (a list, or one list per call); the DJ's answers are the real files."""
    real = intro_ear.Door.words
    heard = []

    def reply(prompt):
        if "Two recordings" in prompt:
            return intro_fakes.answer_for(prompt)
        found = problems(len(heard)) if callable(problems) else list(problems)
        heard.append(prompt)
        return {"bars": ["1: drums"], "problems": [{"bar": b, "severity": s, "kind": "dull", "what": w}
                                                   for b, s, w in found], "play_it": plays, "findings": [], "heard": "x"}

    listener = intro_fakes.install(monkeypatch, intro_fakes.Listener(reply))
    monkeypatch.setattr(intro_ear.Door, "words", real)
    return listener


def _no_voice(monkeypatch):
    """The stub loop returns a constant for every stem, which is a voice in the intro's audio: the song's is silent here."""
    monkeypatch.setattr(sys.modules["djai.lean.groove_loop"], "render_like",
                        lambda x, song, groove: np.zeros((int(round(groove.n_bars * song.bar)), 2), np.float32))


def _built(song, tmp_path):
    _no_voice(_PATCH)
    rep = _run(song, tmp_path, listen=False, owner_heard=False, hear_rebuilds=False)
    assert rep["status"] != "refused", rep["reason"]
    assert rep["verdict"]["decision"] == "undecided"
    return rep


def _listen(song, out, **kw):
    return groove_build.hear_song(song[0], out, dj_approves=True, **CAPS, **kw)


def _answer(out, **answer):
    asked, = written.pending(out)
    asked.with_name(asked.name.replace(".question.txt", ".answer.json")).write_text(json.dumps(answer))
    return asked.read_text()


def _work(tmp_path):
    return tmp_path / "out" / "09 - tune_work"


def _size(folder) -> int:
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())


def test_a_built_and_heard_song_of_four_minutes_keeps_only_a_few_mb(real_ear, stubs, tmp_path, monkeypatch):
    rng = np.random.default_rng(4)
    stems = tmp_path / "stems"
    stems.mkdir()
    x = (rng.standard_normal((RATE * 240, 2)) * 0.05).astype(np.float32)          # noise: FLAC cannot shrink it
    path = tmp_path / "09 - tune.wav"
    audio_io.save_wav(path, x)
    for name in STEMS:
        audio_io.save_wav(stems / f"{'melody' if name == 'other' else name}.wav", x / 4)
    real_build = stubs.build
    stubs.build = lambda *a, **k: real_build(*a, **{**k, "n_bars": 8})            # an 8-bar intro
    sys.modules["djai.lean.groove_loop"].build = stubs.build
    _no_voice(monkeypatch)
    _listener(monkeypatch, [(1, 4, "a hole")])
    out = tmp_path / "out"
    rep = groove_build.build_song(path, stems, out, beats=(np.arange(480) * 0.5, np.arange(120) * 2.0), n_bars=8,
                                  listen=False, four_parts=True)
    assert rep["status"] != "refused", rep["reason"]
    assert _size(_work(tmp_path)) < 8_000_000
    with pytest.raises(written.Waiting):
        _listen((path, stems), out)
    assert _size(_work(tmp_path)) < 8_000_000
    assert not list(_work(tmp_path).rglob("*.wav")) and not list(_work(tmp_path).rglob("*.pkl"))
    _answer(out, stands=False, change="none", why="wanted")
    _listen((path, stems), out)
    assert _size(_work(tmp_path)) < 300_000                                       # decided: the report's scraps only


def test_no_fault_named_is_approved_by_the_listener_and_counts_only_with_the_trap_passed(real_ear, song, tmp_path,
                                                                                          monkeypatch):
    listener, out = _listener(monkeypatch), tmp_path / "out"
    _built(song, tmp_path)
    monkeypatch.setattr(groove_build, "best_edit", lambda *a, **k: pytest.fail("built again"))
    rep = _listen(song, out, review=False)
    found = rep["verdict"]
    assert (found["decision"], found["by"], found["counts"], found["trap_set"]) == ("approved", "listener", False,
                                                                                    "not run")
    assert rep["deliver"] == "hold" and "trap set" in rep["deliver_reason"] and rep["heard"] == "heard_ok"
    assert "nobody has heard" not in str(rep["reason"]) and not written.pending(out)
    assert intro_state.decided(_work(tmp_path), intro_ear.song_key(song[0])) == "approved"
    assert not (_work(tmp_path) / intro_state.NOTE).exists() and not list(_work(tmp_path).rglob("*.flac"))
    sent = len(listener.calls)
    intro_approve.record_trap(out, True)
    again = _listen(song, out)                                                    # decided: only the trap is read
    assert again["verdict"]["counts"] and again["deliver"] != "hold" and len(listener.calls) == sent
    third = _run(song, tmp_path, listen=False)                                    # and not built again unasked
    assert "already decided" in third["warnings"][-1] and third["verdict"]["decision"] == "approved"


def test_a_decided_song_is_built_again_only_when_asked(real_ear, song, tmp_path, monkeypatch):
    _listener(monkeypatch)
    _built(song, tmp_path)
    _listen(song, tmp_path / "out")
    rep = _run(song, tmp_path, listen=False, rebuild=True)
    assert rep["verdict"]["decision"] == "undecided" and (_work(tmp_path) / intro_state.NOTE).exists()


@pytest.mark.parametrize("stands, decision", [(True, "rejected"), (False, "approved")])
def test_a_fault_of_severity_three_is_never_approved_without_the_djs_writing(real_ear, song, tmp_path, monkeypatch,
                                                                              stands, decision):
    _listener(monkeypatch, [(2, 3, "a hole")])
    out = tmp_path / "out"
    _built(song, tmp_path)
    with pytest.raises(written.Waiting):
        _listen(song, out, review=True)
    assert (_work(tmp_path) / intro_state.NOTE).exists()
    question = _answer(out, stands=stands, change="none", why="my reason")
    assert "a hole" in question and "version 1 of at most 3" in question
    rep = _listen(song, out, review=True)
    assert (rep["verdict"]["decision"], rep["verdict"]["by"]) == (decision, "DJ")
    assert any("a hole" in e for e in rep["verdict"]["evidence"])


def test_the_dj_asks_for_changes_and_gets_three_versions_at_most(real_ear, song, tmp_path, monkeypatch):
    listener = _listener(monkeypatch, lambda n: [(1, 4, f"fault {n}")])
    out = tmp_path / "out"
    _built(song, tmp_path)
    labels = []
    for number in (1, 2):
        with pytest.raises(written.Waiting):
            _listen(song, out)
        question = _answer(out, stands=True, change="try_next_window", why="another passage")
        assert f"version {number} of at most 3" in question and "- try_next_window:" in question
    with pytest.raises(written.Waiting):
        _listen(song, out)
    meta = intro_state.load(_work(tmp_path))
    assert meta["actions"] == ["try_next_window", "try_next_window"] and len(meta["history"]) == 2
    labels = [h["version"] for h in meta["history"]] + [meta["label"]]
    assert len(set(labels)) == 3
    asked, = written.pending(out)
    assert "nothing more" in asked.read_text() and "- try_next_window" not in asked.read_text()
    bad = asked.with_name(asked.name.replace(".question.txt", ".answer.json"))
    bad.write_text(json.dumps({"stands": True, "change": "try_next_window", "why": "a fourth"}))
    with pytest.raises(written.Refused):
        _listen(song, out)
    bad.write_text(json.dumps({"stands": True, "change": "none", "why": "no version does it"}))
    rep = _listen(song, out)
    assert rep["verdict"]["decision"] == "rejected" and rep["deliver"] == "hold"
    assert [d["change"] for d in rep["dj_decisions"]] == ["try_next_window", "try_next_window", "none"]
    sent = [(prompt, mono.tobytes()) for (_, prompt), (mono, _) in zip(listener.calls, listener.audio)]
    assert len(set(sent)) == len(sent)                       # reruns bought nothing twice


def test_without_the_stems_the_asked_version_is_not_built_and_nothing_is_thrown_away(real_ear, song, tmp_path,
                                                                                     monkeypatch):
    _listener(monkeypatch, [(1, 4, "a hole")])
    out = tmp_path / "out"
    _built(song, tmp_path)
    with pytest.raises(written.Waiting):
        _listen(song, out)
    _answer(out, stands=True, change="try_next_window", why="another")
    song[1].rename(tmp_path / "away")
    rep = _listen(song, out)
    assert rep["verdict"]["decision"] == "undecided" and "could not be built" in rep["verdict"]["why"]
    assert (_work(tmp_path) / intro_state.NOTE).exists()


def test_the_owners_gate_stands_without_the_dj_flag(real_ear, song, tmp_path, monkeypatch):
    listener, out = _listener(monkeypatch), tmp_path / "out"
    _built(song, tmp_path)
    rep = groove_build.hear_song(song[0], out, review=True, **CAPS)
    assert listener.calls == [] and rep["heard"] == "not_heard" and not (_work(tmp_path) / intro_state.DECIDED).exists()


def test_the_command_refuses_the_dj_flag_elsewhere(capsys, tmp_path):
    base = ["intros", "listen", "a.mp3", "--engine", "groove", "--out", str(tmp_path), "--dj-approves"]
    for argv in (["intros", "build", "a.mp3", "--stems", str(tmp_path), *base[3:]], [*base, "--decide"]):
        with pytest.raises(SystemExit) as stop:
            cli.main(argv)
        assert stop.value.code == 2 and "--dj-approves" in capsys.readouterr().err


# --------------------------------------------------------------------------- the leftover voice and verse 1's pick-up
BAR = RATE * 2


def _intro(report: dict) -> tuple:
    """A 4-bar stems intro at 120 BPM whose audio is the drums, plus the voice of the song in the last beat."""
    rng = np.random.default_rng(6)
    stems = {name: (rng.standard_normal((BAR * 8, 2)) * 0.05).astype(np.float32) for name in STEMS}
    music = Song(sum(stems.values()), stems, BPM, 0, 8, RATE, {})
    beat = BAR // 4
    audio = np.concatenate([stems["drums"][:BAR * 4], music.mix[BAR * 4:]])
    audio[BAR * 4 - beat:BAR * 4] += stems["vocals"][BAR * 4 - beat:BAR * 4] * 4      # verse 1's pick-up
    edit = Edit(audio, BPM, 0, BAR * 4, 4, RATE, {})
    groove = Groove(audio[:BAR * 4], 4, 4, "stems", 0, 4, {}, {"segments": [[0, 4, "stems"]], **report})
    return music, groove, edit


class _Loop:
    @staticmethod
    def render_like(x, song, groove):
        return x[:BAR * 4].copy()


@pytest.mark.parametrize("report, found", [({}, True), ({"pickup_beats": 1.0}, False),
                                           ({"continuous": True, "pickup_in_audio_beats": 1.0}, False)])
def test_the_pick_up_of_verse_one_is_not_a_leftover_voice(monkeypatch, report, found):
    music, groove, edit = _intro(report)
    real = groove_build._module
    monkeypatch.setattr(groove_build, "_module", lambda name: _Loop if name == "groove_loop" else real(name))
    stem = music.stems["vocals"]
    stem[BAR * 4 - BAR // 4:BAR * 4] *= 4
    reference = groove_build.vocal_track(music, groove, edit, 0.0)
    named = [f for f in ear_audit.screen(edit.audio, ear_audit.Geometry(BPM, 4, 0.0), RATE, reference)
             if f["type"] == "leftover_vocal"]
    assert bool(named) is found, named


def test_a_loud_stem_over_a_quiet_stop_is_not_a_leftover_voice_and_the_reading_is_never_over_zero():
    geo = ear_audit.Geometry(BPM, 4, 0.0)
    rng = np.random.default_rng(8)
    audio = (rng.standard_normal(BAR * 6) * 0.1).astype(np.float32)
    audio[BAR * 3:BAR * 4] *= 0.001                                       # a stop
    voice = np.zeros_like(audio)
    voice[BAR * 3:BAR * 4] = (rng.standard_normal(BAR) * 0.3).astype(np.float32)    # the stem sings there, the file not
    found = ear_audit.check("leftover_vocal", audio, geo, (0.0, geo.switch_s), RATE, voice)
    assert found["value"] <= 0 and not found["hit"], found


def test_a_stopped_request_stays_booked_at_the_worst(tmp_path):
    ledger = song_budget.Ledger(tmp_path / "spend.json", "a", 8.0, 8.0)
    ledger.reserve(0.04)
    entry = json.loads(ledger.path.read_text())["songs"]["a"]
    assert entry == {"usd": 0.04, "requests": 1, "unconfirmed_usd": [0.04]}


# --------------------------------------------------------------------------- a build that kept nothing
def _as_another_tree_built_it(song, tmp_path):
    """Only what engine-proof leaves: the finished MP3 and ``_qa.json`` (its stems lie where they did)."""
    _built(song, tmp_path)
    work, out = _work(tmp_path), tmp_path / "out"
    shutil.rmtree(work)
    (out / "09 - tune_beats.json").unlink()                 # such a build wrote none
    report = out / "09 - tune_qa.json"
    rep = json.loads(report.read_text())
    for name in ("verdict", "decided_by"):
        rep.pop(name, None)
    report.write_text(json.dumps(rep))
    assert sorted(p.suffix for p in out.iterdir() if p.is_file() and p.suffix != ".png") == [".json", ".mp3"]
    return out


def test_listen_works_from_the_finished_file_and_the_report_alone(real_ear, song, tmp_path, monkeypatch):
    listener = _listener(monkeypatch)
    out = _as_another_tree_built_it(song, tmp_path)
    monkeypatch.setattr(groove_build, "best_edit", lambda *a, **k: pytest.fail("built again"))
    rep = _listen(song, out)
    assert rep["verdict"]["decision"] == "approved" and listener.calls, rep["reason"]
    assert any("a leftover voice was not measured" in w for w in rep["warnings"])
    assert any("another version cannot be built" in w for w in rep["warnings"])


@pytest.mark.parametrize("stems", [True, False])
def test_a_change_on_such_a_build_is_built_from_the_stems_or_says_it_cannot(real_ear, song, tmp_path, monkeypatch, stems):
    _listener(monkeypatch, lambda n: [(1, 4, "a hole")] if n == 0 else [])
    monkeypatch.setattr(groove_build, "_track",
                        lambda path, beats, trace, warnings: (np.arange(16) * 0.5, np.arange(4) * 2.0))
    out = _as_another_tree_built_it(song, tmp_path)
    how = {"stems_dir": song[1]} if stems else {}
    with pytest.raises(written.Waiting):
        _listen(song, out, **how)
    _answer(out, stands=True, change="try_next_window", why="another")
    rep = _listen(song, out, **how)
    if stems:
        assert rep["verdict"]["decision"] == "approved" and rep["dj_decisions"][0]["change"] == "try_next_window"
    else:
        assert rep["verdict"]["decision"] == "undecided" and "could not be built" in rep["verdict"]["why"]


@pytest.mark.parametrize("break_it, said", [("qa", "no _qa.json"), ("mp3", "MP3 is not in this folder"),
                                            ("field", "names no finished file")])
def test_what_is_missing_is_said_for_that_song_and_nothing_is_raised(real_ear, song, tmp_path, monkeypatch, break_it,
                                                                     said):
    listener = _listener(monkeypatch)
    out = _as_another_tree_built_it(song, tmp_path)
    report = out / "09 - tune_qa.json"
    if break_it == "qa":
        report.unlink()
    elif break_it == "mp3":
        next(out.glob("*.mp3")).unlink()
    else:
        rep = json.loads(report.read_text())
        del rep["entry_s"]
        report.write_text(json.dumps(rep))
    rep = _listen(song, out)
    assert rep["status"] == "refused" and said in rep["reason"] and listener.calls == []
    assert groove_build.format_build(rep).startswith("09: REFUSED")


def test_the_command_goes_on_to_the_next_song_when_one_lacks_something(real_ear, song, tmp_path, monkeypatch, capsys):
    for name in ("REVIEW", "DECIDE", "OWNER_HEARD", "HEAR_REBUILDS"):
        monkeypatch.setattr(cli, name, False)
    _listener(monkeypatch)
    out = _as_another_tree_built_it(song, tmp_path)
    with pytest.raises(SystemExit):                       # the held-songs status, after both
        cli.main(["intros", "listen", str(tmp_path / "08 - gone.wav"), str(song[0]), "--engine", "groove", "--out",
                  str(out), "--dj-approves", "--song-cap-usd", "1", "--run-cap-usd", "8"])
    printed = capsys.readouterr().out
    assert "08: REFUSED" in printed and "09: " in printed and "VERDICT approved" in printed


# --------------------------------------------------------------------------- approval from the measured sheet
def _sheet(song, out):
    return groove_build.hear_song(song[0], out, by_sheet=True, **CAPS)


@pytest.mark.parametrize("stands, decision, deliver", [(False, "approved", "ok_with_note"), (True, "rejected", "hold")])
def test_the_dj_decides_from_a_measured_sheet_and_the_verdict_says_not_heard(real_ear, song, tmp_path, monkeypatch,
                                                                             stands, decision, deliver):
    listener = _listener(monkeypatch)
    out = tmp_path / "out"
    _built(song, tmp_path)
    with pytest.raises(written.Waiting):
        _sheet(song, out)
    question = _answer(out, stands=stands, change="none", why="from the sheet")
    assert "You have NOT heard this file" in question and "How it was built" in question
    assert "What producers and DJs know" in question and "tune" not in question
    rep = _sheet(song, out)
    found = rep["verdict"]
    assert (found["decision"], found["by"], found["heard"], rep["heard"]) == (decision, "DJ", False, "not_heard")
    assert found["why"].startswith("NOT HEARD") and rep["deliver"] == deliver and listener.calls == []
    assert not (out / "spend.json").exists() and "(NOT HEARD)" in groove_build.format_build(rep)
    again = _sheet(song, out)
    assert again["verdict"]["heard"] is False and again["deliver"] == deliver


def test_by_sheet_can_ask_for_another_version(real_ear, song, tmp_path, monkeypatch):
    listener = _listener(monkeypatch)
    out = tmp_path / "out"
    _built(song, tmp_path)
    with pytest.raises(written.Waiting):
        _sheet(song, out)
    _answer(out, stands=True, change="try_next_window", why="another passage")
    with pytest.raises(written.Waiting):
        _sheet(song, out)
    assert "version 2 of at most 3" in written.pending(out)[0].read_text()
    _answer(out, stands=False, change="none", why="this one")
    rep = _sheet(song, out)
    assert rep["verdict"]["decision"] == "approved" and len(rep["dj_decisions"]) == 2 and listener.calls == []


def test_a_failed_file_check_is_not_approved_from_the_sheet():
    found = intro_approve.verdict_unheard("x", [], ["the true peak is over"], {"stands": False, "change": "none",
                                                                              "why": "fine"})
    assert found["decision"] == "rejected" and found["heard"] is False


def test_the_measured_trap_builds_a_song_again_to_learn_what_it_was_made_from(real_ear, song, tmp_path, monkeypatch):
    from djai.lean import intro_measured, intro_trap

    listener = _listener(monkeypatch)
    out = _as_another_tree_built_it(song, tmp_path)
    delivered = next(out.glob("*.mp3")).read_bytes()
    stems = tmp_path / "roots"
    shutil.copytree(song[1], stems / "09 - tune")
    with pytest.raises(intro_trap.Refused, match="--stems"):
        intro_measured._load(song[0], out, None)
    made = intro_measured._load(song[0], out, stems)
    assert made["source"].want.size and made["voice"] is not None and listener.calls == []
    assert next(out.glob("*.mp3")).read_bytes() == delivered and not _work(tmp_path).exists()      # nothing of it touched
