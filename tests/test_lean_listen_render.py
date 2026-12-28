"""tools/stemtrain/listen_render.py: the owner's songs split into one zip of four FLACs each. A fake separator and synthetic songs; no
weights, no network, no real audio."""
import hashlib
import io
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "stemtrain"))
import listen_render as LR  # noqa: E402

RATE = 44100


def fake_separate(src, out):
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(len(Path(src).read_bytes()))
    parts = {k: (rng.standard_normal((RATE, 2)) * 0.05).astype(np.float32) for k in ("drums", "vocals", "bass")}
    parts["melody"] = (rng.standard_normal((RATE, 2)) * 0.05).astype(np.float32) + parts["bass"]      # melody includes bass
    mix = parts["drums"] + parts["vocals"] + parts["melody"]
    paths = {}
    for k, v in {**parts, "mix": mix}.items():
        paths[k] = out / f"{k}.wav"
        sf.write(str(paths[k]), v, RATE, subtype="FLOAT")
    return {**paths, "rate": RATE, "seconds": 1.0}


def make_many(tmp: Path, orders=(1, 2, 3)):
    files = []
    for order in orders:
        name = f"{order:02d}-z.mp3"
        data = f"song {order}".encode()
        (tmp / name).write_bytes(data)
        files.append({"order": order, "filename": f"{order}. Song {order}.mp3", "sha256": hashlib.sha256(data).hexdigest(),
                      "asset": {"name": name}})
    (tmp / LR.INDEX).write_text(json.dumps({"files": files}))


def ledger():
    return {"skipped": [], "remaining": [], "next_song_s": 1.0}


def render(tmp: Path, spec="all", separate=fake_separate, batch=None, **kw):
    return LR.render(tmp, tmp / "o", None, separate, LR.batch_songs(tmp, spec), tmp / "z",
                     ledger() if batch is None else batch, **kw)


def flacs(tmp: Path, order=1) -> dict:
    with zipfile.ZipFile(next((tmp / "z").glob(f"{order:02d}-*.zip"))) as zf:
        return {Path(n).stem: sf.read(io.BytesIO(zf.read(n)))[0] for n in zf.namelist()}


def test_pick_checks_the_hash_and_the_presence(tmp_path):
    make_many(tmp_path)
    wanted = LR.batch_songs(tmp_path, "1,2")
    got = LR.pick(tmp_path, wanted)
    assert [g["order"] for g in got] == [1, 2] and got[0]["title"] == "Song 1"
    (tmp_path / "01-z.mp3").write_bytes(b"changed")
    with pytest.raises(SystemExit, match="sha256"):
        LR.pick(tmp_path, wanted)
    (tmp_path / "02-z.mp3").unlink()
    with pytest.raises(SystemExit):
        LR.pick(tmp_path, wanted)


def test_residual_db_detects_a_missing_stem():
    rng = np.random.default_rng(0)
    s = {k: rng.standard_normal((1000, 2)) for k in LR.STEMS}
    mix = sum(s.values())
    assert LR.residual_db(mix, s) < -150
    assert LR.residual_db(mix, {**s, "bass": s["bass"] * 0}) > -10


def test_a_stem_above_full_scale_is_lowered_with_the_others_and_never_clips(tmp_path):
    make_many(tmp_path, (1,))

    def loud(src, out):
        r = fake_separate(src, out)
        d = sf.read(str(r["drums"]), dtype="float32")[0] * 40          # a drums stem far above full scale
        sf.write(str(r["drums"]), d, RATE, subtype="FLOAT")
        parts = {k: sf.read(str(r[k]), dtype="float32")[0] for k in ("vocals", "melody")}
        sf.write(str(r["mix"]), d + parts["vocals"] + parts["melody"], RATE, subtype="FLOAT")
        return r
    (row,) = render(tmp_path, separate=loud)
    assert row["gain_db"] < -10 and row["residual_db"] < -90           # no clipping: the stems still rebuild the mix
    assert max(float(np.abs(v).max()) for v in flacs(tmp_path).values()) == pytest.approx(LR.PEAK, abs=1e-4)
    assert LR.headroom_gain({"a": np.array([0.5])}) == 1.0


