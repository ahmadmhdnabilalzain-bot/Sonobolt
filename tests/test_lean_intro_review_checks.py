"""Numbers the review picture exposes (DJAI-428/429/430) and the effect lane's timeline: synthetic signals only.

Engineering tests: each check reports what was put into a constructed signal; none says the number matches a listener's ear.
"""

from types import SimpleNamespace

import numpy as np

from djai.lean import intro_render, intro_review

R = 22050
BPM = 120.0
BEAT, BAR = 60.0 / BPM, 240.0 / BPM


def kick(rate=R, f0=60.0, n=0.12):
    t = np.arange(int(n * rate)) / rate
    return np.sin(2 * np.pi * f0 * t) * np.exp(-t * 30)


def track(bars=8, offset_s=0.0, gain=None, tail_bars=0):
    n = int((bars + tail_bars) * BAR * R)
    x = np.zeros(n)
    k = kick()
    for i in range(int((bars + tail_bars) * 4)):
        a = int((i * BEAT + offset_s) * R)
        g = 1.0 if gain is None else gain(i)
        x[a : a + len(k)] += g * k[: max(0, n - a)] if a < n else 0
    return np.stack([x, x], 1).astype(np.float32)


def test_kick_marks_report_a_constant_offset_and_no_drift():
    x = track(8, offset_s=0.024)
    beats = np.arange(32) * BEAT
    m = intro_review.kick_marks(x, R, beats, 31 * BEAT)
    d = intro_review.kick_drift(m)
    assert abs(d["median_ms"] - 24) < 6
    assert abs(d["slope_ms_per_s"]) < 0.5


def test_kick_drift_slope():
    marks = [{"beat_s": i * 0.5, "offset_ms": 2.0 * i} for i in range(20)]
    d = intro_review.kick_drift(marks)
    assert abs(d["slope_ms_per_s"] - 4.0) < 1e-6 and abs(d["span_ms"] - 38.0) < 1e-6


def test_intro_checks_length_and_gradual_bass():
    ramp = track(8, gain=lambda i: min(1.0, i / 24 + 0.02))
    beats = np.arange(32) * BEAT
    c = intro_review.intro_checks(ramp, R, beats, 8 * BAR, BAR)
    assert c["bars"] == 8 and c["beats"] == 32 and c["whole_8_or_16"]
    assert not c["bass_block"]
    flat = intro_review.intro_checks(track(8), R, beats, 8 * BAR, BAR)
    assert flat["bass_block"]
    odd = intro_review.intro_checks(track(8), R, np.arange(30) * BEAT, 7.5 * BAR, BAR)
    assert not odd["whole_8_or_16"]


def test_intro_checks_dead_air():
    x = track(8)
    x = np.concatenate([np.zeros((int(0.5 * R), 2), np.float32), x])
    c = intro_review.intro_checks(x, R, np.arange(32) * BEAT + 0.5, 8 * BAR + 0.5, BAR)
    assert 0.45 < c["dead_air_s"] < 0.6
    assert (
        intro_review.intro_checks(track(8), R, np.arange(32) * BEAT, 8 * BAR, BAR)[
            "dead_air_s"
        ]
        < 0.05
    )


def test_click_count_finds_a_jump_not_a_smooth_seam():
    t = np.arange(4 * R) / R
    smooth = np.sin(2 * np.pi * 100 * t)
    assert not intro_review.click_count(smooth, R, 2.0)["click"]
    jump = smooth.copy()
    jump[2 * R :] += 0.8
    assert intro_review.click_count(jump, R, 2.0)["click"]


def test_seam_checks_dc_floor_and_double_downbeat():
    x = track(8).astype(np.float64)
    x[:, 0] += 0.05
    beats = np.arange(32) * BEAT
    s = intro_review.seam_checks(x, R, [], 8 * BAR, beats, BAR)
    assert s["dc_db"][0] > s["dc_db"][1] + 20
    assert (
        s["noise_floor_db"] < -80 or s["noise_floor_db"] > -40
    )  # silent gaps; the DC channel average is not the floor
    assert s["first_kick"] is not None and s["first_kick"]["rise_ms"] >= 0
    assert not s["double_downbeat"]["double"]
    y = track(8).astype(np.float64)
    a = int(8 * BAR * R) - 3 * len(kick())
    y[a : a + len(kick())] += kick()[:, None]
    z = intro_review.seam_checks(
        np.concatenate([y, y[: int(BAR * R)]]), R, [], 8 * BAR, beats, BAR
    )
    assert z["double_downbeat"]["attacks"] >= 1


