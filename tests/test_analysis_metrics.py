"""Table tests for tests/analysis_metrics.py (hand-made values from the formulas in its docstring), plus the
check that the oracle stays independent of the code it judges."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

import analysis_metrics as M


def test_window_scales_with_duration():
    lo, hi = M.bpm_window(128.0, 134.0)
    assert abs((hi - lo) / 2 - 0.0205) < 0.0005 and lo < 128.0 < hi
    lo2, hi2 = M.bpm_window(128.0, 30.0)
    assert hi2 - lo2 > 4 * (hi - lo)                                   # a shorter clip allows a wider range
    with pytest.raises(ValueError):
        M.bpm_window(128.0, 0.01)


@pytest.mark.parametrize("est,ok", [(128.0, True), (128.02, True), (128.05, False), (127.98, True), (127.9, False)])
def test_the_study_table_128_over_134_s(est, ok):
    assert M.bpm_ok(est, 128.0, 134.0) is ok


def test_each_accepted_ratio_is_reported_separately():
    truth, d = 120.0, 134.0
    got = {M.bpm_match(truth * float(r), truth, d) for r in M.RATIOS}
    assert got == set(M.RATIO_LABELS)                                   # every accepted ratio gets its own label
    assert M.bpm_match(120.0, 120.0, d) == "1" and M.bpm_match(240.0, 120.0, d) == "2"
    assert M.bpm_match(80.0, 120.0, d) == "2/3" and M.bpm_match(90.0, 120.0, d) == "3/4"
    assert M.bpm_match(150.0, 120.0, d) is None                         # 5/4 is not accepted
    assert M.bpm_match(240.0, 120.0, d, allow=(M.Fraction(1),)) is None


def test_phase_on_off_and_wrong_with_wrapping():
    p = 0.5
    assert M.phase_class(10.010, 10.0, p) == "on" and M.phase_class(9.995, 10.0, p) == "on"
    assert M.phase_class(10.0 + p - 0.005, 10.0, p) == "on"             # wraps: one period minus 5 ms is 5 ms early
    assert M.phase_class(10.25, 10.0, p) == "off" and M.phase_class(10.26, 10.0, p) == "off"
    assert M.phase_class(10.10, 10.0, p) == "wrong"
    assert M.phase_class(10.04, 10.0, p, tol_s=M.CLOSE_S) == "on"       # the 102 ms tolerance


def test_off_beat_is_never_counted_as_correct():
    assert M.phase_correct(10.01, 10.0, 0.5) and not M.phase_correct(10.25, 10.0, 0.5)
    s = M.summarise([{"bpm_candidates": [128.0], "truth_bpm": 128.0, "dur_s": 134.0, "phase_est_s": 10.25,
                      "truth_phase_s": 10.0, "period_s": 60 / 128}])
    assert s["phase"] == {"wrong": 1} or s["phase"] == {"off": 1}


def test_top_k_rank_and_summary_counts():
    d = 134.0
    assert M.top_k_rank([64.0, 100.0, 128.0], 128.0, d, allow=(M.Fraction(1),)) == 3
    assert M.top_k_rank([64.0, 100.0, 128.0], 128.0, d, k=2, allow=(M.Fraction(1),)) is None
    assert M.top_k_rank([64.0, 100.0, 128.0], 128.0, d) == 1            # 64 = 1/2 is accepted by default
    rows = [{"bpm_candidates": [128.0, 90.0], "truth_bpm": 128.0, "dur_s": d},
            {"bpm_candidates": [64.0], "truth_bpm": 128.0, "dur_s": d},
            {"bpm_candidates": [100.0, 110.0, 128.01], "truth_bpm": 128.0, "dur_s": d},
            {"bpm_candidates": [128.08], "truth_bpm": 128.0, "dur_s": d}]
    s = M.summarise(rows)
    assert s["n"] == 4 and s["bpm"] == {"1": 1, "1/2": 1, "none": 2} and s["top1"] == 2 and s["top3"] == 3
    assert s["wrong_bpm"] == 2 and s["bpm_close"] == 1                   # 128.08 is inside the 102 ms window but not the 21.5 ms one; 100.0 is in neither


def test_the_oracle_does_not_import_the_code_it_judges():
    tree = ast.parse((Path(__file__).parent / "analysis_metrics.py").read_text(encoding="utf-8"))
    mods = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    mods += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    assert not [m for m in mods if "djai" in m or "grid" in m]
