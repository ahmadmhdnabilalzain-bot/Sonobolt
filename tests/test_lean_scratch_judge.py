"""The scratch judge's deterministic parts and the gate's fallback (docs/scratch/RULEBOOK.md)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import scratch_gate as G
from djai.lean.ears import scratch_judge as J

SR = J.SR
BPM = 96.0
BAR = 240.0 / BPM
T16 = 60.0 / BPM / 4


def _burst(n, seed, rise_ms=3.0, tau=0.03, f=None):
    rng = np.random.default_rng(seed)
    s = np.sin(2 * np.pi * f * np.arange(n) / SR) if f else rng.standard_normal(n)
    env = np.exp(-np.arange(n) / (tau * SR))
    r = int(rise_ms / 1000 * SR)
    env[:r] *= np.linspace(0, 1, r)
    return s * env


def _beat(bars, bpm=BPM, gain=0.5):
    """Kick on every beat (a low thump), a 2 kHz tick on the off-beat 8ths: music with energy in the scratch band."""
    t16 = 60.0 / bpm / 4
    y = np.zeros(int(bars * 16 * t16 * SR) + SR)
    kick = np.sin(2 * np.pi * 55 * np.arange(int(0.15 * SR)) / SR) * np.exp(-np.arange(int(0.15 * SR)) / (0.05 * SR))
    tick = _burst(int(0.05 * SR), 1, rise_ms=1.0, tau=0.01, f=2000)
    t = np.arange(len(y)) / SR
    y += 0.02 * (np.sin(2 * np.pi * 1800 * t) + np.sin(2 * np.pi * 2700 * t))   # a pad: real songs fill 1-4 kHz
    for k in range(bars * 16):
        i = int(round(k * t16 * SR))
        if k % 4 == 0:
            y[i:i + len(kick)] += kick
        if k % 4 == 2:
            y[i:i + len(tick)] += 0.4 * tick
    return gain * y[:int(bars * 16 * t16 * SR)]


def _scratch_hits(n, starts, f=1500.0, gain=0.05, seed=3):
    y = np.zeros(n)
    for j, t in enumerate(starts):
        i = int(round(t * SR))
        h = _burst(int(0.07 * SR), seed + j, rise_ms=3.0, tau=0.025, f=f)
        y[i:i + len(h)] += gain * h
    return y


def _clean_transition(level_gain=0.3, gap=0.06, starts=None, source=None):
    """A: three bars of beat; B: the same beat from its beat 1 at 3 bars; the scratch: 1/16 hits on A's last bar,
    ending ``gap`` s before B's beat 1."""
    tb = 3 * BAR
    n = int((tb + BAR) * SR)
    music = np.zeros(n)
    a = _beat(3)
    music[:len(a)] += a
    b = _beat(1)
    music[int(tb * SR):int(tb * SR) + len(b)] += b
    if starts is None:
        starts = [2 * BAR + k * T16 for k in (4, 6, 8, 10, 11, 12, 13, 14)]  # builds toward B (R34), < 2.2 s (R36)
    sc = _scratch_hits(n, starts, gain=level_gain)
    cut = int((tb - gap) * SR)
    sc[cut:] = 0
    mix = music + sc
    st = lambda x: np.stack([x, x], axis=1)  # noqa: E731
    ctx = J.Context(bpm_a=BPM, bpm_b=BPM, downbeat_a=0.0, tb=tb, vocal=[], history=[], key_b_pitch_classes=None,
                    source=source or J.Source(kind="licensed_recording", label="test CC0 hit", licence="CC0"),
                    technique="cut", sends={"reverb": False, "throw": False},
                    stroke_speeds=[dict(t=t, min=0.0, peak=1.8 * (1 + 0.15 * ((j * 7) % 5 - 2) / 2),
                                        dur=0.06 * (1 + 0.12 * ((j * 3) % 4 - 1.5) / 1.5))
                                   for j, t in enumerate(starts)])
    return st(mix), st(sc), ctx


def _rule(res, rid):
    return next(r for r in res["rules"] if r["id"] == rid)


