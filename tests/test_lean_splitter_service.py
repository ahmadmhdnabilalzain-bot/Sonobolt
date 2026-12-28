"""The splitter service's model and cleaning parts with a fake network: no weights, no torch, no network."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.lean import ModelError
from djai.lean.splitter_service import cleaning as C
from djai.lean.splitter_service import model as M
from djai.lean.splitter_service import pipeline as P

RATE = 44100
_spec = importlib.util.spec_from_file_location("splitter_bench",
                                               Path(__file__).parents[1] / "tools/stemtrain/jobs/splitter_bench.py")
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)


def fake_loader(name, settings, heads):
    """Each head a fixed share of its input, in the order asked for."""
    share = {"drums": 0.3, "percussion": 0.2, "bass": 0.25, "vocal": 0.15}

    def run(chunks):
        return np.stack([share.get(h, 0.1) * chunks for h in heads], 1).astype(np.float32)
    run.batch, run.device = 2, "cpu"
    return run


def noise(seconds, level=0.1, seed=0):
    return (level * np.random.default_rng(seed).standard_normal((int(seconds * RATE), 2))).astype(np.float32)


@pytest.fixture
def sep():
    return M.Separator(loader=fake_loader)


def test_louder_bin_never_adds_the_two_heads():
    x = noise(1)
    assert np.allclose(C.louder_bin(x, x), x, atol=1e-5)                        # both hear it: counted once
    assert np.allclose(C.louder_bin(0 * x, x), x, atol=1e-5)                    # only percussion hears it: kept
    assert np.allclose(C.louder_bin(x, 0 * x), x, atol=1e-5)


def test_parts_add_up_to_the_song(sep):
    mix = noise(12)
    got = P.split_span(sep, mix)
    assert set(got) == set(("beat_bass", "melody", "vocals")) and all(v.shape == mix.shape for v in got.values())
    assert np.abs(sum(got.values()) - mix).max() < 1e-6


def test_window_is_sample_exact(sep):
    mix = noise(40)
    got = P.split_span(sep, mix, (12.5, 20.25))
    assert len(got["beat_bass"]) == round(7.75 * RATE)
    assert np.allclose(got["vocals"], 0.15 * mix[round(12.5 * RATE):round(20.25 * RATE)], atol=1e-6)
    with pytest.raises(ModelError):
        P.split_span(sep, mix, (41, 45))


def test_one_common_gain_and_no_clipping(sep, tmp_path):
    mix = noise(3, level=0.9)
    rec = P.split(sep, mix, tmp_path)
    assert rec["gain_db"] < 0 and rec["sum_error_db"] < -80
    for k in ("beat_bass", "melody", "vocals"):
        x, rate = sf.read(str(tmp_path / f"{k}.wav"), always_2d=True)
        assert rate == RATE and sf.info(str(tmp_path / f"{k}.wav")).subtype == "PCM_24"
        assert C.true_peak(x.astype(np.float32)) <= 10 ** (-1 / 20) + 1e-3


def test_quiet_song_keeps_its_level(sep, tmp_path):
    assert P.split(sep, noise(3, level=0.05), tmp_path)["gain_db"] == 0


def test_bench_reports_numbers_only(sep, tmp_path):
    in_dir, out = tmp_path / "in", tmp_path / "out"
    in_dir.mkdir()
    sf.write(str(in_dir / "07-abc.wav"), noise(6), RATE, subtype="FLOAT")
    sha = hashlib.sha256((in_dir / "07-abc.wav").read_bytes()).hexdigest()
    (in_dir / "i.json").write_text(json.dumps({"files": [{"order": 7, "filename": "Secret Title.wav", "sha256": sha,
                                                          "asset": {"name": "07-abc.wav"}}]}))
    assert B.bench(in_dir, out, None, 0.82, songs=(("intro", "i.json", 7),), sep=sep) == 0
    report = (out / "splitter_bench.json").read_text()
    assert "Secret" not in report and json.loads(report)["songs"][0]["whole"]["sum_error_db"] < -80
    assert sorted(p.name for p in out.iterdir()) == ["intro-07.zip", "splitter_bench.json"]


def test_bench_refuses_a_changed_file(sep, tmp_path):
    (tmp_path / "a.wav").write_bytes(b"x")
    (tmp_path / "i.json").write_text(json.dumps({"files": [{"order": 1, "sha256": "0" * 64, "asset": {"name": "a.wav"}}]}))
    assert B.bench(tmp_path, tmp_path / "o", None, 0.82, songs=(("intro", "i.json", 1),), sep=sep) == 1


def test_the_four_part_recipe_is_still_there():
    mix = noise(3)
    got = P.split_span(M.Separator(loader=fake_loader, recipe="four"), mix)
    assert set(got) == {"drums", "bass", "vocals", "melody"} and np.abs(sum(got.values()) - mix).max() < 1e-6
