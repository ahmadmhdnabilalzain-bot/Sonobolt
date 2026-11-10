"""Kick scratch drop (DJAI-282): kick isolation, the drop patterns, the bass swap and the judge's drop rules.
Demo and gate work only; scratches stay off in customer mixes."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import scratch_demo as D
from djai.lean import scratch_kick as K
from djai.lean import scratch_transitions as X
from djai.lean import scratch_ttm as S
from djai.lean.ears import scratch_judge as J

SR = 44100
BPM = 98.0
BEAT = 60.0 / BPM


def _kick(n=int(0.18 * SR), f=55.0):
    t = np.arange(n) / SR
    phase = 2 * np.pi * (f * t + 2 * f * 0.01 * (1 - np.exp(-t / 0.01)))      # f(t) = f + 2f e^(-t/10 ms): a pitch drop
    return np.sin(phase) * np.exp(-t / 0.05)


def _hat(seed):
    n = int(0.03 * SR)
    return np.random.default_rng(seed).standard_normal(n) * np.exp(-np.arange(n) / (0.005 * SR))


def _drums(seconds=8.0, first_dirty=False, double=False):
    y = np.zeros(int(seconds * SR))
    for k in range(int(seconds / BEAT)):
        i = int((0.5 + k * BEAT) * SR)
        if i + int(0.2 * SR) >= len(y):
            break
        y[i:i + int(0.18 * SR)] += 0.5 * _kick()
        if double:
            j = i + int(0.06 * SR)
            y[j:j + int(0.18 * SR)] += 1.0 * _kick()
        h = 0.25 if (first_dirty and k == 0) else 0.02
        for e in (0, 1):
            j = i + int(e * BEAT / 2 * SR)
            y[j:j + int(0.03 * SR)] += h * _hat(k * 2 + e)
    return np.stack([y, y], axis=1)


def test_a_clean_first_beat_kick_is_used_as_it_is():
    k, rep = K.isolate_first_kick(_drums(), 0.5)
    assert "first-beat hit itself (clean)" in rep["method"]
    assert len(k) == int(K.KICK_LENGTH_S * SR) and rep["result_hf_db"] <= K.MAX_HF_DB
    assert abs(k[0]) < 1e-3 and abs(k[-1]) < 1e-3              # faded in and out


def test_a_dirty_first_beat_is_replaced_by_aligned_hits_of_the_same_kick():
    k, rep = K.isolate_first_kick(_drums(first_dirty=True), 0.5)
    assert rep["method"].startswith("average of")
    assert rep["result_hf_db"] < rep["first_beat_hit"]["hf_db"] - 6


def test_a_double_kick_is_cut_before_its_second_hit():
    k, rep = K.isolate_first_kick(_drums(double=True), 0.5)
    assert "cut" in rep["method"] and len(k) / SR < 0.06
    assert len(J.attacks(k, smooth_ms=J.PERC_SMOOTH_MS)) <= 1


def test_stroke_steps_build_quarters_then_eighths():
    assert K.stroke_steps(2) == [0, 4, 8, 12, 16, 18, 20, 22, 24, 26, 28, 30]
    assert K.stroke_steps(1) == [0, 2, 4, 6, 8, 10, 12, 14]


def test_drop_stabs_play_the_kick_at_its_pitch_on_the_grid():
    p = K.drop_stabs(BPM, 2, 0.19)
    src = S.Source(S.trim_to_transient(_kick()), "kick", synthetic=True)
    r = S.render(S.end_before(p, BPM, 80.0), BPM, src)
    t16 = BEAT / 4
    on = [o for o in r.onsets]
    assert len(on) == 12
    assert max(min(abs(t - s * t16) for s in K.stroke_steps(2)) for t in on) < 0.002
    sounding = np.abs(r.speed[r.gate > 0.5])
    assert sounding.max() <= K.STAB_SPEED * 1.1                    # no squeal: the kick near its own pitch


def test_low_cut_takes_the_lows_out_only_inside_its_window_without_clicks():
    t = np.arange(4 * SR) / SR
    x = 0.3 * np.sin(2 * np.pi * 60 * t) + 0.05 * np.sin(2 * np.pi * 3000 * t)
    y = K.low_cut(np.stack([x, x], axis=1), 1.0, 3.0)
    lo = lambda z: J.band_frames_db(z, 30, 150)                    # noqa: E731
    assert np.median(lo(y[int(1.5 * SR):int(2.5 * SR)])) < np.median(lo(y[:int(0.8 * SR)])) - 40
    assert np.allclose(y[:int(0.9 * SR), 0], x[:int(0.9 * SR)], atol=1e-3)
    assert D.click_spikes(y) == []


def _songs(bars=8):
    n = int((0.5 + bars * 4 * BEAT + 2) * SR)
    y = np.zeros(n)
    for k in range(bars * 4 + 4):
        i = int((0.5 + k * BEAT) * SR)
        if i + int(0.18 * SR) < n:
            y[i:i + int(0.18 * SR)] += 0.4 * _kick()
        for e in (0, 1):
            j = i + int(e * BEAT / 2 * SR)
            if j + int(0.03 * SR) < n:
                y[j:j + int(0.03 * SR)] += 0.05 * _hat(k + e)
    st = np.stack([y, y], axis=1)
    return X.Song(st, BPM, 0.5, "A"), X.Song(st.copy(), BPM, 0.5, "B")


def test_kick_drop_passes_the_judges_drop_rules():
    a, b = _songs()
    k, _ = K.isolate_first_kick(b.audio, b.downbeat)
    tr = K.kick_drop(a, 5, b, K.kick_source(k, "B kick"), gain_db=-6.0)
    assert tr.report["golden_ok"] and tr.report["b_on_grid"]
    g = 10 ** (tr.report["master_gain_db"] / 20)
    layer = tr.parts["scratch"] * g
    ctx = J.Context(bpm_a=BPM, bpm_b=BPM, downbeat_a=tr.tb - a.bar(), tb=tr.tb, vocal=[], history=[],
                    key_b_pitch_classes=list(range(12)), source=J.Source(kind="song_stem", label="B kick", song="B"),
                    technique="drop_stabs", sends={"reverb": False, "throw": False}, percussive=True, drop=True)
    res = J.judge(tr.audio, layer, ctx, scratch_dry=layer, a_heard=tr.parts["a"] * g)
    for rid in ("R28", "R29", "R30", "R31", "R7", "R14"):
        assert next(r for r in res["rules"] if r["id"] == rid)["status"] == "pass", rid
    assert len(D.new_clicks(tr.audio, D._music_parts(tr))) == 0


def test_kick_drop_needs_matched_tempos():
    a, b = _songs()
    with pytest.raises(ValueError):
        K.kick_drop(a, 5, X.Song(b.audio, BPM + 2, 0.5, "B"), S.Source(_kick(), "k", synthetic=True))
