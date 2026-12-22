"""PR-2: beat_grid mode, stability table, static lock, tempo map, High Precision plumbing.

All inputs are synthetic click tracks (beat times with a little jitter): these tests prove the decision logic,
not that real songs get the right mode (docs/analysis/measurements/beat-grid.md says what was measured).
"""
from __future__ import annotations

import json

import numpy as np
import pytest

from djai.lean import grid as G
from djai.lean.analysis import beat_grid as BG
from djai.lean.analysis import record, schema

DUR = 120.0


def _clicks(bpm_of_beat, dur=DUR, jitter_ms=1.5, seed=0, t0=0.5):
    """Beat times for a tempo function of beat number (BPM), with Gaussian jitter."""
    rng = np.random.default_rng(seed)
    t, out, k = t0, [], 0
    while t < dur - 0.5:
        out.append(t)
        t += 60.0 / bpm_of_beat(k)
        k += 1
    out = np.array(out)
    return out + rng.normal(0, jitter_ms / 1000, len(out))


def _run(beats, dur=DUR, drums=True, true_beats=None):
    """``true_beats``: where the drums really sit when the detections are quantised or noisy."""
    downs = beats[::4]
    g0 = G.build_grid(beats, downs, dur)
    tb = beats if true_beats is None else true_beats
    onsets = np.sort(np.concatenate([tb, tb + 0.25 * np.gradient(tb)])) if drums else None
    refined, rinfo = G.refine_grid(g0, beats, downs, onsets=onsets, mode="auto")
    return g0, refined, rinfo, onsets, downs


def _decide(beats, **kw):
    g0, refined, rinfo, onsets, downs = _run(beats, **kw)
    return BG.decide(g0, beats, downs, refined, rinfo, onsets=onsets)


def test_constant_tempo_is_static_and_passes_the_check():
    beats = _clicks(lambda k: 128.0)
    g, dec = _decide(beats)
    assert dec["mode"] == "static" and dec["rechecked"] is True
    st = dec["stability"]
    assert st["static_ok"] and st["failed"] == []
    assert st["max_abs_residual_ms"] < 10 and abs(st["drift_ms_per_min"]) < 1
    assert "all limits met" in dec["mode_reason"] and "CV" not in dec["mode_reason"]
    assert g.regular and abs(g.bpm - 128.0) < 0.05
    assert g.bpm == round(g.bpm, BG.BPM_DECIMALS)        # stored to BPM_DECIMALS decimals
    # one tempo: every grid beat is t0 + k * period
    d = np.diff(g.beats)
    assert np.ptp(d) < 1e-9


def _quantised(beats, step=0.02):
    return np.round(beats / step) * step                  # Beat This output rate: 50 frames per second


def test_constant_tempo_snapped_to_a_20ms_grid_is_static():
    for bpm, seed in ((128.0, 0), (123.456, 1), (96.0, 2)):
        true = _clicks(lambda k: bpm, jitter_ms=0.0, seed=seed)
        beats = _quantised(true)
        g, dec = _decide(beats, true_beats=true)
        st = dec["stability"]
        assert dec["mode"] == "static", (bpm, dec["mode_reason"])
        assert st["static_ok"] and "beat_interval_cv_pct" not in st["failed"]
        assert st["beat_interval_cv_corrected_pct"] <= st["beat_interval_cv_pct"]
        assert abs(g.bpm - bpm) < 0.05


def test_slow_ramp_on_a_20ms_grid_is_still_dynamic():
    beats = _quantised(_clicks(lambda k: 128.0 * (1 + 0.003 * k / 250), jitter_ms=0.0))
    g0 = G.build_grid(beats, beats[::4], DUR)
    constant, rinfo = G.refine_grid(g0, beats, beats[::4], mode="keep")
    g, dec = BG.decide(g0, beats, beats[::4], constant, rinfo)
    assert dec["mode"] == "dynamic" and dec["stability"]["failed"]


def test_least_squares_bpm_has_no_buildup_of_drift():
    beats = _clicks(lambda k: 127.9, jitter_ms=3.0, seed=3)
    g, dec = _decide(beats)
    assert dec["mode"] == "static"
    assert abs(g.bpm - 127.9) < 0.01
    # end of the grid vs the true end: 0.01 BPM at 128 would be ~9 ms after 2 min; we want much less
    true_end = 0.5 + (len(g.beats) - 1) * 60 / 127.9
    assert abs(g.beats[-1] - (g.beats[0] + (true_end - 0.5))) < 0.003


