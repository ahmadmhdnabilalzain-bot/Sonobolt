"""Synthetic, offline checks of the perceptual layer: ``hear.perceive`` and ``hear.taste`` (DJAI-305, DJAI-309).

No weights and no real audio. Stand-in models play Audiobox Aesthetics and Cnn14; without them every learned field
must be ``unavailable`` and named. These tests establish plumbing and the maths of the taste model, not whether it
hears what the owner hears (that is measured in docs/hear/PERCEPTION.md).
"""
import hashlib
import json

import numpy as np
import pytest

from djai.lean.hear import api, cli, models, perceive, taste

SR = 44100


def tone(sec=12.0, freq=220.0, amp=0.3):
    t = np.arange(int(SR * sec)) / SR
    return (amp * (np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * 2 * freq * t))).astype(np.float32)


def beat(sec=12.0, bpm=120.0, seed=0):
    """Kick, hats and a pad: a stand-in for 'music'."""
    rng = np.random.default_rng(seed)
    x = 0.08 * tone(sec, 330.0, 1.0)
    step = int(SR * 60 / bpm)
    t = np.arange(int(0.25 * SR)) / SR
    kick = (np.sin(2 * np.pi * (50 + 60 * np.exp(-t * 30)) * t) * np.exp(-t * 12)).astype(np.float32)
    for i in range(0, len(x) - len(kick), step):
        x[i:i + len(kick)] += 0.7 * kick
        h = i + step // 2
        x[h:h + 2000] += (0.1 * rng.standard_normal(2000) * np.exp(-np.arange(2000) / 300)).astype(np.float32)
    return x


class FakeAes:
    """Audiobox stand-in: production quality falls with the share of noise-like energy (spectral flatness)."""

    def __init__(self):
        self.calls = 0

    def __call__(self, y16):
        self.calls += 1
        y = np.asarray(y16, np.float64)
        spec = np.abs(np.fft.rfft(y)) + 1e-9
        flat = float(np.exp(np.mean(np.log(spec))) / np.mean(spec))
        rms = float(np.sqrt(np.mean(y ** 2)))
        return {"PQ": 8.0 - 6.0 * flat, "PC": 2.0 + 10 * rms, "CE": 7.0 - 3.0 * flat, "CU": 7.5}


class FakeCnn:
    """Cnn14 stand-in: an embedding from coarse band energies, AudioSet-like scores for a few classes."""

    names = ["Music", "Noise", "Singing", "Drum kit", "Scratching (performance technique)", "Sine wave"]

    def __init__(self):
        self.labels = [{"index": str(i), "display_name": n} for i, n in enumerate(self.names)]

    def embed(self, w):
        w = np.asarray(w, np.float64)
        spec = np.abs(np.fft.rfft(w)) ** 2
        bands = np.array_split(spec, 16)
        e = np.log10(np.array([b.sum() for b in bands]) + 1e-9)
        e = e - e.min()
        flat = float(np.exp(np.mean(np.log(spec + 1e-12))) / (np.mean(spec) + 1e-12))
        scores = np.array([0.9 - 0.8 * flat, flat, 0.05, 0.3, 0.01, 0.5 * (1 - flat)])
        return e, scores

    def __call__(self, w):
        return self.embed(w)[1]


@pytest.fixture(autouse=True)
def no_installed_models(tmp_path, monkeypatch):
    """Point every model folder at an empty directory, so the absence path is what runs unless a stand-in is given."""
    monkeypatch.setenv("DJAI_AUDIOBOX_DIR", str(tmp_path / "none-aes"))
    monkeypatch.setenv("DJAI_PANNS_DIR", str(tmp_path / "none-panns"))
    perceive.reset()
    yield
    perceive.reset()


# ------------------------------------------------------------------------------------------- perceive
def test_without_weights_learned_fields_are_unavailable_and_measures_stay():
    p = perceive.perceive((beat(), SR))
    fields = {u["field"] for u in p["unavailable"]}
    assert {"aesthetics", "embedding", "classes"} <= fields
    assert p["aesthetics"] is None and p["similarity"] is None
    assert p["windows"] and all(w["aesthetics"] is None and w["classes"] is None for w in p["windows"])
    assert p["windows"][0]["measures"]["crest_db"] is not None
    assert "not available" in p["summary"].lower()
    assert "HEURISTIC" in p["label"] and "probab" in p["label"]          # "not probabilities", said outright


def test_with_stand_in_models_every_axis_and_window_is_reported():
    aes, cnn = FakeAes(), FakeCnn()
    x = np.concatenate([beat(10.0), 0.3 * np.random.default_rng(1).standard_normal(SR * 10).astype(np.float32)])
    p = perceive.perceive((x, SR), aes_model=aes, cnn_model=cnn, hop=5.0)
    assert p["unavailable"] == []
    assert set(p["aesthetics"]) == set(perceive.AXES)
    # the noise half is the worst window for the stand-in's production quality
    assert p["aesthetics"]["PQ"]["lowest_window_start_s"] >= 5.0
    assert p["similarity"]["neighbour_cosine_min"] < p["similarity"]["neighbour_cosine_mean"] + 1e-9
    assert all(w["classes"]["Music"] is not None for w in p["windows"])
    assert aes.calls == len(p["windows"])
    assert "model scores, not the owner's ear" in p["summary"]


