"""Intros v2 PR-1: anchor rules on small inline synthetic signals (no files, no audio committed).

Pass marks follow docs/products/INTROS-V2.md section 4 (T1-T5, T7, 7.5) in miniature: few seeds and short songs,
so they are engineering checks of the rules, not measurements on real songs. The benchmark fixtures of PR-0 are added
here once they are on main."""
from __future__ import annotations

import numpy as np
import pytest
from timing_synth import kick, noise_burst, place

from djai.lean import intro_anchor as A
from djai.lean.analysis.audit import first_audible_s

SR = 22050
BPM = 120.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT


def drum_stem(n_bars, *, start_bar=0, gain=1.0, t0=0.0, jitter_ms=0.0, seed=0, skip_bars=()):
    """Kick on every beat, snare on 2 and 4, from ``start_bar``; hits at ``t0 + beat`` (+ Gaussian jitter)."""
    rng = np.random.default_rng(seed)
    x = np.zeros(int((n_bars * BAR + t0 + 1.0) * SR))
    snare = noise_burst(rate=SR, n_s=0.12, decay_s=0.03, gain=0.5, seed=3, band=(180, 3000))
    for b in range(start_bar, n_bars):
        if b in skip_bars:
            continue
        for q in range(4):
            t = t0 + b * BAR + q * BEAT + rng.normal(0, jitter_ms) * 1e-3
            place(x, gain * kick(rate=SR, n_s=0.25, attack_ms=1.5), t)
            if q in (1, 3):
                place(x, gain * snare, t)
    return x


def vocal_stem(n_samples, spans, gain=0.3, seed=1):
    x = np.zeros(n_samples)
    rng = np.random.default_rng(seed)
    for a, b in spans:
        i, j = int(a * SR), min(n_samples, int(b * SR))
        t = np.arange(j - i) / SR
        x[i:j] = gain * np.sin(2 * np.pi * 440 * t) * (0.6 + 0.4 * rng.random(j - i))
    return x


def tracker(n_bars, t0=0.0):
    """Beat This stand-in: true downbeats quantised to 20 ms (beat_grid.QUANTISATION_MS)."""
    return np.round((t0 + np.arange(n_bars) * BAR) / 0.02) * 0.02


# ----------------------------------------------------------------------------------- rule 1 (T1)
def _hiss_then_groove(hiss_db, zero_s=0.35, hiss_s=1.2):
    n0, n1 = int(zero_s * SR), int(hiss_s * SR)
    rng = np.random.default_rng(2)
    hiss = rng.normal(size=n1)
    hiss *= 10 ** (hiss_db / 20) / hiss.std()
    groove = 0.5 * np.sin(2 * np.pi * 110 * np.arange(SR) / SR)
    return np.concatenate([np.zeros(n0), hiss, groove]), zero_s + hiss_s


@pytest.mark.parametrize("hiss_db", [-90.0, -60.0, -52.0])
def test_quiet_hiss_is_not_audible(hiss_db):
    x, t_groove = _hiss_then_groove(hiss_db)
    t = first_audible_s(x, SR)
    assert t is not None and abs(t - t_groove) <= 0.010


def test_loud_hiss_is_audible_and_digital_silence_is_none():
    x, t_groove = _hiss_then_groove(-45.0)
    t = first_audible_s(x, SR)
    assert t is not None and t < t_groove - 1.0
    assert first_audible_s(np.zeros(SR), SR) is None


def test_first_audible_is_a_sample_not_a_window_start():
    x = np.zeros(SR)
    x[10000:10100] = 0.5
    t = first_audible_s(x, SR)
    assert t == pytest.approx(10000 / SR, abs=1 / SR)


