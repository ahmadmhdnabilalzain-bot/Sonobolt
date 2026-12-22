"""The scoreboard: scoring rules, aggregation, selection, resume and the report. No network, no models, no audio."""
import json

import pytest

from tools.analysis import cases as C
from tools.analysis import engine_run as E
from tools.analysis import scoreboard as B
from tools.analysis import scoring as S

EVERYTHING = C.PREDICTION_KEYS
BEATS = [i * 0.5 for i in range(64)]                       # 120 BPM, 4/4


def case(**kw):
    base = {"id": "a", "dataset": "d", "split": "tune", "audio": "x.wav", "duration_s": 32.0, "bpm": 120.0,
            "beats": BEATS, "downbeats": BEATS[::4], "key": "A minor"}
    base.update(kw)
    return base


def pred(**kw):
    return {**C.empty_prediction(), **kw}


def test_perfect_answer_scores_full_marks():
    s = S.score(case(), pred(bpm=120.0, beats=BEATS, downbeats=BEATS[::4], key="A minor"), EVERYTHING)
    assert s["tempo_005"] == s["beat_f70"] == s["beat_f20"] == s["beat1"] == s["key_exact"] == 1.0
    assert s["grid_offset_ms"] == pytest.approx(0) and s["grid_drift_ms"] == pytest.approx(0, abs=1e-6)


def test_tempo_tolerance_and_double():
    assert S.score(case(), pred(bpm=120.049), EVERYTHING)["tempo_005"] == 1.0
    near = S.score(case(), pred(bpm=120.06), EVERYTHING)
    assert near["tempo_005"] == 0.0 and near["tempo_4pct"] == 1.0
    assert S.score(case(), pred(bpm=240.0), EVERYTHING)["tempo_half_double"] == 1.0


def test_offset_and_drift_are_measured_apart():
    late = [t + 0.01 for t in BEATS]
    offset, drift = S.offset_and_drift(BEATS, late)
    assert offset == pytest.approx(10) and drift == pytest.approx(0, abs=1e-6)
    stretched = [t * 1.001 for t in BEATS]                   # 31.5 ms late at the last beat
    assert S.offset_and_drift(BEATS, stretched)[1] == pytest.approx(31.5, rel=0.01)


def test_no_answer_is_a_miss_but_no_capability_is_not_counted():
    missing = S.score(case(), pred(), EVERYTHING)
    assert missing["tempo_005"] == 0.0 and missing["beat_f70"] == 0.0 and missing["key_exact"] == 0.0
    assert missing["grid_offset_ms"] is None
    assert set(S.score(case(), pred(), {"bpm"})) == {"tempo_005", "tempo_4pct", "tempo_half_double"}


def test_unlabelled_values_are_not_scored():
    s = S.score(case(bpm=None, key=None), pred(bpm=100.0, key="C major"), EVERYTHING)
    assert "tempo_005" not in s and "key_exact" not in s


def test_labels_scored_only_for_engine_vocabulary():
    secs = [[0.0, "intro"], [16.0, "chorus"]]
    p = pred(sections=secs)
    assert S.score(case(sections=secs, section_labels="engine"), p, EVERYTHING)["section_label"] == 1.0
    letters = S.score(case(sections=[[0.0, "A"], [16.0, "B"]], section_labels="other"), p, EVERYTHING)
    assert "section_label" not in letters and letters["boundary_f05"] == 1.0


def test_vocal_scores():
    good = S.vocal_scores([[1.0, 3.0]], [[1.0, 3.0]], 10.0)
    assert good["vocal_f"] == 1.0 and good["vocal_onset"] == 1.0
    assert S.vocal_scores([], [[0.0, 2.0]], 10.0) == {"vocal_false_s": pytest.approx(2.0)}


def test_aggregate_uses_median_for_ms_and_counts_songs():
    agg = S.aggregate([{"grid_offset_ms": -2.0, "beat1": 1.0}, {"grid_offset_ms": 40.0, "beat1": 0.0},
                       {"grid_offset_ms": 4.0}])
    assert agg["grid_offset_ms"] == {"value": 4.0, "n": 3}
    assert agg["beat1"] == {"value": 0.5, "n": 2}


