"""Scratch v4: the gate's inputs from the engine's analysis (scratch_context), source tuning and the word-hits transition.
Demo and gate work only; scratches stay off in customer mixes."""
from __future__ import annotations

import json

import numpy as np
import pytest

from djai.lean import scratch_context as C
from djai.lean import scratch_demo_v4 as V4
from djai.lean import scratch_transitions as X
from djai.lean import scratch_ttm as S
from djai.lean.ears import scratch_judge as J

SR = 44100


def _tone(f, s, amp=0.3):
    t = np.arange(int(s * SR)) / SR
    return amp * np.sin(2 * np.pi * f * t)


# ---------------------------------------------------------------- vocal activity
def test_vocal_intervals_follow_the_engines_rule_bridge_and_pad():
    v = np.zeros(int(4 * SR))
    v[int(1.0 * SR):int(1.5 * SR)] = _tone(220, 0.5)
    v[int(1.6 * SR):int(2.0 * SR)] = _tone(220, 0.4)          # a 100 ms breath: bridged
    v[int(3.0 * SR):int(3.3 * SR)] = _tone(220, 0.3, amp=0.001)   # bleed: > 15 dB under the singing, under -45 dBFS
    iv = C.vocal_intervals(np.stack([v, v], axis=1))
    assert len(iv) == 1
    a, b = iv[0]
    assert a == pytest.approx(0.9, abs=0.06) and b == pytest.approx(2.1, abs=0.06)


def test_a_silent_stem_has_no_vocal():
    assert C.vocal_intervals(np.zeros((SR, 2))) == []


def test_shift_intervals_maps_song_time_to_clip_time_and_clips():
    iv = [(10.0, 12.0), (20.0, 21.0)]
    assert C.shift_intervals(iv, -9.0, 0.0, 2.5) == [(1.0, 2.5)]
    assert C.shift_intervals(iv, 0.0, 0.0, 100.0, scale=0.5) == [(5.0, 6.0), (10.0, 10.5)]
    assert C.sung_share([(1.0, 2.0)], 0.0, 4.0) == pytest.approx(0.25)
    assert list(C.vocal_curve_16ths([(0.0, 0.1)], 0.0, 0.1, 3)) == pytest.approx([1.0, 0.0, 0.0])


def test_separate_excerpt_runs_the_engines_overlap_add_with_a_stand_in_model():
    def model(chunks):            # (batch, 2, frames) -> (batch, heads=2, 2, frames): drums = 0.25 x, vocals = 0.5 x
        return np.stack([0.25 * chunks, 0.5 * chunks], axis=1)
    x = np.random.default_rng(0).standard_normal((SR, 2)) * 0.1
    st = C.separate_excerpt(x, model=model)
    assert set(st) == {"drums", "vocals", "melody"}
    assert np.allclose(st["vocals"], 0.5 * x, atol=1e-5)
    assert np.allclose(st["drums"] + st["vocals"] + st["melody"], x, atol=1e-6)


