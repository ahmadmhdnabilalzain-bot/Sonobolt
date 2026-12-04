"""BUILD-LIST item 14 / study virtualdj F9-F13: the BeatRoot-style cross-check tracker. Synthetic drum onsets with
known truth. Agreement with a reference grid is tested here, never accuracy on music."""
from __future__ import annotations

import json
import time
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.analysis import beat_grid, schema
from djai.lean.analysis import xcheck_beatroot as B


def _pattern(bpm, dur=60.0, start=0.5, hats=True, jitter_ms=3.0, seed=0):
    rng = np.random.default_rng(seed)
    p = 60.0 / bpm
    k = np.arange(start, dur, p)
    t, s = [k], [np.full(len(k), 1.0)]
    if hats:
        t.append(k + p / 2)
        s.append(np.full(len(k), 0.5))
    t, s = np.concatenate(t), np.concatenate(s)
    t = t + rng.normal(0, jitter_ms / 1000, len(t))
    o = np.argsort(t)
    return t[o], s[o]


def _truth(bpm, dur=60.0, start=0.5):
    return np.arange(start, dur, 60.0 / bpm)


@pytest.mark.parametrize("bpm", [128.0, 174.0])
def test_constant_pattern_agrees_with_the_true_grid(bpm):
    t, s = _pattern(bpm)
    r = B.track(t, s)
    assert abs(r["tempo"] / bpm - 1) < 0.01
    c = B.compare(_truth(bpm), r, bpm)
    assert c["label"] == "agree" and c["beat_f_measure_70ms"] > 0.95 and abs(c["phase_offset_ms"]) < 10


def test_main_tracker_at_the_wrong_octave_is_octave_only():
    t, s = _pattern(128.0)
    r = B.track(t, s)
    half = _truth(128.0)[::2]                                      # a main tracker that found 64 BPM
    c = B.compare(half, r, 64.0)
    assert c["label"] == "octave_only" and c["tempo_agreement"] == "octave_only"
    double = np.sort(np.concatenate([_truth(128.0), _truth(128.0) + 60 / 256]))     # and one that found 256
    assert B.compare(double, r, 256.0)["label"] == "octave_only"


def test_eight_seconds_of_silence_then_a_pattern_has_the_right_phase():
    t, s = _pattern(120.0, dur=70.0, start=8.5, hats=False)
    r = B.track(t, s)
    assert abs(r["start_s"] - 8.5) < 0.05 and abs(r["tempo"] - 120.0) < 0.5
    c = B.compare(_truth(120.0, 70.0, 8.5), r, 120.0)
    assert c["label"] == "agree" and abs(c["phase_offset_ms"]) < 10


def test_every_tempo_hypothesis_group_gets_its_spawn():
    t, s = _pattern(128.0)
    r = B.track(t, s)
    assert len(r["hypotheses"]) >= 2 and len(r["spawned"]) == len(r["hypotheses"])
    assert all(n > 0 for n in r["spawned"].values())               # including the last group (the study's off-by-one)


def test_beats_off_the_main_grid_are_a_disagreement_with_the_numbers():
    t, s = _pattern(128.0)
    r = B.track(t, s)
    shifted = _truth(128.0) + 0.5 * 60 / 128                       # main grid half a beat late: wrong phase
    c = B.compare(shifted, r, 128.0)
    assert c["label"] == "disagree" and c["tempo_agreement"] == "equal" and c["beat_f_measure_70ms"] < 0.2
    assert abs(abs(c["phase_offset_ms"]) - 0.5 * 60 / 128 * 1000) < 15 and "off the main grid" in c["reason"]


def test_tempo_ramp_does_not_look_like_a_constant_grid():
    t = [0.5]
    while t[-1] < 60:
        t.append(t[-1] + 60.0 / (100 + 60 * t[-1] / 60))           # 100 -> 160 BPM
    t = np.array(t)
    r = B.track(t, np.ones(len(t)))
    ref = _truth(130.0)                                            # a constant grid at the mean tempo
    assert B.compare(ref, r, 130.0)["label"] in {"disagree", "octave_only"} or r.get("status") == "not_run"


def test_no_drums_silence_and_short_input_are_not_run():
    assert B.track([], None)["status"] == "not_run"
    assert B.track(np.arange(40) * 0.5, np.zeros(40))["status"] == "not_run"
    assert B.track(np.arange(10) * 0.5, np.ones(10))["status"] == "not_run"
    assert B.compare([1.0, 2.0], {"status": "not_run", "reason": "x"})["label"] == "not_run"
    assert B.crosscheck_block([], None, [0.5, 1.0])["status"] == "not_run"
    rng = np.random.default_rng(1)
    noise = np.sort(rng.uniform(0, 30, 200))                       # no pulse: either not_run or a weak, flagged answer
    r = B.track(noise, np.ones(200))
    assert r.get("status") == "not_run" or r["score"] < B.track(*_pattern(128.0, dur=30.0))["score"]


