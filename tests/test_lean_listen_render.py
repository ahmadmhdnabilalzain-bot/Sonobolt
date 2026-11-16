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
