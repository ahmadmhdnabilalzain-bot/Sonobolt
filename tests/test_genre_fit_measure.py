import json

import numpy as np
import pytest

from djai.lean.genre_fit import measure as m


def synth(n_per=40, classes=("house", "techno", "pop"), noise=0.6, seed=0, windows=1, artists_per=10):
    rng = np.random.default_rng(seed)
    rows = []
    for ci, c in enumerate(classes):
        for i in range(n_per):
            base = np.eye(len(classes))[ci] + rng.normal(0, noise, len(classes))
            for w in range(windows):
                s = base + rng.normal(0, 0.1, len(classes))
                rows.append({"id": f"{c}{i}", "artist": f"{c}-a{i % artists_per}", "label": c,
                             "scores": dict(zip(classes, s.tolist()))})
    return rows


def test_wilson_known_value():
    lo, hi = m.wilson(30, 64)
    assert 0.34 < lo < 0.36 and 0.58 < hi < 0.60
    assert m.wilson(0, 0) == (0.0, 1.0)
    assert m.wilson(10, 10)[1] == 1.0


def test_bootstrap_by_group_matches_closed_form_roughly():
    rng = np.random.default_rng(1)
    ok = rng.random(300) < 0.6
    groups = np.repeat(np.arange(100), 3)
    r = m.bootstrap_by_group(lambda idx: float(ok[idx].mean()), groups, n_boot=400)
    lo, hi = m.wilson(int(ok.sum()), 300)
    assert abs(r["lo"] - lo) < 0.03 and abs(r["hi"] - hi) < 0.03
    assert r["n_groups"] == 100


def test_group_split_is_artist_disjoint_and_deterministic():
    rows = synth()
    a = m.group_split(rows, seed=3)
    assert a == m.group_split(rows, seed=3)
    assert sum(len(v) for v in a.values()) == len({r["id"] for r in rows})
    split_of = {t: s for s, ids in a.items() for t in ids}
    tagged = [{**r, "split": split_of[r["id"]]} for r in rows]
    m.assert_artist_disjoint(tagged)
    assert all(a[s] for s in m.SPLITS)


def test_leak_check_fails_when_one_artist_in_train_and_test():
    rows = synth()
    split_of = {t: s for s, ids in m.group_split(rows).items() for t in ids}
    tagged = [{**r, "split": split_of[r["id"]]} for r in rows]
    victim = next(r for r in tagged if r["split"] == "train")
    leaker = next(r for r in tagged if r["split"] == "test")
    leaker["artist"] = victim["artist"]
    with pytest.raises(m.LeakageError, match="more than one split"):
        m.assert_artist_disjoint(tagged)
    with pytest.raises(m.LeakageError):
        m.evaluate(tagged)


def test_missing_artist_cannot_pass_the_check():
    with pytest.raises(m.LeakageError, match="no artist"):
        m.assert_artist_disjoint([{"id": "a", "artist": "", "label": "x", "scores": {}, "split": "test"}])


def test_artist_check_is_case_insensitive():
    rows = [{"id": "1", "artist": "Amr Diab", "split": "train"}, {"id": "2", "artist": "amr diab", "split": "test"}]
    with pytest.raises(m.LeakageError):
        m.assert_artist_disjoint(rows)


def test_aggregate_windows_modes():
    w = np.array([[5.0, 0, 0], [0, 4.0, 0], [0, 4.0, 0]])
    assert m.aggregate_windows(w, "vote").tolist() == pytest.approx([1 / 3, 2 / 3, 0])
    assert m.aggregate_windows(w, "mean_prob").argmax() == 1
    valid = np.array([False, True, True])
    assert m.aggregate_windows(w, "mean_logit", valid).argmax() == 1
    assert m.aggregate_windows(w, "vote", np.zeros(3, bool)).sum() == pytest.approx(1.0)   # all-invalid falls back


def test_auc_and_f1_basics():
    assert m.auc_binary(np.array([3.0, 2.0]), np.array([1.0, 0.0])) == 1.0
    assert m.auc_binary(np.array([1.0]), np.array([1.0])) == 0.5
    assert np.isnan(m.auc_binary(np.array([]), np.array([1.0])))
    y = np.array([0, 0, 1, 1])
    assert m.macro_f1(y, y, 3) == 1.0          # class 2 absent: not averaged
    assert m.macro_f1(y, np.array([1, 1, 0, 0]), 2) == 0.0


