"""INTROS-V2 PR-3: the melody tease (source choice, filters, tail, arrangement, fallbacks, root note, QA, control).

Engineering tests on synthetic songs (``intro_fixtures`` with ``melody=``): they show the engine builds, gates and falls
back as specified, not that any tease sounds good. Nothing here was measured on real songs or listened to (DJAI-352)."""
import json

import numpy as np
import pytest
from scipy.signal import welch

from djai.lean import SAMPLE_RATE, audio_io, cli, intro_anchor, intro_qa, intro_render, intro_tease as T
from djai.lean.intro_fixtures import MELODIES, intro_case

RATE = SAMPLE_RATE
KEY_A = {"tonic": "A", "mode": "minor", "confidence": 0.1}       # the fixture's bass sits on A (55 Hz) on beat 1
KEY_C = {"tonic": "C", "mode": "minor", "confidence": 0.1}       # a key no bass note of the fixture is on


def stems_of(case):
    L = case.layers
    return {"drums": L["drums"], "vocals": L["vocal"], "bass": L["bass"], "other": L["melody"] if "melody" in L else L["pad"]}


def plan_of(case, family="house"):
    return intro_anchor.plan_anchor(case.audio, case.layers["drums"], case.layers["vocal"], case.rate, case.downbeats,
                                    family=family, margin=0.5, beats=case.beats)


_cache: dict = {}


def edit_of(melody, *, family="house", tease="tease", key=None, sections=None):
    """The edit of the house fixture with a melody layer, rendered once per argument set."""
    k = (melody, family, tease, None if key is None else key["tonic"], None if sections is None else len(sections))
    if k not in _cache:
        c = intro_case("house", 0, melody=melody)
        plan = plan_of(c, family)
        r = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="club", family=family, seed=1, tease=tease,
                                     key=key, sections=sections)
        _cache[k] = (c, plan, r)
    return _cache[k]


def grid_of(case, plan):
    from djai.lean import intro_loop
    return intro_loop.downbeat_grid(case.layers["drums"], case.rate, plan["b0_s"], plan["bar_s"], plan["n_bars"])[0]


def rows_of(melody):
    c = intro_case("house", 0, melody=melody)
    return c, T.bar_stats(stems_of(c)["other"], c.layers["vocal"], RATE, grid_of(c, plan_of(c)))


# --- fixtures and the measurements that choose a window ----------------------------------------------------------

def test_the_default_fixtures_are_unchanged_and_each_melody_adds_one_layer():
    base = intro_case("house", 0)
    assert "melody" not in base.layers and base.truth.get("melody") is None
    for m in MELODIES:
        c = intro_case("house", 0, melody=m)
        assert c.layers["melody"].shape == c.layers["drums"].shape and c.truth["melody"]["kind"] == m   # riff_open is a longer song
        assert np.abs(c.layers["melody"]).max() > 0 and np.allclose(c.audio, sum(c.layers.values()), atol=1e-6)
    assert np.array_equal(intro_case("house", 0, melody="stabs").audio, intro_case("house", 0, melody="stabs").audio)
    with pytest.raises(ValueError):
        intro_case("house", 0, melody="choir")


def test_a_stab_is_stab_like_and_vocal_free_a_pad_is_pad_like_and_the_thresholds_have_margin():
    c, rows = rows_of("stabs")
    for b in range(1, 5):
        r = rows[b]
        assert r["eligible"] and r["stab_like"] and not r["pad_like"]
        assert r["crest_db"] >= T.CREST_STAB_DB + 5 and r["gap_share"] >= T.GAP_STAB + 0.3      # margin on the fixture
    assert rows[5]["stab_like"] and not rows[5]["eligible"]          # bar 6's vocal starts inside bar 5's 200 ms overhang
    assert not rows[0]["eligible"] and not rows[7]["eligible"]                                  # silent / under the vocal
    c, rows = rows_of("pad")
    assert all(r["pad_like"] and not r["stab_like"] for r in rows[:6])
    assert max(r["crest_db"] for r in rows) <= T.PAD_CREST_DB and max(r["flat_db"] for r in rows) < T.PAD_FLAT_DB


def test_vocal_overlap_makes_no_window_eligible():
    c, rows = rows_of("vocal_overlap")
    assert not any(r["eligible"] for r in rows)
    assert all(r["vocal_db"] > T.VOCAL_MAX_DB for r in rows[6:11] if r["level_db"] > T.LEVEL_MIN_DB)