def test_mix_checks_flags_antiphase_low_band_and_identical_bars():
    x = track(8, tail_bars=4)
    x[:, 1] = -x[:, 0]
    beats = np.arange(32) * BEAT
    m = intro_review.mix_checks(x, R, 8 * BAR, BAR, beats)
    assert m["low_lr"]["flag"] and m["low_lr"]["corr"] < 0
    assert m["last_bars"]["identical"]  # a flat loop: the last bars equal bar 1
    ok = intro_review.mix_checks(track(8, tail_bars=4), R, 8 * BAR, BAR, beats)
    assert not ok["low_lr"]["flag"]
    assert ok["level"]["false_drop"]  # the "main part" is the same loop: within 3 dB


def test_mix_checks_real_drop_and_thinning():
    x = track(8, gain=lambda i: 0.05 if i < 32 else 1.0, tail_bars=4)
    m = intro_review.mix_checks(x, R, 8 * BAR, BAR, np.arange(32) * BEAT)
    assert m["level"]["ramp_db"] > 10 and not m["level"]["false_drop"]
    thin = track(8, gain=lambda i: 1.0 if i < 4 else 0.3, tail_bars=4)
    assert intro_review.mix_checks(thin, R, 8 * BAR, BAR, np.arange(32) * BEAT)[
        "last_bars"
    ]["thinner"]


def test_fx_timeline_for_the_effect_lane():
    e = SimpleNamespace(effects=["hp_sweep", "suck_back"], entry_s=16.0, bpm=BPM)
    tl = intro_render.fx_timeline(e)
    by = {t["name"]: t for t in tl}
    assert (
        by["hp_sweep"]["start_s"] == 16.0 - 2 * BAR
        and by["suck_back"]["start_s"] == 16.0 - BAR
    )
    assert by["last-beat mute"]["start_s"] == 16.0 - BEAT and all(
        t["approx"] for t in tl
    )
    assert (
        intro_render.fx_timeline(SimpleNamespace(effects=None, entry_s=1.0, bpm=BPM))
        == []
    )
    assert len(intro_review.fx_rows(tl)) == 3


def _hat_noise(n, rate=R, seed=1):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(4, 5000, btype="high", fs=rate, output="sos"), np.random.default_rng(seed).standard_normal(n))


def test_last_bar_kinds():
    beats = np.arange(32) * BEAT
    ent = 8 * BAR
    base = track(8, tail_bars=2).astype(np.float64)
    # riser: high-band noise whose level rises over the last bar
    r = base.copy()
    a, e = int((8 * BAR - BAR) * R), int(8 * BAR * R)
    ramp = np.linspace(0.01, 0.4, e - a) ** 2
    r[a:e] += (_hat_noise(e - a) * ramp)[:, None]
    assert intro_review.last_bar_checks(r, R, ent, BAR)["kind"] == "riser"
    # drum drop: the kicks of beats 3-4 are gone
    d = base.copy()
    d[int((8 * BAR - 2 * BEAT) * R):e] = 0
    lb = intro_review.last_bar_checks(d, R, ent, BAR)
    assert lb["kind"] == "drum drop" and lb["beats"][0]["kicks"] >= 1 and lb["beats"][3]["kicks"] == 0
    # flat: the loop just repeats
    assert intro_review.last_bar_checks(base, R, ent, BAR)["kind"] == "flat (flag)"


