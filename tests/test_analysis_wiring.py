"""A4: the wiring. Hot-start in ``grid.estimate_beats``, silence audit in the record, section-novelty and
start-of-music evidence in the bar-phase vote at weight 0 (today's behaviour) until PR-11 measures them."""
from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf
from test_analysis_beat_grid import _work
from timing_synth import SR, kick, place

from djai.lean import downbeat as D
from djai.lean import grid as G
from djai.lean.analysis import beat_grid as BG
from djai.lean.analysis import record, schema


# ------------------------------------------------------------------------------------ hot start in estimate_beats
def _toy(path_str, checkpoint="final0"):
    y, r = sf.read(path_str, dtype="float32")
    y = y.mean(axis=1) if y.ndim == 2 else y
    hop = int(0.01 * r)
    e = np.sqrt(np.add.reduceat(y.astype(float) ** 2, np.arange(0, len(y) - hop, hop)))
    d = np.diff(e, prepend=e[0])
    pk = np.flatnonzero((d > 0.3 * d.max()) & (d >= np.roll(d, 1)) & (d > np.roll(d, -1)))
    b = pk * hop / r
    return b, b[::4]


def _kick_file(path, start):
    x = np.zeros(int(8 * SR))
    for i in range(14):
        place(x, kick(SR, n_s=0.2), (0.0 if start else 0.3) + i * 0.5)
    sf.write(str(path), x, SR, subtype="FLOAT")


def test_estimate_beats_pads_a_hot_start_and_keeps_the_signature(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "_estimate_beats_raw", _toy)
    _kick_file(tmp_path / "hot.wav", True)
    b, d = G.estimate_beats(str(tmp_path / "hot.wav"))
    assert abs(b[0]) <= 0.02 and G.estimate_beats.last_hot_start["padded"] is True
    plain = G.estimate_beats(str(tmp_path / "hot.wav"), hot_start=False)[0]
    assert plain[0] > 0.2 and G.estimate_beats.last_hot_start is None      # the beat at 0 is lost without the pad
    _kick_file(tmp_path / "cold.wav", False)
    G.estimate_beats(str(tmp_path / "cold.wav"))
    assert G.estimate_beats.last_hot_start["padded"] is False