# ---------------------------------------------------------------- measures
def test_attacks_are_timed_within_three_ms_of_a_struck_onset():
    times = [0.5 + k * T16 for k in range(10)]
    x = _scratch_hits(int(3 * SR), times, gain=0.3)
    got = [a["t"] for a in J.attacks(x)]
    assert len(got) == len(times)
    assert all(0 <= g - t <= 0.003 for g, t in zip(got, times))


def test_grid_deviation_is_signed_and_uses_the_division():
    assert J.grid_deviation_ms([T16 + 0.010], BPM, 0.0)[0] == pytest.approx(10.0)
    assert J.grid_deviation_ms([T16 - 0.010], BPM, 0.0)[0] == pytest.approx(-10.0)
    trip = 60.0 / BPM / 6
    assert J.grid_deviation_ms([trip], BPM, 0.0, division=6)[0] == pytest.approx(0.0, abs=1e-9)


def test_timing_measures_offset_and_scatter():
    rng = np.random.default_rng(1)
    tight = [k * T16 + 0.012 + rng.normal(0, 0.004) for k in range(32)]
    tm = J.timing(tight, BPM, 0.0)
    assert tm["grid"] == "1/16" and tm["offset_ms"] == pytest.approx(12, abs=2) and tm["spread_median_ms"] < 5
    loose = list(rng.uniform(0, 32 * T16, 32))
    # random placement scatters about a quarter of the grid step: R5 at 25 ms is a gross check only (RULEBOOK R5)
    assert J.timing(loose, BPM, 0.0)["spread_median_ms"] > 15


def test_band_level_and_true_peak():
    t = np.arange(SR) / SR
    tone = 0.1 * np.sin(2 * np.pi * 2000 * t)
    assert np.median(J.band_frames_db(tone, *J.BAND)) == pytest.approx(10 * np.log10(0.1 ** 2 / 2), abs=0.5)
    assert np.median(J.band_frames_db(0.1 * np.sin(2 * np.pi * 200 * t), *J.BAND)) < -50
    assert J.true_peak_db(np.stack([tone, tone], axis=1)) == pytest.approx(-20.0, abs=0.1)


def test_flatness_tells_noise_from_a_tone():
    rng = np.random.default_rng(0)
    f_noise, _ = J.spectral_flatness_frames(rng.standard_normal(SR))
    f_tone, _ = J.spectral_flatness_frames(np.sin(2 * np.pi * 1000 * np.arange(SR) / SR))
    assert np.median(f_noise) > J.NOISE_FLATNESS > np.median(f_tone)