def test_tempo_ramp_is_dynamic_with_the_reason_recorded():
    beats = _clicks(lambda k: 118 + 0.06 * k)            # 118 -> ~132 BPM over the track
    g, dec = _decide(beats)
    assert dec["mode"] == "dynamic"
    assert dec["mode_reason"]
    assert g.method == "tempo_curve"
    tm = BG.tempo_map(g.beats, g.tempo_bpm, g.bpm)
    assert len(tm) > 3 and tm[0]["bpm"] < tm[-1]["bpm"]
    assert tm[0]["start_beat"] == 0 and all(a["start_beat"] < b["start_beat"] for a, b in zip(tm, tm[1:]))


def test_rubato_is_dynamic():
    rng = np.random.default_rng(5)
    walk = np.cumsum(rng.normal(0, 0.9, 400))
    beats = _clicks(lambda k: 120 + walk[k] * 0.8)
    _, dec = _decide(beats)
    assert dec["mode"] == "dynamic"
    assert dec["mode_reason"]


def test_step_tempo_map_breakpoint_within_one_beat():
    n_step = 120
    beats = _clicks(lambda k: 100.0 if k < n_step else 124.0)
    g, dec = _decide(beats)
    assert dec["mode"] == "dynamic"
    tm = BG.tempo_map(g.beats, g.tempo_bpm, g.bpm)
    at = [e["start_beat"] for e in tm[1:]]
    assert any(abs(b - n_step) <= 1 for b in at), (n_step, at, [e["bpm"] for e in tm])


def test_static_grid_that_fails_the_recheck_switches_to_dynamic():
    # a slow 0.3 % tempo ramp: constant-fit std stays under the old 25 ms rule (build_grid calls it regular),
    # but the largest residual breaks the 20 ms limit, so the locked grid must be rejected
    beats = _clicks(lambda k: 128.0 * (1 + 0.003 * k / 250), jitter_ms=1.0)
    g0 = G.build_grid(beats, beats[::4], DUR)
    assert g0.regular                                     # today's rule alone would have kept it static
    constant, rinfo = G.refine_grid(g0, beats, beats[::4], mode="keep")
    g, dec = BG.decide(g0, beats, beats[::4], constant, rinfo)
    assert dec["rechecked"] is True
    assert dec["mode"] == "dynamic"
    assert "max_abs_residual_ms" in dec["mode_reason"] or "drift" in dec["mode_reason"]
    assert "beat_interval_cv_pct" not in dec["stability"]["failed"]
    assert dec["stability"]["failed"] and dec["stability"]["static_ok"] is False
    assert g.method == "tempo_curve"


def test_stability_table_names_the_failed_measure():
    beats = _clicks(lambda k: 120.0)
    beats[100:] += 0.060                                   # a 60 ms step: one late section
    period, t0 = BG.fit_line(beats, 0.5)
    st = BG.stability_table(beats, period, t0)
    assert not st["static_ok"] and "max_abs_residual_ms" in st["failed"]
    assert "max_abs_residual_ms" in BG._reason_failed(st)


def test_drum_offset_range_blocks_static_when_drums_wander():
    beats = _clicks(lambda k: 128.0)
    period, t0 = BG.fit_line(beats, 60 / 128)
    st = BG.stability_table(beats, period, t0, drum_offsets_ms=[0.0, 4.0, 22.0, 3.0])
    assert st["drum_offset_range_ms"] == 22.0 and "drum_offset_range_ms" in st["failed"]
    ok = BG.stability_table(beats, period, t0, drum_offsets_ms=[0.0, 4.0, 6.0])
    assert ok["static_ok"]


def test_too_few_beats_is_never_static():
    beats = _clicks(lambda k: 120.0)[:10]
    period, t0 = BG.fit_line(beats, 0.5)
    st = BG.stability_table(beats, period, t0)
    assert st["static_ok"] is False and st["failed"] == ["too_few_beats"]


def test_drum_offsets_by_window_reads_a_constant_lag():
    beats = np.arange(0, 64, 0.5)
    ons = beats + 0.012
    off = BG.drum_offsets_by_window(beats, ons, 4)
    assert off and all(abs(o - 12.0) < 0.1 for o in off)


# ------------------------------------------------------------------ record block
def _record(beats, dec, g):
    return {"grid": g.to_json(), "grid_v2": {"beat_grid": json.loads(json.dumps(dec, default=float)),
                                             "second_tracker": "beat_this small0",
                                             "phase_vote": {"margin": 0.31, "agree": {"downbeats": True, "kick": True}},
                                             "high_precision": {"second_tracker": "small0"}},
            "grid_drum_snap": {"applied": True, "offset_ms": -3.2}}


