"""tools/analysis (PR-11): scorers against hand-computed toy cases, label loaders, and a full run on synthetic records.
No audio is read or written; labels and predictions are made up in tmp_path."""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.analysis import metrics as M  # noqa: E402
from tools.analysis.labels import LabelError, load_labels, norm_id, parse_time  # noqa: E402
from tools.analysis.records import find_tracks, load_record, predictions  # noqa: E402
from tools.analysis.run_eval import evaluate, main, render_note  # noqa: E402

TEMPLATES = ROOT / "tools" / "analysis" / "templates"


# --------------------------------------------------------------------------- scorers

def test_beat_f_measure_hand_computed():
    ref = [6.0, 6.5, 7.0, 7.5]
    est = [6.02, 6.55, 7.2, 7.52, 8.0]            # 6.02 hit, 6.55 miss (50 ms is inside 70!), 7.2 miss, 7.52 hit
    # 6.0~6.02 hit; 6.5~6.55 hit (50 ms); 7.0 vs 7.2 miss; 7.5~7.52 hit; 8.0 extra -> 3 hits
    f = M.beat_f_measure(ref, est)
    assert (f["n_hit"], f["n_ref"], f["n_est"]) == (3, 4, 5)
    assert f["precision"] == pytest.approx(0.6) and f["recall"] == pytest.approx(0.75)
    assert f["f"] == pytest.approx(2 * 0.6 * 0.75 / 1.35)


def test_beat_f_measure_ignores_first_five_seconds_and_is_one_to_one():
    assert M.beat_f_measure([1, 2, 3], [1, 2, 3])["n_ref"] == 0          # all before 5 s
    # two estimates near one reference may only match once
    f = M.beat_f_measure([10.0], [9.99, 10.01])
    assert (f["n_hit"], f["n_est"]) == (1, 2)


def test_a_grid_shifted_by_a_beat_scores_zero_at_70ms():
    ref = [5.0 + 0.5 * i for i in range(20)]
    est = [t + 0.25 for t in ref]
    assert M.beat_f_measure(ref, est)["f"] == 0.0


def test_tempo_acc1_acc2_and_relations():
    assert M.tempo_score(128, 130)["acc1"]                  # 1.6 %
    assert not M.tempo_score(128, 135)["acc1"]              # 5.5 %
    d = M.tempo_score(87, 174)
    assert (d["acc1"], d["acc2"], d["relation"]) == (False, True, "double")
    assert M.tempo_score(174, 87)["relation"] == "half"
    assert M.tempo_score(90, 270)["relation"] == "triple"
    assert M.tempo_score(120, 40)["relation"] == "third"
    o = M.tempo_score(120, 180)                             # 3:2 is not an Acc2 factor
    assert (o["acc2"], o["relation"]) == (False, "other")
    assert M.tempo_score(100, 100)["error_pct"] == 0
    with pytest.raises(ValueError):
        M.tempo_score(0, 100)


def test_bar1_statuses():
    down = [1.0, 3.0, 5.0]
    beats = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert M.bar1_check(1.03, down, beats)["status"] == "hit"
    assert M.bar1_check(1.03, down, beats)["error_ms"] == pytest.approx(-30)
    assert M.bar1_check(2.01, down, beats)["status"] == "beat_not_downbeat"
    assert M.bar1_check(2.5, down, beats)["status"] == "off"
    assert M.bar1_check(1.0, [], [])["error_ms"] is None


def test_static_grid_stability_perfect_and_drifting():
    p = 60 / 120
    perfect = [1.0 + i * p for i in range(100)]
    s = M.static_grid_stability(perfect, 120.0)
    assert s["fit_rms_ms"] < 1e-6 and s["ibi_iqr_ms"] < 1e-6
    assert s["grid_bpm"] == pytest.approx(120.0) and abs(s["drift_ms"]) < 1e-6
    # reported 120.5 but beats really at 120: the grid built from the reported BPM slips earlier by ~ N*(P_rep - P)
    s = M.static_grid_stability(perfect, 120.5)
    expected = 99 * (60 / 120.5 - 60 / 120) * 1000       # negative: reported grid runs ahead
    assert s["drift_ms"] == pytest.approx(-expected)
    assert s["bpm_gap_pct"] == pytest.approx(100 * (120 - 120.5) / 120.5)
    # one beat 20 ms late: max residual near 20 ms, rms well below it
    jit = list(perfect)
    jit[50] += 0.020
    s = M.static_grid_stability(jit)
    assert 18 < s["fit_max_ms"] < 20.5 and s["fit_rms_ms"] < 3
    with pytest.raises(ValueError):
        M.static_grid_stability([1, 2, 3])