def test_click_detector_finds_a_step_but_not_a_smooth_tone():
    t = np.arange(SR) / SR
    x = 0.2 * np.sin(2 * np.pi * 440 * t)
    assert J.click_spikes(x) == []
    y = x.copy()
    y[SR // 2:] += 0.3
    assert len(J.click_spikes(y)) >= 1
    assert len(J.new_clicks(y, x)) >= 1


def test_tail_periodicity_finds_the_echo_lag():
    beat = 60.0 / 98.0
    n = int(4 * SR)
    x = np.zeros(n)
    for k in range(6):
        i = int(k * beat * SR)
        h = _burst(int(0.08 * SR), k, f=1200) * 0.5 ** k
        x[i:i + len(h)] += h
    tp = J.tail_periodicity(x, 0.0, 3.6, [beat])
    assert tp is not None
    assert tp["lag_any_s"] == pytest.approx(beat, rel=0.02)
    assert tp["best_at_lags"] >= 0.85 * tp["best_any"]


# ---------------------------------------------------------------- the judge
def test_a_clean_quiet_transition_passes_every_blocking_rule():
    mix, sc, ctx = _clean_transition()
    res = J.judge(mix, sc, ctx)
    assert res["verdict"] == "PASS", res["reasons"]
    assert res["failed_blocking"] == []
    assert 0 <= res["score"] <= 10
    assert "not a probability" in res["score_note"]
    assert "R24" in res["not_checked"]          # musical sense is never claimed


def test_too_loud_is_trash():
    mix, sc, ctx = _clean_transition(level_gain=2.0)
    res = J.judge(mix, sc, ctx)
    assert res["verdict"] == "FAIL" and res["trash"]
    assert "R10b" in res["failed_blocking"] and "R10" in res["failed_advisory"]
    assert res["score"] <= 4.0


def test_too_quiet_to_hear_is_trash_too():
    """DJAI-281: the owner heard no scratch in clips 19-24 LU under the music."""
    mix, sc, ctx = _clean_transition(level_gain=0.01)
    res = J.judge(mix, sc, ctx)
    assert "R10b" in res["failed_blocking"]
    assert _rule(res, "R10b")["measured"]["scratch_minus_music_lu"] < J.LEVEL_LUFS_MIN


def test_a_synthetic_source_is_trash_even_when_it_measures_clean():
    mix, sc, ctx = _clean_transition(source=J.Source(kind="synthetic", label="voiced vowel made in code", synthetic=True))
    res = J.judge(mix, sc, ctx)
    assert "R11" in res["failed_blocking"]
    ctx2 = _clean_transition()[2]
    ctx2.added_sounds = [J.Source(kind="synthetic", label="synthesized crash", synthetic=True)]
    assert "R11" in J.judge(mix, sc, ctx2)["failed_blocking"]


def test_running_into_b_or_stopping_too_early_fails_the_golden_rule():
    starts = [2 * BAR + k * 2 * T16 for k in range(7)] + [3 * BAR - 0.03]    # a hit sounding through B's beat 1
    mix, sc, ctx = _clean_transition(gap=0.0, starts=starts)
    assert "R7" in J.judge(mix, sc, ctx)["failed_blocking"]
    starts = [2 * BAR + k * 2 * T16 for k in range(3)]       # last hit far before B: a hole before the hand-off
    mix, sc, ctx = _clean_transition(starts=starts)
    r7 = _rule(J.judge(mix, sc, ctx), "R7")
    assert r7["status"] == "fail" and r7["measured"]["gap_ms"] > 60000 / BPM


def test_a_scratch_outside_the_last_two_bars_is_not_a_transition_scratch():
    starts = [k * 2 * T16 for k in range(8)] + [2 * BAR + k * 2 * T16 for k in range(7)]
    mix, sc, ctx = _clean_transition(starts=starts)
    res = J.judge(mix, sc, ctx)
    assert "R1" in res["failed_blocking"]


def test_scratching_over_a_vocal_fails_and_unknown_vocals_are_not_checked():
    mix, sc, ctx = _clean_transition()
    ctx.vocal = [(2 * BAR, 2.5 * BAR)]
    assert "R3" in J.judge(mix, sc, ctx)["failed_blocking"]
    ctx.vocal = None
    res = J.judge(mix, sc, ctx)
    assert _rule(res, "R3")["status"] == "not_checked"
    assert res["verdict"] == "PASS"                     # not strict: listed, not silently passed
    assert J.judge(mix, sc, ctx, strict=True)["verdict"] == "FAIL"


def test_hits_late_against_the_grid_fail_timing():
    starts = [2 * BAR + k * 2 * T16 + 0.045 for k in range(7)]
    mix, sc, ctx = _clean_transition(starts=starts)
    r5 = _rule(J.judge(mix, sc, ctx), "R5")
    assert r5["status"] == "fail" and r5["measured"]["offset_ms"] > J.GRID_OFFSET_MS


def test_noise_bed_between_strokes_fails():
    mix, sc, ctx = _clean_transition()
    rng = np.random.default_rng(2)
    bed = np.zeros(len(sc))
    i0, i1 = int(2 * BAR * SR), int((3 * BAR - 0.06) * SR)
    bed[i0:i1] = 0.004 * rng.standard_normal(i1 - i0)
    sc2 = sc + np.stack([bed, bed], axis=1)
    res = J.judge(mix + np.stack([bed, bed], axis=1), sc2, ctx)
    assert _rule(res, "R13")["status"] == "fail"


def test_backspin_twice_in_a_mix_and_back_to_back_scratches_fail():
    mix, sc, ctx = _clean_transition()
    ctx.technique = "backspin"
    ctx.history = ["", "", "backspin", "", ""]
    assert "R9" in J.judge(mix, sc, ctx)["failed_blocking"]
    ctx.technique = "cut"
    ctx.history = ["", "chirp"]
    assert "R9" in J.judge(mix, sc, ctx)["failed_blocking"]
    ctx.history = ["chirp", "", ""]
    assert _rule(J.judge(mix, sc, ctx), "R9")["status"] == "pass"


def test_passage_mode_marks_transition_rules_not_applicable():
    mix, sc, ctx = _clean_transition()
    ctx.mode, ctx.tb = "passage", None
    res = J.judge(mix, sc, ctx)
    for rid in ("R1", "R2", "R7", "R8"):
        assert _rule(res, rid)["status"] == "not_applicable"


def test_a_layer_with_sends_and_no_dry_stem_cannot_be_placed():
    mix, sc, ctx = _clean_transition()
    ctx.sends = {"reverb": True, "throw": False}
    res = J.judge(mix, sc, ctx)
    assert _rule(res, "R7")["status"] == "not_checked"
    assert J.judge(mix, sc, ctx, strict=True)["verdict"] == "FAIL"
    assert _rule(J.judge(mix, sc, ctx, scratch_dry=sc), "R7")["status"] == "pass"


def test_silent_scratch_is_a_failure_not_a_pass():
    mix, sc, ctx = _clean_transition()
    res = J.judge(mix, np.zeros_like(sc), ctx)
    assert res["verdict"] == "FAIL"


# ---------------------------------------------------------------- the gate
def _plain():
    return np.full((10, 2), 0.25)


def test_gate_keeps_a_passing_scratch_and_records_it():
    mix, sc, ctx = _clean_transition()
    ctx.key_b_pitch_classes = list(range(12))
    reasons = []
    out = G.gate_transition(lambda: G.ScratchRender(mix, sc, ctx, scratch_dry=sc, label="cut"), _plain,
                            reasons=reasons, transition_label="A->B")
    assert out.used_scratch and out.verdict == "PASS"
    assert out.audio is mix
    assert out.history_entry == "cut"
    assert reasons and reasons[0]["used_scratch"] and "not a probability" in reasons[0]["reason"]


def test_gate_falls_back_to_the_plain_transition_on_fail_and_says_why():
    mix, sc, ctx = _clean_transition(level_gain=0.8)
    ctx.key_b_pitch_classes = list(range(12))
    reasons = []
    out = G.gate_transition(lambda: G.ScratchRender(mix, sc, ctx, scratch_dry=sc), _plain, reasons=reasons,
                            transition_label="A->B")
    assert not out.used_scratch and out.verdict == "FAIL"
    assert np.array_equal(out.audio, _plain())
    assert out.history_entry == ""
    assert "R10b" in reasons[0]["failed"] and "plain transition used" in reasons[0]["reason"]


def test_gate_is_strict_about_missing_context():
    mix, sc, ctx = _clean_transition()
    ctx.vocal = None                                     # the engine did not say where the vocals are
    out = G.gate_transition(lambda: G.ScratchRender(mix, sc, ctx, scratch_dry=sc), _plain)
    assert not out.used_scratch and out.verdict == "FAIL"


def test_gate_falls_back_when_the_render_raises():
    def boom():
        raise RuntimeError("no source")
    reasons = []
    out = G.gate_transition(boom, _plain, reasons=reasons)
    assert not out.used_scratch and out.verdict == "ERROR"
    assert "RuntimeError" in reasons[0]["reason"]


# ---------------------------------------------------------------- v4: the Library of Congress grant, context from metadata
def test_the_citizen_dj_grant_is_an_allowed_licence_and_an_unknown_one_is_not():
    mix, sc, ctx = _clean_transition(source=J.Source(kind="licensed_recording", label="Citizen DJ 'hey'",
                                                     licence="loc-free-reuse"))
    assert J.judge(mix, sc, ctx)["verdict"] == "PASS"
    mix, sc, ctx = _clean_transition(source=J.Source(kind="licensed_recording", label="some site", licence="free?"))
    assert "R11" in J.judge(mix, sc, ctx)["failed_blocking"]


def test_v4_metadata_gives_the_strict_judge_every_input(tmp_path):
    import json
    import soundfile as sf
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "qa"))
    import scratch_judge_calibrate as C
    mix, sc, ctx = _clean_transition(source=J.Source(kind="licensed_recording", label="cdj", licence="loc-free-reuse"))
    sf.write(tmp_path / "v4_x.wav", mix, SR, subtype="FLOAT")
    sf.write(tmp_path / "v4_x_scratch.wav", sc, SR, subtype="FLOAT")
    sf.write(tmp_path / "v4_x_dry.wav", sc, SR, subtype="FLOAT")
    meta = dict(scratch_stem="v4_x_scratch.wav", scratch_dry_stem="v4_x_dry.wav", report={},
                judge_context=dict(bpm_a=BPM, downbeat_a=0.0, bpm_b=BPM, tb=ctx.tb, vocal=[[0.0, 0.5]],
                                   key_b_pitch_classes=[0, 2, 4, 6, 7, 9, 11], history=[], technique="cut",
                                   sends={"reverb": False, "throw": False},
                                   source=dict(kind="licensed_recording", label="cdj", licence="loc-free-reuse"),
                                   stroke_speeds=ctx.stroke_speeds))
    (tmp_path / "v4_x.json").write_text(json.dumps(meta))      # the hits are a 1.5 kHz tone (F#): G major holds it
    rows = C.judge_clip_dir(tmp_path, strict=True)
    assert len(rows) == 1
    r = rows[0]
    for rid in ("R3", "R9", "R11", "R17"):
        assert rid not in r["not_checked"], rid
    assert r["verdict"] == "PASS", r["reasons"]


