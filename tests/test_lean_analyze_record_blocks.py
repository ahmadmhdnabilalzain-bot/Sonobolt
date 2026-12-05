"""``analyze`` puts the loudness/stereo block, source-quality flags and spectrum sidecar into one run.

The merge train joined three independent additions in ``analyze.py`` (``_levels``,
``_source_quality``, ``_write_spectrum``). Synthetic stereo signal, cached stems/beats/ASR
so nothing heavy runs; this checks the wiring and that a failure in any one never stops the job.
"""
import json

import numpy as np
import soundfile as sf

from djai.lean import SAMPLE_RATE as RATE
from djai.lean import analyze as A
from djai.lean.analysis import spectrum

BEATS = 0.5 + np.arange(190) * 0.5
WORDS = [{"start": 20.0 + i, "end": 20.5 + i, "word": "la", "p": 0.9} for i in range(40)]


def _cached(tmp_path):
    rng = np.random.default_rng(0)
    n = 100 * RATE
    drums = np.zeros((n, 2), np.float32)
    burst = (rng.standard_normal((2000, 2)) * np.exp(-np.arange(2000) / 300)[:, None]).astype(np.float32)
    for t in BEATS:
        a = int(t * RATE)
        drums[a:a + 2000] += burst
    vocals = (0.05 * rng.standard_normal((n, 2))).astype(np.float32)
    vocals[:20 * RATE] = 0
    parts = {"drums": drums, "vocals": vocals,
             "bass": (0.03 * rng.standard_normal((n, 2))).astype(np.float32),
             "other": (0.03 * rng.standard_normal((n, 2))).astype(np.float32)}
    src = tmp_path / "song.wav"
    sf.write(src, sum(parts.values()), RATE, subtype="FLOAT")
    work = tmp_path / "work"
    (work / "stems/htdemucs/song").mkdir(parents=True)
    for k, v in parts.items():
        sf.write(work / "stems/htdemucs/song" / f"{k}.wav", v, RATE, subtype="FLOAT")
    (work / "beats.json").write_text(json.dumps({"beats": BEATS.tolist(), "downbeats": BEATS[::4].tolist()}))
    (work / "asr.json").write_text(json.dumps({"model": "t", "language": "es", "language_probability": 1.0,
                                               "words": WORDS}))
    return src, work


def _offline(monkeypatch):
    def nope(*a, **k):
        raise AssertionError("cached work was redone")
    for name in ("transcribe", "estimate_beats"):
        monkeypatch.setattr(A, name, nope)
    monkeypatch.setattr(A.subprocess, "run", nope)
    monkeypatch.setattr(A, "snap_grid_to_drums", lambda grid, drums, rate: (grid, {"applied": False}))   # needs librosa

    def feats(mix, harmonic, vocals, grid, rate):                    # needs librosa
        k = len(grid.bars)
        return {"mix_db": np.zeros(k), "vocal_db": np.zeros(k), "vocal_active": np.ones(k, bool)}
    monkeypatch.setattr(A, "bar_features", feats)
    monkeypatch.setattr(A, "find_choruses", lambda *a, **k: [])
    monkeypatch.setattr(A, "refine_boundaries", lambda ch, *a, **k: ch)
    monkeypatch.setattr(A, "first_vocal_bar", lambda *a, **k: 0)
    monkeypatch.setattr(A, "refine_entry", lambda v, g, cue, r: (cue, {}))


def test_analyze_record_carries_levels_source_quality_and_spectrum_sidecar(tmp_path, monkeypatch):
    src, work = _cached(tmp_path)
    _offline(monkeypatch)
    rec = A.analyze(src, work)
    assert "error" not in rec["levels"]
    assert isinstance(rec["levels"]["stereo"], dict)
    assert "bandwidth_verdict" in rec["source_quality"]
    assert json.loads((work / spectrum.SIDECAR).read_text())["schema"] == spectrum.STRIP_SCHEMA
    top = list(rec)
    assert len(top) == len(set(top)) and {"levels", "source_quality", "preflight", "stems"} <= set(top)
    assert "stereo" not in top                      # the stereo report lives inside levels only
    assert json.loads((work / "analysis.json").read_text())["levels"] == rec["levels"]


def test_a_failure_in_any_of_the_three_never_blocks_the_job(tmp_path, monkeypatch):
    src, work = _cached(tmp_path)
    _offline(monkeypatch)

    def boom(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr("djai.lean.levelreport.loudness_block", boom)
    monkeypatch.setattr(A.source_quality, "compute", boom)
    monkeypatch.setattr(A.spectrum, "build_strip", boom)
    rec = A.analyze(src, work, force=True)
    assert rec["levels"] == {"error": "RuntimeError: boom"}
    assert rec["source_quality"] is None
    assert not (work / spectrum.SIDECAR).exists()
    assert rec["grid"] and (work / "analysis.json").exists()