# ----------------------------------------------------------------------------------- rule 2 (T2)
@pytest.mark.parametrize("gap,cls", [(0.0, "clean"), (0.1, "clean"), (0.14, "clean"), (-0.1, "clean"),
                                     (0.16, "clean"), (0.4, "clean"), (0.49, "clean"), (-0.49, "clean"),     # CLEAN_TOL_S 0.500, DJAI-448
                                     (0.51, "pickup"), (BAR / 2, "pickup"),
                                     (BAR / 2 + 0.05, "lead_in"), (3 * BEAT, "lead_in"),
                                     (-0.16, "clean"), (-0.51, "grid_after_audio"), (-0.9, "grid_after_audio")])
def test_start_class(gap, cls):
    assert A.start_class(1.0 - gap, 1.0, BAR) == cls


# ----------------------------------------------------------------------------------- rule 3 (T5)
@pytest.mark.parametrize("sigma_ms,passes", [(0.0, True), (2.0, True), (8.0, False)])
def test_grid_check_on_jittery_drummer(sigma_ms, passes):
    ok = 0
    for seed in range(10):
        x = drum_stem(12, t0=0.5, jitter_ms=sigma_ms, seed=seed)
        att = A.attack_downbeats(x, SR, tracker(9, 0.5))
        res = A.grid_window_check(att[:9])
        ok += res["ok"]
    assert (ok == 10) if passes else (ok == 0)


def test_raw_tracker_times_fail_the_5ms_check_where_attack_times_pass():
    bar = 1.93                                           # not a multiple of the 20 ms tracker frame
    true = 0.513 + np.arange(9) * bar
    raw = np.round(true / 0.02) * 0.02
    assert not A.grid_window_check(raw)["ok"]            # quantisation alone gives std ~ 9 ms
    assert A.grid_window_check(true + np.random.default_rng(0).normal(0, 0.0005, 9))["ok"]


def test_ramp_is_flagged():
    t = np.cumsum(np.full(9, BAR) * np.linspace(1.0, 0.98, 9))
    assert not A.grid_window_check(t)["ok"]


def test_grid_check_refuses_short_windows_and_a_gap_in_a_short_window():
    assert A.grid_window_check([1.0, 3.0])["reason"] == "fewer than 3 downbeats"
    assert not A.grid_window_check([1.0, 3.0, np.nan, 7.0])["ok"]       # 1 of 4 missing: no tolerance on short windows
    assert not A.grid_window_check([np.nan, np.nan, 5.0, np.nan])["ok"]


def _bars(n=9, bar=1.88, t0=0.1, sigma_ms=0.0, seed=0):
    return t0 + np.arange(n) * bar + np.random.default_rng(seed).normal(0, sigma_ms * 1e-3, n)


def test_one_missing_attack_in_nine_passes_two_fail():
    t = _bars(sigma_ms=1.0)
    for i in (0, 3, 8):                                  # a drop-out at the start, middle or end of the window
        w = t.copy()
        w[i] = np.nan
        r = A.grid_window_check(w)
        assert r["ok"] and r["n_valid"] == 8 and r["std_ms"] < 5.0, (i, r)
    w = t.copy()
    w[[2, 5]] = np.nan
    r = A.grid_window_check(w)
    assert not r["ok"] and "2 downbeats without a usable attack" in r["reason"]


def test_gap_does_not_inflate_the_std():
    """The interval across a missing downbeat spans 2 bars; per-bar it is the same as its neighbours."""
    t = _bars(n=123, sigma_ms=1.0, seed=3)
    w = t.copy()
    w[::7] = np.nan
    whole = A.grid_window_check(w, max_missing=len(w))
    ref = A.grid_window_check(t, max_missing=0)
    assert whole["std_ms"] == pytest.approx(ref["std_ms"], abs=1.0) and whole["std_ms"] < 3.0
    assert whole["n_valid"] == len(w) - len(w[::7])
    naive = float(np.std(np.diff(w[~np.isnan(w)]))) * 1000
    assert naive > 500                                   # the old measurement: the 2-bar intervals dominated


