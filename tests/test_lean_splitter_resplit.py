"""The re-split job with a fake network: three parts that add up, measuring heads apart, numbers only."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf

from djai.lean.splitter_service import model as M
from djai.lean.splitter_service import cleaning as C
from djai.lean.splitter_service import recipes as RC

JOBS = Path(__file__).parents[1] / "tools/stemtrain/jobs"
sys.path.insert(0, str(JOBS))
_spec = importlib.util.spec_from_file_location("resplit_job", JOBS / "resplit.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)


def loader(name, settings, heads):
    return lambda c: np.stack([(0.3 if h in C.BEAT_HEADS else 0.1) * c for h in heads], 1).astype(np.float32)


def test_every_head_a_recipe_names_is_one_mega53_has():
    have = set("""accordion acoustic-guitar back-vocal banjo bass bassoon bells bowed_strings brass cello clarinet congas
        digital-piano dobro double-bass drums electric-guitar flute french-horn glockenspiel guitar harmonica harp
        harpsichord hh keys kick lead-vocal mandolin marimba oboe organ percussion piano saxophone sitar snare strings
        synth tambourine timpani toms triangle trombone trumpet tuba ukulele viola violin vocal wind wind-chimes woodwind""".split())
    for r in RC.RECIPES.values():
        assert set(r.heads) <= have and set(r.measure) <= set(r.heads) and len(set(r.heads)) == len(r.heads)
    groups = (C.BEAT_HEADS, C.BASS_HEADS, C.PITCHED_HEADS, C.VOICE_HEADS)
    assert sorted(h for g in groups for h in g) == sorted(have)          # every head is in exactly one group


def test_three_parts_add_up_and_measuring_is_apart(tmp_path, capsys):
    mix = (0.1 * np.random.default_rng(0).standard_normal((3 * 44100, 2))).astype(np.float32)
    sf.write(str(tmp_path / "01.wav"), mix, 44100, subtype="FLOAT")
    sha = hashlib.sha256((tmp_path / "01.wav").read_bytes()).hexdigest()
    (tmp_path / R.INDEX).write_text(json.dumps({"files": [{"order": 1, "filename": "Secret Title.wav", "sha256": sha,
                                                           "asset": {"name": "01.wav"}}]}))
    rep = R.run(tmp_path, tmp_path / "out", [1, 2], M.Separator(loader=loader))
    assert rep["done"] == [1] and rep["failed"] == [{"order": 2, "error": "ValueError"}]
    assert rep["per_song"][0]["residual_db"] < -80
    z = zipfile.ZipFile(tmp_path / "out" / "01-song.zip")
    assert sorted(z.namelist()) == ["beat_bass.flac", "instrumental.flac", "measuring/bass.flac", "measuring/drums.flac",
                                    "measuring/melody.flac", "measuring/vocals.flac"]
    names = ("instrumental", "beat_bass", "measuring/vocals", "measuring/melody")
    x = {n: sf.read(io.BytesIO(z.read(n + ".flac")), dtype="float32", always_2d=True)[0] for n in names}
    assert np.abs(mix - x["instrumental"] - x["measuring/vocals"]).max() < 1e-6                 # song - instrumental = vocals
    assert np.abs(x["instrumental"] - x["beat_bass"] - x["measuring/melody"]).max() < 1e-6
    assert "secret" not in (capsys.readouterr().out + (tmp_path / "out" / "batch.json").read_text()).lower()
    assert R.run(tmp_path, tmp_path / "out", [1], M.Separator(loader=loader))["skipped_existing"] == [1]


def test_the_job_stops_by_itself_when_the_first_song_does_not_fit(tmp_path):
    def too_big(name, settings, heads):
        def run(chunks):
            raise MemoryError()
        return run
    sf.write(str(tmp_path / "01.wav"), np.zeros((44100, 2), np.float32), 44100, subtype="FLOAT")
    sha = hashlib.sha256((tmp_path / "01.wav").read_bytes()).hexdigest()
    (tmp_path / R.INDEX).write_text(json.dumps({"files": [{"order": 1, "sha256": sha, "asset": {"name": "01.wav"}}]}))
    rep = R.run(tmp_path, tmp_path / "out", [1, 2, 4], M.Separator(loader=too_big))
    assert rep["stopped"] and rep["remaining"] == [2, 4] and len(rep["failed"]) == 1