def test_last_bar_beat4_peak_tail_and_transient():
    ent = 8 * BAR
    x = track(8, tail_bars=2).astype(np.float64)
    hot = x.copy()
    hot[int((ent - 0.2) * R):int((ent - 0.19) * R)] = 1.0
    lb = intro_review.last_bar_checks(hot, R, ent, BAR)
    assert lb["beat4_flag"] and lb["beat4_peak_dbfs"] >= -1.0
    quiet = x.copy() * 0.3
    assert not intro_review.last_bar_checks(quiet, R, ent, BAR)["beat4_flag"]
    # tail: sound right up to the line crosses it; a muted last 50 ms does not
    t = np.arange(len(x)) / R
    loud = x + 0.3 * np.sin(2 * np.pi * 400 * t)[:, None] * (t < ent)[:, None]
    assert intro_review.last_bar_checks(loud, R, ent, BAR)["tail"]["crosses_line"]
    cut = loud.copy()
    cut[int((ent - 0.05) * R):int(ent * R)] = 0
    assert not intro_review.last_bar_checks(cut, R, ent, BAR)["tail"]["crosses_line"]
    # first transient: the song's kick 25 ms late is on the line (50 ms limit, DJAI-445), 70 ms late = gap; kicks 30 ms apart = double spike
    base = np.zeros_like(x)
    k = kick()[:, None]
    on = base.copy()
    a = int((ent + 0.025) * R)
    on[a:a + len(k)] += k
    ft = intro_review.last_bar_checks(on + 0.0, R, ent, BAR)["first_transient"]
    assert ft["kind"] == "on the line" and not ft["flag"] and 20 < ft["offset_ms"] < 40
    late = base.copy()
    a = int((ent + 0.070) * R)
    late[a:a + len(k)] += k
    ft = intro_review.last_bar_checks(late + 0.0, R, ent, BAR)["first_transient"]
    assert ft["kind"] == "gap" and ft["flag"] and 60 < ft["offset_ms"] < 80
    dbl = base.copy()
    for off in (0.0, 0.030):
        a = int((ent + off) * R)
        dbl[a:a + len(k)] += k
    assert intro_review.last_bar_checks(dbl, R, ent, BAR)["first_transient"]["kind"] == "double spike"


def test_last_bar_bass_under_vocal_pickup():
    ent = 8 * BAR
    x = track(8, tail_bars=2).astype(np.float64)
    t = np.arange(len(x)) / R
    voc = (0.2 * np.sin(2 * np.pi * 1000 * t) * ((t > ent - BEAT) & (t < ent)))
    lb = intro_review.last_bar_checks(x + voc[:, None], R, ent, BAR, vocal=voc[:, None])
    assert lb["bass_vs_vocal"]["bass_minus_vocal_db"] is not None
    bass = x * 0
    bass += (0.5 * np.sin(2 * np.pi * 60 * t) * ((t > ent - BEAT) & (t < ent)))[:, None]
    lb2 = intro_review.last_bar_checks(bass + voc[:, None] * 0.05, R, ent, BAR, vocal=voc[:, None] * 0.05)
    assert lb2["bass_vs_vocal"]["flag"]


def test_kick_marks_skip_weak_hits_but_count_them():
    x = track(8, gain=lambda i: 0.2 if i % 4 == 2 else 1.0)           # beat 3 of every bar is a ghost
    beats = np.arange(32) * BEAT
    weak: list = []
    m = intro_review.kick_marks(x, R, beats, 31 * BEAT, weak=weak)
    assert len(m) == 24 and len(weak) == 8 and all(not k["flagged"] for k in m)


def test_song_beat_shift_finds_a_constant_grid_offset():
    """Synthetic click track whose kicks sit 30 ms after the tracker beats: shift is +30 ms and the shifted lines land every kick within 20 ms."""
    x = track(16, offset_s=0.030)[:, 0]
    beats = np.arange(64) * BEAT
    sh = intro_render.song_beat_shift(x, R, beats)
    assert sh is not None and abs(sh - 0.030) < 0.006
    m = intro_review.kick_marks(x, R, beats + sh, 60 * BEAT)
    assert len(m) >= 56 and all(not k["flagged"] for k in m)
    assert abs(intro_render.song_beat_shift(track(16)[:, 0], R, beats)) < 0.006
    assert intro_render.song_beat_shift(np.zeros(16 * R), R, beats) is None