def test_real_drift_still_fails_with_a_gap():
    t = np.cumsum(np.full(9, 1.88) * np.linspace(1.0, 0.97, 9))
    t[4] = np.nan
    assert not A.grid_window_check(t)["ok"]


# ----------------------------------------------------------------------------------- rule 4 (T4)
def _bars_db(levels):
    return 20 * np.log10(np.asarray(levels, float) + 1e-9)


def test_groove_threshold_is_amplitude_ratio():
    n = 24
    hits = np.full(n, 4)
    base = np.ones(n)
    for ratio, expect in ((0.3, 8), (0.5, 4)):           # bleed at 0.3 x skipped, at 0.5 x is the first bar
        lv = base.copy()
        lv[:4] = 0.0001
        lv[4:8] = ratio
        g = A.groove_bar(_bars_db(lv), hits, hits)
        assert g["bar"] == expect
    assert 20 * np.log10(A.GROOVE_RATIO) == pytest.approx(-7.96, abs=0.01)


def test_one_loud_impact_in_the_pad_is_not_the_anchor():
    lv = np.ones(20)
    lv[:6] = 0.0001
    lv[2] = 3.0                                          # one bar impact, 3 x median
    hits = np.full(20, 4)
    assert A.groove_bar(_bars_db(lv), hits, hits)["bar"] == 6


def test_bars_without_support_do_not_qualify():
    lv = np.ones(10)
    kick_hits = np.array([0, 0, 1, 1, 2, 2, 2, 2, 2, 2])
    ons = np.array([0, 0, 3, 3, 0, 0, 0, 0, 0, 0])
    assert A.groove_bar(_bars_db(lv), kick_hits, ons)["bar"] == 4
    assert A.groove_bar(_bars_db(np.zeros(6) + 1e-9), np.zeros(6), np.zeros(6))["bar"] is None


# ----------------------------------------------------------------------------------- rule 6 (T7)
@pytest.mark.parametrize("family,bpm,bars", [("hip_hop", 90, 8), ("pop", 100, 8), ("reggaeton", 95, 8),
                                             ("trap", 140, 8), ("house", 124, 16), ("techno", 130, 16),
                                             ("edm", 128, 16), ("dnb", 174, 16), ("dubstep", 140, 16),
                                             ("amapiano", 112, 16), ("house", 70, 8), ("rock", 120, 8)])
def test_intro_length(family, bpm, bars):
    assert A.intro_bars_for(family, 0.5, bpm)["bars"] == bars


def test_length_falls_back_to_8():
    assert A.intro_bars_for("house", 0.1, 124)["bars"] == 8
    assert A.intro_bars_for("house", None, 124)["bars"] == 8
    assert A.intro_bars_for(None, 0.9, 124)["bars"] == 8
    assert A.intro_bars_for("not_a_family", 0.9, 124)["bars"] == 8


def test_every_genre_family_has_a_length_rule():
    import json
    from importlib import resources
    fam = json.loads((resources.files("djai.lean") / "genre_rules.json").read_text())["families"]
    assert set(fam) == set(A.LONG_FAMILIES) | set(A.SHORT_FAMILIES)


# ----------------------------------------------------------------------------------- 7.5
def test_has_dj_intro():
    n = 24
    db = _bars_db(np.ones(n))
    quiet = np.zeros(int(n * BAR / 0.05), bool)
    assert A.has_dj_intro(db, quiet, 0.05, anchor_bar=0, bar_s=BAR)["has_dj_intro"]
    sung = quiet.copy()
    a = int(2 * BAR / 0.05)
    sung[a:a + int(2 * BAR / 0.05)] = True               # vocals from bar 2
    assert not A.has_dj_intro(db, sung, 0.05, anchor_bar=0, bar_s=BAR)["has_dj_intro"]
    thin = np.ones(n)
    thin[3] = 0.2                                        # one bar under half the median
    assert not A.has_dj_intro(_bars_db(thin), quiet, 0.05, anchor_bar=0, bar_s=BAR)["has_dj_intro"]


