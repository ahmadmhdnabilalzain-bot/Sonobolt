"""The exam that compares the engine's judges with the owner's verdicts (DJAI-510)."""
import json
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


def _song(name, verdict, song):
    return ve.Case(name, Path("x.mp3"), verdict, 120.0, 8, "", song)


def test_versions_of_one_song_make_pairs_and_the_requests_are_counted():
    cases = [_song("a", "accepted", "s1"), _song("b", "rejected", "s1"), _song("c", "rejected", "s1"), _case("d", "accepted")]
    assert [(x.id, y.id) for x, y in ve.pairs(cases)] == [("a", "b"), ("a", "c")]
    assert ve.requests_needed(cases, ["checks"]) == 0
    assert ve.requests_needed(cases, ["dj"]) == 4 + 2 * 2
    assert ve.requests_needed(cases, ["dj", "dj+reviewer"]) == 4 * 2 + 2 * 4
    assert ve.requests_needed(cases, ["reviewer"]) == 4 + 2 * 2


def test_the_reviewer_is_trusted_more_only_at_six_to_none_or_eight_to_one():
    cases = [_case(str(i), "rejected") for i in range(9)] + [_case("ok", "accepted")]
    alone = {c.id: {"passes": True} for c in cases}

    def flipped(n, wrong):
        out = {c.id: {"passes": False if int(c.id) < n else True} for c in cases[:9]}
        return {**out, "ok": {"passes": not wrong}}

    assert ve.changed(cases, alone, flipped(5, False))["trusted"] is False
    assert ve.changed(cases, alone, flipped(6, False))["trusted"] is True
    assert ve.changed(cases, alone, flipped(7, True))["trusted"] is False
    assert ve.changed(cases, alone, flipped(8, True))["trusted"] is True
    assert ve.changed(cases, alone, {})["changed_right"] == []


def _files(tmp_path):
    import numpy as np
    import soundfile as sf

    t = np.arange(int(26 * 44100)) / 44100
    for name, freq in (("good", 220), ("bad", 330)):
        sf.write(tmp_path / f"{name}.wav", 0.3 * np.sin(2 * np.pi * freq * t), 44100)
    path = tmp_path / "m.csv"
    path.write_text("id,file,verdict,bpm,intro_bars,fault,song\n"
                    "g,good.wav,accepted,120,8,,s\nb,bad.wav,rejected,120,8,XQZFAULT,s\n", encoding="utf-8")
    return path


def test_the_plan_says_how_many_requests_and_sends_nothing(tmp_path, monkeypatch, capsys):
    from djai.lean import ear_audit
    monkeypatch.setattr(ear_audit, "ask_gemini", lambda *a, **k: pytest.fail("sent"))
    assert ve.main([str(_files(tmp_path)), "--judge", "dj", "dj+reviewer", "--plan"]) == 0
    assert "2 files, 1 pairs, 8 requests" in capsys.readouterr().out


def test_the_exam_runs_both_judges_with_as_many_requests_as_it_said(tmp_path, monkeypatch, capsys):
    from djai.lean import ear_audit

    sent = []

    def fake(model, wav, prompt, tries, read, **limits):
        sent.append((wav, prompt))
        fault = '{"bar":2,"what":"loop","severity":4,"symptom":"loop_obvious"}' if "did not make it" in prompt else ""
        text = ('{"recording_1":"a","recording_2":"b","better":"same"}' if '"recording_1"' in prompt
                else f'{{"bars":["1: x"],"faults":[{fault}],"better":0,"problems":[],"play_it":true}}')
        return read({"choices": [{"message": {"content": text}}]}), {"attempts": 1}

    monkeypatch.setattr(ear_audit, "ask_gemini", fake)
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "1")
    ve.judge_by_dj.cache_clear()
    ve.pair_by_dj.cache_clear()
    ve.judge_by_reviewer.cache_clear()
    ve.pair_by_reviewer.cache_clear()
    out = tmp_path / "r.json"
    ve.main([str(_files(tmp_path)), "--judge", "dj+reviewer", "--out", str(out)])
    result = json.loads(out.read_text())
    assert len(sent) == 8
    assert not any("XQZFAULT" in prompt or "\nCase: " in prompt for _, prompt in sent)
    assert result["dj"]["score"]["passed"] == 1 and result["dj+reviewer"]["score"]["caught"] == 1
    assert result["reviewer"]["score"]["caught"] == 1 and result["reviewer"]["score"]["passed"] == 0   # apart
    assert result["reviewer"]["answers"]["g"]["evidence"] == "single file, weak evidence"
    assert result["changed"] == {"changed_right": ["b"], "changed_wrong": ["g"], "trusted": False}
    assert result["dj"]["pairs"] == result["dj+reviewer"]["pairs"] == {"g>b": "undecided"}
    assert "not proven" in capsys.readouterr().out


def _built(folder, stem, name, bpm=100):
    folder.mkdir(exist_ok=True)
    (folder / name).write_bytes(b"x")
    (folder / f"{stem}_qa.json").write_text(json.dumps({"song": f"{stem}.mp3", "bpm": bpm, "intro_bars": 8,
                                                        "output": {"name": name}}), encoding="utf-8")


def test_a_manifest_is_made_from_ids_and_verdicts_and_the_built_files(tmp_path):
    _built(tmp_path / "a", "02", "02 - A - B.mp3")
    _built(tmp_path / "b", "02b", "02b.mp3", 96)
    _built(tmp_path / "a", "20", "20 - C - D.mp3")
    verdicts = tmp_path / "v.csv"
    verdicts.write_text("id,verdict,fault\n02,accepted,\n02b,rejected,late\n20,accepted,\n", encoding="utf-8")
    out = tmp_path / "m.csv"
    assert ve.main([str(out), "--make-manifest", str(verdicts), "--builds", str(tmp_path / "a"), str(tmp_path / "b")]) == 0
    cases = ve.read_manifest(out)
    assert [(c.id, c.verdict, c.bpm, c.song) for c in cases] == [
        ("02", "accepted", 100, "2"), ("02b", "rejected", 96, "2"), ("20", "accepted", 100, "20")]
    assert len(ve.pairs(cases)) == 1


def test_a_manifest_is_refused_for_an_unknown_or_doubled_id_and_inside_git(tmp_path):
    _built(tmp_path / "a", "02", "02 - A - B.mp3")
    verdicts = tmp_path / "v.csv"
    verdicts.write_text("id,verdict\n07,accepted\n", encoding="utf-8")
    with pytest.raises(ValueError, match="0 built files"):
        ve.make_manifest(verdicts, [tmp_path / "a"], tmp_path / "m.csv")
    _built(tmp_path / "b", "02", "02 - A - B.mp3")
    verdicts.write_text("id,verdict\n02,accepted\n", encoding="utf-8")
    with pytest.raises(ValueError, match="2 built files"):
        ve.make_manifest(verdicts, [tmp_path / "a", tmp_path / "b"], tmp_path / "m.csv")
    (tmp_path / ".git").mkdir()
    with pytest.raises(ValueError, match="Git"):
        ve.make_manifest(verdicts, [tmp_path / "a"], tmp_path / "m.csv")