@pytest.mark.parametrize("fn, mode", [(lambda k: 128.0, "static"), (lambda k: 118 + 0.06 * k, "dynamic")])
def test_block_validates_against_the_schema_for_both_modes(fn, mode):
    beats = _clicks(fn)
    g, dec = _decide(beats)
    block = BG.block_from_record(_record(beats, dec, g))
    assert block["mode"] == mode
    rec = {"beat_grid": block}
    assert schema.validate({"schema": schema.SCHEMA_ID, **rec}) and True   # other blocks missing: only look at ours
    errs = [e for e in schema.validate({"schema": schema.SCHEMA_ID, **rec}) if e.startswith("$.beat_grid")]
    assert errs == []
    assert block["high_precision"]["applied"] and block["high_precision"]["second_tracker"] == "small0"
    assert block["high_precision"]["drum_snap_ms"] == -3.2
    assert len(block["tempo_map"]) == 1 if mode == "static" else len(block["tempo_map"]) > 1
    assert len(block["downbeats"]) == len(block["downbeat_beat_index"])
    assert schema.leaks(block) == []


def test_old_cache_without_a_decision_is_recomputed_and_says_so(tmp_path):
    beats = _clicks(lambda k: 128.0)
    g0 = G.build_grid(beats, beats[::4], DUR)
    d = tmp_path / "t"
    d.mkdir()
    (d / "analysis.json").write_text(json.dumps({"grid": g0.to_json()}))
    (d / "beats.json").write_text(json.dumps({"beats": beats.tolist(), "downbeats": beats[::4].tolist()}))
    ctx = record.load_context(d)
    block = BG.build(ctx)
    assert block["mode"] == "static" and "recomputed" in block["mode_reason"]
    assert "recomputed_from_cache_without_drums" in block["mode_evidence"]["flags"]


def test_missing_grid_is_a_not_run_marker(tmp_path):
    assert BG.build(None)["status"] == "not_run"
    d = tmp_path / "t"
    d.mkdir()
    assert BG.build(record.load_context(d))["status"] == "not_run"


# ------------------------------------------------------------------ High Precision plumbing
def test_second_tracker_is_run_and_cached_not_just_read(tmp_path, monkeypatch):
    from djai.lean import upgrade as U
    calls = []

    def fake(path, checkpoint="final0"):
        calls.append(checkpoint)
        return np.array([0.5, 1.0, 1.5]), np.array([0.5])

    monkeypatch.setattr(U, "estimate_beats", fake)
    rec = U.ensure_second_tracker(tmp_path, tmp_path / "x.wav")
    assert calls == ["small0"] and rec["beats"] == [0.5, 1.0, 1.5]
    assert (tmp_path / "beats_small0.json").is_file()
    assert U._load_alt(tmp_path, None)["beats"] == [0.5, 1.0, 1.5]       # the file _load_alt reads now exists
    U.ensure_second_tracker(tmp_path, tmp_path / "x.wav")
    assert calls == ["small0"]                                           # cached: not run twice


def test_second_tracker_failure_falls_back_without_raising(tmp_path, monkeypatch):
    from djai.lean import upgrade as U

    def boom(path, checkpoint="final0"):
        raise ModuleNotFoundError("beat_this")

    monkeypatch.setattr(U, "estimate_beats", boom)
    assert U.ensure_second_tracker(tmp_path, tmp_path / "x.wav") is None
    assert not (tmp_path / "beats_small0.json").exists()


def test_bad_precision_is_refused(tmp_path):
    from djai.lean import upgrade as U
    with pytest.raises(ValueError, match="precision"):
        U.upgrade_analysis(tmp_path, precision="ultra")


# ------------------------------------------------------------------ end to end through upgrade_analysis
def _work(tmp_path):
    import soundfile as sf
    from test_lean_downbeat import _song, _vocals            # synthetic 120 BPM song used by the v2 tests

    rate = 44100
    beats = 0.5 + np.arange(96) * 0.5
    s = _song(beats, 1, rate=rate)
    voc, words = _vocals(beats, range(9, 90, 8), rate=rate)
    n = min(len(x) for x in (*s.values(), voc))
    stems = {k: v[:n] for k, v in {**s, "vocals": voc}.items()}
    work = tmp_path / "tracks" / "01"
    (work / "stems" / "mvsep").mkdir(parents=True)
    sf.write(tmp_path / "01.wav", sum(stems.values()), rate, subtype="FLOAT")
    for k, v in stems.items():
        sf.write(work / "stems" / "mvsep" / f"{k}.wav", v, rate, subtype="FLOAT")
    dur = n / rate
    v1 = G.Grid(beats=beats, bar_beat_index=3, beats_per_bar=4, bpm=120.0, regular=True, drift_s=0.0, duration=dur)
    (work / "analysis.json").write_text(json.dumps({
        "source": {"path": str(tmp_path / "01.wav"), "duration_s": dur, "sha256": "x"},
        "stems": {"provider": "MVSEP", "paths": {k: f"stems/mvsep/{k}.wav" for k in stems}},
        "grid": v1.to_json(), "chorus": {"occurrences": []}, "limits": []}))
    (work / "beats.json").write_text(json.dumps({"beats": beats.tolist(), "downbeats": beats[1::4].tolist()}))
    (work / "asr_mvsep.json").write_text(json.dumps({"words": words, "model": "t", "language": "en",
                                                     "language_probability": 1.0}))
    return work, beats


