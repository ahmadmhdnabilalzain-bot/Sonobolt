"""``tempo_level`` in the pipeline: the three calls (analyze, the grid builders, the tempo block) and one whole run.
Synthetic audio; the tracker is replaced by a fixed answer and no words are recognised."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("librosa")
soundfile = pytest.importorskip("soundfile")

from djai.lean import analyze as A  # noqa: E402
from djai.lean import grid as G  # noqa: E402
from djai.lean import upgrade as U  # noqa: E402
from djai.lean.analysis import beat_grid as BG  # noqa: E402
from djai.lean.analysis import bpm_window as W  # noqa: E402

RATE = 44100
EIGHTH = 60 / 216                      # a 6/8 at 72 dotted beats a minute, as a tracker that counts eighths hears it
LEVEL = {"factor": 1 / 3, "certainty": "evidence", "levels": [72.0, 216.0], "min_bar_s": 1.5}


def _six_eight(bars: int = 30) -> tuple[dict[str, np.ndarray], np.ndarray, np.ndarray]:
    """Four stems of a 6/8 (kick, two hats, snare, two hats) and the tracker's answer: every eighth, a downbeat
    every six."""
    rng = np.random.default_rng(0)
    beats = 0.1 + EIGHTH * np.arange(6 * bars)
    n = int((beats[-1] + 1) * RATE)
    drums = np.zeros(n)
    u = np.arange(4000) / RATE
    hit = {0: 0.8 * np.sin(2 * np.pi * 60 * u) * np.exp(-u * 30), 3: 0.4 * rng.standard_normal(4000) * np.exp(-u * 60)}
    hat = 0.001 * rng.standard_normal(4000) * np.exp(-u * 150)
    for i, t in enumerate(beats):
        a = int(round(t * RATE))
        drums[a:a + 4000] += hit.get(i % 6, hat)
    t = np.arange(n) / RATE
    stems = {"drums": drums, "bass": 0.1 * np.sin(2 * np.pi * 55 * t), "other": 0.05 * np.sin(2 * np.pi * 220 * t),
             "vocals": np.zeros(n)}
    return ({k: np.repeat(v[:, None], 2, axis=1).astype(np.float32) for k, v in stems.items()}, beats, beats[::6])


def _prepare(root, monkeypatch):
    stems, beats, downs = _six_eight()
    paths = {}
    for k, v in stems.items():
        paths[k] = root / f"{k}.wav"
        soundfile.write(paths[k], v, RATE, subtype="FLOAT")
    mix = root / "01.wav"
    soundfile.write(mix, sum(stems.values()), RATE, subtype="FLOAT")
    monkeypatch.setattr(A, "estimate_beats", lambda path, *a, **k: (beats, downs))
    monkeypatch.setattr(A, "transcribe", lambda path, **kw: {"model": "none", "language": "en",
                                                             "language_probability": 0.0, "words": []})
    return mix, paths, beats


def test_analyze_takes_the_chosen_beats_and_records_the_level(tmp_path, monkeypatch):
    mix, paths, beats = _prepare(tmp_path, monkeypatch)
    seen = []
    build = A.build_grid
    monkeypatch.setattr(A, "build_grid", lambda *a, **kw: (seen.append(kw), build(*a, **kw))[1])

    record = A.analyze(mix, tmp_path / "w", given_stems=paths)

    assert record["tempo_level"] == {**LEVEL, "factor": pytest.approx(1 / 3),
                                     "levels": pytest.approx(LEVEL["levels"], abs=0.5)}
    assert record["grid"]["bpm"] == pytest.approx(72, abs=0.3)
    assert seen == [{"min_bar_s": 1.5}]
    cached = A.json.loads((tmp_path / "w" / "beats.json").read_text())
    assert len(cached["beats"]) == pytest.approx(len(beats) / 3, abs=1)
    assert cached["tracked"]["beats"] == pytest.approx(beats.tolist())


def test_a_cache_from_before_is_levelled_once(tmp_path, monkeypatch):
    mix, paths, beats = _prepare(tmp_path, monkeypatch)
    work = tmp_path / "w"
    work.mkdir()
    (work / "beats.json").write_text(A.json.dumps(
        {"model": "cached", "beats": beats.tolist(), "downbeats": beats[::6].tolist()}))
    monkeypatch.setattr(A, "estimate_beats", lambda *a, **k: pytest.fail("the cache is there"))

    A.analyze(mix, work, given_stems=paths)
    once = (work / "beats.json").read_text()
    record = A.analyze(mix, work, given_stems=paths, force=True)

    assert (work / "beats.json").read_text() == once
    assert record["grid"]["bpm"] == pytest.approx(72, abs=0.3)


def _three_beat(bpm: float = 138.0, n: int = 240):
    beats = 60 / bpm * np.arange(n)
    return beats, beats[::3], float(beats[-1]) + 1


def test_refine_grid_passes_the_shortest_bar_to_the_piecewise_grid(monkeypatch):
    seen = []
    monkeypatch.setattr(G, "_piecewise_grid", lambda grid, det, downs, min_bar_s: seen.append(min_bar_s))
    beats, downs, duration = _three_beat()
    g0 = G.build_grid(beats, downs, duration, min_bar_s=1.125)

    G.refine_grid(g0, beats, downs, min_bar_s=1.125)
    BG.decide(g0, beats, downs, g0, {}, min_bar_s=1.125)

    assert seen and set(seen) == {1.125}


def test_a_piece_of_a_three_beat_song_is_not_halved():
    head = 60 / 138 * np.arange(96)
    beats = np.concatenate((head, head[-1] + 60 / 138 + 60 / 150 * np.arange(96)))
    downs, duration = beats[::3], float(beats[-1]) + 1
    g0 = G.build_grid(beats, downs, duration, min_bar_s=1.125)

    kept, _ = G.refine_grid(g0, beats, downs, min_bar_s=1.125)
    halved, _ = G.refine_grid(g0, beats, downs)

    assert [round(a["bpm"]) for a in kept.anchors] == [138, 150]
    assert [round(a["bpm"]) for a in halved.anchors] == [69, 75]


@pytest.mark.parametrize("level,value", [(LEVEL, 72.0), ({**LEVEL, "certainty": "tracked"}, 144.0), (None, 144.0)])
def test_the_tempo_block_does_not_fold_a_level_chosen_from_the_audio(monkeypatch, level, value):
    """72 BPM and a window that only holds its double: folded, unless the level came from the onsets."""
    beats = 60 / 72 * np.arange(120)
    grid = {"beats": beats.tolist(), "downbeat_beat_index": list(range(0, 120, 4)), "beats_per_bar": 4,
            "tempo_map": [{"start_s": 0.0, "end_s": float(beats[-1]), "bpm": 72.0}], "mode": "static"}
    monkeypatch.setattr(BG, "build", lambda ctx: grid)
    monkeypatch.setattr(W.xcheck_tempo, "load_drum_onsets", lambda ctx: None)
    monkeypatch.setattr(W.xcheck_tempo, "load_drum_cache", lambda ctx: None)
    monkeypatch.setattr(W, "default_window", lambda: [100.0, 180.0])

    block = W.build(SimpleNamespace(caches={"analysis": {"tempo_level": level} if level else {}}, track_dir=None))

    assert block["value"] == pytest.approx(value)
    assert (block["correction"] is None) == (value == 72.0)


def test_a_six_eight_song_stays_at_its_dotted_beat_to_the_end(tmp_path, monkeypatch):
    """analyze, the v2 upgrade with its promotion, then the tempo block of the finished record."""
    mix, paths, _ = _prepare(tmp_path, monkeypatch)
    work = tmp_path / "w"
    A.analyze(mix, work, given_stems=paths)

    U.promote_v2(work, U.upgrade_analysis(work, mix_path=mix, precision="fast", waveform=False))

    record = A.json.loads((work / "analysis.json").read_text())
    assert record["version"] == 2 and record["tempo_level"]["certainty"] == "evidence"
    assert record["grid"]["bpm"] == pytest.approx(72, abs=0.3)
    block = W.build(SimpleNamespace(caches={"analysis": record}, track_dir=work))
    assert block["value"] == pytest.approx(72, abs=0.3) and block["correction"] is None
