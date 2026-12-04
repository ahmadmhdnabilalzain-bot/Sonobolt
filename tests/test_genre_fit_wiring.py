"""genre.py reads the tag prior, the fitted certainty words and the embedding head; with nothing configured it is unchanged."""
import json

import numpy as np
import pytest

from djai.lean import genre
from djai.lean.genre_fit import calibrate, head as H
from djai.lean.genre_fit.measure import class_manifest

FAMILIES = list(genre.rules()["families"])
_ROW = genre.rules()["rhythms"]["four_on_floor"]
FEATURES = {"bars": 32, "presence": 1.0, "bpm": 126.0, "hat_per_beat_p90": 0.0, "language": None,
            "steps": {b: [{"x": 1.0, "o": 0.5, ".": 0.0}[c] for c in _ROW[b]] for b in genre.BANDS_HZ}}   # house and techno share it


@pytest.fixture(autouse=True)
def _nothing_configured(monkeypatch):
    for name in ("DJAI_GENRE_HEAD", "DJAI_GENRE_THRESHOLDS", "DJAI_GENRE_TAG_WEIGHT"):
        monkeypatch.delenv(name, raising=False)
    genre._HEADS.clear()


def test_default_is_the_hand_set_rule_layer():
    out = genre.classify(FEATURES, {"House music": 0.5})
    assert out["family"] == "house" and out["head_used"] is False
    assert "fused" not in out["method"]
    assert calibrate.DEFAULT["clear_margin"] == 0.30 and genre.LIKELY_MARGIN == 0.15
    assert out["certainty"]["level"] in ("clear", "likely", "unsure")


def test_fitted_thresholds_change_the_word_and_a_bad_file_is_ignored(tmp_path, monkeypatch):
    base = genre.classify(FEATURES, {"House music": 0.5})
    margin = base["margin"]
    t = {"schema": 1, "kind": "genre_certainty_thresholds", "score_source": "rules", "fitted": True,
         "clear_margin": margin + 0.5, "likely_margin": margin + 0.4, "classes_sha256": class_manifest(FAMILIES)["sha256"]}
    p = tmp_path / "t.json"
    p.write_text(json.dumps(t))
    monkeypatch.setenv("DJAI_GENRE_THRESHOLDS", str(p))
    assert genre.classify(FEATURES, {"House music": 0.5})["certainty"]["level"] == "unsure"     # margin now below 'likely'
    p.write_text(json.dumps(dict(t, classes_sha256="0" * 64)))                                 # made for another class list
    assert genre.classify(FEATURES, {"House music": 0.5})["certainty"]["level"] == base["certainty"]["level"]
    p.write_text(json.dumps(dict(t, score_source="fused")))                                    # other kind of score
    assert genre.classify(FEATURES, {"House music": 0.5})["certainty"]["level"] == base["certainty"]["level"]


def test_rule_only_family_never_gets_the_word_clear():
    out = genre.certainty(0.9, ["arabic", "pop", "house"], {"arabic": 1.0, "pop": 0.1, "house": 0.0},
                          tags_used=True, pattern="maqsoum", rhythm_score=0.9)
    assert out["level"] == "likely" and out["text"].startswith("Probably")
    out = genre.certainty(0.9, ["house", "pop", "rock"], {"house": 1.0, "pop": 0.1, "rock": 0.0},
                          tags_used=True, pattern="four_on_floor", rhythm_score=0.9)
    assert out["level"] == "clear"


def test_tag_prior_is_off_by_default_weak_when_on_and_never_overrides(monkeypatch):
    tags = {"House music": 0.5}
    plain = genre.classify(FEATURES, tags)
    assert genre.classify(FEATURES, tags, tag_text="Techno")["scores"] == plain["scores"]       # weight 0
    monkeypatch.setenv("DJAI_GENRE_TAG_WEIGHT", "0.1")
    nudged = genre.classify(FEATURES, tags, tag_text="Techno")
    assert nudged["scores"]["techno"] == pytest.approx(plain["scores"]["techno"] + 0.1)
    assert nudged["scores"]["house"] == plain["scores"]["house"]
    assert nudged["family"] == plain["family"] == "house"                                       # the audio's gap is bigger
    assert genre.classify(FEATURES, tags, tag_text="not a genre")["scores"] == plain["scores"]
    monkeypatch.setenv("DJAI_GENRE_TAG_WEIGHT", "0.9")
    with pytest.raises(ValueError, match="never an override"):
        genre.classify(FEATURES, tags, tag_text="Techno")


