"""The stretcher measures (DJAI-579): an unchanged signal reads as unchanged, known damage reads as damage, and a run that
was stopped goes on where it was."""
from __future__ import annotations

import json
import shutil

import numpy as np
import pytest

pytest.importorskip("scipy")
pytest.importorskip("librosa")

from tools.stretch import measure  # noqa: E402

RATE = 44100


def _voice(seconds=14):
    t = np.arange(seconds * RATE) / RATE
    x = sum(a * np.sin(2 * np.pi * 220 * k * t) for k, a in ((1, 0.2), (2, 0.1), (3, 0.15), (5, 0.05)))
    x *= 0.5 + 0.5 * (np.sin(2 * np.pi * 1.5 * t) > 0)                   # syllables
    return np.stack((x, 0.8 * x), 1).astype(np.float32)


def test_unchanged_reads_unchanged_and_damage_reads_as_damage():
    x = _voice(8)
    same = measure.measure(x, x, 1.0, 1.0)
    assert same["harm_db"] < 0.01 and abs(same["noise_db"]) < 0.01 and same["start_ms"] == 0 and same["length_ms"] == 0
    assert abs(same["side_db"]) < 0.01 and abs(same["corr"]) < 1e-6
    noisy = x + 0.03 * np.random.default_rng(1).standard_normal(x.shape).astype(np.float32)
    assert measure.measure(x, noisy, 1.0, 1.0)["noise_db"] > 3
    late = np.concatenate((np.zeros((RATE // 50, 2), np.float32), x))[: len(x)]
    assert measure.measure(x, late, 1.0, 1.0)["start_ms"] == pytest.approx(20, abs=2)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_a_run_writes_a_table_a_tool_and_goes_on_where_it_was(tmp_path):
    folder = tmp_path / "07"
    folder.mkdir()
    np.save(folder / "vocals.npy", (_voice() * 20000).astype(np.int16))
    np.save(folder / "other.npy", np.zeros((14 * RATE, 2), np.int16))
    (folder / "song.json").write_text(json.dumps({"scale": 1 / 32767}))
    rows = measure.run([folder], tmp_path / "out", seconds=6, wanted=["vocoder"])
    assert len(rows) == 8 and {r["part"] for r in rows} == {"vocals"}
    text = (tmp_path / "out" / "table.txt").read_text()
    assert "TOOL vocoder (1 songs)" in text and "key +2" in text and str(tmp_path) not in text
    before = (tmp_path / "out" / "results.jsonl").read_text()
    assert len(measure.run([folder], tmp_path / "out", seconds=6, wanted=["vocoder"])) == 8
    assert (tmp_path / "out" / "results.jsonl").read_text() == before