def test_key_parsing_and_camelot_round_trip():
    assert M.parse_key("A minor") == (9, "minor") and M.parse_key("Am") == (9, "minor")
    assert M.parse_key("F#m") == (6, "minor") and M.parse_key("Bb major") == (10, "major")
    assert M.parse_key("Db") == (1, "major") and M.parse_key("C#") == (1, "major")
    assert M.parse_key("8A") == (9, "minor") and M.parse_key("8B") == (0, "major")
    assert M.parse_key("12b") == (4, "major")                # 12B = E major
    for pc in range(12):
        for mode in ("major", "minor"):
            assert M.parse_key(M.key_to_camelot(pc, mode)) == (pc, mode)
    for bad in ("H minor", "A weird", "13A"):
        with pytest.raises(ValueError):
            M.parse_key(bad)


def test_camelot_matches_the_engine_when_importable():
    setplan = pytest.importorskip("djai.lean.setplan")
    for pc in range(12):
        for mode in ("major", "minor"):
            assert M.key_to_camelot(pc, mode) == setplan.camelot_code(pc, mode)


def test_mirex_weights_for_every_category():
    ref = "C major"
    assert M.mirex_key_score(ref, "C major") == (1.0, "exact")
    assert M.mirex_key_score(ref, "G major") == (0.5, "fifth")          # estimate a fifth above
    assert M.mirex_key_score(ref, "F major") == (0.0, "other")          # a fifth below is not a MIREX fifth
    assert M.mirex_key_score(ref, "A minor") == (0.3, "relative")
    assert M.mirex_key_score(ref, "C minor") == (0.2, "parallel")
    assert M.mirex_key_score("A minor", "C major") == (0.3, "relative")
    assert M.mirex_key_score("A minor", "E minor") == (0.5, "fifth")
    assert M.mirex_key_score(ref, "F# major")[0] == 0.0
    assert M.mirex_key_score("8B", "8A") == (0.3, "relative")


def test_camelot_class():
    assert M.camelot_class("C major", "C major") == "exact"
    assert M.camelot_class("C major", "F major") == "neighbour"        # fifth below: neighbour even though MIREX says other
    assert M.camelot_class("C major", "G major") == "neighbour"
    assert M.camelot_class("C major", "A minor") == "relative"
    assert M.camelot_class("C major", "E minor") == "diagonal"
    assert M.camelot_class("C major", "F# major") == "other"
    assert M.camelot_class("1B", "12B") == "neighbour"                 # wraps


def test_genre_top_k_and_confusion():
    assert M.top_k_hit("House", ["techno", "house", "edm"], 1) is False
    assert M.top_k_hit("house", ["techno", "house", "edm"], 3) is True
    c = M.confusion([("house", "house"), ("house", "edm"), ("trap", "house"), ("house", "house")])
    assert c == {"house": {"house": 2, "edm": 1}, "trap": {"house": 1}}


def test_boundary_f_drops_track_start_and_matches_within_window():
    ref = [0.0, 30.0, 60.0, 90.0]
    est = [0.0, 30.4, 63.0, 120.0]
    f05 = M.boundary_f_measure(ref, est, 0.5)           # ref 30,60,90 / est 30.4,63,120: only 30 hits
    assert (f05["n_hit"], f05["n_ref"], f05["n_est"]) == (1, 3, 3)
    f3 = M.boundary_f_measure(ref, est, 3.0)            # 30 and 60 (3.0 s exactly) hit
    assert f3["n_hit"] == 2 and f3["recall"] == pytest.approx(2 / 3)


def test_label_agreement_and_label_events():
    ref = [(0.0, "intro"), (10.0, "drop")]
    est = [(0.0, "intro"), (12.0, "drop")]
    assert M.label_agreement(ref, est, 20.0) == pytest.approx(0.9)   # 10-12 s disagree
    assert M.label_agreement(ref, ref, 20.0) == 1.0
    e = M.label_event_prf(ref, est, "drop", 3.0)
    assert (e["n_hit"], e["n_ref"], e["n_est"]) == (1, 1, 1)
    assert M.label_event_prf(ref, est, "drop", 1.0)["n_hit"] == 0
    assert M.label_event_prf(ref, est, "chorus")["n_ref"] == 0


