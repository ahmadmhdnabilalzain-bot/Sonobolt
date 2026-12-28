"""The re-split job's recipe ``mega`` through listen_render's own batch path, with a fake network."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf

from djai.lean.splitter_service import model as M

ROOT = Path(__file__).parents[1]
_spec = importlib.util.spec_from_file_location("listen_render_resplit", ROOT / "tools/stemtrain/listen_render.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)


def test_mega_batch_writes_four_parts_that_add_up(tmp_path, monkeypatch, capsys):
    def loader(name, settings, heads):
        return lambda c: np.stack([0.2 * c for _ in heads], 1).astype(np.float32)
    real = M.Separator
    monkeypatch.setattr(M, "Separator", lambda: real(loader=loader))
    mix = (0.1 * np.random.default_rng(0).standard_normal((3 * 44100, 2))).astype(np.float32)
    sf.write(str(tmp_path / "01.wav"), mix, 44100, subtype="FLOAT")
    sha = hashlib.sha256((tmp_path / "01.wav").read_bytes()).hexdigest()
    (tmp_path / "i.json").write_text(json.dumps({"files": [{"order": 1, "filename": "Secret Title.wav", "sha256": sha, "asset": {"name": "01.wav"}}]}))
    assert R.main([str(tmp_path), str(tmp_path / "flac"), "--batch", "--index", "i.json", "--recipe", "mega",
                   "--zip-dir", str(tmp_path / "out")]) == 0
    rep = json.loads((tmp_path / "out" / "batch.json").read_text())
    assert rep["done"] == [1] and rep["per_song"][0]["residual_db"] < -80
    names = zipfile.ZipFile(next((tmp_path / "out").glob("*.zip"))).namelist()
    assert sorted(n.split("/")[1] for n in names) == ["bass.flac", "drums.flac", "melody.flac", "vocals.flac"]
    said = capsys.readouterr().out + (tmp_path / "out" / "batch.json").read_text() + " ".join(names)
    assert "secret" not in said.lower()                  # numbers only: the runner prints these into a public log