# ---------------------------------------------------------------- the kick scratch drop (DJAI-282): R28-R31
def _kick(n=int(0.15 * SR), f=55.0):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t) * np.exp(-t / 0.04)


def _drop(a_low=False, a_out=True, b_late_ms=0.0, off_grid_ms=0.0):
    """A: hats only (or with a low thump) for 3 bars; the scratch: B's kick on quarters then eighths over A's last two
    bars; B (kicks) dropped at tb (late by ``b_late_ms``); A cut at tb unless ``a_out`` is False."""
    tb = 3 * BAR
    n = int((tb + BAR) * SR)
    a = np.zeros(n)
    tick = _burst(int(0.03 * SR), 1, rise_ms=1.0, tau=0.008, f=6000)
    beat = 60.0 / BPM
    for k in range(int(tb / (beat / 2)) + 8):
        i = int(k * beat / 2 * SR)
        if i + len(tick) < n:
            a[i:i + len(tick)] += 0.2 * tick
        if a_low and k % 2 == 0 and i + int(0.15 * SR) < n:
            a[i:i + int(0.15 * SR)] += 0.5 * _kick()
    if a_out:
        a[int(tb * SR):] = 0
    b = np.zeros(n)
    for q in range(4):
        i = int((tb + b_late_ms / 1000 + q * beat) * SR)
        b[i:i + int(0.15 * SR)] += 0.5 * _kick()
    sc = np.zeros(n)
    grid = [tb - 2 * BAR + q * beat for q in range(4)] + [tb - BAR + e * beat / 2 for e in range(8)]
    for j, g in enumerate(grid):
        i = int((g + (off_grid_ms / 1000 if j == 5 else 0)) * SR)
        h = _kick(int(0.1 * SR)) * 0.06
        sc[i:i + len(h)] += h
    sc[int((tb - 0.06) * SR):] = 0
    st = lambda x: np.stack([x, x], axis=1)  # noqa: E731
    ctx = J.Context(bpm_a=BPM, bpm_b=BPM, downbeat_a=0.0, tb=tb, vocal=[], history=[], key_b_pitch_classes=list(range(12)),
                    source=J.Source(kind="song_stem", label="B's first-beat kick", song="B"), technique="drop_stabs",
                    sends={"reverb": False, "throw": False}, percussive=True, drop=True)
    return st(a + b + sc), st(sc), ctx, st(a)