def test_explicit_span_precision_recall():
    ref = [(10.0, 10.3), (50.0, 50.4), (90.0, 90.2)]
    est = [(10.1, 10.4), (50.5, 50.7), (70.0, 70.2)]    # 1st overlaps; 2nd within the 0.2 s pad of 50.4? 50.5-0.2 <= 50.4+0.2 yes
    r = M.span_hits(ref, est)
    assert (r["n_hit"], r["n_ref"], r["n_est"]) == (2, 3, 3)
    assert r["recall"] == pytest.approx(2 / 3) and r["precision"] == pytest.approx(2 / 3)
    assert M.span_hits(ref, est, pad=0.0)["n_hit"] == 1
    t = M.sum_counts([r, M.span_hits([(1.0, 1.1)], [])])
    assert (t["n_hit"], t["n_ref"], t["n_est"]) == (2, 4, 3)
    assert M.span_hits([], [])["f"] == 0.0


def test_word_error_rate():
    r = M.word_error_rate("the quick brown fox", "the quick red fox jumps")      # 1 substitution + 1 insertion
    assert (r["errors"], r["n_ref"]) == (2, 4) and r["wer"] == 0.5
    assert M.word_error_rate("Hello, World!", "hello world")["wer"] == 0
    assert M.word_error_rate("a b c", "")["wer"] == 1.0
    assert M.word_error_rate("مَرْحَبًا بكم", "مرحبا بكم")["wer"] == 0          # tashkeel ignored
    with pytest.raises(ValueError):
        M.word_error_rate("...", "x")


# --------------------------------------------------------------------------- labels

def _write(d: Path, name: str, text: str):
    (d / name).parent.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(text, encoding="utf-8")


def test_parse_time_and_ids():
    assert parse_time("83.5") == 83.5 and parse_time("1:23.5") == 83.5
    with pytest.raises(LabelError):
        parse_time("abc", "x")
    assert norm_id("01") == norm_id("1") == "1" and norm_id("Song-A") == "song-a"


def test_blank_templates_load_as_empty():
    lab = load_labels(TEMPLATES)
    assert lab.ids() == [] and lab.warnings == []


