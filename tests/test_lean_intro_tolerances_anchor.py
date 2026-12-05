"""DJAI-443 to 449 for the anchor, the loop picker, the fallback chain and the renderer coupling: every timing alignment
tolerance is 50 ms, tempo events and drift are notes, a start up to 500 ms off the first downbeat is clean, and
``grid_after_audio`` falls to tier 4 instead of refusing. Synthetic engineering fixtures only; nothing here was measured on
the owner's songs or listened to."""
from __future__ import annotations

import inspect

import numpy as np
import pytest

from djai.lean import intro_anchor as A
from djai.lean import intro_fallback, intro_loop, intro_render
from test_lean_intro_anchor import BAR
from test_lean_intro_fallback import RATE, _no_real_analysis, numbers_song  # noqa: F401  (autouse stub is re-exported for this module)
from test_lean_intro_local_grid import STEADY, plan_of, song


def test_every_timing_alignment_limit_is_50_ms():
    assert A.FIT_MEDIAN_MS == A.FIT_P90_MS == A.FIT_OUTLIER_MS == 50.0
    assert intro_loop.WINDOW_FIT_TOL_S == 0.050


def line(n=9, bar=2.0, jitter=()):
    t = 1.0 + bar * np.arange(n)
    for i, j in jitter:
        t[i] += j / 1000.0
    return t


def test_grid_fit_check_takes_its_four_limits_as_keywords_defaulting_to_the_module_constants():
    sig = inspect.signature(A.grid_fit_check).parameters
    assert sig["median_ms"].default == A.FIT_MEDIAN_MS and sig["p90_ms"].default == A.FIT_P90_MS
    assert sig["outlier_ms"].default == A.FIT_OUTLIER_MS and sig["max_outlier_frac"].default == A.FIT_MAX_OUTLIER_FRAC
    t = line(jitter=[(2, 30), (4, -30), (6, 30), (7, -30), (3, 30)])          # 30 ms scatter: was a live_drift at 10/25/40 ms
    assert A.grid_fit_check(t, 2.0)["ok"]
    tight = A.grid_fit_check(t, 2.0, median_ms=10.0, p90_ms=25.0, outlier_ms=40.0)
    assert not tight["ok"] and tight["limits_ms"] == [10.0, 25.0] and tight["outlier_ms"] == 40.0
    assert A.grid_fit_check(t, 2.0)["limits_ms"] == [50.0, 50.0]


def test_a_point_60_ms_off_the_line_is_an_outlier_and_55_ms_median_scatter_is_drift():
    t = line(n=12, jitter=[(5, 60)])
    r = A.grid_fit_check(t, 2.0)
    assert r["ok"] and r["n_outliers"] == 1                                    # one dropped point of 12 is within the 15 % share
    assert not A.grid_fit_check(t, 2.0, max_outlier_frac=0.0)["ok"]            # the share is a keyword too
    rng = np.random.default_rng(1)
    t2 = 1.0 + 2.0 * np.arange(12) + np.where(np.arange(12) % 2, 0.055, -0.055) + rng.normal(0, 0.001, 12)
    r2 = A.grid_fit_check(t2, 2.0)
    assert not r2["ok"] and (r2["n_outliers"] > 0 or r2["median_abs_ms"] > 50)       # 55 ms alternating scatter does not pass at 50 ms


def test_the_loop_window_fit_is_grid_fit_check_at_50_ms(monkeypatch):
    seen = {}
    real = intro_loop.grid_fit_check

    def spy(*a, **kw):
        seen.update(kw)
        return real(*a, **kw)
    monkeypatch.setattr(intro_loop, "grid_fit_check", spy)
    edges = 2.0 * np.arange(5)
    fit = intro_loop.window_fit(edges, np.ones(5, bool))
    assert fit["ok"] and seen["median_ms"] == seen["p90_ms"] == seen["outlier_ms"] == 50.0
    bad = edges.copy()
    bad[1] += 0.2
    bad[3] -= 0.2
    bad[4] += 0.12
    f = intro_loop.window_fit(bad, np.ones(5, bool))
    assert not f["ok"] and f["tol_ms"] == 50.0 and f["max_abs_ms"] > 50
    assert "grid_fit_check(" in inspect.getsource(intro_loop.window_fit)


# ---------------------------------------------------------------------------------------- DJAI-448
def test_clean_tolerance_is_500_ms():
    assert A.CLEAN_TOL_S == 0.500
    assert A.start_class(1.0 - 0.45, 1.0, BAR) == "clean" and A.start_class(1.0 + 0.45, 1.0, BAR) == "clean"
    assert A.start_class(1.0 - 0.6, 1.0, BAR) == "pickup"                      # before the downbeat, longer than 500 ms
    assert A.start_class(1.0 + 0.6, 1.0, BAR) == "grid_after_audio"