def test_cached_stems_reuse_the_cache(tmp_path):
    calls = []

    def model(chunks):
        calls.append(1)
        return np.stack([0 * chunks, chunks], axis=1)
    x = np.random.default_rng(1).standard_normal((SR // 2, 2)) * 0.1
    a = C.cached_stems(x, tmp_path / "c.npz", model=model)
    n = len(calls)
    b = C.cached_stems(x, tmp_path / "c.npz", model=model)
    assert len(calls) == n and np.allclose(a["vocals"], b["vocals"])


# ---------------------------------------------------------------- key
def test_key_scale_of_an_a_minor_chord_progression():
    y = sum(_tone(f, 4.0, 0.1) for f in (220.0, 261.63, 329.63)) + sum(_tone(f, 4.0, 0.05) for f in (293.66, 349.23, 440.0))
    k = C.key_scale(np.stack([y, y], axis=1))
    assert k["pitch_classes"] is not None and len(k["pitch_classes"]) == 7
    assert {9, 0, 4} <= set(k["pitch_classes"])          # A, C, E are in the scale found
    assert "not a probability" in k["method"] or "heuristic" in k["method"]


# ---------------------------------------------------------------- sources
def test_declared_from_manifest_reads_the_licence_key(tmp_path):
    m = dict(collection="Citizen DJ test", clips=[dict(name="hey", file="x.wav", licence="loc-free-reuse", url=None,
                                                       sha256="ab")])
    p = tmp_path / "MANIFEST-citizen-dj.json"
    p.write_text(json.dumps(m))
    d = C.declared_from_manifest(p, "hey")
    assert d.kind == "licensed_recording" and d.licence == "loc-free-reuse" and "Citizen DJ test" in d.label
    with pytest.raises(KeyError):
        C.declared_from_manifest(p, "nope")


def test_tune_shift_lands_on_the_nearest_scale_note():
    c_major = [0, 2, 4, 5, 7, 9, 11]
    assert V4.tune_shift(440.0, c_major) == 0.0                      # A4 is in C major
    st = V4.tune_shift(466.16, c_major)                              # A#4: one semitone from A or B
    assert abs(abs(st) - 1.0) < 0.01
    assert V4.tune_shift(450.0, c_major) == pytest.approx(12 * np.log2(440 / 450), abs=0.01)


def test_speed_shift_moves_pitch_and_length_together():
    x = _tone(200.0, 1.0)
    y = V4.speed_shift(x, 12.0)
    assert len(y) == pytest.approx(len(x) / 2, rel=0.01)
    f = np.fft.rfftfreq(len(y), 1 / SR)[np.argmax(np.abs(np.fft.rfft(y)))]
    assert f == pytest.approx(400.0, rel=0.02)


# ---------------------------------------------------------------- word hits and the clip context
def _songs(bpm=98.0, bars=8):
    t16 = 60.0 / bpm / 4
    n = int((bars * 16 * t16 + 2) * SR)
    y = np.zeros(n)
    kick = np.sin(2 * np.pi * 55 * np.arange(int(0.12 * SR)) / SR) * np.exp(-np.arange(int(0.12 * SR)) / (0.04 * SR))
    for k in range(bars * 16):
        if k % 4 == 0:
            i = int(round(k * t16 * SR))
            y[i:i + len(kick)] += 0.5 * kick
    y += 0.02 * np.sin(2 * np.pi * 2000 * np.arange(n) / SR)
    st = np.stack([y, y], axis=1)
    return X.Song(st, bpm, 0.0, "A"), X.Song(st.copy(), bpm, 0.0, "B")


def _word():
    w = _tone(300.0, 0.4, 0.5) * np.exp(-np.arange(int(0.4 * SR)) / (0.15 * SR))
    return S.Source(S.trim_to_transient(w), "test word", synthetic=True)


def test_word_hits_end_before_b_and_stay_under_the_music():
    a, b = _songs()
    tr = X.word_hits(a, 5, b, _word())
    assert tr.report["golden_ok"] and tr.report["gap_ms_measured"] >= 59.0
    assert [h["step"] for h in tr.report["hits"]] == [12, 13, 14]
    assert tr.report["band_target_db"] == X.BAND_VS_MUSIC_DB
    assert len(D_new_clicks(tr)) == 0


def D_new_clicks(tr):
    from djai.lean import scratch_demo as D
    return D.new_clicks(tr.audio, D._music_parts(tr))


def test_clip_context_puts_vocals_in_clip_time_and_names_every_strict_input():
    a, b = _songs()
    tr = X.word_hits(a, 5, b, _word())
    a_iv = [(a.bar_start(5) + 0.1, a.bar_start(5) + 0.3)]        # sung in A's final bar, before the cut
    b_iv = [(1.0, 2.0)]                                            # B sings from 1 s after its beat 1
    src = J.Source(kind="licensed_recording", label="w", licence="loc-free-reuse")
    ctx, info = V4.clip_context(tr, a, 5, b, a_iv, b_iv, [0, 2, 4, 5, 7, 9, 11], src, "word hits")
    a0 = a.bar_start(6) - tr.tb
    assert ctx.vocal[0] == pytest.approx((a_iv[0][0] - a0, a_iv[0][1] - a0), abs=1e-3)
    assert ctx.vocal[1] == pytest.approx((tr.tb + 1.0, tr.tb + 2.0), abs=1e-3)
    assert ctx.history == [] and ctx.key_b_pitch_classes and ctx.source.licence == "loc-free-reuse"
    assert info["sung_share_under_scratch"] == 0.0
    layer, dry = V4.layers(tr)
    assert np.allclose(layer, dry)                                  # no sends on word hits
    res = J.judge(tr.audio, layer, ctx, scratch_dry=dry, strict=True)
    missing = [r for r in ("R1", "R3", "R7", "R8", "R9", "R11", "R17") if r in res["not_checked"]]
    assert missing == []


def test_pick_bar_prefers_a_vocal_free_phrase_end():
    a, _ = _songs(bars=40)
    sung = [(a.bar_start(6), a.bar_start(8))]                       # A sings over bars 6-7
    p = V4.pick_bar(a, sung, [7, 15, 23], bars=2)
    assert p["chosen"] == 15
    assert p["table"][0]["sung_share"] == 0.0


# ---------------------------------------------------------------- grid phase, tuning by chroma, level fit, on-grid chirps
def _clicks_song(bpm=98.0, bars=24, early_ms=24.0):
    """Hits on every 8th, ``early_ms`` before the grid line at downbeat 0.5 s (a beat tracker's late grid)."""
    t16 = 60.0 / bpm / 4
    n = int((0.5 + bars * 16 * t16 + 1) * SR)
    y = np.zeros(n)
    hit = np.random.default_rng(0).standard_normal(int(0.02 * SR)) * np.exp(-np.arange(int(0.02 * SR)) / (0.004 * SR))
    for k in range(0, bars * 16, 2):
        i = int(round((0.5 + k * t16 - early_ms / 1000) * SR))
        y[i:i + len(hit)] += 0.5 * hit
    st = np.stack([y, y], axis=1)
    return X.Song(st, bpm, 0.5, "clicks")


def test_phase_aligned_moves_a_late_grid_onto_the_hits():
    s = _clicks_song()
    ph = V4.onset_phase_ms(s.audio, s.bpm, s.downbeat)
    assert ph["median_ms"] == pytest.approx(-24.0, abs=4.0)
    s2, info = V4.phase_aligned(s)
    assert info["applied"] and abs(info["after"]["median_ms"]) < 4.0
    assert s2.downbeat == pytest.approx(0.5 - 0.024, abs=0.004)


def test_snap_downbeat_takes_the_nearest_attack_not_the_loudest():
    s = _clicks_song(early_ms=0.0)
    y = s.audio.copy()
    i = int(round((0.5 + 0.03) * SR))                     # a louder hit 30 ms after the beat (a roll)
    y[i:i + int(0.02 * SR)] += 2.0 * np.random.default_rng(1).standard_normal((int(0.02 * SR), 2)) * 0.3
    s2, info = V4.snap_downbeat(X.Song(y, s.bpm, s.downbeat, "b"))
    assert abs(s2.downbeat - 0.5) < 0.006


def test_best_tuning_puts_a_tone_on_the_scale():
    x = _tone(277.18, 1.0)                                # C#4: not in C major
    st, info = V4.best_tuning(x, 277.18, [0, 2, 4, 5, 7, 9, 11])
    assert abs(st) <= 2.05 and abs(st - round(st)) < 0.01      # chroma leaks, so the nearest note is not always the best fit
    assert info["in_key_share"] > V4.key_fit(x, [0, 2, 4, 5, 7, 9, 11]) + 0.2


def test_fit_level_lowers_the_scratch_until_the_judges_r10_has_its_margin():
    a, b = _songs()
    word = S.Source(S.trim_to_transient(_tone(1500.0, 0.3, 0.5)), "loud test word", synthetic=True)
    src = J.Source(kind="licensed_recording", label="w", licence="CC0")
    tr, ctx, info, steps = V4.fit_level(lambda t: X.word_hits(a, 5, b, word, target_db=t, k_cap_db=40.0), a, 5, b, [], [],
                                        [0, 2, 4, 5, 7, 9, 11], src, "word hits", target_db=30.0)
    assert steps[0]["r10_db"] > 0 > steps[-1]["r10_db"]
    assert steps[-1]["r10_db"] == pytest.approx(-V4.LEVEL_MARGIN_DB, abs=0.3)


def test_on_grid_chirp_opens_both_sounds_on_16ths():
    p = S.chirp(4, 98.0, on_grid=True)
    clicks = [f for f in p.fader if f.state == "click"]
    assert [f.step for f in clicks] == [1.0, 3.0] and all(f.align != "centre" for f in clicks)
    S.validate(p, 98.0, 200.0)


def test_stutter_gain_and_trim():
    a, b = _songs()
    t0 = X.stutter_intro(a, 5, b)
    t1 = X.stutter_intro(a, 5, b, trim=True, gain_db=-6.0)
    r0 = np.sqrt(np.mean(t0.parts["scratch"] ** 2))
    r1 = np.sqrt(np.mean(t1.parts["scratch"] ** 2))
    assert r1 < r0 * 0.6 and t1.report["golden_ok"]