def test_templates_are_blank_and_have_headers():
    for name, header in (("tracks.csv", "track_id,bpm,bar1_s,key,genre,notes"), ("sections.csv", "track_id,start_s,label"),
                         ("explicit.csv", "track_id,start_s,end_s,word"), ("beats.csv", "track_id,time_s,kind")):
        rows = [ln for ln in (TEMPLATES / name).read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
        assert rows == [header]


def test_load_labels_full_set(tmp_path):
    d = tmp_path / "labels"
    _write(d, "tracks.csv", "# comment\ntrack_id,bpm,bar1_s,key,genre,notes\n01,128,0:01.5,A minor,House,ok\n02,,,8B,,\n")
    _write(d, "sections.csv", "track_id,start_s,label\n01,30,Drop\n01,0,intro\n01,60,odd label\n")
    _write(d, "explicit.csv", "track_id,start_s,end_s,word\n01,10,10.4,x\n")
    _write(d, "beats.csv", "track_id,time_s,kind\n01,6.0,beat\n01,6.5,downbeat\n")
    _write(d / "lyrics", "01.txt", "some words")
    lab = load_labels(d)
    assert lab.tracks["1"]["bpm"] == 128 and lab.tracks["1"]["bar1_s"] == 1.5 and lab.tracks["1"]["genre"] == "house"
    assert lab.tracks["2"]["key"] == "8B" and lab.tracks["2"]["bpm"] is None
    assert lab.sections["1"] == [(0.0, "intro"), (30.0, "drop"), (60.0, "odd_label")]
    assert any("odd_label" in w for w in lab.warnings)
    assert lab.beats["1"]["downbeat"] == [6.5] and lab.beats["1"]["beat"] == [6.0, 6.5]
    assert lab.explicit["1"] == [(10.0, 10.4, "x")] and lab.lyrics["1"] == "some words"
    assert lab.ids() == ["1", "2"]


@pytest.mark.parametrize("name,text,msg", [
    ("tracks.csv", "track_id,bpm\n01,fast\n", "bpm"),
    ("tracks.csv", "track_id,bpm,key\n01,120,H flat\n", "key"),
    ("tracks.csv", "track_id,bpm\n01,0\n", "positive"),
    ("tracks.csv", "track_id,bpm\n01,120\n1,121\n", "twice"),
    ("tracks.csv", "id,bpm\n01,120\n", "missing column"),
    ("sections.csv", "track_id,start_s,label\n01,x,chorus\n", "time"),
    ("explicit.csv", "track_id,start_s,end_s\n01,5,4\n", "end before start"),
    ("beats.csv", "track_id,time_s,kind\n01,5,snare\n", "kind"),
])
def test_label_errors_are_clear(tmp_path, name, text, msg):
    _write(tmp_path, name, text)
    with pytest.raises(LabelError, match=msg):
        load_labels(tmp_path)


def test_missing_label_folder():
    with pytest.raises(LabelError):
        load_labels("/nonexistent/labels")


# --------------------------------------------------------------------------- records and the runner

def _record(track="01", *, bpm=128.0, mode="static", key=("8A", "A minor"), genre=("house", ["house", "edm"]),
            n_beats=120, drift=0.0, with_spans=((10.1, 10.4),), words="hello world"):
    period = 60.0 / (bpm * (1 + drift))
    beats = [1.0 + i * period for i in range(n_beats)]
    return {
        "schema": "analysis_record/1", "track_id": track, "source": {"duration_s": 100.0},
        "bpm": {"value": bpm},
        "beat_grid": {"mode": mode, "beats": beats, "downbeats": beats[::4]},
        "key": {"camelot": key[0], "traditional": key[1]} if key else {"status": "not_run"},
        "genre": {"family": genre[0], "ranked": [{"family": f, "score": 0.5} for f in genre[1]]},
        "sections": [{"label": "intro", "start_s": 0.0, "label_source": "energy"},
                     {"label": "drop", "start_s": 31.0, "label_source": "energy"},
                     {"label": "outro", "start_s": 80.0, "label_source": "energy"}],
        "lyrics": {"words": [{"text": w} for w in words.split()],
                   "explicit_spans": [{"start_s": s, "end_s": e} for s, e in with_spans]},
    }


def test_predictions_reads_stubs_as_none():
    p = predictions({"bpm": {"status": "not_run"}, "key": {"status": "failed"}, "sections": [], "lyrics": {"status": "not_run"}})
    assert all(v is None for v in p.values())
    q = predictions(_record())
    assert q["bpm"] == 128.0 and q["key_camelot"] == "8A" and q["genre_ranked"] == ["house", "edm"]
    assert q["sections"][1][:2] == (31.0, "drop") and q["explicit_spans"] == [(10.1, 10.4)] and q["duration_s"] == 100.0


def test_find_tracks_matches_names_without_reading_audio(tmp_path):
    for n in ("01 - Artist - Song.mp3", "02_name.wav", "10.flac", "notes.txt", "song3.m4a"):
        (tmp_path / n).write_bytes(b"")
    t = find_tracks(tmp_path)
    assert t == {"1": "01 - Artist - Song.mp3", "2": "02_name.wav", "10": "10.flac", "song3": "song3.m4a"}


def _setup_run(tmp_path):
    labels, recs, tracks = tmp_path / "labels", tmp_path / "records", tmp_path / "tracks"
    tracks.mkdir()
    recs.mkdir()
    for n in ("01.mp3", "02.mp3", "03.mp3"):
        (tracks / n).write_bytes(b"")
    _write(labels, "tracks.csv",
           "track_id,bpm,bar1_s,key,genre\n01,128,1.0,A minor,house\n02,87,1.0,C major,edm\n03,120,,G major,trap\n")
    _write(labels, "sections.csv", "track_id,start_s,label\n01,0,intro\n01,30,drop\n01,80,outro\n")
    _write(labels, "explicit.csv", "track_id,start_s,end_s,word\n01,10,10.3,a\n01,40,40.2,b\n")
    _write(labels, "lyrics/01.txt", "hello brave world")
    (recs / "01.json").write_text(json.dumps(_record("01")), encoding="utf-8")
    # 02: dynamic grid, double-time BPM, wrong key a fifth above; 03: no record
    r2 = _record("02", bpm=174.0, mode="dynamic", key=("9B", "G major"), genre=("techno", ["techno", "house", "edm"]))
    (recs / "02").mkdir()
    (recs / "02" / "analysis_record.json").write_text(json.dumps(r2), encoding="utf-8")
    return labels, recs, tracks


def test_full_run_scores_match_hand_computation(tmp_path):
    labels, recs, tracks = _setup_run(tmp_path)
    lab = load_labels(labels)
    records = {k: load_record(recs, k) for k in lab.ids()}
    res = evaluate(lab, records, find_tracks(tracks))
    assert res["songs"]["no_record"] == ["03"] and res["songs"]["no_audio"] == []
    b = res["bpm"]
    assert (b["n"], b["n_labelled"]) == (2, 3) and b["acc1"] == 0.5 and b["acc2"] == 1.0
    assert b["relations"] == {"exact": 1, "double": 1}
    assert res["bar1"]["hit"] == 1.0 and res["bar1"]["n"] == 2 and res["bar1"]["n_labelled"] == 2   # 01 and 02 both have a downbeat at 1.0
    k = res["key"]
    assert k["n"] == 2 and k["mirex"] == {"exact": 1, "fifth": 1} and k["mirex_weighted"] == pytest.approx(0.75)
    assert k["camelot"] == {"exact": 1, "neighbour": 1}
    g = res["genre"]
    assert (g["n"], g["top1"], g["top3"]) == (2, 0.5, 1.0) and g["confusion"]["edm"] == {"techno": 1}
    assert g["per_family"]["house"] == {"n": 1, "top1": 1, "top3": 1}
    # sections: ref starts 30, 80 vs est 31, 80 -> within 0.5 s only 80 hits; within 3 s both
    sc = res["sections"]
    assert sc["f_0.5"]["n_hit"] == 1 and sc["f_3.0"]["n_hit"] == 2
    assert sc["events"]["drop"]["n_hit"] == 1
    assert sc["label_agreement_mean"] == pytest.approx(0.99)        # 30-31 s: ref drop, est intro
    ex = res["explicit"]["total"]
    assert (ex["n_hit"], ex["n_ref"], ex["n_est"]) == (1, 2, 1)
    assert res["wer"]["rows"][0]["errors"] == 1 and res["wer"]["wer_pooled"] == pytest.approx(1 / 3)
    # grid: only 01 is static; perfect line, reported BPM equals the grid
    gr = res["grid"]
    assert gr["n"] == 1 and gr["skipped_dynamic"] == 1 and gr["fit_rms_ms_median"] < 1e-6
    json.dumps(res)                                                  # JSON-safe


def test_cli_writes_note_and_json_and_note_content(tmp_path):
    labels, recs, tracks = _setup_run(tmp_path)
    out, js = tmp_path / "note.md", tmp_path / "res.json"
    assert main(["--tracks", str(tracks), "--labels", str(labels), "--records", str(recs), "--out", str(out),
                 "--json", str(js), "--date", "2026-12-03", "--title", "Toy run"]) == 0
    text = out.read_text(encoding="utf-8")
    for needle in ("# Toy run", "2026-12-03", "## Method", "| Implemented |", "| Measured |", "| Listened | no.", "Limits:",
                   "heuristic", "Acc1 50 %", "MIREX weighted score 0.750", "Labelled but no record: 03",
                   "Top-1 50 %", "recall 0.50"):
        assert needle in text, needle
    assert json.loads(js.read_text(encoding="utf-8"))["bpm"]["n"] == 2


def test_cli_with_no_labels_fails_cleanly(tmp_path):
    shutil.copytree(TEMPLATES, tmp_path / "labels")
    (tmp_path / "records").mkdir()
    assert main(["--labels", str(tmp_path / "labels"), "--records", str(tmp_path / "records"), "--out", str(tmp_path / "n.md")]) == 2


def test_not_run_features_are_not_available_not_wrong(tmp_path):
    labels, recs, _ = _setup_run(tmp_path)
    (recs / "01.json").write_text(json.dumps({"schema": "analysis_record/1", "bpm": {"status": "not_run"},
                                              "key": {"status": "not_run"}}), encoding="utf-8")
    lab = load_labels(labels)
    res = evaluate(lab, {k: load_record(recs, k) for k in lab.ids()})
    assert res["bpm"]["n"] == 1 and res["key"]["n"] == 1
    note = render_note(res, date="2026-12-03")
    assert "not available" in note