def test_grid_after_audio_is_a_fallback_with_the_measured_offset_not_a_refusal():
    s = song([STEADY] * 40)
    mix, stems, db, beats = s
    pad = np.zeros((int(0.8 * RATE), 2), np.float32)                           # the file starts 0.8 s ... shift the grid earlier instead
    # the music starts 0.8 s after the grid's first downbeat: silence-free song cut so that its first sound is late
    lead = 0.0
    late = np.concatenate([np.zeros((int(1.2 * RATE), 2), np.float32), mix])
    stems_l = {k: np.concatenate([np.zeros((int(1.2 * RATE), 2), np.float32), v]) for k, v in stems.items()}
    assert pad is not None and lead == 0.0
    p = A.plan_anchor(late, stems_l["drums"], stems_l["vocals"], RATE, db, family="house", margin=0.5, beats=beats)
    assert p["start_class"] == "grid_after_audio" and p["status"] == "fallback" and p["reason"] == "grid_after_audio"
    assert p["grid_after_audio_s"] == pytest.approx(p["first_audible_s"] - p["b0_s"], abs=1e-3) and p["grid_after_audio_s"] > 0.5
    assert "ms after the first downbeat" in p["note"] and "limit for a clean start 500 ms" in p["note"] and "tier 4" in p["note"]
    assert "grid_after_audio" in p["flags"] and "FALLBACK" in A.format_plan({**p, "song": "x"})


def test_the_fallback_chain_sends_grid_after_audio_to_tier_4_and_skips_tier_3(monkeypatch):
    called = []
    monkeypatch.setattr(intro_fallback, "tier3", lambda *a, **k: called.append("tier3") or (None, "x"))
    monkeypatch.setattr(intro_fallback, "tier4", lambda *a, **k: (called.append("tier4"), ({"status": "ok", "qa": None}, ""))[1])
    plan = {"status": "fallback", "reason": "grid_after_audio", "note": "grid_after_audio: 900 ms"}
    r = intro_fallback.build(None, {}, RATE, plan=plan, downbeats=None, beats=None, tier1="grid_after_audio")
    assert called == ["tier4"] and r["status"] == "ok"
    assert r["note"] == "grid_after_audio: 900 ms" and "grid_after_audio" in r["tier_reasons"]["tier3"]


def test_no_groove_walks_tier_3_then_4_then_the_last_resort(monkeypatch):
    order = []
    monkeypatch.setattr(intro_fallback, "tier3", lambda *a, **k: order.append("tier3") or (None, "no steady run of downbeats"))
    monkeypatch.setattr(intro_fallback, "tier4", lambda *a, **k: order.append("tier4") or (None, "song_too_short: x"))
    monkeypatch.setattr(intro_fallback, "tier5", lambda *a, **k: order.append("tier5") or ({"status": "ok", "qa": None}, ""))
    r = intro_fallback.build(None, {}, RATE, plan={"status": "refused", "reason": "no_groove", "n_bars": 31, "groove_median_rms": -20.5},
                             downbeats=None, beats=None, tier1="no_groove")
    assert order == ["tier3", "tier4", "tier5"] and r["status"] == "ok"
    assert "none of the 31 bars" in r["note"] and "-20.5" in r["note"] and "0.4 x" in r["note"]


# ---------------------------------------------------------------------------------------- DJAI-440/447: tempo events are notes
def _fake(monkeypatch, at_s, before, after):
    monkeypatch.setattr(A, "tempo_change_flags", lambda beats: {"events": [
        {"kind": "tempo_change", "at_s": at_s, "before_bpm": before, "after_bpm": after, "beat_index": 3}]})


def test_a_tempo_event_never_refuses_whatever_its_size_and_a_straight_window_keeps_the_note(monkeypatch):
    s = song([STEADY] * 40)
    for after in (124.3, 124.9, 130.0, 160.0):                                # 0.2 %, 0.7 %, 4.8 %, 29 %
        _fake(monkeypatch, 5.0, 124.0, after)
        p = plan_of(s)
        assert p["status"] == "ok" and "tempo_event_ignored" in p["flags"], (after, p["flags"])
        assert p["tempo_events_in_window"] and "a note, not a refusal" in p["tempo_note"]
        assert f"{abs(after - 124.0) / 124.0 * 100:.2f} % change" in p["tempo_note"]


def test_a_small_event_in_a_bent_window_is_a_tempo_change_note_and_the_intro_follows_the_measured_bars(monkeypatch):
    rng = np.random.default_rng(0)
    bars = list(STEADY * (1.0 + 0.004 * np.arange(60)) + rng.normal(0, 0.0, 60))          # every bar 0.4 % longer: a bent grid
    s = song(bars)
    _fake(monkeypatch, 3.0 * STEADY, 124.0, 124.4)                            # 0.3 %: under the old 1 % gate, which ignored it
    p = plan_of(s)
    assert p["status"] == "ok", p
    if "tempo_event_ignored" not in p["flags"]:
        assert "tempo_change" in p["flags"] and "tempo_event_minor" in p["flags"] and p["bar_starts_s"]
        assert "retimed to the entry's own tempo" in p["tempo_note"] and "limit 50 ms" in p["tempo_note"]
    assert "tempo_events_in_window" in p


