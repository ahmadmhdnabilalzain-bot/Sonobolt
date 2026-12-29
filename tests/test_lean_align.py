"""Stems line up with the mix once, in ``analyze``, before anything reads them.

Synthetic signals: software behaviour of the alignment and its cache refresh, not
musical quality.
"""
import json

import numpy as np
import pytest
import soundfile as sf

from djai.lean import SAMPLE_RATE as RATE, cli
from djai.lean import analyze as A
from djai.lean.analyze import analyze
from djai.lean.grid import Grid

LATE = 1105                    # HTDemucs on an MP3: the encoder delay
BEATS = 0.5 + np.arange(190) * 0.5
WORDS = [{"start": 20.0 + i, "end": 20.5 + i, "word": "la", "p": 0.9} for i in range(40)]


def _parts(secs=100):
    rng = np.random.default_rng(0)
    n = secs * RATE
    drums = np.zeros((n, 2), np.float32)
    burst = (rng.standard_normal((2000, 2)) * np.exp(-np.arange(2000) / 300)[:, None]).astype(np.float32)
    for t in BEATS:
        a = int(t * RATE)
        drums[a:a + 2000] += burst
    vocals = (0.05 * rng.standard_normal((n, 2))).astype(np.float32)
    vocals[:20 * RATE] = 0
    return {"drums": drums, "vocals": vocals,
            "bass": (0.03 * rng.standard_normal((n, 2))).astype(np.float32),
            "other": (0.03 * rng.standard_normal((n, 2))).astype(np.float32)}


def _late(x, lag=LATE):
    return np.concatenate((np.zeros((lag, 2), np.float32), x[:-lag]))


def _cached(tmp_path, stems_dir="stems/htdemucs/song", lag=LATE):
    """A track work dir holding what separation, Beat This and Whisper left behind."""
    parts = _parts()
    src = tmp_path / "song.wav"
    sf.write(src, sum(parts.values()), RATE, subtype="FLOAT")
    work = tmp_path / "work"
    (work / stems_dir).mkdir(parents=True)
    for k, v in parts.items():
        sf.write(work / stems_dir / f"{k}.wav", _late(v, lag), RATE, subtype="FLOAT")
    (work / "beats.json").write_text(json.dumps({"beats": BEATS.tolist(), "downbeats": BEATS[::4].tolist()}))
    asr = {"model": "t", "language": "es", "language_probability": 1.0, "words": WORDS}
    (work / ("asr_mvsep.json" if "mvsep" in stems_dir else "asr.json")).write_text(json.dumps(asr))
    return src, work, parts


def _offline(monkeypatch):
    """Anything expensive that a refresh must not redo raises."""
    def nope(*a, **k):
        raise AssertionError("cached work was redone")
    for name in ("transcribe", "estimate_beats"):
        monkeypatch.setattr(A, name, nope)
    monkeypatch.setattr(A.splitter, "mega", nope)


def _stale(rec, stems_dir="htdemucs/song"):
    """The record an analysis made before alignment moved into ``analyze``."""
    rec = json.loads(json.dumps(rec))
    del rec["stems"]["alignment"]
    rec["stems"]["paths"] = {k: p.replace("aligned", stems_dir) for k, p in rec["stems"]["paths"].items()}
    return rec


def _deck_stems(monkeypatch, src, work):
    """The stems ``build_deck`` hands to the edit."""
    class Seen(Exception):
        pass
    seen = {}

    def prepare(mix, stems, *a, **k):
        seen.update(stems)
        raise Seen
    monkeypatch.setattr(cli, "prepare_track", prepare)
    with pytest.raises(Seen):
        cli.build_deck(src, work, last=True, style="chorus")
    return seen


def _on_transients(rec, tol_s=0.006):
    return np.abs(Grid.from_json(rec["grid"]).beats[:, None] - BEATS).min(axis=0).max() < tol_s


@pytest.mark.slow
def test_late_drums_leave_the_grid_on_the_true_transients(tmp_path):
    src, work, _ = _cached(tmp_path)
    rec = analyze(src, work)
    assert rec["grid_drum_snap"]["applied"]
    assert _on_transients(rec)
    assert rec["stems"]["alignment"]["applied"] and rec["stems"]["alignment"]["lag_frames"] == LATE


@pytest.mark.slow
def test_disk_readers_of_the_record_get_aligned_stems_and_originals_survive(tmp_path):
    src, work, parts = _cached(tmp_path)
    rec = analyze(src, work)
    data, _ = sf.read(rec["stems"]["paths"]["drums"], dtype="float32")
    assert np.array_equal(data[:-LATE], parts["drums"][:-LATE])
    orig, _ = sf.read(work / "stems/htdemucs/song/drums.wav", dtype="float32")
    assert np.array_equal(orig, _late(parts["drums"]))
    assert A.separate(src, work)["drums"].samefile(work / "stems/htdemucs/song/drums.wav")


