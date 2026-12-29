"""The paired listener trial (DJAI-655): answers that go by position never count, the mark is written before anything is
asked and does not move, and the money stops hold. The listener is a fake: nothing is sent."""
from __future__ import annotations

import io
import json
import random

import numpy as np
import pytest

pytest.importorskip("librosa")
sf = pytest.importorskip("soundfile")

import intro_fakes  # noqa: E402

from djai.lean import cli, ear_audit, intro_ear, intro_pair_set, intro_pairs, intro_trap  # noqa: E402


def _wav(value: float) -> bytes:
    out = io.BytesIO()
    sf.write(out, np.full(1600, value, np.float32), 16000, format="WAV", subtype="PCM_16")
    return out.getvalue()


def _clips() -> list[dict]:
    """In place of the made songs: each clip a level of its own, so that the fake can tell them apart."""
    levels = iter(np.arange(1, 40) / 100)
    return [{group: {fault: _wav(next(levels)) for fault in intro_pairs.KIND_OF}
             for group in ("reference", "untouched", "faulted")} for _ in range(2)]


def _heard_levels(listener) -> list[float]:
    """The levels of recording 1 and recording 2 of the last request."""
    mono, _rate = listener.audio[-1]
    half = len(mono) // 2
    return [round(float(np.median(part[np.abs(part) > 0])), 2) for part in (mono[:half], mono[-half:])]


@pytest.fixture
def clips(monkeypatch):
    made = _clips()
    monkeypatch.setattr(intro_pair_set, "build", lambda: made)
    return made


def _listener(monkeypatch, choose, **kw) -> intro_fakes.Listener:
    """``choose(prompt, levels) -> choice``."""
    listener = intro_fakes.Listener(**kw)
    listener.reply = lambda prompt: {"choice": choose(prompt, _heard_levels(listener))}
    return intro_fakes.install(monkeypatch, listener)


def _truthful(made, late=True, wrong=()):
    """Names the faulted clip of a fault's own question, else neither."""
    bad = {round(float(sf.read(io.BytesIO(w))[0][0]), 2): intro_pairs.KIND_OF[f]
           for song in made for f, w in song["faulted"].items()
           if (late or f != "late_beat") and f not in wrong}

    def choose(prompt, levels):
        for place, level in enumerate(levels, 1):
            if level in bad and intro_pairs.prompt(bad[level]) in prompt:
                return str(place)
        return "neither"

    return choose


def test_a_finding_needs_the_same_clip_in_both_orders():
    assert intro_pairs.named("1", "ab") == "a" == intro_pairs.named("2", "ba")
    assert intro_pairs.finding("a", "a") == "a" and intro_pairs.finding("b", "b") == "b"
    for first, second in (("a", "b"), ("neither", "neither"), ("a", "neither"), (None, None), ("a", None)):
        assert intro_pairs.finding(first, second) is None


def test_the_questions_are_the_same_both_ways_and_name_no_fault():
    for kind in intro_pairs.KINDS:
        asked = intro_pairs.prompt(kind).lower()
        for word in ("plan", "reference", "finished", "fault", "left in", "jump", "cut", "foreign", "60"):
            assert word not in asked, (kind, word)


@pytest.mark.parametrize("answer", ["1", "2", "neither"])
def test_answers_by_position_never_count(tmp_path, clips, monkeypatch, answer):
    _listener(monkeypatch, lambda prompt, levels: answer)
    found = intro_pairs.run(tmp_path, 1.0, rng=random.Random(1))
    assert found["requests"] == 44 and not found["passed"] and not any(r["confirmed"] for r in found["rows"])


@pytest.mark.parametrize("late, wrong, passed", [(True, (), True), (False, (), True), (True, ("beat_cut",), False)])
def test_the_trial_passes_on_the_coarse_faults_and_clean_pairs(tmp_path, clips, monkeypatch, late, wrong, passed):
    listener = _listener(monkeypatch, _truthful(clips, late, wrong))
    found = intro_pairs.run(tmp_path, 1.0, rng=random.Random(2))
    assert found["passed"] is passed and len(listener.calls) == 44 and len(found["rows"]) == 22
    assert sum(r["group"] == "faulted" for r in found["rows"]) == 10
    assert sum(r["group"] != "faulted" for r in found["rows"]) == 12
    assert found["cost_usd"] == pytest.approx(44 * intro_fakes.USD)
    assert all(r["cost_usd"] == pytest.approx(intro_fakes.USD) for r in found["records"])
    text = intro_pairs.table(found)
    assert text.endswith("\nPASSED" if passed else "NOT PASSED")
    assert f"late beat confirmed {2 if late else 0} of 2" in text
    assert json.loads((tmp_path / "pairs" / "result.json").read_text())["passed"] is passed


def test_a_finding_on_a_clean_pair_fails_even_for_the_reference_clip(tmp_path, clips, monkeypatch):
    truth = _truthful(clips)
    reference = round(float(sf.read(io.BytesIO(clips[0]["reference"]["beat_cut"]))[0][0]), 2)
    untouched = round(float(sf.read(io.BytesIO(clips[0]["untouched"]["beat_cut"]))[0][0]), 2)

    def choose(prompt, levels):
        if sorted(levels) == sorted([reference, untouched]):
            return str(levels.index(reference) + 1)
        return truth(prompt, levels)

    _listener(monkeypatch, choose)
    assert not intro_pairs.run(tmp_path, 1.0)["passed"]