# ----------------------------------------------------------------------------------- plan_anchor (T2-T4 end to end)
def _song(*, pad_bars=0, pickup_s=0.0, n_bars=40, bleed=0.0, vocal_from_bar=2):
    """pad_bars of beatless pad then the groove; optional pickup before the first groove bar."""
    t0 = pad_bars * BAR + 0.5
    drums = drum_stem(n_bars, t0=t0 - pad_bars * BAR + 0.0, start_bar=pad_bars)
    if bleed:
        drums += bleed * drum_stem(n_bars, t0=t0 - pad_bars * BAR, start_bar=0) * (np.arange(len(drums)) < pad_bars * BAR * SR + 0.5 * SR)
    n = len(drums)
    pad = (0.3 * np.sin(2 * np.pi * 220 * np.arange(n) / SR) * (np.arange(n) < t0 * SR) * (np.arange(n) > 0.2 * SR)
           if pad_bars else np.zeros(n))
    voc = vocal_stem(n, [(t0 + vocal_from_bar * BAR, t0 + (n_bars - 1) * BAR)])
    if pickup_s:
        voc += vocal_stem(n, [(t0 - pickup_s, t0)], seed=7)
    return drums + voc + pad, drums, voc, t0


def test_clean_start_club_edit():
    mix, drums, voc, t0 = _song()
    p = A.plan_anchor(mix, drums, voc, SR, tracker(38, t0), family="house", margin=0.5)
    assert p["status"] == "ok", p
    assert p["start_class"] == "clean" and p["b_groove_bar"] == 0
    assert p["b0_s"] == pytest.approx(t0, abs=0.003)
    assert p["entry_s"] == pytest.approx(t0, abs=0.003) and p["loop"] is True
    assert p["intro"]["bars"] == 16 and p["grid_check"]["first_8_bars"]["ok"]


def test_pickup_keeps_b0_as_the_anchor():
    mix, drums, voc, t0 = _song(pickup_s=0.5 * BAR * 0.5)       # a quarter bar of vocal before bar 1
    p = A.plan_anchor(mix, drums, voc, SR, tracker(38, t0))
    assert p["status"] == "ok", p
    assert p["start_class"] == "pickup"
    assert p["b0_s"] == pytest.approx(t0, abs=0.003)
    a, b = p["pickup_s"]
    assert b == pytest.approx(t0, abs=0.003) and b - a == pytest.approx(0.5, abs=0.1)


def test_skit_is_skipped_in_club_edit_and_kept_in_full_intro():
    pad = 4
    mix, drums, voc, t0 = _song(pad_bars=pad)
    db = tracker(34, t0 - 0.0)
    club = A.plan_anchor(mix, drums, voc, SR, db[:], family="pop", margin=0.5)
    assert club["status"] == "ok", club
    assert club["start_class"] == "lead_in"
    assert club["b_groove_bar"] == 0                     # first downbeat given is already the groove: B0 == B_groove
    assert club["entry_s"] > 0.0
    full = A.plan_anchor(mix, drums, voc, SR, db, full_intro=True)
    assert full["status"] == "ok" and full["loop"] is False and full["mode"] == "full"
    assert full["entry_s"] == pytest.approx(full["first_audible_s"] - A.FILE_START_LEAD_S, abs=1e-6)


def test_groove_after_a_beatless_stretch_with_the_tracker_downbeat_in_the_pad():
    """Tracker puts B0 in the pad (4 bars before the groove): B_groove is the first bar with drums."""
    pad = 4
    mix, drums, voc, t0 = _song(pad_bars=pad)
    db = tracker(38, t0 - pad * BAR)
    p = A.plan_anchor(mix, drums, voc, SR, db, family="pop", margin=0.5)
    assert p["status"] == "ok", p
    assert p["b_groove_bar"] == pad
    assert p["b_groove_s"] == pytest.approx(t0, abs=0.01)
    assert p["entry_s"] == pytest.approx(t0, abs=0.01)


