"""The first audio questions are blind, the money stop holds when a reply costs more than it reserved, and the trap set
has its pass mark before any answer (DJAI-655). The listener is a fake: nothing is sent."""
from __future__ import annotations

import json
import random
from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

import intro_fakes  # noqa: E402

from djai.lean import (cli, decide, ear_audit, intro_approve, intro_ear, intro_state, intro_trap, knowledge,  # noqa: E402
                       listen_api, reviewer, song_budget)
from djai.lean.groove_types import Edit, Groove, Song  # noqa: E402
from djai.lean.listen_api import qwen  # noqa: E402

RATE, BPM = 16000, 120
BAR = 2 * RATE

# --------------------------------------------------------------------------- blind


def _first_questions() -> dict[str, str]:
    case = reviewer.Case(np.zeros(BAR, np.float32), RATE,
                         {"bpm": 120, "intro bars": 8, "bar length": "2.00 s", "style": "house", "vocals": "Arabic"},
                         12, ("house",), "intro")
    geo = ear_audit.Geometry(120.0, 8, 0.0)
    return {"DJ": decide.question(BPM, 8), "comparison": decide.compare_question(BPM, 8),
            "reviewer": reviewer.prompt_for(case, ["intro_vocal", "intro_level"]),
            "finished file": ear_audit.prompt_for(geo, 0.0, 28.0)}


@pytest.mark.parametrize("who", ["DJ", "comparison", "reviewer", "finished file"])
def test_the_first_question_holds_no_plan_point_hint_or_expected_answer(who):
    asked = _first_questions()[who].lower()
    for entry in knowledge.pool():
        for text in (entry.listen_for, entry.when, entry.do, entry.id):
            assert text.lower() not in asked, (who, entry.id)
    for text in ("measured:", "listen for", "check these points", "do not invent", "many ", "most good", "intro_vocal",
                 "arabic", "house", "added beat", "no surprises", "steady beat"):
        assert text not in asked, (who, text)


def test_a_join_of_a_mix_still_gets_its_brief():
    case = reviewer.Case(np.zeros(BAR, np.float32), RATE, {"bpm": 120}, 8, stage="mix")
    assert "What to listen for" in reviewer.prompt_for(case) and "Measured: bpm: 120." in reviewer.prompt_for(case)


# --------------------------------------------------------------------------- money
def test_the_worst_assumes_far_more_output_than_max_tokens():
    assert qwen.WORST_OUTPUT_TOKENS >= 3 * 5000
    assert qwen.Qwen().worst_cost_usd(0, "") == pytest.approx(qwen.WORST_OUTPUT_TOKENS * qwen.PRICE_OUT / 1e6)


def test_a_reply_dearer_than_its_reservation_stops_the_run_until_allowed(tmp_path):
    path = tmp_path / "spend.json"
    ledger = song_budget.Ledger(path, "a", 8.0, 8.0)
    ledger.settle(ledger.reserve(0.01), 0.05)
    found = json.loads(path.read_text())
    assert found["stopped"] and found["over_worst"] == [{"song": "a", "reserved_usd": 0.01, "cost_usd": 0.05}]
    with pytest.raises(listen_api.ListenerOff, match="stopped"):
        song_budget.Ledger(path, "b", 8.0, 8.0).reserve(0.01)                    # every song of the run
    song_budget.allow_again(path)
    song_budget.Ledger(path, "b", 8.0, 8.0).reserve(0.01)
    found = json.loads(path.read_text())
    assert "stopped" not in found and found["over_worst"] and "" not in found["songs"]


def test_a_request_without_a_confirmed_cost_is_listed_as_booked_at_worst(tmp_path):
    path = tmp_path / "spend.json"
    ledger = song_budget.Ledger(path, "a", 8.0, 8.0)
    ledger.settle(ledger.reserve(0.04), 0.014)
    ledger.reserve(0.04)                                                         # killed before its reply
    entry = json.loads(path.read_text())["songs"]["a"]
    assert entry["unconfirmed_usd"] == [0.04] and entry["usd"] == pytest.approx(0.054)


