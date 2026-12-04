"""Intros v2, DJAI-413 (owner: "all songs need to have an intro. thats not optional"): every song that has audible samples
gets an edit. Tier 1 is the drum loop; tiers 2-4 are ``intro_fallback``. QA advises: a failed check is ``ok_with_issues``,
never a deleted edit.

The real-song tests replay the owner's measured beats and downbeats (tests/fixtures/intro_real, numbers only) and put
synthetic drums, bass, vocal and pad on them (an excerpt around the steady run), because the fixtures hold no audio
(DJAI-037). They say the chain builds the edit and which tier built it on those songs' own grids, not that it sounds right
(nothing here was listened to). On main every one of these songs ends without an edit when the loop window or the plan
refuses, and ``intro_fallback`` does not exist."""
from __future__ import annotations

import json

import numpy as np
import pytest

from djai.lean import SAMPLE_RATE, audio_io, intro_fallback, intro_fixtures as X, intro_qa, intro_render
from djai.lean.intro_fixtures import intro_case
from test_lean_intro_build import _write_song, plan_of, stems_of
from test_lean_intro_real import load

RATE = SAMPLE_RATE
REAL = ["09", "18", "20", "44", "45", "50", "51"]       # the real songs that refused or fell to qa/no_loop_window on main


@pytest.fixture(autouse=True)
def _no_real_analysis(monkeypatch):
    def refuse(song, work, stems):
        raise RuntimeError("analysis stubbed out")
    monkeypatch.setattr(intro_render, "_run_analysis", refuse)


def numbers_song(n: str, t0: float, t1: float, seed: int = 0) -> dict:
    """Synthetic audio on song ``n``'s real beats and downbeats between ``t0`` and ``t1`` (shifted to start at 0)."""
    d = load(n)
    rng = np.random.default_rng(seed)
    beats = np.array(d["beats_s"], float)
    beats = beats[(beats >= t0) & (beats < t1)] - t0
    db = d["db"][(d["db"] >= t0) & (d["db"] < t1)] - t0
    size = int((t1 - t0) * RATE)
    drums, bass = np.zeros((size, 2), np.float32), np.zeros((size, 2), np.float32)
    kick, clap = X._kick(RATE), X._noise_burst(rng, RATE, 600, 4000, 0.12, 0.03)
    hat = X._noise_burst(rng, RATE, 6000, 10000, 0.05, 0.012)
    bars = set(np.round(db, 3))
    for i, b in enumerate(beats):
        X._add(drums, kick, b, RATE, 0.85 if round(b, 3) in bars else 0.6)
        X._add(drums, hat, b + 0.12, RATE, 0.3)
        if i % 2:
            X._add(drums, clap, b, RATE, 0.4)
    tt = np.arange(RATE) / RATE
    note = (np.sin(2 * np.pi * 55 * tt) * X._env(RATE, RATE, 0.004, 0.4)).astype(np.float32)
    for b in db:
        X._add(bass, note, b, RATE, 0.5)
    vocals = np.zeros((size, 2), np.float32)
    vocals[int(8 * RATE):] = X._speech(rng, RATE, size - int(8 * RATE)) * 0.3
    other = (X._pad(rng, RATE, size) * 0.3).astype(np.float32)
    mix = drums + bass + vocals + other
    mix *= 0.7 / np.abs(mix).max()
    return {"mix": mix.astype(np.float32), "stems": {"drums": drums, "bass": bass, "vocals": vocals, "other": other},
            "beats": beats, "db": db}


def _source_after_entry(r: dict) -> bool:
    e = r["edit"]
    return bool(np.array_equal(r["audio"][int(round(e.entry_s * RATE)):], e.source))


# ------------------------------------------------------------------------------------ the helpers, on real numbers
@pytest.mark.parametrize("n", REAL)
def test_real_songs_have_a_steady_run_and_a_tracker_tempo(n):
    d = load(n)
    run = intro_fallback.steady_run(d["db"])
    assert run is not None and run["need"] == intro_fallback.RUN_FULL, f"song {n}: no steady run of 9 downbeats"
    bpm, flag = intro_fallback.tracker_bpm(d["beats_s"], d["db"])
    assert flag is None and intro_fallback.BPM_RANGE[0] <= bpm <= intro_fallback.BPM_RANGE[1]
    assert bpm == pytest.approx(240.0 / run["bar_s"], rel=0.1) or bpm == pytest.approx(480.0 / run["bar_s"], rel=0.1) \
        or bpm == pytest.approx(120.0 / run["bar_s"], rel=0.1)