def make_head(tmp_path, weight=1.0):
    rng = np.random.default_rng(0)
    classes = ["house", "techno", "pop"]
    mu = rng.normal(size=(3, 16)) * 3
    W = {f"t{i}": mu[i % 3] + rng.normal(size=(4, 16)) for i in range(30)}
    L = {f"t{i}": classes[i % 3] for i in range(30)}
    h = H.fit_head(W, L, {t: f"a{t}" for t in W}, classes)
    h.fusion = {"weight": weight, "temperature": 0.25}
    p = tmp_path / "head.json"
    H.save_head(p, h)
    return p, mu


def test_head_is_used_only_when_configured(tmp_path, monkeypatch):
    p, mu = make_head(tmp_path)
    emb = np.stack([mu[1] + 0.1] * 4)                                                           # sounds like "techno"
    plain = genre.classify(FEATURES, {"House music": 0.5}, embeddings=emb)
    assert plain["head_used"] is False and plain == genre.classify(FEATURES, {"House music": 0.5})
    monkeypatch.setenv("DJAI_GENRE_HEAD", str(p))
    fused = genre.classify(FEATURES, {"House music": 0.5}, embeddings=emb)
    assert fused["head_used"] is True and fused["family"] == "techno" and "fused" in fused["method"]
    assert set(fused["scores"]) == set(FAMILIES)
    assert genre.classify(FEATURES, {"House music": 0.5})["head_used"] is False                 # no embeddings: rules only


def test_fused_scores_use_fused_thresholds_only(tmp_path, monkeypatch):
    p, mu = make_head(tmp_path)
    monkeypatch.setenv("DJAI_GENRE_HEAD", str(p))
    emb = np.stack([mu[1]] * 4)
    t = {"schema": 1, "kind": "genre_certainty_thresholds", "fitted": True, "clear_margin": 5.0, "likely_margin": 4.0,
         "classes_sha256": class_manifest(FAMILIES)["sha256"], "score_source": "rules"}
    tp = tmp_path / "t.json"
    tp.write_text(json.dumps(t))
    monkeypatch.setenv("DJAI_GENRE_THRESHOLDS", str(tp))
    got = genre.classify(FEATURES, {"Techno": 0.5}, embeddings=emb)
    assert got["head_used"] and got["certainty"]["level"] != "unsure"       # the 'rules' file does not apply to fused margins
    tp.write_text(json.dumps(dict(t, score_source="fused")))
    assert genre.classify(FEATURES, {"Techno": 0.5}, embeddings=emb)["certainty"]["level"] == "unsure"


def test_a_wrong_head_path_is_loud_and_a_head_with_unknown_classes_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("DJAI_GENRE_HEAD", str(tmp_path / "missing.json"))
    with pytest.raises(OSError):
        genre.classify(FEATURES, None, embeddings=np.ones((2, 16)))
    p, _ = make_head(tmp_path)
    monkeypatch.setenv("DJAI_GENRE_HEAD", str(p))
    table = genre.rules()
    table["families"] = {k: v for k, v in table["families"].items() if k != "techno"}
    with pytest.raises(ValueError, match="rule table lacks"):
        genre.classify(FEATURES, None, table, embeddings=np.ones((2, 16)))


def test_detect_track_runs_the_tagger_once_and_passes_embeddings(tmp_path, monkeypatch):
    track = tmp_path / "work" / "tracks" / "01"
    track.mkdir(parents=True)
    (track / "analysis.json").write_text(json.dumps({"source": {"path": "audio\\song.wav"}}))
    calls = []

    class Fake:
        labels = [{"display_name": "House music"}, {"display_name": "Techno"}]

    def fake_tag_windows(x, rate):
        calls.append(1)
        genre._TAGGER = Fake()
        return [np.array([0.5, 0.0])] * 3, [np.ones(16)] * 3

    seen = {}
    real = genre.classify_windows
    monkeypatch.setattr(genre, "tagger_available", lambda: True)
    monkeypatch.setattr(genre, "tag_windows", fake_tag_windows)
    monkeypatch.setattr(genre, "_sound", lambda track, rel: (np.zeros(10), 32000))
    monkeypatch.setattr(genre, "rhythm_of_track", lambda t: FEATURES)
    monkeypatch.setattr(genre.metadata, "read_genre_tag", lambda p: seen.setdefault("tag_read", "Techno"))
    monkeypatch.setattr(genre, "classify_windows", lambda f, w, **kw: seen.update(kw) or real(f, w, **kw))
    out = genre.detect_track(track)
    assert calls == [1] and out["family"] == "house" and seen["embeddings"].shape == (3, 16)
    assert "tag_read" not in seen and seen["tag_text"] is None                                  # weight 0: tag file not even read
    monkeypatch.setenv("DJAI_GENRE_TAG_WEIGHT", "0.05")
    genre.detect_track(track)
    assert seen["tag_text"] == "Techno"
