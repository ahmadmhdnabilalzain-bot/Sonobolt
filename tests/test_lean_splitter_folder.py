"""A made-up song through the re-split job (fake network) into a DJ song folder, and what its check catches."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.lean.splitter_service import model as M

JOBS = Path(__file__).parents[1] / "tools/stemtrain/jobs"
sys.path.insert(0, str(JOBS))


def module(name):
    spec = importlib.util.spec_from_file_location(f"{name}_t", JOBS / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


R, F = module("resplit"), module("song_folder")
RATE = 44100


def loader(name, settings, heads):
    share = {"vocal": 0.2, "drums": 0.3, "piano": 0.4, "bass": 0.1}
    return lambda c: np.stack([share.get(h, 0.0) * c for h in heads], 1).astype(np.float32)


@pytest.fixture
def made(tmp_path):
    mix = (0.4 * np.random.default_rng(0).standard_normal((4 * RATE, 2))).astype(np.float32)     # loud: a gain applies
    sf.write(str(tmp_path / "07.wav"), mix, RATE, subtype="FLOAT")
    sha = hashlib.sha256((tmp_path / "07.wav").read_bytes()).hexdigest()
    (tmp_path / R.INDEX).write_text(json.dumps({"files": [{"order": 7, "sha256": sha, "asset": {"name": "07.wav"}}]}))
    assert R.run(tmp_path, tmp_path / "zips", [7], M.Separator(loader=loader))["done"] == [7]
    return tmp_path, tmp_path / "zips" / "07-song.zip", tmp_path / "07.wav"


def test_the_folder_holds_three_files_and_the_measuring_parts_apart(made):
    tmp, packed, song = made
    rec = F.build(packed, song, tmp / "dj")
    folder = tmp / "dj" / "07"
    assert sorted(p.name for p in folder.iterdir()) == ["beat_bass.flac", "check.json", "instrumental.flac", "measuring", "song.wav"]
    assert sorted(p.name for p in (folder / "measuring").iterdir()) == ["bass.flac", "drums.flac", "melody.flac", "vocals.flac"]
    assert (folder / "song.wav").read_bytes() == song.read_bytes()
    assert rec["order"] == 7 and rec["lengths"] and rec["sums"] and rec["no_clipping"] and rec["gain"] < 1
    assert F.main([str(packed), str(song), str(tmp / "again")]) == 0


def rewrite(packed, name, change):
    with zipfile.ZipFile(packed) as z:
        held = {n: z.read(n) for n in z.namelist()}
    x, rate = sf.read(io.BytesIO(held[name]), dtype="float32", always_2d=True)
    b = io.BytesIO()
    sf.write(b, change(x), rate, format="FLAC", subtype="PCM_24")
    held[name] = b.getvalue()
    with zipfile.ZipFile(packed, "w") as z:
        for n, data in held.items():
            z.writestr(n, data)


@pytest.mark.parametrize("name, change, failed", [
    ("instrumental.flac", lambda x: x[:-100], "lengths"),
    ("beat_bass.flac", lambda x: 0.5 * x, "sums"),
    ("instrumental.flac", lambda x: np.clip(3 * x, -1, 1), "no_clipping")])
def test_a_broken_song_is_caught(made, name, change, failed):
    tmp, packed, song = made
    rewrite(packed, name, change)
    assert F.build(packed, song, tmp / "dj")[failed] is False


def test_voice_and_drums_left_behind_are_read():
    rng = np.random.default_rng(2)
    voice, other = (0.1 * rng.standard_normal((2, 2 * RATE, 2))).astype(np.float32)
    drums = np.zeros_like(voice)
    for t in range(RATE // 4, 2 * RATE - RATE // 4, RATE // 4):
        drums[t:t + 2000] = 0.3 * rng.standard_normal((2000, 2)) * np.exp(-np.arange(2000) / 300)[:, None]

    def parts(voice_left, drums_left):
        mel = 0.05 * other + drums_left * drums
        return {"instrumental": mel + drums + voice_left * voice, "beat_bass": drums.copy(), "measuring/vocals": voice,
                "measuring/melody": mel, "measuring/drums": drums, "measuring/bass": 0 * voice}
    clean = F.check(voice + 0.05 * other + drums, parts(0.0, 0.0))
    dirty = F.check(voice + 0.05 * other + drums, parts(0.3, 0.6))
    assert dirty["voice_left_db"] > clean["voice_left_db"] + 10 and dirty["drums_left_db"] > clean["drums_left_db"] + 10
    assert dirty["melody_jumps_at_hits"] > 0.8 > clean["melody_jumps_at_hits"] + 0.6