def test_silent_file_and_too_few_downbeats_are_refused():
    z = np.zeros(SR * 5)
    assert A.plan_anchor(z, z, z, SR, [0.5, 2.5, 4.5, 6.5])["reason"] == "silent_file"
    mix, drums, voc, t0 = _song()
    assert A.plan_anchor(mix, drums, voc, SR, [t0, t0 + BAR])["reason"] == "no_downbeats"


def test_drums_only_start_is_a_dj_intro():
    n_bars = 40
    drums = drum_stem(n_bars, t0=0.5)
    voc = vocal_stem(len(drums), [(0.5 + 20 * BAR, 0.5 + 38 * BAR)])
    p = A.plan_anchor(drums + voc, drums, voc, SR, tracker(38, 0.5))
    assert p["status"] == "ok" and "has_dj_intro" in p["flags"]       # owner, 4 Dec: flagged, never skipped


def test_format_plan_and_refusal_line():
    mix, drums, voc, t0 = _song()
    p = A.plan_anchor(mix, drums, voc, SR, tracker(38, t0), family="pop", margin=0.5)
    p["song"] = "x.wav"
    line = A.format_plan(p)
    assert "clean" in line and "N 8" in line and "pass" in line
    assert A.format_plan({"song": "y.wav", "status": "refused", "reason": "no_groove"}) == "y.wav: REFUSED no_groove"
    full = A.plan_anchor(mix, drums, voc, SR, tracker(38, t0), full_intro=True)
    full["song"] = "x.wav"
    assert "no loop" in A.format_plan(full)


def test_cli_parses_intros_plan():
    import djai.lean.cli as cli
    with pytest.raises(SystemExit):          # --stems is required
        cli.main(["intros", "plan", "a.wav"])


def test_late_hits_count_as_drift_not_as_missing_attacks():
    """With 8 ms jitter some hits fall outside the beat placement's +-15 ms; they must show up with their real
    offset (std over 5 ms) and not be dropped into the one-missing-attack tolerance."""
    for seed in range(10):
        x = drum_stem(12, t0=0.5, jitter_ms=8.0, seed=seed)
        r = A.grid_window_check(A.attack_downbeats(x, SR, tracker(9, 0.5))[:9])
        assert r["n_valid"] == 9 and not r["ok"], (seed, r)


def test_plan_retries_a_shifted_window_when_the_first_has_too_few_attacks():
    mix, drums, voc, t0 = _song(n_bars=60)
    kb = drums.copy()
    for b in (1, 2, 3, 4, 5):                            # no hit on 5 of the first 9 downbeats (rest of each bar plays): under 5 valid
        i = int((t0 + b * BAR - 0.02) * SR)
        kb[i:i + int(0.17 * SR)] = 0.0
    p = A.plan_anchor(kb + voc, kb, voc, SR, tracker(58, t0), family="pop", margin=0.5)
    assert p["status"] == "ok", p
    assert p["grid_check"]["window_shift_bars"] in (1, 2, 3) and p["grid_check"]["first_8_bars"]["ok"]


# ----------------------------------------------------------------------------------- robust grid fit
def _grid(n=150, bar=1.88, t0=0.1, sigma_ms=7.0, seed=0):
    return t0 + np.arange(n) * bar + np.random.default_rng(seed).normal(0, sigma_ms * 1e-3, n)


def test_fit_passes_a_steady_grid_with_attack_jitter_and_missing_hits():
    """Song 1 shape: steady tempo, ~7 ms attack jitter, about a fifth of the downbeats without a drum hit."""
    rng = np.random.default_rng(1)
    t = _grid()
    t[rng.random(len(t)) < 0.22] = np.nan
    r = A.grid_fit_check(t, 1.88)
    assert r["ok"], r
    assert r["median_abs_ms"] < 10 and r["bar_fit_ms"] == pytest.approx(1880, abs=1.0)
    w = _grid(9, seed=2)
    w[[2, 6]] = np.nan                                   # two of nine missing: the interval-std rule refused, 7 valid here
    assert A.grid_fit_check(w, 1.88)["ok"]