def test_high_band_flatness_reads_noise_as_artefacts_and_a_pluck_as_clean():
    c = intro_case("house", 0, melody="artefact")
    p = plan_of(c)
    g = grid_of(c, p)
    a, e = int(g[1] * RATE), int(g[2] * RATE)
    art = T.hf_flatness(c.layers["melody"][a:e, 0], RATE)
    assert art["artefacts"] and art["flatness"] > 0.5 and art["share_db"] > T.HF_SHARE_MIN_DB
    s = intro_case("house", 0, melody="stabs")
    clean = T.hf_flatness(s.layers["melody"][a:e, 0], RATE)
    assert not clean["artefacts"] and clean["share_db"] < T.HF_SHARE_MIN_DB                       # nothing up there to read


def test_the_chorus_level_comes_from_the_records_chorus_1_else_from_the_p90_of_the_bars():
    c, rows = rows_of("stabs")
    o = c.layers["melody"]
    sec = {"chorus1_s": rows[1]["start_s"], "verse_s": 0.0}
    a = T.chorus_level_db(o, RATE, rows, sec)
    assert a["source"] == "chorus_1_from_record" and a["section"][0] == sec["chorus1_s"]
    b = T.chorus_level_db(o, RATE, rows, None)
    assert b["source"] == "p90_active_bars" and abs(a["db"] - b["db"]) < 1.5                  # every stab bar is alike here
    assert T.chorus_level_db(o, RATE, rows, {"chorus1_s": 1e6})["source"] == "p90_active_bars"   # past the end: own rule


def test_the_turnaround_bar_before_chorus_1_is_the_fallback_when_no_bar_is_stab_like():
    c, rows = rows_of("stabs")
    sec = {"chorus1_s": rows[4]["start_s"], "verse_s": 0.0}
    assert T.turnaround_bar(rows, sec) == 3 and T.turnaround_bar(rows, None) is None
    soft = [dict(r, stab_like=False, score=None, crest_db=11.0, pad_like=False) for r in rows]   # sustained, not a pad
    got = T.choose_source(soft, sec, "house", 0, c.layers["melody"], RATE)
    assert got["status"] == "ok" and got["bar"] == 3 and got["how"] == "turnaround_before_chorus_1"
    no_sec = T.choose_source(soft, None, "house", 0, c.layers["melody"], RATE)
    assert no_sec["status"] == "fallback" and no_sec["reason"] == "dense_pads"
    padded = [dict(r, pad_like=True) if r["bar"] == 3 else r for r in soft]
    assert T.choose_source(padded, sec, "house", 0, c.layers["melody"], RATE)["reason"] == "dense_pads"


def test_the_pluck_families_prefer_the_bars_just_before_chorus_1_and_house_ignores_it():
    c, rows = rows_of("stabs")
    sec = {"chorus1_s": rows[4]["end_s"], "verse_s": 0.0}
    inside = [r for r in rows if r["stab_like"] and r["eligible"] and r["end_s"] <= sec["chorus1_s"]]
    assert T.choose_source(rows, sec, "pop", 0, c.layers["melody"], RATE)["bar"] == max(inside, key=lambda r: r["score"])["bar"]
    far = {"chorus1_s": rows[11]["end_s"], "verse_s": 0.0}                     # the pre-chorus window holds no stab: any
    assert T.choose_source(rows, far, "pop", 0, c.layers["melody"], RATE)["status"] == "ok"


# --- sound: filters, tail, delay -------------------------------------------------------------------------------

