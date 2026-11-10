"""The reusable kick-scratch layer and the blend under it (DJAI-283..286). Demo and gate work only."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import scratch_kick as K
from djai.lean import scratch_layer as L
from djai.lean import scratch_transitions as X
from djai.lean import scratch_ttm as S
from djai.lean.ears import scratch_judge as J

SR = 44100
BPM = 98.0
BEAT = 60.0 / BPM


def _kick(n=int(0.19 * SR), f=50.0):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (f * t + 2 * f * 0.01 * (1 - np.exp(-t / 0.01)))) * np.exp(-t / 0.06)


def _hat(seed):
    n = int(0.03 * SR)
    return np.random.default_rng(seed).standard_normal(n) * np.exp(-np.arange(n) / (0.005 * SR))


def _song(bars=10, seed=0):
    n = int((0.5 + bars * 4 * BEAT + 2) * SR)
    y = np.zeros(n)
    t = np.arange(n) / SR
    y += 0.03 * np.sin(2 * np.pi * 330 * t) + 0.02 * np.sin(2 * np.pi * 1200 * t)      # a pad
    y += 0.01 * np.random.default_rng(seed + 99).standard_normal(n)   # an air bed: real songs are never HF-silent (R14)
    for k in range(bars * 4 + 4):
        i = int((0.5 + k * BEAT) * SR)
        if i + int(0.19 * SR) < n:
            y[i:i + int(0.19 * SR)] += 0.4 * _kick()
        for e in (0, 1):
            j = i + int(e * BEAT / 2 * SR)
            if j + int(0.03 * SR) < n:
                y[j:j + int(0.03 * SR)] += 0.05 * _hat(seed + k * 2 + e)
    return X.Song(np.stack([y, y], axis=1), BPM, 0.5, "song")


def test_the_arc_builds_and_every_stroke_differs():
    p = L.arc_plan(2, seed=3)
    steps = [x["step"] for x in p]
    assert steps[:4] == [0, 4, 8, 12]                                    # relaxed quarters first
    assert [x["kind"] for x in p[-3:]] == ["zig_push", "zig_pull", "zig_push"]   # a 16th zig-zag last
    first, last = np.mean([x["peak"] for x in p[:4]]), np.mean([x["peak"] for x in p[-3:]])
    assert last > first * 1.2                                            # faster into B
    babies = [x for x in p if x["kind"] == "baby"]
    assert all(x["back"] >= 1.1 * x["push"] for x in babies[:4])         # the hand pulls back slower
    assert all(p[i]["peak"] != p[i + 1]["peak"] or p[i]["push"] != p[i + 1]["push"] for i in range(len(p) - 1))
    assert p == L.arc_plan(2, seed=3) and p != L.arc_plan(2, seed=4)    # seeded


def test_the_arc_never_squeals():
    p = L.arc_plan(2, seed=0, max_peak=2.0)
    assert max(x["peak"] for x in p) <= 2.0


def test_the_layer_is_silent_before_b_mono_in_the_lows_and_its_sends_stop_at_the_1():
    n, tb = int(8 * SR), 6.0
    lay = L.kick_scratch_layer(n, tb, BPM, S.Source(S.trim_to_transient(_kick()), "k", synthetic=True), seed=2)
    i_gap = int((tb - 0.06) * SR)
    assert np.abs(lay.dry[i_gap:]).max() < 1e-6                          # golden rule
    assert np.abs(lay.sends[int(tb * SR):]).max() < 1e-9                  # space stops at B's 1
    assert np.allclose(lay.dry[:, 0], lay.dry[:, 1])                       # mono (no Haas)
    peaks = [s["peak"] for s in lay.stroke_speeds]
    assert min(peaks) >= J.STROKE_PEAK_MIN and np.std(peaks) / np.mean(peaks) >= J.HUMAN_CV
    assert all(abs((s["t"] - (tb - 2 * 4 * BEAT)) / (BEAT / 4) - round((s["t"] - (tb - 2 * 4 * BEAT)) / (BEAT / 4)))
               * BEAT / 4 < 0.03 for s in lay.stroke_speeds[:1])


def test_the_blend_swaps_the_lows_and_the_judge_passes_its_kick_rules():
    a, b = _song(seed=0), _song(seed=50)
    src = K.kick_source(_kick(), "B kick")
    tr = L.blend_scratch(a, 7, b, 2, src, gain_db=0.0, seed=1)
    tb = tr.tb
    lo = lambda x: J.band_frames_db(x, 30, 150)                         # noqa: E731
    b_before = lo(tr.parts["b"][int((tb - 2.0) * SR):int((tb - 0.1) * SR)])
    b_after = lo(tr.parts["b"][int((tb + 0.05) * SR):int((tb + 1.0) * SR)])
    assert np.percentile(b_after, 90) > np.percentile(b_before, 90) + 30  # B's lows come in on the 1
    assert np.abs(tr.parts["a"][int((tb + 0.01) * SR):]).max() < 1e-6     # A is out at the 1
    g = 10 ** (tr.report["master_gain_db"] / 20)
    layer, dry = (tr.parts["scratch"] + tr.parts["scratch_reverb"]) * g, tr.parts["scratch"] * g
    ctx = J.Context(bpm_a=BPM, bpm_b=BPM, downbeat_a=tb - a.bar(), tb=tb, vocal=[], history=[],
                    key_b_pitch_classes=list(range(12)), source=J.Source(kind="song_stem", label="B kick", song="B"),
                    technique="kick_arc", sends={"reverb": True, "throw": True}, percussive=True, drop=True,
                    stroke_speeds=tr.report["stroke_speeds"])
    res = J.judge(tr.audio, layer, ctx, scratch_dry=dry, a_heard=tr.parts["a"] * g)
    for rid in ("R7", "R14", "R28", "R30", "R31", "R33", "R34"):
        assert next(r for r in res["rules"] if r["id"] == rid)["status"] == "pass", (rid, next(
            r for r in res["rules"] if r["id"] == rid)["measured"])


def test_the_blend_needs_matched_tempos():
    a, b = _song(), _song()
    with pytest.raises(ValueError):
        L.blend_scratch(a, 7, X.Song(b.audio, BPM + 3, 0.5, "B"), 2, K.kick_source(_kick(), "k"))


# ---------------------------------------------------------------- v7: the short climax and the tuned kick (DJAI-287)
def test_pc_hz_puts_every_pitch_class_in_the_kick_octave():
    for pc in range(12):
        f = L.pc_hz(pc)
        assert L.KICK_BAND_HZ[0] <= f < L.KICK_BAND_HZ[1]
        assert round(69 + 12 * np.log2(f / 440.0)) % 12 == pc


def test_the_synth_kick_lands_on_its_note_and_reads_on_small_speakers():
    k = L.synth_kick(L.pc_hz(4))                      # E1
    f0 = L.tail_f0(k)
    assert abs(1200 * np.log2(f0 / L.pc_hz(4))) < 10
    assert 0.15 <= len(k) / SR <= 0.25 and np.abs(k).max() <= 0.9 + 1e-9
    spec = np.abs(np.fft.rfft(k)) ** 2
    f = np.fft.rfftfreq(len(k), 1 / SR)
    assert spec[(f > 150) & (f < 1000)].sum() / spec.sum() > 0.01   # saturation harmonics over 150 Hz


def test_kick_target_uses_the_bass_note_when_the_key_margin_is_low():
    t = np.arange(4 * SR) / SR
    bass = 0.5 * np.sin(2 * np.pi * L.pc_hz(7) * 2 * t)  # G2
    audio = np.stack([bass, bass], axis=1)
    sure = L.kick_target(dict(key="E minor", tonic="E", confidence=0.12), audio, 0.0, 4.0)
    assert sure["pc"] == 4 and sure["targets_pc"] == [4, 11]
    unsure = L.kick_target(dict(key="E major", tonic="E", confidence=0.03), audio, 0.0, 4.0)
    assert unsure["pc"] == 7 and "bass note" in unsure["method"]


def test_the_climax_is_short_and_doubles_its_density():
    p = L.climax_plan(3, seed=2)
    assert p[0]["kind"] == "baby" and all(x["kind"].startswith("zig") for x in p[1:])
    pushes = [x for x in p if x["kind"] == "zig_push"]
    assert [x["step"] for x in pushes] == [4, 6, 8, 10]
    assert all(x["push"] < 2.0 - x["push"] + 0.15 for x in pushes)        # pulls a little slower
    lay = L.kick_scratch_layer(int(9 * SR), 6.0, BPM, S.Source(L.synth_kick(L.pc_hz(4)), "k", True), beats=3, seed=2,
                               sends_until_beats=2.0)
    assert 6.0 - lay.span[0] <= J.SCRATCH_MAX_S
    assert np.abs(lay.sends[int((6.0 + 2 * BEAT) * SR):]).max() < 1e-9      # the echo rings 2 beats into B, then stops
    assert np.abs(lay.sends[int(6.05 * SR):int(6.3 * SR)]).max() > 0         # ... but does ring past the 1


def test_the_climax_blend_passes_r35_and_r36():
    a, b = _song(seed=0), _song(seed=50)
    k = L.synth_kick(L.pc_hz(4))
    tr = L.blend_scratch(a, 7, b, 2, S.Source(k, "tuned kick", True), gain_db=0.0, seed=1, beats=3,
                         sends_until_beats=2.0, a_carve_hz=350.0)
    g = 10 ** (tr.report["master_gain_db"] / 20)
    layer, dry = (tr.parts["scratch"] + tr.parts["scratch_reverb"]) * g, tr.parts["scratch"] * g
    ctx = J.Context(bpm_a=BPM, bpm_b=BPM, downbeat_a=tr.tb - a.bar(), tb=tr.tb, vocal=[], history=[],
                    key_b_pitch_classes=list(range(12)), source=J.Source(kind="synth_drum", label="k", licence="owned",
                                                                          synthetic=True),
                    technique="kick_climax", sends={"reverb": True, "throw": True}, percussive=True, drop=True,
                    drop_bars=1, stroke_speeds=tr.report["stroke_speeds"], source_f0_hz=L.tail_f0(k), tone_targets_pc=[4, 11])
    res = J.judge(tr.audio, layer, ctx, scratch_dry=dry, a_heard=tr.parts["a"] * g)
    for rid in ("R11", "R35", "R36", "R33", "R34", "R31"):
        rr = next(r for r in res["rules"] if r["id"] == rid)
        assert rr["status"] == "pass", (rid, rr["measured"])