def test_fit_ignores_spurious_tracker_downbeats():
    t = _grid(30)
    t = np.sort(np.concatenate([t, [t[10] + 0.24, t[20] + 0.9]]))      # extra downbeats 240 ms and half a bar late
    r = A.grid_fit_check(t, 1.88)
    assert r["ok"] and r["n_outliers"] == 2, r


def test_fit_needs_five_valid_downbeats_in_a_window():
    w = _grid(9)
    w[:5] = np.nan
    assert not A.grid_fit_check(w, 1.88)["ok"]           # 4 valid
    w = _grid(9)
    w[:4] = np.nan
    assert A.grid_fit_check(w, 1.88)["ok"]               # 5 valid


def test_fit_rejects_a_two_percent_tempo_drift_over_the_song():
    bar = 1.88 * np.linspace(1.0, 1.02, 150)             # period ramps by 2 % across the song
    t = 0.1 + np.concatenate([[0.0], np.cumsum(bar[:-1])]) + np.random.default_rng(0).normal(0, 0.005, 150)
    r = A.grid_fit_check(t, 1.88)
    assert not r["ok"] and r["reason"] == "live_drift", r


def test_fit_rejects_a_tempo_change():
    bars = np.concatenate([np.full(75, 1.88), np.full(75, 1.88 * 120 / 126)])    # 120 to 126 BPM halfway
    t = 0.1 + np.concatenate([[0.0], np.cumsum(bars[:-1])]) + np.random.default_rng(0).normal(0, 0.005, 150)
    r = A.grid_fit_check(t, 1.88)
    assert not r["ok"], r


def test_plan_passes_a_steady_song_whose_groove_window_has_two_silent_downbeats():
    mix, drums, voc, t0 = _song(n_bars=60)
    kb = drums.copy()
    for b in (1, 4):
        i = int((t0 + b * BAR - 0.02) * SR)
        kb[i:i + int(0.4 * SR)] = 0.0
    p = A.plan_anchor(kb + voc, kb, voc, SR, tracker(58, t0), family="pop", margin=0.5)
    assert p["status"] == "ok" and p["grid_check"]["window_shift_bars"] == 0, p
    assert p["grid_check"]["first_8_bars"]["n_valid"] == 7


def test_whole_song_phase_slips_are_reported_not_drift():
    """Song 1 shape: steady grid, about a quarter of the tracker downbeats in the wrong place (phase slips)."""
    rng = np.random.default_rng(4)
    t = _grid(150, sigma_ms=5.0)
    bad = rng.random(150) < 0.27
    t[bad] += rng.choice([-0.5, 0.45, 0.7], bad.sum())
    r = A.grid_fit_check(t, 1.88)
    assert not r["ok"] and not r["drift"] and r["reason"] == "outliers", r
    assert r["median_abs_ms"] < 10 and r["p90_ms"] < 25


def test_drift_flag_is_set_for_drift_and_tempo_change_not_for_a_steady_grid():
    ramp = 1.88 * np.linspace(1.0, 1.02, 150)
    t1 = 0.1 + np.concatenate([[0.0], np.cumsum(ramp[:-1])]) + np.random.default_rng(0).normal(0, 0.005, 150)
    steps = np.concatenate([np.full(75, 1.88), np.full(75, 1.88 * 120 / 126)])
    t2 = 0.1 + np.concatenate([[0.0], np.cumsum(steps[:-1])]) + np.random.default_rng(0).normal(0, 0.005, 150)
    assert A.grid_fit_check(t1, 1.88)["drift"] and A.grid_fit_check(t2, 1.88)["drift"]
    assert not A.grid_fit_check(_grid(150), 1.88)["drift"]
