import json

import numpy as np
import pytest

from djai.lean.genre_fit import calibrate as cal
from djai.lean.genre_fit.measure import class_manifest

SHA = class_manifest(["a", "b"])["sha256"]


def synth_margin_acc(n=2000, seed=0):
    """Accuracy rises with margin: P(correct) = 0.5 + 0.5 * min(margin / 0.6, 1)."""
    rng = np.random.default_rng(seed)
    mg = rng.random(n) * 0.6
    ok = rng.random(n) < 0.5 + 0.5 * np.minimum(mg / 0.6, 1)
    return mg, ok


def test_ece_perfect_and_bad():
    rng = np.random.default_rng(0)
    c = rng.random(20000)
    assert cal.ece(c, rng.random(20000) < c) < 0.02
    assert cal.ece(np.full(100, 0.9), np.zeros(100)) == pytest.approx(0.9)
    assert cal.ece(np.full(100, 0.5), np.arange(100) % 2) == pytest.approx(0.0)


def test_risk_coverage_monotone_for_informative_margin():
    mg, ok = synth_margin_acc()
    rc = cal.risk_coverage(mg, ok)
    assert rc[0]["coverage"] < rc[-1]["coverage"] == 1.0
    assert rc[0]["risk"] < rc[-1]["risk"]


def test_fit_thresholds_reaches_targets_and_orders_words():
    mg, ok = synth_margin_acc()
    t = cal.fit_thresholds(mg[:1000], ok[:1000], SHA, target_clear=0.85, target_likely=0.65)
    assert t["fitted"] and t["likely_margin"] <= t["clear_margin"]
    held = cal.check_words(t, mg[1000:], ok[1000:])
    assert held["clear"]["accuracy"] >= 0.85 and held["likely"]["accuracy"] >= 0.62
    assert held["clear"]["accuracy"] > held["likely"]["accuracy"] > held["unsure"]["accuracy"]
    assert cal.gate(t, mg[1000:], ok[1000:])["passed"]


def test_unreachable_target_keeps_hand_set_default():
    mg = np.linspace(0, 0.5, 200)
    ok = np.arange(200) % 2 == 0                               # 50 % right at every margin
    t = cal.fit_thresholds(mg, ok, SHA, target_clear=0.85, target_likely=0.65)
    assert t["fitted"] is False
    assert (t["clear_margin"], t["likely_margin"]) == (0.30, 0.15)
    assert t["fitted_words"] == {"clear": False, "likely": False}


def test_too_few_tracks_is_not_fitted():
    t = cal.fit_thresholds(np.ones(10), np.ones(10, bool), SHA, min_n=30)
    assert not t["fitted"]


def test_gate_fails_on_a_split_where_the_words_do_not_hold():
    mg, ok = synth_margin_acc()
    t = cal.fit_thresholds(mg, ok, SHA, target_clear=0.85, target_likely=0.65)
    rng = np.random.default_rng(5)
    shifted = rng.random(len(mg)) < 0.5                         # margin carries no information here
    g = cal.gate(t, mg, shifted)
    assert not g["passed"] and any("Wilson" in r for r in g["reasons"])


def test_gate_flags_collapsed_coverage():
    t = {"clear_margin": 0.99, "likely_margin": 0.2, "fitted_words": {"clear": True, "likely": False}, "targets": {"clear": 0.5, "likely": 0.5}}
    g = cal.gate(t, np.linspace(0, 1, 100), np.ones(100, bool), min_n=1)
    assert not g["passed"] and any("covers" in r for r in g["reasons"])


def test_default_until_fitted_file_exists(tmp_path):
    assert cal.load_thresholds(None)["clear_margin"] == 0.30 and cal.load_thresholds(None)["likely_margin"] == 0.15
    assert cal.load_thresholds(tmp_path / "missing.json")["fitted"] is False
    bad = tmp_path / "bad.json"
    bad.write_text("not json")
    assert cal.load_thresholds(bad)["fitted"] is False
    mg, ok = synth_margin_acc()
    t = cal.fit_thresholds(mg, ok, SHA)
    p = tmp_path / "t.json"
    cal.save_thresholds(p, t)
    assert cal.load_thresholds(p, SHA) == json.loads(p.read_text())
    assert cal.load_thresholds(p, "0" * 64)["fitted"] is False   # made for another class list
    unfitted = dict(t, fitted=False)
    cal.save_thresholds(p, unfitted)
    assert cal.load_thresholds(p)["clear_margin"] == 0.30


def test_word_for_and_rule_only_cap():
    d = cal.DEFAULT
    assert cal.word_for(0.31, d) == "clear" and cal.word_for(0.2, d) == "likely" and cal.word_for(0.05, d) == "unsure"
    for fam in ("arabic", "amapiano", "reggaeton", "afrobeats"):
        assert cal.word_for(0.9, d, fam) == "likely"             # capped at "Probably"
        assert cal.word_for(0.05, d, fam) == "unsure"
    assert cal.word_for(0.9, d, "house") == "clear"
    assert cal.word_text("likely") == "Probably"
