"""The exam that compares the engine's judges with the owner's verdicts (DJAI-510)."""
from pathlib import Path

import pytest

from tools.qa import verdict_exam as ve


def _case(name, verdict):
    return ve.Case(name, Path("x.mp3"), verdict, 120.0, 8, "")


def test_a_judge_is_right_when_it_fails_what_he_rejected_and_passes_what_he_accepted():
    cases = [_case("a", "accepted"), _case("b", "accepted"), _case("c", "rejected"), _case("d", "rejected"), _case("e", "rejected")]
    answers = {k: {"passes": v} for k, v in {"a": True, "b": False, "c": False, "d": True, "e": None}.items()}
    s = ve.score(cases, answers)
    assert (s["caught"], s["rejected"], s["missed"]) == (1, 2, ["d"])
    assert (s["passed"], s["accepted"], s["false_alarm"]) == (1, 2, ["b"])
    assert s["not_judged"] == ["e"]            # a file nobody heard is no agreement


def test_passing_everything_is_worth_no_more_than_a_coin():
    cases = [_case("a", "accepted"), _case("b", "accepted"), _case("c", "rejected")]
    assert ve.score(cases, {c.id: {"passes": True} for c in cases})["balanced"] == 0.5
    assert ve.score(cases[:2], {c.id: {"passes": True} for c in cases})["balanced"] is None


def test_what_only_code_found_is_not_credited_to_the_model(monkeypatch):
    from djai.lean import ear_audit
    found = [{"type": "click", "status": "measured only"}, {"type": "off_beat", "status": "confirmed"}]
    monkeypatch.setattr(ear_audit, "verify", lambda *a, **k: {"status": "heard_faults", "findings": found})
    answer = ve.judge_by_ear(_case("a", "rejected"))
    assert answer["why"] == ["click", "off_beat"] and answer["heard"] == ["off_beat"] and answer["passes"] is False


@pytest.mark.parametrize("rows, says", [
    ("a,x.mp3,good,120,8,", "verdict"), ("a,none.mp3,accepted,120,8,", "no file"),
    ("a,x.mp3,accepted,120,8,\na,x.mp3,rejected,120,8,", "twice")])
def test_a_manifest_with_a_bad_row_is_refused(tmp_path, rows, says):
    (tmp_path / "x.mp3").write_bytes(b"")
    path = tmp_path / "m.csv"
    path.write_text(f"id,file,verdict,bpm,intro_bars,fault\n{rows}\n", encoding="utf-8")
    with pytest.raises(ValueError, match=says):
        ve.read_manifest(path)