def test_a_clean_kick_drop_passes_the_drop_rules():
    mix, sc, ctx, a = _drop()
    res = J.judge(mix, sc, ctx, a_heard=a)
    for rid in ("R28", "R29", "R30", "R31"):
        assert _rule(res, rid)["status"] == "pass", (rid, _rule(res, rid)["measured"])


def test_kick_drop_rules_catch_each_mistake():
    mix, sc, ctx, a = _drop(a_low=True)
    assert "R28" in J.judge(mix, sc, ctx, a_heard=a)["failed_blocking"]           # A's lows under the kick
    mix, sc, ctx, a = _drop(b_late_ms=30.0)
    assert "R29" in J.judge(mix, sc, ctx, a_heard=a)["failed_blocking"]           # B late on the 1
    mix, sc, ctx, a = _drop(a_out=False)
    assert "R30" in J.judge(mix, sc, ctx, a_heard=a)["failed_blocking"]           # A still playing
    mix, sc, ctx, a = _drop(off_grid_ms=40.0)
    assert "R31" in J.judge(mix, sc, ctx, a_heard=a)["failed_blocking"]           # a stroke off the drop grid
    mix, sc, ctx, a = _drop()
    res = J.judge(mix, sc, ctx, strict=True)                                       # A alone missing: strict fails
    assert res["verdict"] == "FAIL" and "R30" in res["not_checked"]