# --------------------------------------------------------------------------- the trap set
def _state(seed: int) -> dict:
    """A built intro of a synthetic song: 8 bars of intro, then the song."""
    rng = np.random.default_rng(seed)
    t = np.arange(BAR * 24) / RATE
    stems = {"drums": rng.standard_normal(len(t)) * 0.05 * (np.mod(t, 0.5) < 0.05),
             "bass": 0.05 * np.sin(2 * np.pi * 110 * t), "other": 0.08 * np.sin(2 * np.pi * (220 + 55 * seed) * t),
             "vocals": 0.1 * np.sin(2 * np.pi * 440 * t + 3 * np.sin(2 * np.pi * 5 * t))}
    stems = {k: np.repeat(v[:, None], 2, axis=1).astype(np.float32) for k, v in stems.items()}
    song = Song(sum(stems.values()), stems, float(BPM), 0, 24, RATE)
    audio = (stems["drums"] + stems["bass"] + stems["other"])[:BAR * 16].copy()
    edit = Edit(audio, float(BPM), 0, BAR * 8, 8, RATE, {})
    groove = Groove(audio[:BAR * 8], 8, 8, "stems", 0, 4, {}, {})
    return {"song": song, "best": {"edit": edit, "groove": groove}}


def _materials(state: dict) -> dict:
    """What ``variants`` takes, from a state."""
    edit = state["best"]["edit"]
    voice, melody, tonic = intro_trap.materials(state["song"], state["best"]["groove"], edit)
    mono = replace(edit, audio=edit.audio.mean(axis=1, keepdims=True))
    return {"edit": mono, "voice": voice, "melody": melody, "tonic": tonic, "bpm": edit.bpm}


def _keep(work, state: dict) -> None:
    mine = _materials(state)
    edit = mine["edit"]
    for name, mono in (("clip", edit.audio[:, 0]), ("voice", mine["voice"]), ("melody", mine["melody"])):
        intro_state.put(work, name, mono, edit.rate)
    intro_state.note(work, {"tonic": mine["tonic"], "edit": {"bpm": edit.bpm, "beat0": edit.beat0, "entry": edit.entry,
                                                            "intro_bars": edit.intro_bars, "rate": edit.rate}})


@pytest.fixture
def built(tmp_path):
    songs = [tmp_path / "01 - A - Name.mp3", tmp_path / "02 - B - Other.mp3"]
    for n, song in enumerate(songs):
        _keep(tmp_path / f"{song.stem}_work", _state(n + 1))
    return songs, tmp_path


def test_every_made_fault_changes_the_audio_where_it_says():
    mine = _materials(_state(1))
    made = intro_trap.variants(mine, _materials(_state(2)))
    clean = mine["edit"].audio
    assert set(made) == {*intro_trap.UNTOUCHED, *intro_trap.FAULTS} and len(made) == 7
    for name in intro_trap.UNTOUCHED:
        assert np.array_equal(made[name].audio, clean)

    def changed(name):
        at = np.flatnonzero(np.abs(made[name].audio[:len(clean)] - clean).max(axis=1) > 1e-4)
        return at[0] / BAR + 1, at[-1] / BAR + 1

    for name, (first, last) in (("voice_left_in", (3, 5)), ("second_melody", (5, 9)), ("late_beat", (1, 9))):
        a, b = changed(name)
        assert first <= a < first + 0.1 and last - 0.3 < b <= last + 0.01, (name, a, b)
    assert changed("late_beat")[0] == pytest.approx(1 + intro_trap.LATE_S * RATE / BAR, abs=0.01)
    assert made["level_jump"].audio[:BAR * 8].std() == pytest.approx(clean[:BAR * 8].std() * 10 ** (-6 / 20), rel=0.01)
    assert np.array_equal(made["level_jump"].audio[BAR * 8:], clean[BAR * 8:])
    beat = RATE // 2
    assert len(made["beat_cut"].audio) == len(clean) - beat and made["beat_cut"].entry == BAR * 8 - beat
    assert np.array_equal(made["beat_cut"].audio[BAR * 8 - beat:], clean[BAR * 8:])


def _heard(*problems, plays=True):
    return decide.opinion({"play_it": plays, "bars": ["1"],
                           "problems": [{"bar": b, "severity": s, "kind": k, "what": "x"} for b, s, k in problems]})