def test_estimate_beats_falls_back_to_the_plain_call_if_the_check_breaks(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "_estimate_beats_raw", _toy)
    from djai.lean.analysis import timeline

    def boom(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(timeline, "estimate_beats_hot_start", boom)
    _kick_file(tmp_path / "hot.wav", True)
    b, _ = G.estimate_beats(str(tmp_path / "hot.wav"))
    assert len(b) > 5 and G.estimate_beats.last_hot_start is None


# ------------------------------------------------------------------------------------ vote at weight 0
def _profile(best, k=0.9, bpb=4):
    P = np.full(bpb, 0.1)
    P[best] = 0.7
    u = np.zeros(bpb)
    u[best] = 1.0
    return {"P": P.tolist(), "u": u.tolist(), "k": k, "bars": 8, "best": best}


def test_zero_weight_evidence_leaves_the_vote_unchanged_and_a_weight_moves_it():
    rng = np.random.default_rng(0)
    ev = {"kick": rng.random(64)}
    base = D.vote_phase(ev, 4)
    zero = D.vote_phase(ev, 4, extra_profiles={"novelty": _profile(2), "start_prior": _profile(3)})
    assert zero["phase"] == base["phase"] and zero["scores"] == base["scores"] and zero["margin"] == base["margin"]
    assert zero["weights"]["novelty"] == 0.0 and "novelty" in zero["agree"]
    w = {**D.WEIGHTS, "novelty": 5.0}
    moved = D.vote_phase(ev, 4, weights=w, extra_profiles={"novelty": _profile(2)})
    assert moved["phase"] == 2
    # decide_phase takes them as keywords too
    out = D.decide_phase(np.arange(64) * 0.5, 4, 22050, novelty=_profile(1), weights=w, drums=np.zeros(22050 * 32))
    assert "novelty" in out["weights"] or out["method"] == "no evidence"


# ------------------------------------------------------------------------------------ through upgrade_analysis
@pytest.mark.slow
def test_upgrade_records_evidence_and_the_vote_phase_is_the_same_as_before(tmp_path):
    from djai.lean import upgrade as U
    work, beats = _work(tmp_path)
    (work / "beats.json").write_text(
        __import__("json").dumps({"beats": beats.tolist(), "downbeats": beats[1::4].tolist(),
                                  "hot_start": {"padded": True, "pad_ms": 50.0, "dropped_beats": 0}}))
    rec = U.upgrade_analysis(work, precision="fast", write=False)
    v2 = rec["grid_v2"]
    assert v2["hot_start"]["padded"] is True
    assert "scores" in v2["downbeat_evidence"] and "profile" not in v2["downbeat_evidence"]
    assert "vote" in v2["start_prior"] and "profile" not in v2["start_prior"]
    assert v2["phase_vote"]["weights"].get("novelty") == 0.0
    assert v2["timing"]["mode"] in ("shift", "per_beat") and v2["timing"]["accepted"] in (True, False)
    assert v2["grid_qa"]["sections"] and v2["half_beat"]["status"] in ("ok", "skipped")
    assert "beat_support" in v2["beat_grid"]["stability"]
    block = BG.block_from_record(rec)
    assert block["grid_qa"] and block["half_beat"] and block["timing"] and "beat_support" in block["stability"]
    assert block["hot_start"]["padded"] and "downbeat_evidence" in block and "start_prior" in block
    again = U.upgrade_analysis(work, precision="fast", write=False, evidence_weights={"novelty": 0.3})
    assert again["grid_v2"]["phase_vote"]["weights"]["novelty"] == 0.3


# ------------------------------------------------------------------------------------ silence audit in the record
def test_record_carries_the_silence_audit(tmp_path):
    x = np.concatenate([np.zeros(SR * 2), 0.2 * np.sin(2 * np.pi * 220 * np.arange(SR * 5) / SR)])
    audio = tmp_path / "t.wav"
    sf.write(str(audio), x, SR, subtype="FLOAT")
    work = tmp_path / "work"
    work.mkdir()
    rec = record.assemble(work, track_id="t", audio_path=audio)
    s = rec["audit"]["silence"]
    assert s["lead_s"] == pytest.approx(2.0, abs=0.1) and s["rms_floor_dbfs"] == -70.0 and "valid" not in s
    assert schema.validate(rec) == []
    none = record.assemble(work, track_id="t")
    assert schema.is_status_block(none["audit"]) and schema.validate(none) == []


# ------------------------------------------------------------------------------------ preflight and click CLI
def test_analyze_stores_preflight_and_the_record_carries_the_block(tmp_path):
    from djai.lean.analysis import preflight as PF
    m = 0.2 * np.sin(2 * np.pi * 220 * np.arange(SR * 6) / SR)
    src = tmp_path / "t.wav"
    sf.write(str(src), np.stack([m, m], axis=1), SR, subtype="FLOAT")
    pf = PF.preflight(src)
    work = tmp_path / "work"
    work.mkdir()
    (work / "analysis.json").write_text(__import__("json").dumps({"preflight": {**pf, "ffmpeg_errors": ["x"]}}))
    rec = record.assemble(work, track_id="t")
    assert rec["preflight"]["dual_mono"] is True and rec["preflight"]["ffmpeg_error_count"] == 1
    assert "ffmpeg_errors" not in rec["preflight"] and schema.validate(rec) == []
    empty = tmp_path / "w2"
    empty.mkdir()
    assert schema.is_status_block(record.assemble(empty, track_id="t")["preflight"])


def test_gridclick_dev_cli_writes_a_wav_in_the_output_dir(tmp_path):
    import importlib.util
    import json
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("gridclick_cli", Path(__file__).parents[1] / "tools/qa/gridclick.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    beats = 0.5 + np.arange(32) * 0.5
    g = G.build_grid(beats, beats[::4], 20.0)
    work = tmp_path / "trk"
    work.mkdir()
    (work / "analysis.json").write_text(json.dumps({"grid": g.to_json()}))
    dest = cli.main([str(work), str(tmp_path / "out")])
    assert dest.parent == tmp_path / "out" and dest.name == "trk_click.wav"
    y, sr = sf.read(str(dest))
    assert len(y) == int(round(g.duration * sr)) and np.abs(y).max() > 0.5


# ------------------------------------------------------------------------------------ mutation check on grid_qa
def test_grid_qa_flags_a_known_good_grid_moved_by_20_ms():
    """The oracle is the synthetic generator's own onset times (timing_synth), never grid.py."""
    from timing_synth import kick_train
    from djai.lean.analysis import gridaudit as GA
    x, truth = kick_train(dur=40.0, attack_ms=2.0)
    good = GA.audit(x, SR, truth)["timing_offset"]
    assert good["usable"] and not good["flagged"] and abs(good["offset_ms"]) < 3.0
    for shift_ms in (20.0, -20.0):
        mut = GA.audit(x, SR, truth + shift_ms / 1000)["timing_offset"]
        assert mut["flagged"], mut
        assert mut["offset_ms"] == pytest.approx(-shift_ms, abs=3.0)      # and it says which way and by how much
    assert not GA.audit(x, SR, truth + 0.005)["timing_offset"]["flagged"]  # 5 ms is inside the tolerance