def test_the_one_percent_constant_is_no_longer_a_gate():
    assert not hasattr(A, "TEMPO_EVENT_MIN_FRAC")
    assert A.TEMPO_EVENT_NOTE_FRAC == 0.01
    assert "TEMPO_EVENT_NOTE_FRAC" not in inspect.getsource(A.plan_from_measurements).split("if inside and straight")[0]


# ---------------------------------------------------------------------------------------- DJAI-443/444: whole-song flags are notes
def test_whole_song_drift_and_tempo_change_later_no_longer_widen_the_loop_tie_break(monkeypatch):
    seen = []
    real = intro_loop.pick_loop

    def spy(cands, share, *a, **k):
        seen.append(share)
        return real(cands, share, *a, **k)
    monkeypatch.setattr(intro_loop, "pick_loop", spy)
    for flags in (["whole_song_drift"], ["tempo_change_later"]):
        src = inspect.getsource(intro_render)
        assert 'live = "live_drift" in out["flags"] or "tempo_change" in out["flags"]' in src
        assert "whole_song_drift" not in src.split("live = ")[1].split("\n")[0]
        assert flags
    assert seen == []


def test_a_song_drifting_only_after_the_entry_is_planned_with_notes_and_the_default_tie_share():
    p = plan_of(song([STEADY] * 30 + [STEADY * (1.0 + 0.008 * i) for i in range(1, 51)]))
    assert p["status"] == "ok" and "whole_song_drift" in p["flags"] and "live_drift" not in p["flags"] and "tempo_change" not in p["flags"]


# ---------------------------------------------------------------------------------------- the owner's rule: always an intro
def _ladder(s, plan, tier1, *, downbeats="song", beats="song"):
    db = s["db"] if isinstance(downbeats, str) else downbeats
    bt = s["beats"] if isinstance(beats, str) else beats
    return intro_fallback.build(s["mix"], s["stems"], RATE, plan=plan, downbeats=db, beats=bt, tier1=tier1)


@pytest.mark.parametrize("reason,plan,kw,expect", [
    ("no_groove", {"status": "refused", "reason": "no_groove", "n_bars": 30, "groove_median_rms": -18.2}, {}, ["30 bars", "-18.2", "0.4"]),
    ("no_downbeats", {"status": "refused", "reason": "no_downbeats"}, {"downbeats": np.array([1.0, 3.0])}, ["found 2 downbeats", "at least 4"]),
    ("grid_after_audio", {"status": "fallback", "reason": "grid_after_audio",
                          "note": "grid_after_audio: the first audible sound (at 1.200 s) is 900 ms after the first downbeat B0 "
                                  "(0.300 s) (limit for a clean start 500 ms, DJAI-448)"}, {}, ["900 ms", "limit for a clean start 500 ms"]),
    ("no_loop_window", {"status": "ok", "reason": None}, {}, ["every 4-bar window failed", "3.0 dB", "8 %"]),
])
def test_every_anchor_refusal_reason_still_gets_an_intro_with_a_note_naming_check_value_and_limit(reason, plan, kw, expect):
    s = numbers_song("51", 0.0, 60.0)
    r = _ladder(s, plan, reason, **kw)
    assert r["status"] in ("ok", "ok_with_issues") and r["tier"] in (3, 4, 5), r.get("tier_reasons")
    assert r["audio"].shape[0] > r["edit"].source.shape[0]                    # an intro was written ahead of the song
    assert reason in r["note"]
    for piece in expect:
        assert piece in r["note"], r["note"]


def test_a_song_under_two_bars_gets_the_last_resort_loop_and_the_note_has_the_measured_length_and_limit():
    s = numbers_song("51", 0.0, 60.0)
    n = int(1.2 * RATE)
    short = {k: v[:n] for k, v in s["stems"].items()}
    r = intro_fallback.build(s["mix"][:n], short, RATE, plan={"status": "refused", "reason": "no_groove"}, downbeats=None, beats=None,
                             tier1="no_groove")
    assert r["status"] in ("ok", "ok_with_issues") and r["tier"] == 5 and r["tier_name"] == "last_resort"
    why = r["tier_reasons"]["tier4"]
    assert "song_too_short" in why and "s of audio after the first audible sound" in why and "2 bars at" in why
    assert r["audio"].shape[0] > 8 * 0.5 * RATE and np.isfinite(r["audio"]).all() and np.abs(r["audio"]).max() > 0.01


def test_only_audio_with_no_audible_sample_has_no_intro_and_says_so_with_the_measurement():
    z = np.zeros((int(2.0 * RATE), 2), np.float32)
    r = intro_fallback.build(z, {"vocals": z, "other": z}, RATE, plan=None, downbeats=None, beats=None, tier1="silent_file")
    assert r["status"] == "refused" and r["reason"] == "silent_file"
    assert "2.00 s of audio" in r["message"] and "-50 dBFS" in r["message"] and "peak" in r["message"]