def test_a_low_kick_is_one_attack_when_the_power_is_smoothed():
    """A 55 Hz kick's 1 ms power ripples at 110 Hz; the 1 ms detector finds false attacks in its decay (DJAI-282)."""
    t = np.arange(int(0.3 * SR)) / SR
    k = np.zeros(int(0.5 * SR))
    k[int(0.1 * SR):int(0.1 * SR) + len(t)] = np.sin(2 * np.pi * (55 * t + 1.1 * (1 - np.exp(-t / 0.01)))) * np.exp(-t / 0.08)
    smooth = J.attacks(k, smooth_ms=J.PERC_SMOOTH_MS)
    assert len(smooth) == 1 and abs(smooth[0]["t"] - 0.1) < 0.008



def test_an_inaudible_stroke_and_a_retriggered_sample_are_trash():
    """DJAI-283: strokes buried in the music, and strokes at a constant 1x (a sample retriggered, not a hand)."""
    mix, sc, ctx = _clean_transition(level_gain=0.3)
    res = J.judge(mix, sc, ctx)
    assert _rule(res, "R32")["status"] == "pass" and _rule(res, "R33")["status"] == "pass"
    ctx.stroke_speeds = [dict(t=0.0, min=1.0, peak=1.0)] * 7
    assert "R33" in J.judge(mix, sc, ctx)["failed_blocking"]
    music = mix - sc
    bed = np.random.default_rng(7).standard_normal(len(music)) * 0.05     # a full-band bed: every band has music in it
    music = music + np.stack([bed, bed], axis=1)
    quiet = sc * 0.05
    res = J.judge(music + quiet, quiet, _clean_transition(level_gain=0.3)[2])
    assert "R32" in res["failed_blocking"]
    loud = sc * 3.0
    assert _rule(J.judge(music + loud, loud, _clean_transition(level_gain=0.3)[2]), "R32")["status"] == "pass"



def test_robotic_strokes_and_a_density_that_does_not_build_fail():
    """DJAI-286: the same stroke again and again reads as an effect button; a scratch builds toward B."""
    mix, sc, ctx = _clean_transition()
    assert _rule(J.judge(mix, sc, ctx), "R34")["status"] == "pass", _rule(J.judge(mix, sc, ctx), "R34")["measured"]
    ctx.stroke_speeds = [dict(t=s["t"], min=0.0, peak=1.8, dur=0.06) for s in ctx.stroke_speeds]
    assert "R34" in J.judge(mix, sc, ctx)["failed_blocking"]
    mix, sc, ctx = _clean_transition()
    ctx.stroke_speeds = [dict(s, t=2 * BAR + 0.01 * j) for j, s in enumerate(ctx.stroke_speeds)]   # all crammed early
    assert "R34" in J.judge(mix, sc, ctx)["failed_blocking"]