def test_case_validation():
    with pytest.raises(C.CaseError):
        C.validate(case(split="test"))
    with pytest.raises(C.CaseError):
        C.validate(case(id="../x"))
    with pytest.raises(C.CaseError):
        C.validate(case(beats=[1.0, 0.5]))


def test_select_alternates_splits_and_is_stable():
    cs = [case(id=f"{i:02d}", split="tune" if i < 5 else "heldout") for i in range(10)]
    assert [c["id"] for c in B.select(cs, {None: 4})] == ["00", "01", "05", "06"]
    assert [c["id"] for c in B.select(cs, {None: 4, "d": 2})] == ["00", "05"]
    assert B.select(cs, {}) == cs
    assert B.parse_limits(["12", "guitarset=24"]) == {None: 12, "guitarset": 24}


def test_resume_needs_same_engine_audio_and_no_error():
    done = {"fingerprint": "f", "audio_sha256": "s", "errors": {}}
    assert B.is_current(done, "f", "s")
    assert not B.is_current(done, "other", "s")
    assert not B.is_current({**done, "errors": {"analyze": "boom"}}, "f", "s")
    assert not B.is_current(None, "f", "s")


def test_fingerprint_changes_with_engine_code(tmp_path):
    (tmp_path / "a.py").write_text("x = 1")
    first = E.engine_fingerprint(tmp_path)
    (tmp_path / "a.py").write_text("x = 2")
    assert E.engine_fingerprint(tmp_path) != first


def test_vocal_spans_merge_words_into_lines():
    words = [{"start_s": 1.0, "end_s": 1.5}, {"start_s": 1.8, "end_s": 2.0}, {"start_s": 5.0, "end_s": 6.0}]
    assert E.vocal_spans(words) == [[1.0, 2.0], [5.0, 6.0]]


def test_score_only_writes_report_from_cached_results(tmp_path):
    data, out = tmp_path / "data", tmp_path / "out"
    (data / "audio").mkdir(parents=True)
    (data / "audio" / "a.wav").write_bytes(b"not decoded in this test")
    C.write_case(data, case(audio="audio/a.wav"))
    C.write_case(data, case(id="b", split="heldout", audio="audio/a.wav"))
    loaded = C.load_cases(data)
    path = B.result_path(out, B.ENGINE, loaded[0])
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"prediction": pred(bpm=120.0, beats=BEATS), "errors": {}}))
    assert B.main(["--data", str(data), "--out", str(out), "--score-only"]) == 0
    report = json.loads((out / "scoreboard.json").read_text())
    metrics = report["programs"]["engine"]["groups"]["all"]["metrics"]
    assert metrics["tempo_005"] == {"value": 0.5, "n": 2}          # the song without a result is a miss
    assert "| tempo within 0.05 BPM | 50.0 % (2) |" in (out / "scoreboard.md").read_text()


def test_comparator_failure_is_a_recorded_miss(tmp_path):
    res = B.run_comparator("false", "librosa", str(tmp_path / "a.wav"))
    assert res["prediction"] is None and res["errors"]


def test_beat1_skips_a_downbeat_at_the_very_start_of_the_file():
    """A right bar phase must not score as wrong because nothing can be detected at sample 0."""
    case = {"downbeats": [0.0, 2.0, 4.0]}
    right = S.score(case, {"downbeats": [2.01, 4.01], "beats": [0.5, 2.01]}, {"downbeats"})
    wrong = S.score(case, {"downbeats": [0.5, 2.5], "beats": [0.5, 2.0]}, {"downbeats"})
    assert right["beat1"] == 1.0
    assert wrong["beat1"] == 0.0


def test_beat1_keeps_the_first_downbeat_when_a_beat_was_found_there():
    case = {"downbeats": [0.0, 2.0]}
    got = S.score(case, {"downbeats": [0.02, 4.0], "beats": [0.02, 1.0, 2.0]}, {"downbeats"})
    assert got["beat1"] == 1.0