def test_a_drifting_grid_has_no_steady_run_and_an_empty_tracker_gives_the_assumed_tempo():
    rng = np.random.default_rng(3)
    db = np.cumsum(2.0 * (1 + rng.uniform(-0.12, 0.12, 40)))
    assert intro_fallback.steady_run(db) is None
    assert intro_fallback.tracker_bpm(None, None) == (intro_fallback.ASSUMED_BPM, "tempo_assumed")
    assert intro_fallback.tracker_bpm(np.arange(0, 20, 0.25), None)[0] == pytest.approx(120.0)      # 240 BPM folds into 70-180


# ------------------------------------------------------------------------------------ tier 3 on real songs
@pytest.mark.parametrize("n", ["51", "09", "20"])
def test_a_song_the_loop_and_the_plan_refuse_gets_the_mix_loop_with_hp_sweep_and_suck_back(n):
    d = load(n)
    run = intro_fallback.steady_run(d["db"])
    t0 = float(d["db"][run["i"]]) - 3.0
    s = numbers_song(n, max(t0, 0.0), max(t0, 0.0) + 75.0)
    plan = {"status": "refused", "reason": "live_drift"}
    r = intro_fallback.build(s["mix"], s["stems"], RATE, plan=plan, downbeats=s["db"], beats=s["beats"], tier1="live_drift")
    assert r["status"] in ("ok", "ok_with_issues"), r["tier_reasons"]
    assert r["tier"] == 3 and r["tier_name"] == "mix_loop" and r["tier_reasons"] == {"tier1": "live_drift"}
    assert r["effects"] == ["hp_sweep", "suck_back"]
    assert (r["status"] == "ok") == r["qa"].passed and r["qa"].failed == [c for c in r["qa"].checks if not r["qa"].checks[c].passed]
    assert _source_after_entry(r)                                  # the song after the entry is the source, sample for sample
    bar = float(np.median(np.diff(s["db"])))
    assert r["edit"].entry_s == pytest.approx(intro_fallback.INTRO_BARS * bar, rel=0.04)
    beat = int(bar * RATE / 4)
    entry = int(round(r["edit"].entry_s * RATE))
    last = r["audio"][entry - beat:entry - int(0.02 * RATE)]
    assert 20 * np.log10(np.sqrt(np.mean(last ** 2)) + 1e-12) > -70       # the suck-back is audible where the loop is muted


def test_tier_2_uses_the_plans_grid_with_drums_and_bass_when_the_drum_stem_is_too_sparse():
    c = intro_case("house", 0)
    plan, st = plan_of(c), stems_of(c)
    d = st["drums"].copy()
    for k in range(1, 14, 2):                                      # every second bar of the drum stem is empty
        d[int((c.truth["b_groove_s"] + k * c.bar_s - 0.05) * RATE):int((c.truth["b_groove_s"] + (k + 1) * c.bar_s - 0.05) * RATE)] = 0
    sparse = {**st, "drums": d}
    t1 = intro_render.render_edit(c.audio, sparse, RATE, plan, level="club", family="house", tease="drums")
    assert t1["status"] == "refused" and t1["reason"] == "no_loop_window"        # what main stops at
    r = intro_fallback.build(c.audio, sparse, RATE, plan=plan, downbeats=c.downbeats, beats=c.beats, tier1="no_loop_window",
                             family="house")
    assert r["status"] in ("ok", "ok_with_issues") and r["tier"] == 2 and r["tier_name"] == "rhythm_loop"
    assert r["rhythm_source"] == "drums+bass" and r["tier_reasons"] == {"tier1": "no_loop_window"}
    assert r["attempts"] and _source_after_entry(r)