def test_a_babys_audible_pull_is_part_of_its_stroke_for_r31():
    """DJAI-286: babies sound front AND back; the pull's attack follows the push without silence and is not a new stroke."""
    mix, sc, ctx, a = _drop()
    beat = 60.0 / BPM
    sc1 = sc[:, 0].copy()
    for q in range(3):                                   # a pull right after each first-bar stroke, 70 ms later
        i = int((ctx.tb - 2 * BAR + q * beat + 0.07) * SR)
        h = _kick(int(0.06 * SR)) * 0.08
        sc1[i:i + len(h)] += h
    st = np.stack([sc1, sc1], axis=1)
    res = J.judge(mix - sc + st, st, ctx, a_heard=a)
    assert _rule(res, "R31")["status"] == "pass", _rule(res, "R31")["measured"]



def test_a_tuned_kick_must_sit_on_bs_tonic_or_fifth_and_the_scratch_must_be_short():
    """DJAI-287: the scratched kick "feels off key"; scratching "too long ... annoying"."""
    mix, sc, ctx = _clean_transition(source=J.Source(kind="synth_drum", label="tuned kick", synthetic=True))
    ctx.percussive = True
    ctx.tone_targets_pc = [4, 11]                       # E minor: tonic E, fifth B
    ctx.source_f0_hz = 41.2                             # E1
    r = J.judge(mix, sc, ctx)
    assert _rule(r, "R35")["status"] == "pass" and _rule(r, "R11")["status"] == "pass"
    ctx.source_f0_hz = 43.65                            # F1: a semitone off
    assert "R35" in J.judge(mix, sc, ctx)["failed_blocking"]
    long_mix, long_sc, long_ctx = _clean_transition(starts=[BAR + k * T16 for k in (8, 12, 16, 20, 24, 28, 30)])  # > 3.7 s
    assert "R36" in J.judge(long_mix, long_sc, long_ctx)["failed_blocking"]
    voice = _clean_transition(source=J.Source(kind="synthetic", label="voiced vowel", synthetic=True))
    assert "R11" in J.judge(*voice)["failed_blocking"]  # a synthesized voice stays refused


def test_frame_times_use_the_real_frame_length():
    """5 ms frames are 220 samples at 44.1 kHz; counting them as 5 ms put a span ending at 12 s 28 ms late (R7)."""
    x = np.zeros(int(13 * SR))
    x[int(11.5 * SR):int(12.0 * SR)] = 0.3 * np.sin(2 * np.pi * 1000 * np.arange(int(0.5 * SR)) / SR)
    a, b = J.audible_span(x)
    assert abs(a - 11.5) < 0.006 and abs(b - 12.0) < 0.006
    segs = J.stroke_segments(x)
    assert len(segs) == 1 and abs(segs[0][1] - 12.0) < 0.006


def test_the_reference_rules_and_the_learned_ear_run_with_a_stand_in_model():
    """DJAI-294: R37-R46 on; the ear is the Cnn14 tagger in production, a stand-in model here."""
    from djai.lean.ears.scratch_ear import SCRATCHING, ScratchEar
    probs = np.zeros(527)
    probs[SCRATCHING] = 0.5
    ear = ScratchEar(model=lambda y: probs)
    mix, sc, ctx = _clean_transition()
    ctx.reference_rules = True
    res = J.judge(mix, sc, ctx, ear=ear)
    ids = {r["id"]: r for r in res["rules"]}
    for rid in ("R37", "R38", "R39", "R40", "R42", "R43", "R44", "R46"):
        assert ids[rid]["status"] in ("pass", "fail"), rid
    assert ids["R46"]["status"] == "pass" and ids["R46"]["measured"]["max"] == 0.5
    probs[SCRATCHING] = 0.01
    assert "R46" in J.judge(mix, sc, ctx, ear=ear)["failed_blocking"]