# ---------------------------------------------------------------- the batch: any songs, one zip per song
def test_batch_songs_all_or_listed_and_unknown_refused(tmp_path):
    make_many(tmp_path)
    assert [o for o, *_ in LR.batch_songs(tmp_path, "all")] == [1, 2, 3] == [o for o, *_ in LR.batch_songs(tmp_path, "")]
    assert [o for o, *_ in LR.batch_songs(tmp_path, "3,1,3")] == [3, 1]
    with pytest.raises(SystemExit, match=r"\[9\]"):
        LR.batch_songs(tmp_path, "1,9")


def test_batch_writes_one_zip_per_song_frees_the_flacs_and_resumes(tmp_path, capsys):
    make_many(tmp_path)
    rows = render(tmp_path, "1,2")
    assert [r["order"] for r in rows] == [1, 2] and all("wall_s" in r and r["residual_db"] < -90 for r in rows)
    out, zips = tmp_path / "o", tmp_path / "z"
    assert sorted(p.name for p in zips.glob("*.zip")) == ["01-song.zip", "02-song.zip"] and not list(zips.glob("*.part"))
    with zipfile.ZipFile(zips / "01-song.zip") as zf:
        assert sorted(zf.namelist()) == [f"01-song/{k}.flac" for k in sorted(LR.STEMS)]
        info = sf.info(io.BytesIO(zf.read("01-song/bass.flac")))
    assert info.format == "FLAC" and info.subtype == "PCM_24" and info.frames == RATE
    assert not list(out.rglob("*.flac"))          # the zip is the product; the pod's disk is freed
    # a rerun over songs 1-3 skips the two finished ones and renders only the third
    batch = ledger()
    rows = render(tmp_path, batch=batch)
    assert [r["order"] for r in rows] == [3] and batch["skipped"] == [1, 2]


def test_titles_name_the_folders_only_when_asked(tmp_path):
    make_many(tmp_path, (1,))
    render(tmp_path, titles=True)
    assert [p.name for p in (tmp_path / "z").glob("*.zip")] == ["01-song-1.zip"]


def test_batch_stops_starting_songs_when_the_deadline_is_too_close(tmp_path):
    make_many(tmp_path)
    batch = {"skipped": [], "remaining": [], "next_song_s": 600.0}
    rows = render(tmp_path, batch=batch, deadline=time.time() + 60)
    assert rows == [] and batch["remaining"] == [1, 2, 3] and not list((tmp_path / "z").glob("*.zip"))


def test_batch_main_writes_batch_json_with_timing_cost_and_exit_code(tmp_path, monkeypatch):
    make_many(tmp_path)

    def sep(src, out):
        if b"song 2" in Path(src).read_bytes():
            raise RuntimeError("model blew up")
        return fake_separate(src, out)
    monkeypatch.setattr(LR, "mega_separate", lambda: sep)
    z = tmp_path / "z"
    args = [str(tmp_path), str(tmp_path / "o"), "--batch", "--songs", "all", "--zip-dir", str(z), "--usd-per-hr", "0.6"]
    rc = LR.main(args)
    rep = json.loads((z / "batch.json").read_text())
    assert rc == 1 and rep["recipe"] == "mega" and rep["done"] == [1, 3] and [f["order"] for f in rep["failed"]] == [2]
    assert "model blew up" in rep["failed"][0]["error"] and rep["remaining"] == []
    assert rep["wall_s"] >= 0 and rep["est_usd_upper_bound"] >= 0 and len(rep["per_song"]) == 2 and rep["audio_s"] == 2.0
    assert sorted(p.name for p in z.glob("*.zip")) == ["01-song.zip", "03-song.zip"]
    with pytest.raises(SystemExit):
        LR.main([*args, "--recipe", "cascade"])                      # there is no other splitter to name
    with pytest.raises(SystemExit):
        LR.main([str(tmp_path), str(tmp_path / "o"), "--batch"])     # no --zip-dir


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
    rows = LR.render(tmp_path, tmp_path / "o", None, fake_separate, LR.batch_songs(tmp_path, "all", "intro-inputs.json"), tmp_path / "z",
                     ledger(), index="intro-inputs.json")
    assert [r["order"] for r in rows] == [1, 2]
