"""PR-7: dnb / dubstep / trap templates, the margin and its plain-words certainty, the not_run and failed paths,
and the record block against the schema. Audio is synthetic drums made here, never committed.

These checks show that the rules read the patterns they are built from. They say nothing about accuracy on real
songs (docs/analysis/measurements/genre.md).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.lean import genre
from djai.lean.analysis import genre_record, record, schema

RATE = 22050
BARS = 16


def _hit(band: str, rng) -> np.ndarray:
    n = int((0.18 if band == "low" else 0.09) * RATE)
    t = np.arange(n) / RATE
    if band == "low":
        return np.sin(2 * np.pi * 60 * t) * np.exp(-t * 18)
    if band == "mid":
        return np.sin(2 * np.pi * 700 * t) * np.exp(-t * 40) + 0.3 * rng.standard_normal(n) * np.exp(-t * 40)
    return 0.4 * np.diff(rng.standard_normal(n + 1)) * np.exp(-t * 90)


def drums(pattern: str, grid_bpm: float, hats: str | None = None) -> tuple[np.ndarray, np.ndarray]:
    """BARS bars of a template (``hats`` overrides its high band); bars are 240 / grid_bpm seconds long."""
    row = {**genre.rules()["rhythms"][pattern]}
    if hats:
        row["high"] = hats
    rng = np.random.default_rng(1)
    bar = 240.0 / grid_bpm
    y = np.zeros(int((BARS + 1) * bar * RATE))
    level = {"x": 1.0, "o": 0.5, ".": 0.0}
    for b in range(BARS):
        for band in genre.BANDS_HZ:
            for i, c in enumerate(row[band]):
                if level[c]:
                    h = _hit(band, rng) * level[c]
                    a = int((b + i / 16) * bar * RATE)
                    y[a:a + len(h)] += h
    return y / np.abs(y).max(), np.arange(BARS + 1) * bar


def features(pattern: str, grid_bpm: float, hats: str | None = None) -> dict:
    y, down = drums(pattern, grid_bpm, hats)
    f = genre.rhythm_features(y, RATE, down)
    f["language"] = None
    f["bpm"] = grid_bpm
    return f


# ------------------------------------------------------------------ family templates
@pytest.mark.parametrize("pattern,bpm,family", [
    ("breakbeat_dnb", 172.0, "dnb"),
    ("breakbeat_dnb_half", 86.0, "dnb"),          # the grid ran at half tempo: one grid bar holds two dnb bars
    ("half_time_dubstep", 140.0, "dubstep"),
    ("half_time_trap", 142.0, "trap"),
])
def test_new_families_are_read_from_their_own_pattern_and_tempo(pattern, bpm, family):
    got = genre.classify(features(pattern, bpm))
    assert got["rhythm"]["pattern"] == pattern
    assert got["family"] == family and got["tags_used"] is False


def test_dubstep_and_trap_differ_only_by_hat_density():
    dub = genre.match_rhythm(features("half_time_dubstep", 140.0))
    trap = genre.match_rhythm(features("half_time_trap", 140.0))
    assert dub["pattern"] == "half_time_dubstep" and trap["pattern"] == "half_time_trap"
    rows = genre.rules()["rhythms"]
    for band in ("low", "mid"):                    # the kick and snare lanes are the same shape
        assert rows["half_time_trap"][band][:1] == rows["half_time_dubstep"][band][:1]
    assert rows["half_time_dubstep"]["high"].count("o") < rows["half_time_trap"]["high"].count("o")


def test_a_half_time_beat_far_from_140_is_not_called_dubstep():
    near = genre.match_rhythm(features("half_time_dubstep", 140.0))["scores"]["half_time_dubstep"]
    far = genre.match_rhythm(features("half_time_dubstep", 90.0))
    assert far["scores"]["half_time_dubstep"] == pytest.approx(near - 0.3, abs=0.02)


def test_dnb_tags_win_over_generic_edm_for_the_same_rhythm():
    f = features("breakbeat_dnb", 172.0)
    assert genre.classify(f, {"Drum and bass": 0.4, "Electronic dance music": 0.4})["family"] == "dnb"
    got = genre.classify(f, {"Drum and bass": 0.4, "Electronic dance music": 0.4})
    assert got["scores"]["dnb"] > got["scores"]["edm"]
    slow = genre.classify(features("half_time_dubstep", 140.0), {"Dubstep": 0.3, "Electronic dance music": 0.3})
    assert slow["family"] == "dubstep" and slow["scores"]["dubstep"] > slow["scores"]["edm"]


def test_family_windows_follow_the_spec_table():
    fams = genre.rules()["families"]
    assert fams["dnb"]["bpm"] == [160, 180] and fams["dubstep"]["bpm"] == [135, 150]
    assert fams["trap"]["bpm"] == [130, 170]
    for name in ("dnb", "dubstep", "trap"):
        assert name in fams and fams[name]["dj"]["sources"] or "judgement" in fams[name]["dj"]


def test_every_family_rhythm_row_names_a_real_template():
    t = genre.rules()
    for fam in t["families"].values():
        assert set(fam["rhythm"]) <= set(t["rhythms"])


# ------------------------------------------------------------------ margin and certainty
def test_margin_is_best_minus_second_and_labelled_heuristic():
    got = genre.classify(features("dembow", 95.0))
    ranked = sorted(got["scores"].values(), reverse=True)
    assert got["margin"] == pytest.approx(ranked[0] - ranked[1], abs=1e-3)
    assert got["margin_kind"].startswith("heuristic") and "not a probability" in got["margin_kind"]
    assert got["certainty"]["margin_kind"] == "heuristic" and "probab" not in got["certainty"]["text"].replace(
        "not a measured chance", "")


@pytest.mark.parametrize("margin,level", [(0.40, "clear"), (0.30, "clear"), (0.20, "likely"), (0.15, "likely"),
                                          (0.149, "unsure"), (0.0, "unsure")])
def test_certainty_levels_follow_the_margin_with_tags(margin, level):
    scores = {"house": 1.0, "edm": 1.0 - margin, "techno": 0.1}
    got = genre.certainty(margin, ["house", "edm", "techno"], scores, tags_used=True, pattern="four_on_floor")
    assert got["level"] == level and got["margin"] == pytest.approx(margin, abs=1e-3)


def test_without_tags_a_weak_or_generic_rhythm_cannot_be_better_than_unsure():
    scores = {"pop": 1.0, "rock": 0.5, "rnb": 0.2}
    weak = genre.certainty(0.5, ["pop", "rock", "rnb"], scores, tags_used=False, pattern="backbeat", rhythm_score=0.4)
    assert weak["level"] == "unsure" and "no audio tags" in weak["text"]
    strong = genre.certainty(0.5, ["pop", "rock", "rnb"], scores, tags_used=False, pattern="backbeat",
                             rhythm_score=0.9)
    assert strong["level"] == "clear"
    sparse = genre.certainty(0.5, ["pop", "rock", "rnb"], scores, tags_used=False, pattern="sparse", rhythm_score=1.0)
    assert sparse["level"] == "unsure"


def test_close_alternatives_are_named_in_plain_words():
    scores = {"house": 1.0, "edm": 0.95, "techno": 0.5}
    got = genre.certainty(0.05, ["house", "edm", "techno"], scores, tags_used=True, pattern="four_on_floor")
    assert got["close_alternatives"] == ["edm"] and "edm scored almost the same" in got["text"]
    assert got["text"].startswith("Not sure: best guess house")


def test_equal_scores_rank_alphabetically_so_the_call_is_stable():
    f = {"steps": {b: [0.0] * 16 for b in genre.BANDS_HZ}, "presence": 0.0, "bpm": 0.0, "bars": 0}
    a = genre.classify(f)
    b = genre.classify(dict(f))
    assert a["family"] == b["family"] and a["scores"] == b["scores"]
    top = max(a["scores"].values())
    assert a["family"] == sorted(k for k, v in a["scores"].items() if v == top)[0]


# ------------------------------------------------------------------ record block and schema
def _skeleton(tmp_path: Path) -> dict:
    d = tmp_path / "01"
    d.mkdir()
    (d / "analysis.json").write_text("{}", encoding="utf-8")
    rec = record.assemble(d)
    return rec


def test_block_validates_against_the_schema_and_carries_the_plain_words(tmp_path):
    rec = _skeleton(tmp_path)
    block = genre_record.block_from(features("breakbeat_dnb", 172.0))
    rec["genre"] = block
    assert schema.validate(rec) == [] and schema.leaks(rec) == []
    assert block["family"] == "dnb" and block["score_kind"] == "heuristic" and block["margin_kind"] == "heuristic"
    assert block["sub_genre"] is None and block["bpm_range_family"] == [160, 180]
    assert 1 <= len(block["ranked"]) <= genre_record.RANKED_KEEP
    assert block["ranked"][0]["family"] == "dnb"
    assert block["certainty"]["level"] in ("clear", "likely", "unsure") and block["certainty"]["text"]
    assert any("not a probability" in line for line in block["limits"])
    json.dumps(block)


def test_a_probability_label_is_refused_by_the_schema(tmp_path):
    rec = _skeleton(tmp_path)
    rec["genre"] = {**genre_record.block_from(features("dembow", 95.0)), "score_kind": "probability"}
    assert schema.validate(rec)


def test_not_run_marker_is_accepted(tmp_path):
    rec = _skeleton(tmp_path)
    assert rec["genre"]["status"] == "not_run" and schema.validate(rec) == []


# ------------------------------------------------------------------ build(): not_run and failed
def _work(tmp_path: Path, pattern="breakbeat_dnb", bpm=172.0, with_beats=True, with_stem=True) -> Path:
    """work/tracks/01 with analysis.json, beats.json and work/stems/drums.wav, as ``genre.rhythm_of_track`` reads."""
    tracks = tmp_path / "work" / "tracks"
    d = tracks / "01"
    d.mkdir(parents=True)
    y, down = drums(pattern, bpm)
    if with_stem:
        (tmp_path / "work" / "stems").mkdir()
        sf.write(str(tmp_path / "work" / "stems" / "drums.wav"), y.astype("float32"), RATE)
    analysis = {"source": {"sha256": "ab" * 32, "duration_s": 60.0, "sample_rate": 44100, "path": "in.wav"},
                "stems": {"paths": {"drums": "stems/drums.wav"}}, "grid_v2": {"bpm": bpm, "beats_per_bar": 4},
                "lyrics": {"language": None}}
    (d / "analysis.json").write_text(json.dumps(analysis), encoding="utf-8")
    if with_beats:
        beats = np.arange(0, down[-1], 60.0 / bpm)
        (d / "beats.json").write_text(json.dumps({"beats": beats.tolist(), "downbeats": down.tolist()}),
                                      encoding="utf-8")
    return d


def test_build_reads_the_drum_stem_and_assembles_a_valid_record(tmp_path):
    rec = record.assemble(_work(tmp_path))
    g = rec["genre"]
    assert "status" not in g and g["family"] == "dnb" and g["evidence"]["tags_used"] is False
    assert g["certainty"]["level"] == "unsure" or g["certainty"]["level"] in ("likely", "clear")
    assert schema.validate(rec) == [] and "genre_failed" not in rec["qa"]["flags"]
    assert str(tmp_path) not in json.dumps(rec)


def test_not_run_without_beats(tmp_path):
    got = genre_record.build(record.load_context(_work(tmp_path, with_beats=False)))
    assert got["status"] == "not_run" and "beats" in got["reason"]


def test_not_run_without_the_drum_stem_file(tmp_path):
    got = genre_record.build(record.load_context(_work(tmp_path, with_stem=False)))
    assert got["status"] == "not_run"


def test_not_run_without_an_analysis_that_has_stems(tmp_path):
    d = tmp_path / "01"
    d.mkdir()
    (d / "analysis.json").write_text(json.dumps({"source": {}}), encoding="utf-8")
    assert genre_record.build(record.load_context(d))["status"] == "not_run"
    assert genre_record.build(record.load_context(tmp_path / "missing"))["status"] == "not_run"


def test_failed_when_the_classifier_raises_and_the_message_is_not_copied(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("could not read /home/secret/song.wav")
    monkeypatch.setattr(genre, "classify", boom)
    rec = record.assemble(_work(tmp_path))
    assert rec["genre"]["status"] == "failed" and "secret" not in json.dumps(rec)
    assert schema.validate(rec) == [] and "genre_failed" in rec["qa"]["flags"]


def test_a_broken_tag_install_falls_back_to_rhythm_only(tmp_path, monkeypatch):
    monkeypatch.setattr(genre, "tagger_available", lambda: True)

    def broken(*a, **k):
        raise ValueError("Cnn14 asset integrity failed.")
    monkeypatch.setattr(genre, "track_features", broken)
    g = record.assemble(_work(tmp_path))["genre"]
    assert g["evidence"]["tags_used"] is False and "no audio tags" in g["certainty"]["text"]