# ------------------------------------------------------------------------------------ tier 4: no grid at all
def test_no_downbeats_gets_the_songs_own_opening_looped_through_an_opening_filter_at_the_trackers_tempo():
    d = load("51")
    s = numbers_song("51", 0.0, 80.0)
    r = intro_fallback.build(s["mix"], s["stems"], RATE, plan=None, downbeats=None, beats=s["beats"], tier1="no_downbeats")
    assert r["status"] in ("ok", "ok_with_issues") and r["tier"] == 4 and r["tier_name"] == "opening_extend"
    assert set(r["tier_reasons"]) == {"tier1", "tier3"}
    assert r["effects"] == ["riser", "hp_sweep"]
    assert r["tempo"]["flag"] is None and r["tempo"]["bpm"] == pytest.approx(60.0 / np.median(np.diff(d["beats_s"])), rel=0.03)
    bar = 240.0 / r["tempo"]["bpm"]
    assert r["edit"].entry_s == pytest.approx(intro_fallback.INTRO_BARS * bar, rel=0.01)
    assert _source_after_entry(r)
    pre = r["audio"][:int(r["edit"].entry_s * RATE)]
    assert np.abs(pre).max() > 0.01 and np.abs(pre).max() <= np.abs(s["mix"]).max() * 1.0001   # audible, never over the source peak


def test_an_irregular_grid_falls_through_tier_3_to_tier_4_and_nothing_to_loop_is_the_only_refusal():
    s = numbers_song("51", 0.0, 60.0)
    rng = np.random.default_rng(1)
    r = intro_fallback.build(s["mix"], s["stems"], RATE, plan=None, downbeats=np.cumsum(rng.uniform(1, 4, 15)), beats=None,
                             tier1="grid", seed=1)
    assert r["tier"] == 4 and r["tier_reasons"]["tier3"] == "no steady run of downbeats" and r["tempo"]["flag"] is None
    silent = {k: np.zeros_like(v) for k, v in s["stems"].items()}
    z = intro_fallback.build(np.zeros_like(s["mix"]), silent, RATE, plan=None, downbeats=None, beats=None, tier1="silent_file")
    assert z["status"] == "refused" and z["reason"] == "silent_file"
    short = {k: v[:int(3 * RATE)] for k, v in s["stems"].items()}
    t = intro_fallback.build(s["mix"][:int(3 * RATE)], short, RATE, plan=None, downbeats=None, beats=None, tier1="x")
    assert t["status"] == "refused" and t["reason"] == "song_too_short"


# ------------------------------------------------------------------------------------ QA advises, build_song writes
def test_a_qa_failure_is_ok_with_issues_and_the_default_still_refuses():
    c = intro_case("house", 0)
    plan = plan_of(c)
    broken = dict(plan, bar_s=plan["bar_s"] * 1.5)                 # a grid that does not fit the song: the gate fails it
    st = stems_of(c)
    refused = intro_render.render_edit(c.audio, st, RATE, broken, level="clean", family="house", tease="drums")
    kept = intro_render.render_edit(c.audio, st, RATE, broken, level="clean", family="house", tease="drums", keep_failed=True)
    if refused["status"] == "refused" and refused["reason"].startswith("qa_failed"):
        assert kept["status"] == "ok_with_issues" and kept["qa"].failed and not kept["qa"].passed
        assert kept["reason"] == "qa_failed: " + ", ".join(kept["qa"].failed) and kept["audio"].shape[1] == 2
    else:                                                          # this grid broke the loop window instead: the chain takes over
        assert refused["reason"] == "no_loop_window"
        r = intro_fallback.build(c.audio, st, RATE, plan=broken, downbeats=c.downbeats, beats=c.beats, tier1=refused["reason"])
        assert r["status"] in ("ok", "ok_with_issues")


