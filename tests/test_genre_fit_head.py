import json

import numpy as np
import pytest

from djai.lean.genre_fit import RULE_ONLY_FAMILIES, calibrate, embedding, head as H
from djai.lean.genre_fit import measure as m

CLASSES = ["house", "techno", "pop"]
DIM = 24


def tracks(n_per, seed, sep=1.5, windows=6, prefix="t", artist_prefix="a"):
    rng = np.random.default_rng(100)                     # same class means everywhere
    mu = rng.normal(size=(len(CLASSES), DIM)) * sep
    rng = np.random.default_rng(seed)
    W, L, A = {}, {}, {}
    for ci, c in enumerate(CLASSES):
        for i in range(n_per):
            tid = f"{prefix}{c}{i}"
            W[tid] = mu[ci] + rng.normal(size=DIM) * 0.8 + rng.normal(size=(windows, DIM))
            L[tid], A[tid] = c, f"{artist_prefix}-{c}-{i}"
    return W, L, A


def acc(head, W, L):
    return np.mean([head.classes[head.predict_track(W[t]).argmax()] == L[t] for t in W])


def test_head_learns_synthetic_clusters_and_generalises():
    tr, va = tracks(30, 1), tracks(15, 2, prefix="v", artist_prefix="b")
    h = H.fit_head(*tr, CLASSES, C=0.1, eval_artists=[va[2][t] for t in va[0]])
    assert h.meta["converged"] and h.meta["n_windows"] == 90 * 6
    assert acc(h, tr[0], tr[1]) > 0.9 and acc(h, va[0], va[1]) > 0.85


def test_standardisation_is_fitted_on_train_only():
    tr = tracks(10, 1)
    h = H.fit_head(*tr, CLASSES)
    X = np.concatenate(list(tr[0].values()))
    assert np.allclose(h.mean, X.mean(axis=0))
    other = tracks(10, 9, sep=5.0, prefix="o", artist_prefix="o")
    h2 = H.fit_head(*tr, CLASSES)
    h2.predict_track(other[0]["ohouse0"])
    assert np.allclose(h2.mean, h.mean)                  # predicting never refits the scaler


def test_tracks_are_aggregated_not_windows():
    tr = tracks(10, 1, windows=7)
    h = H.fit_head(*tr, CLASSES)
    p = h.predict_track(tr[0]["thouse0"])
    assert p.shape == (3,) and p.sum() == pytest.approx(1.0)
    assert h.log_proba_windows(tr[0]["thouse0"]).shape == (7, 3)


def test_training_with_a_shared_artist_is_refused():
    tr, va = tracks(8, 1), tracks(8, 2, prefix="v", artist_prefix="a")      # same artist names
    with pytest.raises(m.LeakageError):
        H.fit_head(*tr, CLASSES, eval_artists=[va[2][t] for t in va[0]])
    with pytest.raises(m.LeakageError):
        H.select_C(tr, va, CLASSES)


def test_select_C_returns_a_grid_value():
    tr, va = tracks(20, 1), tracks(10, 2, prefix="v", artist_prefix="b")
    best, losses = H.select_C(tr, va, CLASSES, grid=(0.01, 1.0))
    assert best in (0.01, 1.0) and set(losses) == {"0.01", "1.0"}


def test_rule_only_families_are_not_head_classes():
    tr = tracks(4, 1)
    for fam in RULE_ONLY_FAMILIES:
        with pytest.raises(ValueError, match="rule-based"):
            H.fit_head(*tr, CLASSES + [fam])


def test_missing_class_or_label_raises():
    W, L, A = tracks(4, 1)
    with pytest.raises(ValueError, match="no training track"):
        H.fit_head(W, L, A, CLASSES + ["rock"])
    with pytest.raises(ValueError, match="not in the head class list"):
        H.fit_head(W, L, A, ["house", "techno"])


def test_save_load_roundtrip_and_manifest(tmp_path):
    tr = tracks(10, 1)
    h = H.fit_head(*tr, CLASSES)
    h.fusion = {"weight": 0.5, "temperature": 0.25}
    p = tmp_path / "head.json"
    H.save_head(p, h)
    h2 = H.load_head(p, CLASSES)
    assert h2.classes == CLASSES and h2.fusion == h.fusion
    w = tr[0]["thouse0"]
    assert np.allclose(h.predict_track(w), h2.predict_track(w))
    with pytest.raises(ValueError, match="label order"):
        H.load_head(p, ["techno", "house", "pop"])                     # same labels, other order
    d = json.loads(p.read_text())
    d["class_manifest"]["classes"] = ["techno", "house", "pop"]
    p.write_text(json.dumps(d))
    with pytest.raises(ValueError, match="hash"):
        H.load_head(p)
    d["class_manifest"] = m.class_manifest(CLASSES + ["arabic"])
    p.write_text(json.dumps(d))
    with pytest.raises(ValueError):
        H.load_head(p)
    p.write_text(json.dumps({"kind": "other"}))
    with pytest.raises(ValueError, match="not a genre head"):
        H.load_head(p)


def test_load_from_config_path_and_env(tmp_path, monkeypatch):
    h = H.fit_head(*tracks(6, 1), CLASSES)
    p = tmp_path / "h.json"
    H.save_head(p, h)
    monkeypatch.delenv(H.ENV_PATH, raising=False)
    assert H.load_head_from_config({}) is None and H.load_head_from_config(None) is None
    assert H.load_head_from_config({"genre_head": str(p)}, CLASSES).classes == CLASSES
    monkeypatch.setenv(H.ENV_PATH, str(p))
    assert H.load_head_from_config({}).dim == DIM
    monkeypatch.setenv(H.ENV_PATH, str(tmp_path / "nope.json"))
    with pytest.raises(OSError):                                       # a set but wrong path is loud
        H.load_head_from_config({})