def test_the_mark_is_written_first_and_is_not_moved(tmp_path, clips, monkeypatch):
    seen = []
    kept = tmp_path / "pairs" / "mark.json"

    def choose(prompt, levels):
        seen.append(json.loads(kept.read_text()))
        return "neither"

    listener = _listener(monkeypatch, choose)
    intro_pairs.run(tmp_path, 1.0)
    assert seen[0]["passes_when"] == intro_pairs.MARK and len(seen[0]["pairs"]) == 22
    intro_pairs.run(tmp_path, 1.0)
    assert len(listener.calls) == 44                                             # nothing is paid twice
    for name, value in (("MARK", "anything"), ("PROBE_USD", 0.5), ("KINDS", {**intro_pairs.KINDS, "late": "Late?"})):
        with monkeypatch.context() as patch:
            patch.setattr(intro_pairs, name, value)
            with pytest.raises(intro_trap.Refused, match="pass mark"):
                intro_pairs.run(tmp_path, 1.0)
    clips[0]["faulted"]["beat_cut"] = _wav(0.9)
    with pytest.raises(intro_trap.Refused, match="pass mark"):
        intro_pairs.run(tmp_path, 1.0)
    assert len(listener.calls) == 44


def test_one_dear_request_of_the_first_four_stops_the_trial_for_good(tmp_path, clips, monkeypatch):
    listener = _listener(monkeypatch, lambda p, levels: "neither", cost=0.021, worst=0.033)
    for _ in range(2):
        found = intro_pairs.run(tmp_path, 1.0)
        assert len(listener.calls) == 4 == found["requests"] and "first 4" in found["stopped"] and not found["passed"]
        assert found["cost_usd"] == pytest.approx(4 * 0.021)


def test_the_cap_holds_and_refuses_over_one_dollar(tmp_path, clips, monkeypatch):
    listener = _listener(monkeypatch, lambda p, levels: "neither", cost=0.015, worst=0.033)
    for cap in (0.0, 1.01, 8.0):
        with pytest.raises(intro_trap.Refused, match="run-cap-usd"):
            intro_pairs.run(tmp_path, cap)
    assert not listener.calls and not (tmp_path / "pairs").exists()
    found = intro_pairs.run(tmp_path, 0.1)
    assert "cap" in found["stopped"] and found["cost_usd"] <= 0.1 and len(listener.calls) == 5 and not found["passed"]


def test_an_unreadable_answer_is_charged_and_not_asked_again(tmp_path, clips, monkeypatch):
    listener = _listener(monkeypatch, lambda p, levels: "both", worst=0.01)
    found = intro_pairs.run(tmp_path, 1.0)
    assert found["requests"] == 44 and not any(r["heard"] for r in found["rows"]) and not found["passed"]
    intro_pairs.run(tmp_path, 1.0)
    assert len(listener.calls) == 44


def test_a_listener_that_is_off_sends_and_records_nothing(tmp_path, clips, monkeypatch):
    listener = _listener(monkeypatch, lambda p, levels: "neither")
    monkeypatch.setenv("DJAI_EAR_AUDIT", "0")
    found = intro_pairs.run(tmp_path, 1.0)
    assert not listener.calls and found["requests"] == 0 and found["stopped"] and found["cost_usd"] == 0


@pytest.mark.parametrize("kind, choose, result", [
    ("beat", ("finished", "finished"), "confirmed"), ("beat", ("reference", "reference"), "not_confirmed"),
    ("level", ("reference", "reference"), "confirmed"), ("voice", ("1", "1"), "not_confirmed"),
    ("voice", ("neither", "neither"), "not_confirmed"),
])
def test_confirm_asks_both_orders(tmp_path, monkeypatch, kind, choose, result):
    said = iter(choose)

    def reply(prompt, levels):
        word = next(said)
        return word if word in ("1", "neither") else str(levels.index(0.1 if word == "finished" else 0.2) + 1)

    listener = _listener(monkeypatch, reply)
    door = intro_ear.Door(tmp_path, "song", "pairs", 1.0, 1.0)
    assert intro_pairs.confirm(_wav(0.1), _wav(0.2), kind, door) == result and len(listener.calls) == 2


def test_confirm_raises_when_not_heard(tmp_path, monkeypatch):
    _listener(monkeypatch, lambda p, levels: "both")
    with pytest.raises(ear_audit.EarUnavailable):
        intro_pairs.confirm(_wav(0.1), _wav(0.2), "beat", intro_ear.Door(tmp_path, "song", "pairs", 1.0, 1.0))


def test_the_command_needs_the_cap(tmp_path, clips, monkeypatch, capsys):
    listener = _listener(monkeypatch, _truthful(clips))
    for caps in ([], ["--run-cap-usd", "2"]):
        with pytest.raises(SystemExit) as stop:
            cli.main(["intros", "trap", "--pairs", "--out", str(tmp_path), *caps])
        assert stop.value.code == 2 and "--run-cap-usd" in capsys.readouterr().err
    assert not listener.calls
    cli.main(["intros", "trap", "--pairs", "--out", str(tmp_path), "--run-cap-usd", "1"])
    assert len(listener.calls) == 44


def test_the_made_set_has_every_clip_and_the_reference_is_the_file_where_nothing_was_done():
    made = intro_pair_set.build()
    assert len(made) == 2
    for song in made:
        for fault in intro_pairs.KIND_OF:
            (want, rate), (plain, _), (bad, _) = (sf.read(io.BytesIO(song[g][fault]))
                                                  for g in ("reference", "untouched", "faulted"))
            assert len(want) == len(plain) == len(bad) and 3.9 < len(want) / rate < 4.9
            level = 20 * np.log10(np.std(plain) / np.std(want))
            assert abs(level) < 1.0 and np.corrcoef(want, plain)[0, 1] > 0.98, fault
            assert np.abs(bad - plain).max() > 0.02 and np.abs(bad).max() < 0.99, fault
            if fault == "level_jump":
                assert 20 * np.log10(np.std(bad) / np.std(want)) == pytest.approx(6.0, abs=0.7)