@pytest.mark.slow
def test_stale_record_refreshes_from_cache_and_words_move_once(tmp_path, monkeypatch):
    src, work, _ = _cached(tmp_path)
    (work / "analysis.json").write_text(json.dumps(_stale(analyze(src, work))))
    asr = json.loads((work / "asr.json").read_text())
    asr["words"] = WORDS                                         # as Whisper timed them on the late stem
    asr.pop("stems_aligned", None)
    (work / "asr.json").write_text(json.dumps(asr))
    _offline(monkeypatch)

    rec = analyze(src, work)
    assert rec["stems"]["alignment"]["lag_frames"] == LATE and _on_transients(rec)
    moved = json.loads((work / "asr.json").read_text())["words"]
    assert np.allclose([w["start"] for w in moved], [w["start"] - LATE / RATE for w in WORDS], atol=1e-3)

    assert analyze(src, work) == rec                             # current now: returned as is
    analyze(src, work, force=True)                               # recomputed: words stay put
    assert json.loads((work / "asr.json").read_text())["words"] == moved


@pytest.mark.slow
def test_refresh_of_a_promoted_record_stays_v2_on_aligned_stems(tmp_path, monkeypatch):
    from djai.lean.upgrade import promote_v2, read_v1, upgrade_analysis
    src, work, _ = _cached(tmp_path)
    rec = analyze(src, work)
    promote_v2(work, upgrade_analysis(work, mix_path=src, force=True, waveform=False))
    (work / "analysis_v1.json").write_text(json.dumps(_stale(rec)))
    (work / "analysis.json").write_text(json.dumps(
        _stale(json.loads((work / "analysis.json").read_text()))))
    _offline(monkeypatch)

    new = analyze(src, work)
    assert new["version"] == 2 and "grid_v2" in new
    assert new["stems"]["alignment"]["applied"] and _on_transients(new)
    assert "alignment" in read_v1(work)["stems"]                  # upgrade reads this one
    assert json.loads((work / "analysis.json").read_text()) == new


@pytest.mark.slow
def test_refresh_rebuilds_a_cached_structure_on_the_new_timing(tmp_path, monkeypatch):
    from djai.lean import structure
    src, work, _ = _cached(tmp_path)
    (work / "analysis.json").write_text(json.dumps(_stale(analyze(src, work))))
    (work / "structure.json").write_text("{}")
    calls = []
    monkeypatch.setattr(structure, "run_track", lambda d, **k: calls.append((d, k)))
    analyze(src, work)
    assert calls == [(work, {"offline": True})]
    analyze(src, work)
    assert len(calls) == 1


def _mvsep(tmp_path):
    """A song prepared earlier from MVSEP stems (``stems/mvsep``, ``provider``): no longer made, still read."""
    src, work, parts = _cached(tmp_path, lag=0)
    rec = analyze(src, work)
    (work / "stems/mvsep").mkdir()
    paths = {}
    for k, v in parts.items():
        paths[k] = str(work / "stems/mvsep" / f"{k}.wav")
        sf.write(paths[k], _late(v, 200), RATE, subtype="FLOAT")      # 4.5 ms: past the shift threshold
    for k in parts:
        (work / "stems/htdemucs/song" / f"{k}.wav").unlink()
    rec["stems"] = {"provider": "MVSEP", "paths": paths, "check": rec["stems"]["check"]}
    (work / "analysis.json").write_text(json.dumps(rec))
    (work / "asr.json").rename(work / "asr_mvsep.json")
    return src, work, parts


@pytest.mark.slow
def test_mvsep_stems_are_never_shifted(tmp_path, monkeypatch):
    src, work, parts = _mvsep(tmp_path)
    assert not (work / "stems/aligned").exists()
    stems = _deck_stems(monkeypatch, src, work)
    assert np.array_equal(stems["drums"], _late(parts["drums"], 200))


@pytest.mark.slow
def test_old_mvsep_record_is_current_and_never_falls_back_to_separation(tmp_path, monkeypatch):
    src, work, _ = _mvsep(tmp_path)
    before = (work / "analysis.json").read_bytes()
    _offline(monkeypatch)
    analyze(src, work)
    assert (work / "analysis.json").read_bytes() == before


@pytest.mark.slow
def test_deck_takes_the_stems_of_an_aligned_analysis_verbatim(tmp_path, monkeypatch):
    src, work, parts = _cached(tmp_path)
    rec = analyze(src, work)
    stems = _deck_stems(monkeypatch, src, work)
    for k, v in parts.items():
        assert np.array_equal(stems[k][:-LATE], v[:-LATE]), k
    # a residual lag would tempt a second aligner: the deck must not have one
    for k, p in rec["stems"]["paths"].items():
        sf.write(p, _late(parts[k], 200), RATE, subtype="FLOAT")
    stems = _deck_stems(monkeypatch, src, work)
    assert np.array_equal(stems["drums"], _late(parts["drums"], 200))
