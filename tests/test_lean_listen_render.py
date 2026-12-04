"""tools/stemtrain/listen_render.py: the owner's listening set (DJAI-275). A fake separator and synthetic songs; no
weights, no network, no real audio."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "stemtrain"))
import listen_render as LR  # noqa: E402

RATE = 44100


def make_inputs(tmp: Path):
    files = []
    for order, *_ in LR.SONGS:
        name = f"{order:02d}-x.mp3"
        data = f"song {order}".encode()
        (tmp / name).write_bytes(data)
        files.append({"order": order, "filename": f"{order}. Title {order}.mp3", "sha256": hashlib.sha256(data).hexdigest(),
                      "asset": {"name": name}})
    files.append({"order": 1, "filename": "1. Other.mp3", "sha256": "0", "asset": {"name": "01-y.mp3"}})
    (tmp / "playlist24-inputs.json").write_text(json.dumps({"files": files}))


def fake_separate(src, out, settings):
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(len(Path(src).read_bytes()))
    parts = {k: (rng.standard_normal((RATE, 2)) * 0.05).astype(np.float32) for k in ("drums", "vocals", "bass")}
    parts["melody"] = (rng.standard_normal((RATE, 2)) * 0.05).astype(np.float32) + parts["bass"]      # melody includes bass
    mix = parts["drums"] + parts["vocals"] + parts["melody"]
    paths = {}
    for k, v in {**parts, "mix": mix}.items():
        paths[k] = out / f"{k}.wav"
        sf.write(str(paths[k]), v, RATE, subtype="FLOAT")
    return {**paths, "rate": RATE, "seconds": 1.0, "settings": settings}


def test_three_fixed_varied_songs():
    assert [o for o, *_ in LR.SONGS] == [6, 30, 7] and len({r for _, r, _ in LR.SONGS}) == 3


def test_pick_checks_the_hash_and_the_presence(tmp_path):
    make_inputs(tmp_path)
    got = LR.pick(tmp_path)
    assert [g["order"] for g in got] == [6, 30, 7] and got[0]["title"] == "Title 6"
    (tmp_path / "06-x.mp3").write_bytes(b"changed")
    with pytest.raises(SystemExit, match="sha256"):
        LR.pick(tmp_path)
    (tmp_path / "07-x.mp3").unlink()
    with pytest.raises(SystemExit):
        LR.pick(tmp_path)


def test_baseline_renders_four_flac_per_song_and_a_sheet(tmp_path):
    make_inputs(tmp_path)
    out = tmp_path / "o"
    rows = LR.render(tmp_path, out, "baseline", [], separate=fake_separate)
    assert len(rows) == 3
    for r in rows:
        for k in LR.STEMS:
            info = sf.info(str(out / r["dir"] / f"{k}.flac"))
            assert info.format == "FLAC" and info.subtype == "PCM_24" and info.frames == RATE
        assert r["residual_db"] < -90          # the four stems rebuild the mix to FLAC rounding
    text = LR.sheet("baseline", rows, "the production cascade")
    assert "Score 1-5" in text and all(k.capitalize() in text for k in LR.STEMS) and "until you accept them by ear" in text
    assert text.count("### ") == 3


def test_best_needs_a_part_and_baseline_refuses_one(tmp_path):
    make_inputs(tmp_path)
    with pytest.raises(SystemExit, match="at least one --part"):
        LR.render(tmp_path, tmp_path / "o", "best", [], separate=fake_separate)
    with pytest.raises(SystemExit, match="production cascade"):
        LR.render(tmp_path, tmp_path / "o", "baseline", [["drums", "c", "y", "bs"]], separate=fake_separate)


def test_residual_db_detects_a_missing_stem():
    rng = np.random.default_rng(0)
    s = {k: rng.standard_normal((1000, 2)) for k in LR.STEMS}
    mix = sum(s.values())
    assert LR.residual_db(mix, s) < -150
    assert LR.residual_db(mix, {**s, "bass": s["bass"] * 0}) > -10


def test_a_stem_above_full_scale_is_lowered_with_the_others_and_never_clips(tmp_path):
    make_inputs(tmp_path)

    def loud(src, out, settings):
        r = fake_separate(src, out, settings)
        d = sf.read(str(r["drums"]), dtype="float32")[0] * 40          # a drums stem far above full scale
        sf.write(str(r["drums"]), d, RATE, subtype="FLOAT")
        parts = {k: sf.read(str(r[k]), dtype="float32")[0] for k in ("vocals", "melody")}
        sf.write(str(r["mix"]), d + parts["vocals"] + parts["melody"], RATE, subtype="FLOAT")
        return r
    rows = LR.render(tmp_path, tmp_path / "o", "baseline", [], separate=loud)
    for r in rows:
        assert r["gain_db"] < -10 and r["residual_db"] < -90           # no clipping: the stems still rebuild the mix
        peaks = [float(np.abs(sf.read(str(tmp_path / "o" / r["dir"] / f"{k}.flac"))[0]).max()) for k in LR.STEMS]
        assert max(peaks) == pytest.approx(LR.PEAK, abs=1e-4)
    assert "lowered together" in LR.sheet("baseline", rows, "x")
    assert LR.headroom_gain({"a": np.array([0.5])}) == 1.0


# ---------------------------------------------------------------- batch mode (job stems-batch): any songs, any recipe, one zip per song
def make_many(tmp: Path, orders=(1, 2, 3)):
    files = []
    for order in orders:
        name = f"{order:02d}-z.mp3"
        data = f"song {order}".encode()
        (tmp / name).write_bytes(data)
        files.append({"order": order, "filename": f"{order}. Song {order}.mp3", "sha256": hashlib.sha256(data).hexdigest(),
                      "asset": {"name": name}})
    (tmp / "playlist24-inputs.json").write_text(json.dumps({"files": files}))


def test_batch_songs_all_or_listed_and_unknown_refused(tmp_path):
    make_many(tmp_path)
    assert [o for o, *_ in LR.batch_songs(tmp_path, "all")] == [1, 2, 3] == [o for o, *_ in LR.batch_songs(tmp_path, "")]
    assert [o for o, *_ in LR.batch_songs(tmp_path, "3,1,3")] == [3, 1]
    with pytest.raises(SystemExit, match=r"\[9\]"):
        LR.batch_songs(tmp_path, "1,9")


def test_batch_writes_one_zip_per_song_frees_the_flacs_and_resumes(tmp_path):
    import zipfile
    make_many(tmp_path)
    out, zips = tmp_path / "o", tmp_path / "z"
    batch = {"skipped": [], "remaining": [], "next_song_s": 1.0}
    rows = LR.render(tmp_path, out, "baseline", [], separate=fake_separate, wanted=LR.batch_songs(tmp_path, "1,2"), zip_dir=zips, batch=batch)
    assert [r["order"] for r in rows] == [1, 2] and all("wall_s" in r for r in rows)
    assert sorted(p.name for p in zips.glob("*.zip")) == ["01-song-1.zip", "02-song-2.zip"] and not list(zips.glob("*.part"))
    with zipfile.ZipFile(zips / "01-song-1.zip") as zf:
        assert sorted(zf.namelist()) == [f"01-song-1/{k}.flac" for k in sorted(LR.STEMS)]
    assert not list(out.rglob("*.flac"))          # the zip is the product; the pod's disk is freed
    # a rerun over songs 1-3 skips the two finished ones and renders only the third
    batch = {"skipped": [], "remaining": [], "next_song_s": 1.0}
    rows = LR.render(tmp_path, out, "baseline", [], separate=fake_separate, wanted=LR.batch_songs(tmp_path, "all"), zip_dir=zips, batch=batch)
    assert [r["order"] for r in rows] == [3] and batch["skipped"] == [1, 2]


def test_batch_stops_starting_songs_when_the_deadline_is_too_close(tmp_path):
    import time
    make_many(tmp_path)
    batch = {"skipped": [], "remaining": [], "next_song_s": 600.0}
    rows = LR.render(tmp_path, tmp_path / "o", "baseline", [], separate=fake_separate, wanted=LR.batch_songs(tmp_path, "all"),
                     zip_dir=tmp_path / "z", deadline=time.time() + 60, batch=batch)
    assert rows == [] and batch["remaining"] == [1, 2, 3] and not list((tmp_path / "z").glob("*.zip"))


def test_batch_main_writes_batch_json_with_timing_cost_and_exit_code(tmp_path, monkeypatch):
    from djai.lean import stems_local as L
    make_many(tmp_path)

    def sep(src, out, settings):
        if b"song 2" in Path(src).read_bytes():
            raise RuntimeError("model blew up")
        assert settings["recipe"] == "launch"
        return fake_separate(src, out, settings)
    monkeypatch.setattr(L, "separate", sep)
    z = tmp_path / "z"
    rc = LR.main([str(tmp_path), str(tmp_path / "o"), "--batch", "--recipe", "launch", "--songs", "all", "--zip-dir", str(z), "--usd-per-hr", "0.6"])
    rep = json.loads((z / "batch.json").read_text())
    assert rc == 1 and rep["recipe"] == "launch" and rep["done"] == [1, 3] and [f["order"] for f in rep["failed"]] == [2]
    assert "model blew up" in rep["failed"][0]["error"] and rep["remaining"] == []
    assert rep["wall_s"] >= 0 and rep["est_usd_upper_bound"] >= 0 and len(rep["per_song"]) == 2 and rep["audio_s"] == 2.0
    assert sorted(p.name for p in z.glob("*.zip")) == ["01-song-1.zip", "03-song-3.zip"]
    with pytest.raises(SystemExit, match="not a stems_local recipe"):
        LR.main([str(tmp_path), str(tmp_path / "o"), "--batch", "--recipe", "nope", "--zip-dir", str(z)])
    with pytest.raises(SystemExit, match="--zip-dir"):
        LR.main([str(tmp_path), str(tmp_path / "o"), "--batch"])


def test_batch_reads_the_index_it_is_given_and_refuses_a_missing_or_empty_one(tmp_path):
    make_many(tmp_path)
    (tmp_path / "intro-inputs.json").write_text(json.dumps({"files": []}))
    with pytest.raises(SystemExit, match="lists no songs"):
        LR.batch_songs(tmp_path, "all", "intro-inputs.json")
    with pytest.raises(SystemExit, match="not in the inputs"):
        LR.batch_songs(tmp_path, "all", "nope.json")
    # the owner's songs: any audio format, ids = their order in the index
    files = []
    for order, ext in ((1, ".m4a"), (2, ".wav")):
        name = f"{order:02d}-q{ext}"
        data = f"own {order}".encode()
        (tmp_path / name).write_bytes(data)
        files.append({"order": order, "filename": f"My Song {order}{ext}", "sha256": hashlib.sha256(data).hexdigest(), "asset": {"name": name}})
    (tmp_path / "intro-inputs.json").write_text(json.dumps({"files": files}))
    got = LR.pick(tmp_path, LR.batch_songs(tmp_path, "2,1", "intro-inputs.json"), "intro-inputs.json")
    assert [(g["order"], g["title"]) for g in got] == [(2, "My Song 2"), (1, "My Song 1")]
    rows = LR.render(tmp_path, tmp_path / "o", "baseline", [], separate=fake_separate, wanted=LR.batch_songs(tmp_path, "all", "intro-inputs.json"),
                     zip_dir=tmp_path / "z", batch={"skipped": [], "remaining": [], "next_song_s": 1.0}, index="intro-inputs.json")
    assert [r["order"] for r in rows] == [1, 2]