@pytest.mark.parametrize("name, heard, result", [
    ("voice_left_in", _heard((3, 3, "voice_leak")), "caught"),
    ("voice_left_in", _heard((5, 2, "voice_sudden")), "caught"),        # one bar off
    ("voice_left_in", _heard((7, 5, "voice_leak")), "missed"),          # the wrong place
    ("voice_left_in", _heard((3, 5, "muddy")), "missed"),               # the wrong fault
    ("voice_left_in", _heard((3, 1, "voice_leak")), "missed"),
    ("voice_left_in", _heard(plays=False), "missed"),                   # a refusal names nothing
    ("beat_cut", _heard((9, 4, "cut_phrase")), "caught"),
    ("untouched_1", _heard((2, 1, "dull")), "clean"),
    ("untouched_1", _heard((2, 2, "dull")), "false_alarm"),
    ("untouched_2", None, "not_heard"),
])
def test_an_answer_is_scored_by_place_and_kind(name, heard, result):
    assert intro_trap.score(name, heard, 8) == result


def _truthful(monkeypatch, wrong=()):
    """A listener that knows the order: it names each clip's fault, except the ones in ``wrong``."""
    order: list = []
    real = intro_ear.Door.ask

    def ask(self, model, wav, prompt, tries=2, read=None, tag=""):
        order.append(tag.split(":")[2])
        return real(self, model, wav, prompt, tries=tries, read=read, tag=tag)

    def reply(prompt):
        name = order[-1]
        problems = []
        if name in intro_trap.FAULTS and name not in wrong:
            problems = [{"bar": intro_trap.bars_of(name, 8)[0], "severity": 4, "kind": intro_trap.KINDS[name][0],
                         "what": "x"}]
        return {"bars": ["1: drums"], "problems": problems, "play_it": not problems}

    monkeypatch.setattr(intro_ear.Door, "ask", ask)
    return intro_fakes.install(monkeypatch, intro_fakes.Listener(reply, cost=0.0145, worst=0.04))


@pytest.mark.parametrize("wrong, passed", [((), True), (("late_beat",), True), (("level_jump",), False)])
def test_the_set_asks_fourteen_blind_questions_and_passes_on_the_coarse_faults_only(built, monkeypatch, wrong, passed):
    songs, out = built
    listener = _truthful(monkeypatch, wrong)
    found = intro_trap.run(*songs, out, 0.15, 8.0, rng=random.Random(3))
    assert found["passed"] is passed and len(listener.calls) == 14 == len(found["rows"])
    assert {p for _, p in listener.calls} == {decide.question(BPM, 8)}                     # one blind question for all
    assert sorted(r["clip"] for r in found["rows"]) == [f"clip-{c}" for c in "ABCDEFGHIJKLMN"]
    assert [r["was"] for r in found["rows"]] != sorted(r["was"] for r in found["rows"])
    assert intro_approve.trap_status(out) == ("passed" if passed else "failed")
    printed = intro_trap.table(found)
    assert ("late beat named 0 of 2" if wrong == ("late_beat",) else "late beat named 2 of 2") in printed
    assert "Name" not in printed and "Other" not in printed
    spent = json.loads((out / "spend.json").read_text())
    assert spent["run_usd"] == pytest.approx(14 * 0.0145) and set(spent["songs"]) == {"trap-1", "trap-2"}


def test_the_mark_is_written_before_the_first_request_and_is_not_moved(built, monkeypatch):
    songs, out = built
    seen = []

    def reply(prompt):
        seen.append(json.loads((out / "trap" / "mark.json").read_text()))
        return {"bars": ["1"], "problems": [], "play_it": True}

    intro_fakes.install(monkeypatch, intro_fakes.Listener(reply))
    assert not intro_trap.run(*songs, out, 1.0, 8.0)["passed"] and "no untouched clip" in seen[0]["passes_when"]
    kept = out / "trap" / "mark.json"
    kept.write_text(json.dumps({**seen[0], "passes_when": "anything"}))
    with pytest.raises(intro_trap.Refused, match="pass mark"):
        intro_trap.run(*songs, out, 1.0, 8.0)


def test_the_set_refuses_without_both_caps(built, monkeypatch, capsys):
    songs, out = built
    listener = intro_fakes.install(monkeypatch)
    for caps in ([], ["--song-cap-usd", "1"], ["--run-cap-usd", "8"]):
        with pytest.raises(SystemExit) as stop:
            cli.main(["intros", "trap", *map(str, songs), "--engine", "groove", "--out", str(out), *caps])
        assert stop.value.code == 2 and "--song-cap-usd" in capsys.readouterr().err
    with pytest.raises(intro_trap.Refused):
        intro_trap.run(*songs, out)
    assert listener.calls == []


def test_the_worst_of_the_set_is_fourteen_requests():
    assert intro_trap.worst_usd() == pytest.approx(14 * intro_ear.worst_request_usd())
    assert 14 * 0.0145 < 0.25