@pytest.mark.slow
def test_upgrade_writes_the_decision_and_the_assembler_reads_it(tmp_path):
    from djai.lean import upgrade as U
    work, beats = _work(tmp_path)
    rec = U.upgrade_analysis(work, precision="fast")                      # fast: the second tracker is not run
    dec = rec["grid_v2"]["beat_grid"]
    assert dec["mode"] == "static" and dec["rechecked"] is True and rec["grid_v2"]["precision"] == "fast"
    assert rec["grid_v2"]["high_precision"]["second_tracker"] is None
    assert not (work / "beats_small0.json").exists()
    assert abs(rec["grid_v2"]["bpm"] - 120.0) < 0.01
    block = BG.block_from_record(rec)
    assert block["mode"] == "static" and block["high_precision"]["applied"] is False
    assert block["tempo_map"][0]["bpm"] == pytest.approx(120.0, abs=0.01)


@pytest.mark.slow
def test_high_precision_is_the_default_and_runs_the_second_tracker(tmp_path, monkeypatch):
    from djai.lean import upgrade as U
    work, beats = _work(tmp_path)
    calls = []

    def fake(path, checkpoint="final0"):
        calls.append(checkpoint)
        return beats + 0.002, beats[1::4] + 0.002

    monkeypatch.setattr(U, "estimate_beats", fake)
    rec = U.upgrade_analysis(work)                                        # no precision argument = high
    assert calls == ["small0"] and (work / "beats_small0.json").is_file()
    assert rec["grid_v2"]["precision"] == "high" and rec["grid_v2"]["second_tracker"]
    block = BG.block_from_record(rec)
    assert block["high_precision"]["applied"] and block["high_precision"]["second_tracker"] == "small0"


def test_locked_grid_drifts_under_1_ms_over_1000_beats_at_128_bpm():
    """The stored BPM is what the grid is built from, so its rounding is drift. Truth: 128.0005 BPM, a value that
    3 decimals cannot hold: rounded to 128.001 the grid spreads 1.8 ms over 1000 beats. The measure is the range of
    the signed error from the true line (a constant offset is not drift)."""
    true_bpm, n = 128.0005, 1000
    period = 60.0 / true_bpm
    truth = 0.5 + np.arange(n + 20) * period
    g0 = G.build_grid(truth, truth[::4], truth[-1] + 1.0)
    g, info = BG.lock_static(g0, truth)
    j = np.round((g.beats - truth[0]) / period).astype(int)         # which true beat each grid beat is
    err_ms = (g.beats - (truth[0] + j * period)) * 1000
    assert len(g.beats) >= n and np.ptp(err_ms) < 1.0
    assert info["bpm"] == round(info["bpm"], BG.BPM_DECIMALS) and BG.BPM_DECIMALS >= 4


def test_align_offset_moves_the_grid_onto_tight_hits_only():
    beats = np.arange(64) * 0.5 + 1.0
    rng = np.random.default_rng(0)
    early = beats - 0.014 - BG.ONSET_BIAS_S          # hits 14 ms before the grid, onset detector reading early
    tight = BG.align_offset(beats, early + rng.normal(0, 0.003, len(beats)))
    assert tight["applied"] and abs(tight["offset_s"] + 0.014) < 0.002
    loose = BG.align_offset(beats, beats + rng.normal(0, 0.02, len(beats)))
    assert not loose["applied"] and loose["offset_s"] == 0.0
    assert not BG.align_offset(beats, beats[:10])["applied"]
    assert not BG.align_offset(beats, None)["applied"]


def test_one_stray_detection_does_not_fail_the_residual_limit_but_a_step_does():
    det = np.arange(200) * 0.5
    stray = det.copy()
    stray[100] += 0.12
    st = BG.stability_table(stray, 0.5, 0.0)
    assert st["max_abs_residual_raw_ms"] > 100 and "max_abs_residual_ms" not in st["failed"]
    step = det.copy()
    step[100:] += 0.060
    assert "max_abs_residual_ms" in BG.stability_table(step, 0.5, 0.0)["failed"]