def test_window_spans_cover_the_clip_and_respect_hop_and_short_spans():
    assert perceive.window_spans(6.0, 6) == [(0.0, 6.0)]
    spans = perceive.window_spans(60.0, None, hop=10.0)
    assert spans[0] == (0.0, 10.0) and spans[-1][1] == pytest.approx(60.0)
    even = perceive.window_spans(200.0, 6)
    assert len(even) == 6 and even[0][0] == pytest.approx(19.0) and even[-1][1] == pytest.approx(181.0)
    region = perceive.window_spans(64.0, None, hop=5.0, start=19.2, end=53.0)
    assert region[0][0] == pytest.approx(19.2) and region[-1][1] <= 53.0 + 1e-6
    assert perceive.window_spans(64.0, None, hop=5.0, start=60.0, end=64.0) == [(60.0, 64.0)]


def test_audiobox_folder_is_refused_without_a_commercial_manifest(tmp_path):
    root = tmp_path / "aes"
    root.mkdir()
    for name in perceive.AES_ASSETS:
        (root / name).write_bytes(b"x")
    with pytest.raises(models.ModelMissing):
        perceive.AudioboxAesthetics(root)
    assets = {n: {"bytes": 1, "sha256": hashlib.sha256(b"x").hexdigest()} for n in perceive.AES_ASSETS}
    (root / "manifest.json").write_text(json.dumps({"licence": "CC-BY-NC-4.0", "commercial_use": True,
                                                    "assets": assets}))
    with pytest.raises(models.ModelRefused, match="Licence"):
        perceive.AudioboxAesthetics(root)


def test_flat_names_are_stable_and_have_words():
    row = perceive.window_features(perceive.load_clip((beat(), SR)), (0.0, 10.0), aes=FakeAes(), cnn=FakeCnn())
    f = perceive.flat(row)
    assert {"aes_PQ", "cls_Music", "m_crest_db", "m_band_sub", "m_realness_z"} <= set(f)
    assert all(isinstance(v, float) for v in f.values())
    assert "production quality" in perceive.feature_words("aes_PQ")
    assert "Music" in perceive.feature_words("cls_Music")


# ------------------------------------------------------------------------------------------- taste maths
def test_logistic_fit_separates_and_the_penalty_shrinks():
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(-1, 1, (40, 2)), rng.normal(1, 1, (40, 2))])
    y = np.r_[np.zeros(40), np.ones(40)]
    coef, b = taste.fit_logistic(X, y)
    acc = np.mean((taste.sigmoid(X @ coef + b) > 0.5) == y)
    assert acc > 0.8 and coef[0] > 0 and coef[1] > 0
    coef_big, _ = taste.fit_logistic(X, y, l2=10.0)
    assert np.linalg.norm(coef_big) < np.linalg.norm(coef)


def test_balanced_weights_give_each_class_and_group_equal_weight():
    y = np.array([0, 0, 0, 1, 1, 1, 1])
    g = ["a", "a", "b", "c", "c", "c", "d"]
    w = taste.balanced_weights(y, g)
    assert w[y == 0].sum() == pytest.approx(1.0) and w[y == 1].sum() == pytest.approx(1.0)
    assert w[:2].sum() == pytest.approx(w[2]) and w[3:6].sum() == pytest.approx(w[6])


def _row(start, lufs, emb, pq=8.0, music=0.9, swing=1.0, low=-3.0):
    bands = {f"band_{b[0]}": -15.0 for b in perceive.measure.BANDS}
    bands["band_sub"], bands["band_bass"] = low, low
    return {"start": start, "end": start + 5, "aes": {"PQ": pq, "PC": 5.0, "CE": 7.0, "CU": 7.0},
            "classes": {"Music": music, "Scratching (performance technique)": 0.01, "vocals": 0.3},
            "emb": np.asarray(emb, float) / np.linalg.norm(emb),
            "measures": {"lufs": lufs, "st_swing_lu": swing, "centre_oct": 9.0, "realness_z": 0.0, **bands}}


def test_join_features_read_a_dip_an_off_path_sound_and_a_quality_drop():
    a, b = _row(0, -10, [1, 0, 0]), _row(20, -10, [0, 1, 0])
    good = taste.join_features([_row(10, -10.5, [1, 1, 0])], a, b)
    bad = taste.join_features([_row(10, -18, [0, 0, 1], pq=5.0, music=0.4, swing=6.0, low=-20.0)], a, b)
    assert good["j_off_path"] == pytest.approx(1 - np.sqrt(0.5))      # unit vector halfway: 0.29 off the chord
    assert bad["j_off_path"] > 0.5
    assert bad["j_loud_dip"] == pytest.approx(8.0) and bad["j_aes_drop_PQ"] == pytest.approx(3.0)
    assert bad["j_music_drop"] == pytest.approx(0.5) and bad["j_band_hole"] == pytest.approx(17.0)
    d = taste.describe_join([_row(10, -18, [0, 0, 1], pq=5.0, low=-20.0)], a, b)
    assert [p["role"] for p in d["profile"]] == ["A", "join", "B"]
    text = " ".join(d["what_happens"])
    assert "loudness dips 8.0 LU" in text and "goes thin" in text and "production quality" in text