def _gain_db(hz, lpf):
    """Gain of ``process`` at ``hz`` for a stationary sine, measured away from the edges."""
    t = np.arange(2 * RATE) / RATE
    x = np.repeat(np.sin(2 * np.pi * hz * t)[:, None], 2, axis=1).astype(np.float32)
    y = T.process(x, RATE, lpf)[RATE // 2:-RATE // 2]
    return float(20 * np.log10(np.sqrt(np.mean(y ** 2)) / np.sqrt(np.mean(x[RATE // 2:-RATE // 2] ** 2))))


def test_filters_hpf_24db_bell_minus_2_5_core_untouched_and_lpf_12db():
    ref = _gain_db(1000.0, 16000.0)
    assert abs(ref) < 0.5
    assert _gain_db(100.0, 16000.0) - ref < -22 and _gain_db(50.0, 16000.0) - _gain_db(100.0, 16000.0) < -20   # 24 dB/oct
    bell = _gain_db(350.0, 16000.0) - ref
    assert -4.0 < bell < -2.0                                      # the bell's -2.5 dB plus the HPF's small share
    for hz in (800.0, 1500.0, 2500.0, 3500.0):                      # the 800 Hz-3.5 kHz core with the sweep fully open
        assert abs(_gain_db(hz, 16000.0) - ref) < 0.6
    open_, octave = _gain_db(1500.0, 1500.0), _gain_db(3000.0, 1500.0)
    assert -4.0 < open_ - ref < -2.0 and -17.0 < octave - ref < -12.0   # -3 dB at the corner, about -12 dB an octave up


def test_the_overhang_fades_out_exponentially_and_never_ends_in_a_hard_cut():
    t = np.arange(4 * RATE) / RATE
    ring = np.repeat((0.5 * np.sin(2 * np.pi * 440 * t))[:, None], 2, axis=1).astype(np.float32)   # sustains past the bar
    start, end = 0.5, 2.5
    x = T.cut_with_tail(ring, RATE, start, end)
    n_body, n_ov = int(round((end - start + T.LEAD_S) * RATE)), int(T.OVERHANG_S * RATE)
    assert abs(len(x) - (n_body + n_ov)) <= 2
    env = np.abs(x[n_body:, 0])
    for lo, hi in ((0.0, 0.05), (0.05, 0.1), (0.1, 0.15), (0.15, 0.19)):                          # monotone in 50 ms steps
        a, b = int(lo * RATE), int(hi * RATE)
        assert env[a:b].max() > env[b:b + int(0.04 * RATE)].max()
    assert env[:int(0.01 * RATE)].max() > 0.4                       # the ring is still there at the bar line ...
    assert abs(x[-1, 0]) < 1e-3 and np.abs(x[-int(0.01 * RATE):]).max() < 0.5 * 10 ** (-36 / 20)   # ... -40 dB at the end
    assert np.abs(x[n_body - 100:n_body, 0]).max() > 0.4             # the body runs straight into the overhang


def test_an_overhang_with_the_next_hit_in_it_is_cut_before_that_hit():
    c = intro_case("house", 0, melody="stabs")
    g = grid_of(c, plan_of(c))
    x = T.cut_with_tail(c.layers["melody"], RATE, g[1], g[2])        # bar 2 starts a stab exactly at the boundary
    n_body = int(round((g[2] - g[1] + T.LEAD_S) * RATE))
    assert len(x) <= n_body + int(0.01 * RATE) and np.abs(x[n_body:]).max() < 0.1 * np.abs(x[:n_body]).max()


def test_the_delay_is_tempo_synced_ping_pong_20_percent_wet_30_percent_feedback():
    imp = np.zeros((RATE, 2), np.float32)
    imp[100] = 1.0
    d = 0.25
    y = T.delay_stereo(imp, RATE, d)
    n = int(d * RATE)
    assert y[100, 0] == 1.0 and y[100, 1] == 1.0
    for k in (1, 2, 3):
        tap = y[100 + k * n]
        ch = k % 2
        assert tap[ch] == pytest.approx(0.2 * 0.3 ** (k - 1) * 1.0, rel=1e-4) and tap[1 - ch] == 0.0 if k > 0 else True
    assert len(y) == RATE + T.DELAY_TAPS * n


# --- arrangement and genre rules ------------------------------------------------------------------------------

def test_arrangement_default_8_and_16_bars_match_the_owners_table():
    a = T.arrangement(8, None)
    assert a["rule"] == "default" and a["hits"] == [(4, 1500.0, -6.0), (5, 1500.0, -6.0), (6, 3500.0, -4.0),
                                                    (7, 6000.0, -2.0)] and not a["delay_dotted"]      # DJAI-394
    b = T.arrangement(16, "dnb")
    assert [h[0] for h in b["hits"]] == list(range(8, 16))
    assert {h[1:] for h in b["hits"][:4]} == {(1800.0, -6.0)} and {h[1:] for h in b["hits"][4:]} == {(6000.0, -3.0)}
    with pytest.raises(ValueError):
        T.arrangement(12, None)


def test_arrangement_genre_rules_use_the_existing_family_keys():
    for fam in ("house", "techno"):
        a = T.arrangement(8, fam)
        assert a["rule"] == "house_techno" and a["hits"] == [(4, 1500.0, -6.0), (6, 3500.0, -4.0)] and a["delay_dotted"]
        assert [h[0] for h in T.arrangement(16, fam)["hits"]] == [8, 10, 12, 14]
    for fam in ("hip_hop", "trap", "rnb"):
        a = T.arrangement(8, fam)
        assert a["rule"] == "loop_hiphop" and a["motif_bars"] == 2 and not a["delay_dotted"]
        assert [(h[0], h[1], h[2]) for h in a["hits"]] == [(b, 1500.0, -5.0) for b in range(4, 8)]
    for fam in ("pop", "reggaeton", "afrobeats"):
        a = T.arrangement(8, fam)
        assert a["rule"] == "pluck_pop" and a["hits"] == [(4, 1500.0, -6.0), (5, 1500.0, -6.0), (6, 3500.0, -4.0)]
    assert T.arrangement(8, "rock")["rule"] == "default" and T.arrangement(8, "no_such")["rule"] == "default"


def _layer_hit_bars(layer, geometry, n):
    bar = geometry["period"] / 4
    return [b for b in range(n) if np.abs(layer[geometry["pre"] + int(b * bar):geometry["pre"] + int((b + 1) * bar) - int(0.3 * RATE)]).max() > 1e-6]


def _build_layer(family, melody="stabs", key=None):
    c = intro_case("house", 0, melody=melody)
    plan = plan_of(c, family)
    from djai.lean import intro_loop
    grid = grid_of(c, plan)
    period = int(round(plan["bar_s"] * 4 * RATE))
    n = plan["intro"]["bars"]
    geo = {"pre": int(0.01 * RATE), "period": period, "entry": int(0.01 * RATE) + (n // 4) * period, "beat": period // 16}
    tz = T.plan_tease(stems_of(c), RATE, grid, plan, geo, family=family, key=key)
    if "layer" in tz:
        tz["layer"] = tz["layer"] + tz["last"]                   # the whole tease (the last bar's hit is kept apart)
    return plan, geo, tz, intro_loop


@pytest.mark.parametrize("family,bars", [("house", [8, 10, 12, 14]), ("hip_hop", None), (None, None)])
def test_the_layer_has_the_motif_on_exactly_the_arranged_bars_and_nothing_else(family, bars):
    plan, geo, tz, _ = _build_layer(family)
    assert tz["status"] == "used" and tz["mode"] == "melody"
    n = plan["intro"]["bars"]
    got = _layer_hit_bars(tz["layer"], geo, n)
    if family == "hip_hop":                       # hip-hop is an 8-bar family: the filtered loop fills bars 5-8 only
        assert n == 8 and got == [4, 5, 6, 7]
    elif family == "house":
        assert n == 16 and set(bars) <= set(got) and not any(b < 8 for b in got)
    else:
        assert n == 8 and got == [4, 5, 6, 7]
    assert not np.any(tz["layer"][geo["entry"]:]) and len(tz["layer"]) == geo["entry"]


def test_drums_only_before_the_first_hit_and_the_song_is_untouched_after_the_entry():
    c, plan, r = edit_of("stabs")
    d = edit_of("stabs", tease="drums")[2]
    assert r["tease"]["status"] == "used" and d["tease"]["status"] == "drums"
    entry = int(round(r["edit"].entry_s * RATE))
    assert np.array_equal(r["audio"][entry:], d["audio"][entry:]) and np.array_equal(r["audio"][entry:], r["edit"].source_body)
    bar = (entry - int(0.01 * RATE)) / plan["intro"]["bars"]
    first = r["tease"]["arrangement"]["hits"][0][0]
    nz = np.flatnonzero(np.abs(r["layers"]["tease"]).max(axis=1) > 0)
    assert nz[0] >= int(0.01 * RATE + (first - 0.05) * bar) and nz[-1] < entry          # drums only before the first hit
    zb = np.flatnonzero(np.abs(r["layers"]["bass"]).max(axis=1) > 0)
    assert zb[0] >= int(0.01 * RATE + (plan["intro"]["bars"] - 4 - 0.05) * bar)         # bass only on the last 4 bars
    assert d["attempts"][0]["tease"] is False and "tease" in r["qa"].checks and "tease" not in d["qa"].checks


def test_the_tease_level_per_bar_is_6_6_4_2_db_under_the_chorus_level_of_the_stem():
    plan, geo, tz, _ = _build_layer(None)
    ch = tz["chorus_level"]["db"]
    bar = geo["period"] / 4
    for b, db in zip((4, 5, 6, 7), (-6.0, -6.0, -4.0, -2.0)):
        a = geo["pre"] + int(round(b * bar))
        seg = tz["layer"][a:a + int(bar)]
        lvl = 10 * np.log10(np.mean(seg.astype(np.float64) ** 2) + 1e-12)
        assert abs(lvl - (ch + db)) < 1.5, (b, lvl, ch + db)           # the delay's repeats add a little; stereo split


def test_a_tease_end_to_end_passes_every_gate_and_keeps_the_loudness_band():
    c, plan, r = edit_of("stabs")
    assert r["status"] == "ok" and r["qa"].passed and set(r["qa"].checks) == {"grid", "splice", "loudness", "mud", "dropout", "handover", "tease", "transition", "fx_audible", "no_gap"}
    lm = r["qa"].checks["loudness"].measured
    assert -2.5 <= lm["intro_minus_body_lu"] <= 0.5 and lm["true_peak_dbtp"] <= -0.3
    tm = r["qa"].checks["tease"].measured
    assert tm["low_db"] <= -30.0 and tm["vocal_db"] <= T.VOCAL_MAX_DB
    t = r["tease"]
    assert t["mode"] == "melody" and t["source"]["how"] == "scan" and t["arrangement"]["delay_dotted"]
    assert t["arrangement"]["delay_s"] == pytest.approx(60 / 124 / 2 * 1.5, rel=0.01)           # dotted 1/8 for house


def test_house_delay_is_dotted_and_hip_hop_is_straight_eighth_in_the_report():
    assert edit_of("stabs", family="hip_hop")[2]["tease"]["arrangement"]["delay_s"] == pytest.approx(60 / 124 / 2, rel=0.01)


# --- fallbacks, each with its reason -----------------------------------------------------------------------------

@pytest.mark.parametrize("melody,reason", [("pad", "dense_pads"), ("artefact", "separation_artefacts"),
                                           ("vocal_overlap", "no_vocal_free_window")])
def test_a_melody_that_fails_falls_back_to_drums_with_its_reason_and_the_audio_equals_drums_only(melody, reason):
    c, plan, r = edit_of(melody)
    d = edit_of(melody, tease="drums")[2]
    assert r["status"] == "ok" and r["tease"]["status"] == "drums_fallback" and r["tease"]["reason"] == reason
    assert "tease" not in r["qa"].checks and r["layers"]["tease"] is None and r["layers"]["bass"] is not None   # drums + bass
    assert d["layers"]["bass"] is None and d["tease"]["status"] == "drums"
    assert r["tease"]["melody"]["detail"]                                         # the number behind the reason is in the report


def test_a_track_opening_on_its_riff_falls_back_to_the_drums_intro_with_the_reason_in_the_report():
    c, plan, r = edit_of("riff")
    assert r["status"] == "ok" and r["tease"]["status"] == "drums_fallback" and r["tease"]["reason"] == "redrum_not_built"
    assert "opens on its own riff" in r["tease"]["detail"] and r["qa"].passed
    d = edit_of("riff", tease="drums")[2]
    assert d["status"] == "ok" and d["tease"]["status"] == "drums"                 # PR-2's intro is still available
    assert edit_of("stabs")[2]["status"] == "ok"                                   # a stab from bar 2 on is not a riff on bar 1


# --- the root-note alternative --------------------------------------------------------------------------------

def test_root_note_is_cut_from_the_bass_on_the_tonic_at_beat_1_of_the_last_four_bars_low_passed():
    plan, geo, tz, _ = _build_layer("house", "pad", key=KEY_A)
    assert tz["status"] == "used" and tz["mode"] == "root_note" and tz["low_exempt"]
    assert tz["source"]["how"] == "bass_cut" and tz["source"]["reason_melody_failed"] == "dense_pads"
    assert tz["arrangement"]["bars"] == [12, 13, 14, 15]                           # N = 16: the last four bars
    bar = geo["period"] / 4
    got = _layer_hit_bars(tz["layer"], geo, 16)
    assert got == [12, 13, 14, 15]
    f, p = welch(tz["layer"][:, 0].astype(np.float64), RATE, nperseg=8192)
    assert p[f > 2000].sum() < 1e-4 * p.sum()                                        # low-passed
    first = geo["pre"] + int(round(12 * bar))
    assert np.abs(tz["layer"][first - int(0.05 * RATE):first - int(0.01 * RATE)]).max() < 1e-6      # beat 1, not before


def test_root_note_level_is_10_db_under_the_basss_own_beat_one_level():
    plan, geo, tz, _ = _build_layer("house", "pad", key=KEY_A)
    bar = geo["period"] / 4
    a = geo["pre"] + int(round(12 * bar))
    beat = int(bar / 4)
    lvl = 10 * np.log10(np.mean(tz["layer"][a:a + beat].astype(np.float64) ** 2) + 1e-12)
    assert abs(lvl - tz["source"]["level_db"]) < 1.5


def test_synthesis_only_when_the_bass_cut_fails_and_a_weak_or_missing_key_gives_drums():
    plan, geo, tz, _ = _build_layer("house", "pad", key=KEY_C)
    assert tz["status"] == "used" and tz["source"]["how"] == "synth" and tz["source"]["hz"] == pytest.approx(65.41, abs=0.05)
    weak = _build_layer("house", "pad", key={**KEY_C, "confidence": 0.0})[2]
    assert weak["status"] == "fallback" and weak["reason"] == "dense_pads" and weak["root_note"]["reason"] == "key_unsure"
    none = _build_layer("house", "pad", key=None)[2]
    assert none["status"] == "fallback" and none["root_note"]["reason"] == "no_key"
    lazy = _build_layer("house", "pad", key=lambda: KEY_A)[2]                         # the key code runs only when needed
    assert lazy["mode"] == "root_note"
    calls = []
    _build_layer("house", "stabs", key=lambda: calls.append(1) or KEY_A)
    assert not calls                                                                  # the melody tease worked: no key estimation


def test_root_note_edit_passes_qa_and_the_low_end_limit_is_exempt_only_for_it():
    c, plan, r = edit_of("pad", key=KEY_A)
    assert r["status"] == "ok" and r["tease"]["mode"] == "root_note" and r["qa"].passed
    assert "exempt" in r["qa"].checks["tease"].measured["low_end"]


# --- QA: the tease check and the fall back before any refusal ---------------------------------------------------

def _edit_with(tease, vocal, exempt=False):
    c, plan, r = edit_of("stabs")
    e = r["edit"]
    return intro_qa.Edit(e.audio, e.rate, e.bpm, e.beats, e.entry_s, e.splices_s, e.source, None, e.skip_s,
                         tease=tease, tease_vocal=vocal, tease_low_exempt=exempt)


def test_check_tease_fails_on_low_end_on_vocal_in_the_window_and_when_it_cannot_judge():
    t = np.arange(RATE) / RATE
    ok = np.repeat((0.2 * np.sin(2 * np.pi * 800 * t))[:, None], 2, axis=1).astype(np.float32)
    low = np.repeat((0.2 * np.sin(2 * np.pi * 90 * t))[:, None], 2, axis=1).astype(np.float32)
    quiet, loud = np.zeros((RATE, 2), np.float32), np.full((RATE, 2), 0.1, np.float32)
    assert intro_qa.check_tease(_edit_with(ok, quiet)).passed
    assert not intro_qa.check_tease(_edit_with(low, quiet)).passed                       # energy under 180 Hz
    assert intro_qa.check_tease(_edit_with(low, quiet, exempt=True)).passed             # a bass stab is allowed it
    assert not intro_qa.check_tease(_edit_with(ok, loud, exempt=True)).passed            # vocal in the window, always a fail
    assert not intro_qa.check_tease(_edit_with(ok, None)).passed                        # no vocal slice: fails closed
    assert not intro_qa.check_tease(_edit_with(np.zeros_like(ok), quiet)).passed        # empty layer: fails closed
    assert intro_qa.check_tease(_edit_with(low, quiet)).detail.startswith("tease holds")


def test_a_tease_that_fails_qa_falls_back_to_drums_before_any_refusal(monkeypatch):
    real = T.plan_tease

    def bass_heavy(*a, **k):
        tz = real(*a, **k)
        t = np.arange(len(tz["layer"])) / RATE
        tz["layer"] = tz["layer"] + (0.05 * np.sin(2 * np.pi * 90 * t))[:, None].astype(np.float32)
        return tz

    monkeypatch.setattr(T, "plan_tease", bass_heavy)
    c = intro_case("house", 0, melody="stabs")
    r = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan_of(c), level="hype", family="house", seed=1)
    assert r["status"] == "ok" and r["tease"]["status"] == "drums_fallback"
    assert r["tease"]["reason"].startswith("tease_qa_failed:") and "tease" in r["tease"]["reason"]
    assert "tease" not in r["qa"].checks
    tried = [a["tease"] for a in r["attempts"]]
    assert tried[:3] == [True, True, True] and tried[3:] == [False]                      # hype, club, clean, then the fallback
    assert [a["bass_blend"] for a in r["attempts"]] == [True, True, True, True]          # which keeps the bass layer
    assert all("tease" in a["failed"] for a in r["attempts"][:3])


def test_validate_adds_the_tease_gate_only_when_there_is_a_tease():
    c, plan, r = edit_of("pad")
    assert "tease" not in r["qa"].checks
    assert "tease" in edit_of("stabs")[2]["qa"].checks


# --- the bass blend (DJAI-395): its own layer ---------------------------------------------------------------------

def test_bass_gains_are_50_percent_on_the_last_four_bars_and_40_percent_before_them_only_when_asked():
    assert T.bass_gains(8, False) == [0.0] * 4 + [0.5] * 4
    assert T.bass_gains(8, True) == [0.4] * 4 + [0.5] * 4
    assert T.bass_gains(16, False) == [0.0] * 12 + [0.5] * 4 and T.bass_gains(16, True)[:12] == [0.4] * 12


def test_the_bass_envelope_ramps_in_8_ms_ending_7_5_ms_before_the_downbeat_with_no_step():
    pre, period = 480, 4 * 24000
    g = T.bass_gains(8, False)
    env = T.bass_envelope(pre + 2 * period, pre, period, g, RATE)
    bar = period / 4
    at = pre + int(round(4 * bar))
    end = at - int(round(0.0075 * RATE))
    assert env[end - int(0.008 * RATE) - 2] == 0.0 and env[end] == 0.5 and env[at + 100] == 0.5
    assert np.abs(np.diff(env)).max() < 0.5 / (0.008 * RATE) * 1.6                       # a ramp, not a step
    assert not env[:end - int(0.008 * RATE)].any()


def test_the_bass_layer_is_its_own_array_on_bars_5_to_8_at_half_the_stem_scaled_by_the_loop_gain():
    c, plan, r = edit_of("stabs", family=None)
    n = plan["intro"]["bars"]
    assert n == 8 and r["bass_blend"]["gains_per_bar"] == [0.0] * 4 + [0.5] * 4 and r["bass_blend"]["used"] is True
    L = r["layers"]
    assert set(L) == {"drums", "bass", "tease"} and all(L[k].shape == L["drums"].shape for k in L)
    entry = int(round(r["edit"].entry_s * RATE))
    bar = (entry - int(0.01 * RATE)) // n
    pre = int(0.01 * RATE)
    assert not L["bass"][:pre + 4 * bar - int(0.02 * RATE)].any() and L["bass"][pre + 5 * bar:pre + 6 * bar].any()
    stem_rms = np.sqrt(np.mean(c.layers["bass"][int(plan["b0_s"] * RATE):int((plan["b0_s"] + plan["bar_s"]) * RATE)] ** 2))
    got = np.sqrt(np.mean(L["bass"][pre + 5 * bar:pre + 6 * bar] ** 2))
    want = 0.5 * stem_rms * 10 ** (r["level"]["gain_db"] / 20)
    assert 20 * np.log10(got / want) == pytest.approx(0, abs=1.0)
    assert np.abs(L["drums"][pre + 5 * bar:pre + 6 * bar]).max() > 0                       # drums go on alongside it
    d = edit_of("stabs", family=None, tease="drums")[2]
    assert d["layers"]["bass"] is None and "bass_blend" not in d                           # `drums` is PR-2's intro


def test_a_family_that_wants_bass_gets_40_percent_on_bars_1_to_4_in_the_same_layer():
    r = edit_of("stabs", family="pop")[2]
    assert r["bass_blend"]["gains_per_bar"] == [0.4] * 4 + [0.5] * 4 and r["layers"]["bass"][:int(0.5 * RATE)].any()


# --- the control and the CLI ----------------------------------------------------------------------------------

def test_tease_is_validated_and_the_default_is_tease():
    c = intro_case("house", 0, melody="stabs")
    with pytest.raises(ValueError):
        intro_render.render_edit(c.audio, stems_of(c), c.rate, plan_of(c), tease="melody")
    import inspect
    assert inspect.signature(intro_render.render_edit).parameters["tease"].default == "tease"
    assert inspect.signature(intro_render.build_song).parameters["tease"].default == "tease" and T.TEASES == ("drums", "tease")


def test_pop_gets_the_bass_layer_under_bars_1_to_4_when_the_tease_is_on():
    pop = edit_of("stabs", family="pop")[2]
    assert pop["bass_layer"] is True and pop["tease"]["arrangement"]["rule"] == "pluck_pop"
    assert edit_of("stabs", family="pop", tease="drums")[2]["bass_layer"] is False


def _write(tmp_path, melody):
    c = intro_case("house", 0, melody=melody)
    song = tmp_path / "house.wav"
    audio_io.save_wav(song, c.audio, RATE)
    sd = tmp_path / "stems" / "house"
    sd.mkdir(parents=True)
    for name, layer in (("drums", "drums"), ("vocals", "vocal"), ("bass", "bass"), ("other", "melody")):
        audio_io.save_wav(sd / f"{name}.wav", c.layers[layer], RATE)
    return c, song


def test_cli_tease_flag_default_tease_drums_keeps_pr2s_intro_and_the_analysis_record_supplies_chorus_1(
        tmp_path, monkeypatch, capsys):
    c, song = _write(tmp_path, "stabs")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    g = grid_of(c, plan_of(c))
    rec = tmp_path / "analysis.json"                     # the record format of ``intro_render.sections_from_record``
    rec.write_text(json.dumps({"chorus": {"occurrences": [{"start_bar": 1}]}, "grid": {"bars": [float(x) for x in g]},
                               "first_vocal_bar": 0}))
    base = ["intros", "build", str(song), "--stems", str(tmp_path / "stems"), "--family", "house", "--margin", "0.5"]
    cli.main(base + ["--out", str(tmp_path / "t"), "--analysis", str(rec)])
    out = capsys.readouterr().out
    assert "tease used (melody)" in out
    rep = json.loads((tmp_path / "t" / "house_qa.json").read_text())
    assert rep["status"] == "ok" and rep["tease"]["chorus_level"]["source"] == "chorus_1_from_record"
    assert "tease" in rep["qa"]["checks"] and "layers" not in rep
    cli.main(base + ["--out", str(tmp_path / "d"), "--tease", "drums", "--analysis", str(rec)])
    assert "tease drums" in capsys.readouterr().out
    rep_d = json.loads((tmp_path / "d" / "house_qa.json").read_text())
    assert rep_d["tease"]["status"] == "drums" and "tease" not in rep_d["qa"]["checks"]
    a, b = audio_io.load(tmp_path / "t" / "house_edit.wav"), audio_io.load(tmp_path / "d" / "house_edit.wav")
    assert a.shape == b.shape and not np.array_equal(a, b)
    with pytest.raises(SystemExit):
        cli.main(base + ["--out", str(tmp_path / "x"), "--tease", "melody"])


def test_the_tease_yields_its_last_bar_hit_where_the_picker_chose_the_scratch(monkeypatch):
    from djai.lean import intro_pick, intro_scratch
    c = intro_case("house", 0, melody="stabs")
    plan = plan_of(c, None)                                     # 8 bars: the default table has a hit on the last bar
    plain = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="club", seed=1)
    assert plain["status"] == "ok" and plain["tease"]["status"] == "used"
    bar = (int(round(plain["edit"].entry_s * RATE)) - int(0.01 * RATE)) // 8
    last = slice(int(0.01 * RATE) + 7 * bar, int(0.01 * RATE) + 8 * bar)
    assert np.abs(plain["layers"]["tease"][last]).max() > 0

    real = intro_render._choose

    def choose(mix, stems, rate, plan, sections, att_g, bar_s, base, first_attack, beat, stretched, family=None):
        r = real(mix, stems, rate, plan, sections, att_g, bar_s, base, first_attack, beat, stretched, family)
        r["slice"] = intro_scratch.cut_slice(stems["drums"], rate, int(round(att_g * rate)), int(round(bar_s / 4 * rate)))
        return r

    monkeypatch.setattr(intro_render, "_choose", choose)
    monkeypatch.setattr(intro_pick, "effects_for", lambda lvl, chosen, hook=False: ["scratch"])
    sc = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="club", seed=1)
    first = sc["attempts"][0]
    assert first["tease"] and first["tease_yielded_to_scratch"]
    if first["passed"]:
        t = sc["layers"]["tease"]
        before = np.abs(t[int(0.01 * RATE) + 6 * bar:int(0.01 * RATE) + 7 * bar]).max()
        assert before > 0 and np.abs(t[last]).max() < 0.01 * before      # only the ring of bar 7's hit is left in bar 8


def test_cli_riff_song_builds_the_drums_intro_and_says_why(tmp_path, monkeypatch, capsys):
    c, song = _write(tmp_path, "riff")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    base = ["intros", "build", str(song), "--stems", str(tmp_path / "stems"), "--family", "house", "--margin", "0.5"]
    cli.main(base + ["--out", str(tmp_path / "t")])
    out = capsys.readouterr().out
    assert "edit written" in out and "redrum_not_built" in out and list((tmp_path / "t").glob("*.wav"))   # a fallback, not a refusal
    cli.main(base + ["--out", str(tmp_path / "d"), "--tease", "drums"])
    assert "edit written" in capsys.readouterr().out and list((tmp_path / "d").glob("*.wav"))