FULL = ["house", "techno", "pop", "arabic", "amapiano"]


def rule_scores_for(label, rng, strength):
    s = {c: float(rng.normal(0, 0.15)) for c in FULL}
    s[label] += strength
    return s


def test_fusion_without_head_equals_rule_distribution():
    rs = {"house": 1.0, "techno": 0.2, "pop": 0.1, "arabic": 0.0, "amapiano": 0.0}
    p = H.fuse(rs, FULL)
    assert p.sum() == pytest.approx(1.0) and FULL[int(p.argmax())] == "house"
    assert np.allclose(p, H.rule_probs(rs, FULL, 0.25))


def test_head_only_redivides_open_label_mass_and_leaves_rule_only_alone():
    h = H.fit_head(*tracks(20, 1), CLASSES)
    rs = {"house": 0.1, "techno": 0.1, "pop": 0.1, "arabic": 1.0, "amapiano": 0.2}
    w = tracks(1, 3, prefix="x")[0]["xhouse0"]
    rp = H.rule_probs(rs, FULL, 0.25)
    full = H.head_full(h, w, rp, FULL)
    assert full.sum() == pytest.approx(1.0)
    assert full[3] == rp[3] and full[4] == rp[4]                       # arabic / amapiano mass untouched
    assert full[:3].sum() == pytest.approx(rp[:3].sum())


def test_fitted_fusion_beats_rules_alone_on_validation():
    rng = np.random.default_rng(0)
    h = H.fit_head(*tracks(25, 1), CLASSES)
    va = tracks(25, 4, prefix="v", artist_prefix="b")
    ids = list(va[0])
    rules = [rule_scores_for(va[1][t], rng, 0.25) for t in ids]        # weak rule signal, noisy
    f = H.fit_fusion(rules, [va[0][t] for t in ids], [va[1][t] for t in ids], h, FULL)
    assert f["weight"] > 0.5 and f["val_log_loss_fused"] < f["val_log_loss_rule_only"]
    h.fusion = f
    right = np.mean([H.predict_family(r, FULL, h, va[0][t])["family"] == va[1][t] for r, t in zip(rules, ids)])
    right_rule = np.mean([H.predict_family(r, FULL, None, None)["family"] == va[1][t] for r, t in zip(rules, ids)])
    assert right > right_rule


def test_no_head_or_no_windows_or_zero_weight_is_rule_only():
    rs = {"house": 0.3, "techno": 0.9, "pop": 0.1, "arabic": 0.0, "amapiano": 0.0}
    h = H.fit_head(*tracks(8, 1), CLASSES)
    assert not H.predict_family(rs, FULL, None, None)["head_used"]
    assert not H.predict_family(rs, FULL, h, None)["head_used"]
    h.fusion = {"weight": 0.0, "temperature": 0.25}
    assert not H.predict_family(rs, FULL, h, np.zeros((2, DIM)))["head_used"]
    h.fusion = {"weight": 0.8, "temperature": 0.25}
    assert H.predict_family(rs, FULL, h, np.zeros((2, DIM)))["head_used"]


def test_rule_only_family_call_is_capped_at_probably():
    rs = {"house": 0.0, "techno": 0.0, "pop": 0.0, "arabic": 3.0, "amapiano": 0.0}
    out = H.predict_family(rs, FULL, None, None)
    assert out["family"] == "arabic" and out["margin"] > 0.30
    assert calibrate.word_for(out["margin"], calibrate.DEFAULT, out["family"]) == "likely"


def test_embedding_interface_checks():
    assert embedding.check_windows(np.ones(8)).shape == (1, 8)
    with pytest.raises(ValueError):
        embedding.check_windows(np.ones((0, 8)))
    with pytest.raises(ValueError, match="dimension"):
        embedding.check_windows(np.ones((2, 8)), 2048)
    with pytest.raises(ValueError, match="NaN"):
        embedding.check_windows(np.array([[np.nan, 1.0]]))
    assert np.linalg.norm(embedding.l2_normalise(np.array([3.0, 4.0]))) == pytest.approx(1.0)

    def fake_source(audio, rate):                                      # an EmbeddingSource: (n_windows, dim)
        return np.ones((6, embedding.EMBEDDING_DIM))
    assert embedding.check_windows(fake_source(np.zeros(10), 32000), embedding.EMBEDDING_DIM).shape == (6, 2048)


def test_full_pipeline_through_the_harness():
    """Head scores per held-out track -> measure.evaluate -> calibrate: the pieces work together on synthetic data."""
    h = H.fit_head(*tracks(30, 1), CLASSES, C=0.1)
    te = tracks(40, 7, prefix="e", artist_prefix="c")
    rows = [{"id": t, "artist": te[2][t], "label": te[1][t], "split": "test",
             "scores": dict(zip(CLASSES, h.predict_track(te[0][t]).tolist()))} for t in te[0]]
    rows += [{"id": f"tr{i}", "artist": f"tr-a{i}", "label": "house", "split": "train", "scores": {c: 0.0 for c in CLASSES}} for i in range(3)]
    rep = m.evaluate(rows, CLASSES, n_boot=50)
    assert rep["split"]["artist_disjoint_checked"] and rep["top1"]["value"] > 0.8