def test_evaluate_report_shape_and_values():
    rows = synth(n_per=40, windows=1)
    rep = m.evaluate(rows, n_boot=100)
    assert rep["n_tracks"] == 120 and rep["n_artists"] == 30
    assert rep["top1"]["value"] > 0.7 and rep["top3"]["value"] == 1.0          # 3 classes: top-3 is always a hit
    lo, hi = rep["top1"]["wilson"]
    assert lo < rep["top1"]["value"] < hi
    assert rep["macro_f1"]["lo"] <= rep["macro_f1"]["point"] <= rep["macro_f1"]["hi"]
    assert rep["classes"]["sha256"] == m.class_manifest(["house", "pop", "techno"])["sha256"]
    assert rep["per_class"]["house"]["reported"] and 0.8 < rep["per_class"]["house"]["auc"] <= 1.0
    cm = np.array(rep["confusion"]["matrix"])
    assert cm.sum() == 120 and np.trace(cm) / 120 == pytest.approx(rep["top1"]["value"], abs=1e-3)
    cov = rep["coverage_vs_accuracy"]
    assert cov[0]["coverage"] == 1.0 and cov[-1]["coverage"] < cov[0]["coverage"]
    assert cov[-1]["accuracy"] >= cov[0]["accuracy"]                            # higher margin, higher accuracy
    assert {"wall_s_per_track", "decodes_per_track", "peak_rss_mb"} <= set(rep["cost"])
    json.dumps(rep)


def test_small_class_reports_no_number():
    rows = synth(n_per=12, artists_per=4)
    rep = m.evaluate(rows, n_boot=50)
    pc = rep["per_class"]["house"]
    assert pc["reported"] is False and "n too small" in pc["note"] and "auc" not in pc
    assert pc["n_tracks"] == 12 and pc["n_artists"] == 4


def test_windows_are_aggregated_per_track():
    rows = synth(n_per=20, windows=4)
    assert len(rows) == 240
    rep = m.evaluate(rows, n_boot=50)
    assert rep["n_tracks"] == 60                          # one count per track, not per window
    assert rep["cost"]["tracks"] == 60


def test_windows_that_disagree_on_label_raise():
    rows = [{"id": "t", "artist": "a", "label": "x", "scores": {"x": 1.0, "y": 0.0}},
            {"id": "t", "artist": "a", "label": "y", "scores": {"x": 1.0, "y": 0.0}}]
    with pytest.raises(ValueError, match="disagree"):
        m.tracks_from_rows(rows, ["x", "y"])


def test_cli_csv_to_json_and_leak_exit_code(tmp_path, capsys):
    rows = synth(n_per=35, artists_per=7)
    split_of = {t: s for s, ids in m.group_split(rows, seed=1).items() for t in ids}
    classes = ["house", "pop", "techno"]
    head = "id,artist,label,split," + ",".join(f"score_{c}" for c in classes)

    def write(path, fix=None):
        lines = [head]
        for r in rows:
            artist = r["artist"]
            if fix and r["id"] == fix[0]:
                artist = fix[1]
            lines.append(",".join([r["id"], artist, r["label"], split_of[r["id"]]] + [str(r["scores"][c]) for c in classes]))
        path.write_text("\n".join(lines), encoding="utf-8")

    ok = tmp_path / "in.csv"
    write(ok)
    out = tmp_path / "out.json"
    assert m.main([str(ok), str(out), "--n-boot", "50"]) == 0
    rep = json.loads(out.read_text())
    assert rep["split"]["artist_disjoint_checked"] and rep["split"]["evaluated"] == "test"
    train_artist = next(r["artist"] for r in rows if split_of[r["id"]] == "train")
    test_id = next(r["id"] for r in rows if split_of[r["id"]] == "test")
    bad = tmp_path / "bad.csv"
    write(bad, (test_id, train_artist))
    assert m.main([str(bad), str(tmp_path / "x.json"), "--n-boot", "50"]) == 2
    assert "LEAKAGE" in capsys.readouterr().err and not (tmp_path / "x.json").exists()


def test_json_input_and_unknown_label(tmp_path):
    p = tmp_path / "r.json"
    p.write_text(json.dumps(synth(n_per=3)), encoding="utf-8")
    assert len(m.load_rows(p)) == 9
    with pytest.raises(ValueError, match="not in the class list"):
        m.evaluate(synth(n_per=3), classes=["house", "techno"])


def test_cost_tracker_counts_stages_and_decodes():
    c = m.CostTracker()
    with c.stage("decode"):
        c.count_decode()
    c.count_track(2)
    b = c.block()
    assert b["decodes_per_track"] == 0.5 and "decode" in b["wall_s_total"] and b["peak_rss_mb"] > 0
