"""Bridge beat prototype (DJAI-285): method choice, the tempo map and its rates, the beat's hits, A's exit (echo on the
ridden grid, the roll loop), B's landing, and the bridge judge's rules on synthetic songs. Demo and gate work only."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import bridge_beat as BB
from djai.lean.ears import bridge_judge as BJ

SR = 44100


# ---------------------------------------------------------------- the design table
@pytest.mark.parametrize("a,b,method", [
    (120.0, 126.0, "blend"),                      # within 10 BPM (DJAI-053)
    (70.0, 140.0, "blend"),                       # half/double-time (A9)
    (100.0, 115.0, "bridge_beat_ride"),           # ~15 BPM: sync ride (A4)
    (129.0, 98.0, "bridge_beat_masked_ride"),     # ~30 BPM: masked ride (A5)
    (85.0, 128.0, "bridge_beat_masked_ride"),     # L08 would drop it; L09 rides 80 -> 128 masked, inside the rates
    (100.0, 160.0, "drop_on_one_echo_out"),       # 60 BPM: no ride of <= 8 bars keeps the rates (A1/A2)
])
def test_choose_method_follows_the_design_table(a, b, method):
    assert BB.choose_method(a, b)["method"] == method


def test_a_four_thirds_pair_names_the_ratio_loop():
    assert "A8" in BB.choose_method(98.0, 130.5).get("also_possible", "")


@pytest.mark.parametrize("a,b", [(100.0, 111.0), (99.97, 115.0), (100.0, 125.0), (129.0, 97.94), (90.0, 125.0)])
def test_ride_stays_inside_the_lessons_rates(a, b):
    r = BB.ride_bars(a, b)
    assert BB.RATE_MEAN_MIN <= r["mean"] <= BB.RATE_MEAN_MAX + 1e-9
    assert r["peak"] <= BB.RATE_PEAK_MAX + 1e-9
    assert BB.RIDE_BARS[0] <= r["bars"] <= BB.RIDE_BARS[1]


# ---------------------------------------------------------------- the tempo map
def test_tempo_map_runs_from_a_to_b_and_inverts():
    m = BB.tempo_map(100.0, 130.0, 2.0, 16.0, 24.0, 96.0)
    assert m.time_of(0.0) == pytest.approx(2.0)
    assert m.time_of(16.0) == pytest.approx(2.0 + 16 * 0.6, abs=1e-6)           # A's tempo until the ride
    assert m.bpm_at(10.0) == pytest.approx(100.0) and m.bpm_at(50.0) == pytest.approx(130.0)
    b = np.array([3.0, 20.0, 37.5, 80.0, 120.0])                                    # 120 is past the last knot
    assert np.allclose(m.beat_of(m.time_of(b)), b, atol=1e-6)
    t_after = m.time_of(41.0) - m.time_of(40.0)
    assert t_after == pytest.approx(60.0 / 130.0, abs=1e-6)                         # B's tempo after the ride
    # the analytic rate agrees with the numeric derivative of BPM over time
    u = np.linspace(16.5, 39.5, 50)
    num = np.gradient(m.bpm_at(u), m.time_of(u))
    assert np.allclose(num[1:-1], m.rate(u)[1:-1], rtol=0.02, atol=0.02)     # np.gradient is one-sided at the ends


# ---------------------------------------------------------------- the beat
def _click(n=int(0.08 * SR), f=60.0, decay=0.03):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t) * np.exp(-t / decay)


def _kick(n=int(0.18 * SR), f=55.0):
    t = np.arange(n) / SR
    phase = 2 * np.pi * (f * t + 2 * f * 0.01 * (1 - np.exp(-t / 0.01)))      # a pitch drop, as tests of scratch_kick
    return np.sin(phase) * np.exp(-t / 0.05)


def _kit(label, kick_steps=(0, 8), snare=(4, 12), hat=(0, 2, 4, 6, 8, 10, 12, 14)):
    rng = np.random.default_rng(1 if label == "A" else 2)
    n = int(0.05 * SR)
    hat_x = rng.standard_normal(n) * np.exp(-np.arange(n) / (0.006 * SR)) * 0.3
    sn = rng.standard_normal(int(0.12 * SR)) * np.exp(-np.arange(int(0.12 * SR)) / (0.03 * SR)) * 0.5
    return BB.Kit(label, dict(kick=_kick(), snare=sn, hat=hat_x), dict(kick=list(kick_steps), snare=list(snare),
                  hat=list(hat)), dict(kick=1.0, snare=1.0, hat=1.0))


def _plan(a=100.0, b=115.0):
    return BB.plan_bridge(a, 60.0, b, 40.0)


def test_beat_has_a_hit_on_every_beat_from_the_layin_to_the_landing():
    p = _plan()
    hits = BB.beat_hits(_kit("A"), _kit("B"), p)
    u_land = (p.layin_bars + p.bridge_bars) * BB.BPB
    beats = {round(h.beat, 6) for h in hits}
    assert all(float(k) in beats for k in range(0, u_land))
    # nothing but hats after the 1, and those decay
    late = [h for h in hits if h.beat >= u_land]
    assert late and all(h.voice == "hat" for h in late)
    # the kick enters on bar 0 (A's own kick stops there), A's kit until the ride ends, B's after
    kicks = [h for h in hits if h.voice == "kick"]
    assert min(h.beat for h in kicks) == pytest.approx(p.ride_start_beat)
    end = p.ride_start_beat + p.ride_beats
    assert all(h.kit == "A" for h in kicks if h.beat < end) and all(h.kit == "B" for h in kicks if h.beat >= end)


def test_hits_sit_on_the_tempo_map():
    p = _plan(129.0, 97.94)
    hits = BB.beat_hits(_kit("A"), _kit("B"), p)
    for h in hits[::7]:
        assert h.t == pytest.approx(float(p.tmap.time_of(h.beat)), abs=1e-9)


def test_echo_taps_land_on_the_ridden_beats():
    p = _plan(129.0, 97.94)
    src = np.zeros((2000, 2))
    src[0] = 1.0
    y = BB.taps_echo(src, p.ride_start_beat - 1, p.tmap, p.n, feedback=0.5, taps=4)
    for k in range(1, 4):
        i = int(round(float(p.tmap.time_of(p.ride_start_beat - 1 + k)) * SR))
        assert np.abs(y[i:i + 400]).max() > 1e-3
        assert np.abs(y[i - 400:i - 5]).max() < 1e-6


def test_roll_loop_retriggers_without_resampling():
    p = _plan(129.0, 97.94)
    t = np.arange(int(0.6 * SR)) / SR
    src = np.stack([np.sin(2 * np.pi * 440 * t)] * 2, axis=1)
    y, starts = BB.roll_loop(src, p.ride_start_beat, 8, p.tmap, p.n)
    assert len(starts) == 4 + 8                     # 4 single beats, then the last bar in halves
    i = int(round(starts[2] * SR))
    seg = y[i + 200:i + 2200, 0]
    assert np.allclose(seg, src[200:2200, 0], atol=1e-9)    # the repeat is the source itself: pitch unchanged


def test_edge_gain_has_no_step():
    g = BB.edge_gain(SR, 0.2, 0.7)
    assert g[0] == 0 and g[int(0.5 * SR)] == 1 and g[-1] == 0
    assert np.abs(np.diff(g)).max() < 3.0 / (BB.EDGE_MS / 1000 * SR)


# ---------------------------------------------------------------- a whole bridge on synthetic songs, judged
def _song(bpm, seconds, seed, kick_steps=(0, 8)):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    y = 0.05 * np.sin(2 * np.pi * 220 * t) + 0.03 * np.sin(2 * np.pi * 330 * t)
    y = y + 0.003 * rng.standard_normal(n)
    q = 60.0 / bpm / 4
    k = _kick()
    for s in range(int(seconds / q) - 2):
        if s % 16 in kick_steps:
            i = int(round(s * q * SR))
            y[i:i + len(k)] += 0.4 * k
    return np.stack([y, y * 0.98], axis=1)


@pytest.fixture(scope="module")
def bridge():
    a_bpm, b_bpm = 100.0, 115.0
    a = _song(a_bpm, 80.0, 1)
    b = _song(b_bpm, 60.0, 2)
    p = BB.plan_bridge(a_bpm, 60.0, b_bpm, 30.0)
    last = a[int(59.4 * SR):int(60.2 * SR)]
    br = BB.render_bridge(a, last, _kit("A"), b, _kit("B"), p, np.pad(_kick(), (0, int(0.17 * SR))))
    return br, a, b


def test_bridge_render_keeps_its_promises(bridge):
    br, a, b = bridge
    assert br.report["playback_ratio"] == dict(A=1.0, B=1.0, A_loop=1.0, beat_hits=1.0)
    assert BJ.J.true_peak_db(br.audio) <= BB.CEILING_DBTP + 0.05
    p = br.plan
    # A is gone after bar 0, B silent before its intro, the beat's kick silent after the 1
    i0 = int((p.t_bar0 + 0.02) * SR)
    assert np.abs(br.parts["a"][i0:]).max() == 0.0
    assert np.abs(br.parts["b"][:int(p.t_b_in * SR)]).max() == 0.0
    assert np.abs(br.voices["kick"][int((p.t_land + 0.005) * SR):]).max() == 0.0
    assert br.scratch is not None and br.scratch.stroke_speeds


def _judge(br, a, b, vocal_from_1=0.0):
    p, tm = br.plan, br.plan.tmap
    g = br.gains["master"]
    parts = {k: v * g for k, v in br.parts.items()}
    voices = {k: v * g for k, v in br.voices.items()}
    refs = dict(a=BB.place(a, p.a_offset, p.n) * br.gains["a"] * g, b=BB.place(b, p.b_offset, p.n) * br.gains["b"] * g)
    u_land = (p.layin_bars + p.bridge_bars) * BB.BPB
    ctx = BJ.Context(a_bpm=p.a_bpm, b_bpm=p.b_bpm, t_layin=float(tm.time_of(0)), t_bar0=p.t_bar0,
                     t_ride_end=float(tm.time_of(p.ride_start_beat + p.ride_beats)), t_b_in=p.t_b_in, t_land=p.t_land,
                     planned=sorted({(round(h.attack, 5), h.voice, round(h.t, 5)) for h in br.hits if h.t <= p.t_land + 0.01}),
                     grid16=list(tm.time_of(np.arange(0, u_land + 0.01, 0.25))),
                     beat_times=list(tm.time_of(np.arange(0, u_land + 1))), b_vocal_onset=p.t_land + vocal_from_1,
                     playback_ratio=br.report["playback_ratio"], stroke_speeds=br.scratch.stroke_speeds)
    return BJ.judge(br.audio.astype(np.float64), parts, voices, refs, ctx), parts, voices, refs, ctx


def _rule(res, rid):
    return next(r for r in res["rules"] if r["id"] == rid)


def test_judge_measures_the_ride_and_the_beat(bridge):
    br, a, b = bridge
    res, *_ = _judge(br, a, b)
    for rid in ("BR1", "BR2", "BR7", "BR9", "BR10"):
        assert _rule(res, rid)["status"] == "pass", (rid, _rule(res, rid)["measured"])
    m = _rule(res, "BR1")["measured"]
    assert m["peak_bpm_s"] == pytest.approx(br.plan.ride["peak"], abs=0.6)
    assert _rule(res, "L1")["status"] == "not_checked"


def test_judge_fails_a_missing_hit(bridge):
    br, a, b = bridge
    res, parts, voices, refs, ctx = _judge(br, a, b)
    v = {k: x.copy() for k, x in voices.items()}
    t, voice = next((r[0], r[1]) for r in ctx.planned if r[1] == "kick" and r[0] > br.plan.t_bar0 + 1)
    i = int(t * SR)
    v["kick"][i - 200:i + int(0.1 * SR)] = 0.0
    res2 = BJ.judge(br.audio.astype(np.float64), parts, v, refs, ctx)
    assert _rule(res2, "BR2")["status"] == "fail" and res2["verdict"] == "FAIL"


def test_judge_fails_a_resampled_layer_and_a_far_vocal(bridge):
    br, a, b = bridge
    res, parts, voices, refs, ctx = _judge(br, a, b, vocal_from_1=2.0)
    assert _rule(res, "BR4")["status"] == "fail"
    ctx.playback_ratio = dict(ctx.playback_ratio, B=1.15)
    res2 = BJ.judge(br.audio.astype(np.float64), parts, voices, refs, ctx)
    assert _rule(res2, "BR10")["status"] == "fail"


def test_rate_curve_sees_a_too_fast_ride():
    t = np.cumsum(np.full(40, 0.5))
    bpm = np.where(t < 8, 100.0, np.where(t < 10, 100 + (t - 8) * 15.0, 130.0))     # 15 BPM/s for 2 s
    assert np.nanmax(np.abs(BJ.rate_curve(t, bpm))) > BJ.RATE_PEAK_MAX


# ---------------------------------------------------------------- v2 (DJAI-295/297): no loudness hole, no empty bridge
def test_ride_slices_loop_and_hold():
    rows = BB.ride_slices(6, 10, masked=False, loop_beats=8)
    assert [r[2] for r in rows] == [0, 1, 2, 3, 4, 5, 6, 7, 0, 1]          # the 2-bar loop carries on
    m = BB.ride_slices(4, 12, masked=True, loop_beats=8, held=2)
    assert [r[2] for r in m[:4]] == [0, 1, 2, 3] and all(r[2] == 2 for r in m[4:])
    assert len(m) == 4 + 4 + 8                                               # held beats, then the rolled last bar
    assert all(r[1] - r[0] == 0.5 for r in m[-8:])


def test_place_slices_retriggers_without_resampling_and_crossfades_to_unity():
    p = _plan(129.0, 97.94)
    t = np.arange(int(8.0 * SR)) / SR
    src = np.stack([np.sin(2 * np.pi * 330 * t)] * 2, axis=1)
    beat_s = 60.0 / 129.0
    rows = [(float(j), float(j + 1), float(j)) for j in range(4)]
    y = BB.place_slices(src, 0.0, 1.0, beat_s, rows, p.ride_start_beat, p.tmap, p.n)
    t1 = float(p.tmap.time_of(p.ride_start_beat + 1))
    i = int(round(t1 * SR)) + 1500
    k = int(round((1.0 + beat_s - t1) * SR))        # the slice of source beat 1 plays the source itself
    assert np.allclose(y[i:i + 500, 0], src[i + k:i + k + 500, 0], atol=1e-9)
    # on the very first slice's start (source and clip aligned) the crossfade pair sums to one
    ones = BB.place_slices(np.ones((len(src), 2)), 0.0, 1.0, beat_s, [(0.0, 1.0, 0.0), (1.0, 2.0, 1.0)],
                           p.ride_start_beat, p.tmap, p.n)
    t0 = float(p.tmap.time_of(p.ride_start_beat))
    a, b = int((t0 + 0.05) * SR), int((float(p.tmap.time_of(p.ride_start_beat + 2)) - 0.05) * SR)
    assert np.allclose(ones[a:b, 0], 1.0, atol=1e-9)


def test_equal_power_handover():
    gi, go = BB.in_gain(SR, 0.2, 0.8), BB.out_gain(SR, 0.2, 0.8)
    assert np.allclose(gi ** 2 + go ** 2, 1.0)
    assert gi[0] == 0 and go[0] == 1 and gi[-1] == pytest.approx(1) and go[-1] == pytest.approx(0, abs=1e-12)


def test_bass_root_and_pulse_octave():
    t = np.arange(4 * SR) / SR
    x = np.sin(2 * np.pi * 87.31 * t) + 0.3 * np.sin(2 * np.pi * 174.6 * t)      # F2
    pc, info = BB.bass_root(x)
    assert pc == 5 and info["name"] == "F"
    for k in range(12):
        assert 55.0 <= BB.pulse_freq(k) < 110.0


def test_bass_pulse_sits_between_the_kicks():
    p = _plan()
    y, notes = BB.bass_pulse(p.tmap, p.layin_bars, range(0, 2), [(0, 9)], p.n)
    assert len(notes) == 2 * len(BB.BASS_STEPS)
    for st in (0, 8):                                        # nothing sounds on the kick steps
        t = float(p.tmap.time_of(p.layin_bars * BB.BPB + st / 4.0))
        assert np.abs(y[int(t * SR):int((t + 0.01) * SR)]).max() < 1e-6


def test_band_split_sums_back():
    x = np.random.default_rng(2).standard_normal((SR, 2))
    bands = BB.band_split(x)
    assert set(bands) == {"sub", "bass", "low-mid", "mid", "presence", "air"}
    assert np.allclose(sum(bands.values()), x, atol=1e-9)


def test_balance_to_matches_the_target_shape():
    rng = np.random.default_rng(4)
    noise = rng.standard_normal((4 * SR, 2)) * 0.05
    bands = BB.band_split(noise)
    low, high = bands["sub"] + bands["bass"] + bands["low-mid"], bands["mid"] + bands["presence"] + bands["air"]
    target = BB.group_profile(low + 0.1 * high)                      # highs 20 dB under the lows
    gains, info = BB.balance_to(target, dict(low=low, high=high))
    assert info["fitted"] and gains["high"] - gains["low"] == pytest.approx(-20.0, abs=2.5)


def test_level_bed_reaches_the_target_and_holds_the_anchor():
    rng = np.random.default_rng(5)
    fixed = rng.standard_normal((12 * SR, 2)) * 0.02
    own = rng.standard_normal((12 * SR, 2)) * 0.02
    nodes = list(np.arange(2.0, 10.01, 0.5))
    curve, rows = BB.level_bed(fixed, own, nodes, -20.0, window_s=1.0, anchor_first=True)
    assert rows[0]["gain_db"] == 0.0 and curve[0] == pytest.approx(1.0)
    assert all(abs(r["lufs"] - (-20.0)) < 0.3 for r in rows[2:])


def test_lift_dips_lifts_only_sustained_dips():
    rng = np.random.default_rng(6)
    fixed = np.zeros((10 * SR, 2))
    own = rng.standard_normal((10 * SR, 2)) * 0.05
    own[int(4 * SR):int(5 * SR)] *= 0.1                    # a 1 s dip, 20 dB down
    own[int(7 * SR):int(7.05 * SR)] *= 0.1                 # a 50 ms trough
    curve, info = BB.lift_dips(fixed, own, -26.0, 1.0, 9.0)
    assert curve.min() >= 1.0 - 1e-12                        # never cuts
    assert curve[int(4.5 * SR)] > 1.5 and curve[int(7.02 * SR)] == pytest.approx(1.0, abs=0.05)
    assert info["max_lift_db"] <= BB.DIP_LIFT_MAX_DB + 1e-9


def test_gate_lead_keeps_the_hums_and_drops_the_lead():
    t = np.arange(6 * SR) / SR
    v = 0.02 * np.sin(2 * np.pi * 300 * t)
    v[2 * SR:4 * SR] = 0.5 * np.sin(2 * np.pi * 300 * t[2 * SR:4 * SR])          # the lead line
    y = BB.gate_lead(np.stack([v, v], axis=1))
    assert np.abs(y[int(3 * SR):int(3.2 * SR)]).max() < 1e-3
    assert np.abs(y[int(0.5 * SR):int(0.7 * SR)]).max() > 0.015


def test_pad_loop_start_takes_the_fullest_phrase():
    bar_s = 2.0
    x = np.zeros((int(9 * bar_s * SR), 2))
    rng = np.random.default_rng(7)
    x[int(4 * bar_s * SR):int(8 * bar_s * SR)] = rng.standard_normal((int(4 * bar_s * SR), 2)) * 0.1
    x[:int(4 * bar_s * SR)] = rng.standard_normal((int(4 * bar_s * SR), 2)) * 0.1
    x[int(1 * bar_s * SR):int(2 * bar_s * SR)] = 0.0                              # bar 1 of the first phrase is a rest
    start, info = BB.pad_loop_start(x, bar_s, 8)
    assert start == 4 and len(info["candidates"]) == 2


@pytest.fixture(scope="module")
def v1_and_v2():
    a_bpm, b_bpm = 100.0, 115.0
    a = _song(a_bpm, 80.0, 1)
    b = _song(b_bpm, 60.0, 2)
    p = BB.plan_bridge(a_bpm, 60.0, b_bpm, 30.0)
    last = a[int(59.4 * SR):int(60.2 * SR)]
    drums = np.zeros_like(a)
    v1 = BB.render_bridge(a, last, _kit("A"), b, _kit("B"), p, None, a_drums=(0.0, drums))
    v2 = BB.render_bridge(a, last, _kit("A"), b, _kit("B"), p, None, a_drums=(0.0, drums), a_cont=(0.0, a),
                          b_pad=(0.0, b), roots=(9, 4))
    return v1, v2, a, b


def test_v2_keeps_the_level_where_v1_dropped(v1_and_v2):
    from djai.lean.ears import spectrum as SP
    v1, v2, a, b = v1_and_v2
    out = {}
    for name, br in (("v1", v1), ("v2", v2)):
        an = SP.analyse(br.audio.astype(np.float64))
        t0 = br.report["takeover"]["from_s"]
        sp3 = next(f for f in SP.rules(an, t0, br.plan.t_land) if f.rule == "SP3")
        out[name] = sp3.measured["short_min_lu"]
    assert out["v1"] < -2.0                       # the hole the owner heard, on synthetic songs too
    assert out["v2"] > -1.0 and out["v2"] > out["v1"] + 1.5


def test_v2_report_and_key_lock(v1_and_v2):
    _, v2, _, _ = v1_and_v2
    r = v2.report
    assert r["version"] == "v2" and set(r["playback_ratio"].values()) == {1.0}
    assert {"a_ride", "pad", "bass"} <= set(v2.parts)
    assert np.abs(v2.parts["a_ride"]).max() > 0 and np.abs(v2.parts["bass"]).max() > 0
    assert r["b_intro"]["db"] == -BB.B_INTRO_DB_V2 and r["level"]["scratch_room_lu"] == BB.SCRATCH_ROOM_LU
    # the bed's lows stay mono
    assert np.allclose(v2.parts["bass"][:, 0], v2.parts["bass"][:, 1])
    # A before the take-over is untouched by the leveller
    i = int((r["takeover"]["from_s"] - 0.5) * SR)
    ref = BB.place(_song(100.0, 80.0, 1), v2.plan.a_offset, v2.plan.n)[:i] * v2.gains["a"]
    assert np.allclose(v2.parts["a"][:i], ref, atol=1e-9)


def test_planned_moves_name_the_sweep_and_a_pickup(v1_and_v2):
    _, v2, _, _ = v1_and_v2
    pm = BB.planned_moves(v2)
    assert {g for g, _, _ in pm} == {"sub", "bass"}
    assert all(t0 < v2.plan.t_bar0 < t1 for _, t0, t1 in pm[:2])