def test_build_song_writes_the_edit_and_the_tier_for_a_song_that_was_refused_on_main(tmp_path, monkeypatch):
    """The drift fixture bends all the way through: no loop window (main: refused, no file). Now a tier 2/3 edit is written."""
    c, song = _write_song(tmp_path, "drift")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    rep = intro_render.build_song(song, tmp_path / "stems" / "drift", tmp_path / "out", family="funk", margin=0.5)
    assert rep["status"] in ("ok", "ok_with_issues") and rep["tier"] in (2, 3, 4), rep.get("reason")
    assert rep["tier_reasons"]["tier1"] == "no_loop_window" and rep["qa"]["tier"] == rep["tier"]
    assert (tmp_path / "out" / "drift_edit.wav").exists()
    on_disk = json.loads((tmp_path / "out" / "drift_qa.json").read_text())
    assert on_disk["tier"] == rep["tier"] and on_disk["status"] == rep["status"] and on_disk["qa"]["tier"] == rep["tier"]
    assert "tier" in intro_render.format_build(rep)
    assert len(audio_io.load(tmp_path / "out" / "drift_edit.wav")) > len(c.audio) - int(c.truth["b_groove_s"] * RATE)


def test_build_song_without_a_tracker_still_writes_a_tier_4_intro(tmp_path, monkeypatch):
    c, song = _write_song(tmp_path, "house")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: 1 / 0)
    rep = intro_render.build_song(song, tmp_path / "stems" / "house", tmp_path / "out")
    assert rep["status"] in ("ok", "ok_with_issues") and rep["tier"] == 4, rep.get("reason")
    assert "beat_tracker_failed: ZeroDivisionError" in rep["warnings"] and rep["tempo"]["flag"] == "tempo_assumed"
    assert (tmp_path / "out" / "house_edit.wav").exists()


def test_a_normal_song_is_tier_1_and_the_report_says_so(tmp_path, monkeypatch):
    c, song = _write_song(tmp_path, "house")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    rep = intro_render.build_song(song, tmp_path / "stems" / "house", tmp_path / "out", family="house", margin=0.5)
    assert rep["status"] in ("ok", "ok_with_issues") and rep["tier"] == 1 and rep["tier_name"] == "drum_loop"
    assert rep["qa"]["tier"] == 1 and rep["tier_reasons"] == {}


def test_thresholds_are_starting_values_in_one_place():
    assert intro_fallback.TIER_NAMES == {1: "drum_loop", 2: "rhythm_loop", 3: "mix_loop", 4: "opening_extend"}
    assert intro_fallback.INTRO_BARS == 8 and intro_fallback.WINDOW_BARS == 4 and intro_fallback.STEADY_TOL == 0.03
    assert intro_fallback.intro_qa is intro_qa                      # the validator is reused, not copied


def _longest_silence_ms(r: dict, floor_db: float = -60.0) -> float:
    """The longest run of 10 ms blocks under ``floor_db`` before the entry (the owner's defect: digital silence before the switch)."""
    e = int(round(r["edit"].entry_s * RATE))
    x = np.abs(r["audio"][:e]).max(axis=1)
    w = int(0.01 * RATE)
    db = 20 * np.log10(np.array([x[i:i + w].max() for i in range(0, e - w, w)]) + 1e-12)
    run = best = 0
    for v in db:
        run = run + 1 if v < floor_db else 0
        best = max(best, run)
    return best * 10.0


def test_no_tier_leaves_a_silent_gap_before_the_switch():
    """Owner: the defect on heard songs is digital silence (0.3-0.5 s) before the switch. Tiers 3 and 4 fill the muted last beat
    with the suck-back / the riser (the same ``intro_fx`` calls as tier 1, so they inherit the FX session's fixes)."""
    s = numbers_song("51", 0.0, 80.0)
    t3 = intro_fallback.build(s["mix"], s["stems"], RATE, plan={"status": "refused"}, downbeats=s["db"], beats=s["beats"], tier1="x")
    t4 = intro_fallback.build(s["mix"], s["stems"], RATE, plan=None, downbeats=None, beats=s["beats"], tier1="x")
    assert (t3["tier"], t4["tier"]) == (3, 4)
    assert _longest_silence_ms(t3) <= 30.0 and _longest_silence_ms(t4) <= 30.0
    for r in (t3, t4):                                             # the FX session's gates (DJAI-408) judge the fallback tiers too
        assert {"no_gap", "fx_audible", "transition"} <= set(r["qa"].checks)
        assert {"no_gap", "fx_audible", "transition"} & set(r["qa"].failed) == set(), (r["tier"], r["qa"].failed)