def test_edit_beats_apply_the_song_shift_and_keep_the_intro():
    x = track(16, offset_s=0.030)[:, 0]
    grid = np.arange(0, 16 * BAR, BAR)
    entry, period = int(2 * R), int(BAR * R)
    plain = intro_render._edit_beats(grid, 0, 0.0, entry, period, 1, R)
    fit = intro_render._edit_beats(grid, 0, 0.0, entry, period, 1, R, x)
    assert np.allclose(plain[:16], fit[:16]) and abs(np.median(fit[16:] - plain[16:]) - 0.030) < 0.006


# --- DJAI-447/437/435/444: the click check keeps its own zone, and the picture/report says exactly why -------------------------

def test_a_deliberate_click_at_a_join_is_still_caught_through_review_numbers_and_the_verdict():
    """The splice measurement window grew to 50 ms (intro_qa), but the click check (CLICK_MAX = 0) keeps its 5 ms zone and still sees a
    sample jump at a loop join: review numbers -> verdict fails with the click's time and bar.beat."""
    from djai.lean import intro_verdict

    assert intro_review.CLICK_ZONE_S == 0.005 and intro_verdict.CLICK_MAX == 0
    tt = np.arange(int(10 * BAR * R)) / R
    x = np.stack([0.3 * np.sin(2 * np.pi * 100 * tt)] * 2, 1).astype(np.float32)
    beats = np.arange(36) * BEAT
    entry = 8 * BAR
    clean = intro_review.seam_checks(x, R, [4 * BAR], entry, beats, BAR)
    assert clean["click_count"] == 0
    clicked = x.copy()
    i = int(4 * BAR * R)
    clicked[i : i + 2] += 0.9                                    # a two-sample spike on the join
    seam = intro_review.seam_checks(clicked, R, [4 * BAR], entry, beats, BAR)
    assert seam["click_count"] >= 1
    v = intro_verdict.verdict({"switch_s": entry, "bar_s": BAR, "seam": seam})
    assert v["checks"]["seam_clicks"]["status"] == "fail" and "seam_clicks" in v["failed"]
    assert f"click at {4 * BAR:.3f} s (bar 5 beat 1)" in v["checks"]["seam_clicks"]["text"]


def test_reason_lines_put_failures_then_advisory_and_source_notes_on_the_picture_with_exact_numbers():
    d = {"switch_s": 16.0, "bar_s": 2.0, "last_bar": {"kind": "flat (flag)", "hf_slope_db_per_beat": 0.1},
         "mix": {"level": {"main_lufs": -14.0, "ramp_db": 1.0}}, "seam": {"noise_floor_db": -40.0}}
    lines = intro_review.reason_lines(d)
    assert lines[0].startswith("lb_shape FAILED (intro)") and "flat (flag)" in lines[0] and "bar 8 beat 1" in lines[0]
    joined = "\n".join(lines)
    assert "energy_ramp note (advisory)" in joined and "ramp_db 1.0" in joined and "Loudness is advisory" in joined
    assert "noise_floor note (source)" in joined and "-40" in joined
    assert d["reasons"] and d["notes"] and d["verdict_pass"] is False
    assert all("not measured" not in ln for ln in lines)


def test_reason_lines_say_nothing_extra_for_a_clean_review_and_cap_the_picture_at_four_lines():
    assert intro_review.reason_lines({"switch_s": 16.0, "bar_s": 2.0}) == []
    d = {"switch_s": 16.0, "bar_s": 2.0, "seam": {"noise_floor_db": -40.0, "dc_db": [-20.0, -20.0]},
         "mix": {"level": {"main_lufs": -14.0, "ramp_db": 1.0}}, "loudness": {"t": [0.0, 20.0], "lufs": [-12.0, -12.0]},
         "last_bar": {"kind": "flat (flag)", "beat4_peak_dbfs": -0.2, "tail": {"crosses_line": True, "db_at_line": -3.0}}}
    lines = intro_review.reason_lines(d)
    assert len(lines) <= intro_review.REASON_LINES_MAX + 1 and lines[-1].startswith("... ") and len(d["reasons"]) >= 3