def test_deterministic_and_fast_on_a_five_minute_list():
    t, s = _pattern(128.0, dur=300.0)
    t0 = time.perf_counter()
    a = B.track(t, s)
    assert time.perf_counter() - t0 < 5.0
    assert a == B.track(t, s)


def test_override_names_are_checked_and_restored():
    t, s = _pattern(128.0, dur=30.0)
    before = B.SPAWN_S
    B.track(t, s, agent_params={"SPAWN_S": 2.0})
    assert B.SPAWN_S == before
    with pytest.raises(KeyError):
        B.track(t, s, agent_params={"not_a_constant": 1})
    with pytest.raises(KeyError):
        B.track(t, s, ioi_params={"CLUSTER_FRAC_TYPO": 1})


# ------------------------------------------------------------------ the record block and the wiring
def _block(bpm=128.0, dur=60.0):
    beats = _truth(bpm, dur)
    return {"mode": "static", "mode_reason": "x", "beats_per_bar": 4, "beats": beats.tolist(), "downbeats": [],
            "downbeat_beat_index": [], "tempo_map": [{"start_s": 0.5, "end_s": dur, "bpm": bpm, "start_beat": 0}]}


def test_crosscheck_block_reports_agreement_and_states_its_limits():
    t, s = _pattern(128.0)
    cc = B.crosscheck_block(t, s, _truth(128.0), 128.0)
    assert cc["agreement"]["label"] == "agree" and cc["tempo"] > 127 and len(cc["limits"]) == 3
    assert "accuracy" in " ".join(cc["limits"]).lower()
    errs: list[str] = []
    schema._check({"crosscheck": cc}, {"type": "object", "properties": {"crosscheck": {"type": "object"}}},
                  schema.SCHEMA, "x", errs)
    assert not errs


def test_attach_reads_a_cached_onset_list_or_says_not_run(tmp_path):
    t, s = _pattern(128.0)
    ctx = SimpleNamespace(track_dir=tmp_path, caches={})
    assert B.attach(ctx, _block())["crosscheck"]["status"] == "not_run"
    (tmp_path / "drum_onsets.json").write_text(json.dumps({"times": t.tolist(), "strengths": s.tolist()}), encoding="utf-8")
    got = B.attach(ctx, _block())["crosscheck"]
    assert got["agreement"]["label"] == "agree"
    (tmp_path / "drum_onsets.json").write_text("{not json", encoding="utf-8")
    assert B.attach(ctx, _block())["crosscheck"]["status"] == "not_run"
    broken = SimpleNamespace(track_dir=None, caches={"drum_onsets": {"times": "bad"}})
    assert B.attach(broken, _block())["crosscheck"]["status"] in {"failed", "not_run"}
    marker = {"status": "not_run", "reason": "no grid"}
    assert B.attach(ctx, marker) == marker                           # a status block passes through untouched


def _beat_grid_ctx(tmp_path, onsets=None):
    from djai.lean import grid as G
    from djai.lean.analysis import record
    beats = np.arange(0.5, 60.0, 60.0 / 128.0)
    g0 = G.build_grid(beats, beats[::4], 60.0)
    d = tmp_path / "t"
    d.mkdir(parents=True)
    (d / "analysis.json").write_text(json.dumps({"grid": g0.to_json()}))
    (d / "beats.json").write_text(json.dumps({"beats": beats.tolist(), "downbeats": beats[::4].tolist()}))
    if onsets is not None:
        (d / "drum_onsets.json").write_text(json.dumps({"times": onsets[0].tolist(), "strengths": onsets[1].tolist()}))
    return record.load_context(d)


def test_beat_grid_build_carries_the_crosscheck_and_still_validates(tmp_path):
    blk = beat_grid.build(_beat_grid_ctx(tmp_path))
    assert blk["crosscheck"]["status"] == "not_run" and "no drum onsets" in blk["crosscheck"]["reason"]
    errs: list[str] = []
    schema._check(blk, schema.SCHEMA["properties"]["beat_grid"], schema.SCHEMA, "beat_grid", errs)
    assert not errs, errs


def test_beat_grid_build_with_cached_onsets_reports_agreement_with_the_main_grid(tmp_path):
    blk = beat_grid.build(_beat_grid_ctx(tmp_path / "x", _pattern(128.0)))
    cc = blk["crosscheck"]
    assert cc["agreement"]["label"] == "agree" and abs(cc["tempo"] - 128.0) < 1.0
    errs: list[str] = []
    schema._check(blk, schema.SCHEMA["properties"]["beat_grid"], schema.SCHEMA, "beat_grid", errs)
    assert not errs, errs