def toy_weights(path, learned_too=False):
    """A tiny weights file: windows with a high crest read as 'below reference'; joins scored on loudness dip."""
    meas = {"features": ["m_crest_db"], "mean": [12.0], "sd": [3.0], "coef": [2.0], "intercept": 0.0, "log": [],
            "thresholds": {"bad_at": 0.65, "good_at": 0.35}, "heldout_summary": {"auc_files_logo": None}}
    jm = {"features": ["j_loud_dip", "j_swing"], "mean": [0.0, 0.0], "sd": [1.0, 1.0],
          "thresholds": {"bad_at": 1.5, "good_at": 0.5}}
    w = {"version": 1, "fitted_on": "test", "method": "toy", "limits": "toy", "counts": {},
         "window_model": {"variants": {"measures": meas, "learned": meas if learned_too else meas}},
         "join_model": {"variants": {"measures": jm, "learned": jm}}}
    path.write_text(json.dumps(w))
    taste._load.cache_clear()
    return path


def test_judge_without_models_uses_the_measures_variant_and_says_so(tmp_path):
    w = toy_weights(tmp_path / "w.json")
    res = taste.judge((beat(30.0), SR), weights_path=w)
    wv = res["window_view"]
    assert wv["variant"] == "measures" and wv["verdict"] in {"good", "unsure", "bad"}
    assert 0.0 <= wv["taste_index"] <= 1.0 and wv["windows"]
    assert {u["field"] for u in res["unavailable"]} == {"learned:aesthetics", "learned:cnn14"}
    assert "measurement-only" in res["summary"] and "not a probability" in res["summary"]
    assert res["source"]["name"] == "clip"


@pytest.mark.slow
def test_a_join_with_a_hole_is_judged_below_reference_and_described(tmp_path):
    w = toy_weights(tmp_path / "w.json")
    x = beat(40.0)
    x[int(18 * SR):int(22 * SR)] *= 0.02                 # the join empties out for four seconds
    res = taste.judge((x, SR), joins=[20.0], weights_path=w)
    j = res["join_view"][0]
    assert j["verdict"] == "bad" and j["features"]["j_loud_dip"] > 2 and j["features"]["j_swing"] > 5
    assert any("loudness dips" in s for s in j["description"]["what_happens"])
    assert j["reasons"] and "reference DJ" in j["reasons"][0]
    clean = taste.judge((beat(40.0), SR), joins=[20.0], weights_path=w)["join_view"][0]
    assert clean["distance_from_reference_joins"] < j["distance_from_reference_joins"]


def test_a_join_too_close_to_the_edge_cannot_be_judged(tmp_path):
    w = toy_weights(tmp_path / "w.json")
    res = taste.judge((beat(12.0), SR), joins=[{"t": 1.0, "region": [0.0, 3.0], "a_ctx": [0.0, 0.2]}],
                      weights_path=w)
    assert res["join_view"][0]["verdict"] == "cannot judge"


def test_committed_weights_hold_method_counts_and_no_file_names():
    w = json.loads(taste.WEIGHTS_FILE.read_text())
    assert {"method", "limits", "counts", "window_model", "join_model"} <= set(w)
    assert set(w["window_model"]["variants"]) == {"learned", "measures"}
    text = taste.WEIGHTS_FILE.read_text()
    assert ".mp3" not in text and ".wav" not in text and "/home" not in text


# ------------------------------------------------------------------------------------------- API and CLI
def test_api_perceive_and_judge_return_json_safe_results(tmp_path):
    p = api.handle("perceive", {"audio": {"array": beat(12.0).tolist(), "rate": SR}})
    assert p["kind"] == "perceive" and json.dumps(p)
    j = api.handle("judge", {"audio": {"array": beat(30.0).tolist(), "rate": SR}, "joins": [15.0]})
    assert j["kind"] == "judge" and j["join_view"] and json.dumps(j)
    assert api.handle("judge", {"audio": "x.wav", "bogus": 1})["error"]["code"] == "unknown_parameter"
    assert api.handle("perceive", {})["error"]["code"] == "bad_audio"


def test_cli_perceive_and_judge_hide_file_names(tmp_path, capsys):
    import soundfile as sf
    path = tmp_path / "My Secret Song Title.wav"
    sf.write(path, beat(30.0), SR)
    assert cli.main(["perceive", str(path), "--windows", "2"]) == 0
    out = capsys.readouterr().out
    assert "Secret" not in out and json.loads(out)["kind"] == "perceive"
    assert cli.main(["judge", str(path), "--join", "15", "--text"]) == 0
    out = capsys.readouterr().out
    assert "Secret" not in out and "Join at" in out
