"""Synthetic checks of the self-review pieces: listener-novelty fill levels, clean
intro donors and loop seams, beat alignment, drum carry at chorus -> verse
joins, and the render -> critique -> revise loop (``djai.lean.revise_loop``).

Software behaviour only (fast, no audio models, no real songs)."""
import argparse
import json

import numpy as np
import pytest

from djai.lean import fills
from djai.lean.djedit import carry_drums
from djai.lean.grid import Grid
from djai.lean.intro import loop_seam, select_donor, smooth_loop_seam
from djai.lean.mix import onset_lag_ms
from djai.lean.revise_loop import apply_actions, revise_render

RATE = 44100


# --------------------------------------------------------------------- fills
def _hats(seconds, amp, rate=RATE, seed=0):
    """Noise bursts every 1/8 note at 120 BPM (a bright, repeating groove)."""
    rng = np.random.default_rng(seed)
    x = np.zeros((int(seconds * rate), 2))
    step = int(0.25 * rate)
    burst = rng.standard_normal((int(0.03 * rate), 2)) * np.linspace(1, 0, int(0.03 * rate))[:, None]
    for a in range(0, len(x) - len(burst), step):
        x[a:a + len(burst)] += amp * burst
    return x.astype(np.float32)


def test_novelty_sees_a_thin_last_beat_that_plain_audibility_misses():
    bar = 2 * RATE
    music = _hats(6.0, 0.3)
    end = 3 * bar
    music[end - RATE // 4:end] *= 0.3                  # the chorus thins out before the join
    fill, meta = fills.make_fill("snare_roll", 0.5, RATE, length_beats=0.5, seed=1)
    under = music[end - len(fill):end].astype(np.float64)
    expect = [music[end - k * bar - len(fill):end - k * bar] for k in (1, 2)]
    y = fills.tame_peaks(fill.astype(np.float64)) * 0.05
    plain = fills.audibility(y, under, RATE)
    nov = fills.novelty_audibility(y, under, expect, RATE)
    assert nov["region_snr_db"] < plain["region_snr_db"] - 3      # the dip eats the fill's novelty


def test_place_fill_with_expect_reaches_novelty_target_under_cap():
    bar = 2 * RATE
    music = _hats(6.0, 0.3)
    end = 3 * bar
    music[end - RATE // 4:end] *= 0.5
    t = music.copy()
    expect = [music[end - k * bar - RATE // 4:end - k * bar] for k in (1, 2)]
    f = fills.make_fill("snare_roll", 0.5, RATE, length_beats=0.5, seed=2)
    info = fills.place_fill(t, f, end, rate=RATE, expect=expect, fullband_max_db=fills.JOIN_FULLBAND_MAX_DB)
    nov = info["audibility"]["novelty"]
    assert info["fullband_max_db"] == fills.JOIN_FULLBAND_MAX_DB
    assert info["audibility"]["fullband_db"] <= fills.JOIN_FULLBAND_MAX_DB + 0.1
    assert max(nov["fullband_db"], nov["phone_fullband_db"]) <= fills.JOIN_FULLBAND_MAX_DB + 0.1
    # either it pokes out by the target or a cap stopped it (never silently under)
    assert min(nov["region_snr_db"], nov["phone_region_snr_db"]) >= fills.AUDIBLE_TARGET_DB - 0.5 \
        or info["limit"] in ("fullband", "boost")
    assert np.array_equal(t[end:], music[end:])            # still ends on the one


def test_place_fill_default_call_unchanged():
    music = _hats(4.0, 0.2)
    a, b = music.copy(), music.copy()
    f = fills.make_fill("clap_roll", 0.5, RATE, length_beats=1.0, seed=3)
    i1 = fills.place_fill(a, f, 3 * RATE, rate=RATE)
    i2 = fills.place_fill(b, f, 3 * RATE, rate=RATE, fullband_max_db=fills.FULLBAND_MAX_DB)
    assert np.array_equal(a, b) and i1["gain_db"] == i2["gain_db"]


# --------------------------------------------------------------------- intro donor / loop seam
SR8 = 8000


def _song(nb=24, sung=range(0, 12), rate=SR8):
    """Steady 4/4 kick on every beat, bass sine, faint OTHER; vocal sine on ``sung`` bars."""
    bar = 2 * rate
    n = nb * bar + bar
    t = np.arange(n) / rate
    drums = np.zeros((n, 2), np.float32)
    k = (np.exp(-np.arange(int(0.05 * rate)) / (0.01 * rate)) * np.sin(2 * np.pi * 60 * np.arange(int(0.05 * rate)) / rate))
    for a in range(0, n - len(k), rate // 2):
        drums[a:a + len(k)] += 0.5 * k[:, None]
    bass = (0.1 * np.sin(2 * np.pi * 55 * t))[:, None].repeat(2, 1).astype(np.float32)
    other = (0.02 * np.sin(2 * np.pi * 440 * t))[:, None].repeat(2, 1).astype(np.float32)
    voc = np.zeros((n, 2), np.float32)
    for b in sung:
        voc[b * bar:(b + 1) * bar] = (0.3 * np.sin(2 * np.pi * 330 * t[b * bar:(b + 1) * bar]))[:, None]
    beats = np.arange(0, nb * 4 + 1) * 0.5
    g = Grid(beats=beats, bar_beat_index=0, beats_per_bar=4, bpm=120.0, regular=True, drift_s=0.0,
             duration=n / rate)
    return {"drums": drums, "bass": bass, "other": other, "vocals": voc}, g


def test_clean_donor_preferred_and_exclude_honoured():
    stems, g = _song(sung=range(0, 12))
    d = select_donor(stems, g, SR8)
    assert d["bar"] >= 12 and d["metrics"]["clean"] and d["bed_policy"] == "full"
    assert d["metrics"]["vocal_rel_db"] <= -30
    d2 = select_donor(stems, g, SR8, exclude_bars=[d["bar"]])
    assert d2["bar"] != d["bar"] and d2["bar"] >= 12 and d2["excluded"] == [d["bar"]]


def test_rejected_donor_never_replaced_by_a_sung_one():
    stems, g = _song(sung=[b for b in range(25) if not 12 <= b < 16])    # one clean phrase only
    d = select_donor(stems, g, SR8)
    assert d["bar"] == 12 and d["metrics"]["clean"]
    d2 = select_donor(stems, g, SR8, exclude_bars=[12])
    assert d2["bar"] == 12 and d2["exclude_ignored"]


def test_no_clean_donor_falls_back_to_drums_and_bass():
    stems, g = _song(sung=range(0, 25))
    d = select_donor(stems, g, SR8)
    assert not d["metrics"]["clean"] and d["bed_policy"] == "drums_bass"


def test_loop_seam_metric_sees_a_quiet_last_bar():
    rate = SR8
    bar = 2 * rate
    x = np.random.default_rng(0).standard_normal(6 * bar) * 0.2
    frames = [bar * (1 + q) for q in range(5)]
    flat = loop_seam(x, frames, rate)
    y = x.copy()
    y[frames[3]:frames[4]] *= 0.1                      # bar 4 of the loop nearly silent
    step = loop_seam(y, frames, rate)
    assert flat["level_step_db"] < 1.0 and step["level_step_db"] > 15.0
    assert step["direct_jump_db"] > flat["direct_jump_db"] + 10


def test_smooth_loop_seam_preroll_and_direct():
    n = 4000
    base = np.ones((2 * n, 2), np.float32)
    pre = np.full((400, 2), 0.5, np.float32)
    info = smooth_loop_seam(base, n, pre, RATE)
    assert info == {"mode": "preroll", "frames": 400}
    assert base[n - 1, 0] == pytest.approx(0.5 * np.sin((399.5 / 400) * np.pi / 2) + np.cos((399.5 / 400) * np.pi / 2), abs=1e-3)
    assert np.all(base[n:] == 1.0) and np.all(base[:n - 400] == 1.0)    # nothing else touched
    b2 = np.ones((2 * n, 2), np.float32)
    info2 = smooth_loop_seam(b2, n, None, RATE)
    assert info2["mode"] == "direct" and b2[n - 1, 0] < 0.01 and np.all(b2[n:] == 1.0)


# --------------------------------------------------------------------- beat alignment
def _clicks(n, period, offset, rate=RATE, seed=0):
    x = np.zeros((n, 2), np.float32)
    rng = np.random.default_rng(seed)
    c = rng.standard_normal((int(0.004 * rate), 2)).astype(np.float32)
    for a in range(offset, n - len(c), period):
        x[a:a + len(c)] += c
    return x


@pytest.mark.parametrize("lag_ms", [12, -9, 0])
def test_onset_lag_measures_incoming_offset(lag_ms):
    n, period = 6 * RATE, RATE // 4
    out = _clicks(n, period, 2000)
    inc = _clicks(n, period, 2000 + int(lag_ms * RATE / 1000), seed=1)
    lag, gain = onset_lag_ms(out, inc, RATE)
    assert abs(lag - lag_ms) <= 1.5
    if lag_ms:
        assert gain > 0.02


# --------------------------------------------------------------------- drum carry
def test_carry_drums_starts_on_the_one_and_fades_to_zero():
    bar = 2 * RATE
    drums = _clicks(8 * bar, RATE // 2, 0)
    out = np.zeros((6 * bar, 2), np.float32)
    J = 3 * bar
    info = carry_drums(out, drums, J, (2 * bar, 3 * bar), bar, RATE, gain_db=-4.0, bars=1)
    assert info["applied"] and info["bars"] == 1
    assert np.all(out[:J] == 0) and np.all(out[J + bar:] == 0)
    assert np.abs(out[J:J + 3000]).max() > 0.05                        # full level on the one
    assert np.abs(out[J + bar - 200:J + bar]).max() < 1e-3             # gone by the next bar


# --------------------------------------------------------------------- revise actions / loop
def _crit(score, findings):
    return {"score": score, "verdict": "pass" if score >= 8 else "revise", "worst_severity": 0.5,
            "findings": findings}


def _f(code, sev, fix, where, t=10.0):
    return {"code": code, "severity": sev, "time_s": t, "timestamp": "0:10", "title": code,
            "fix": fix, "where": where}


FINDINGS = [
    _f("flam", 0.21, {"action": "nudge_incoming", "deck": "B", "value_ms": 10.0},
       {"seam": 0, "out": "A", "in": "B"}, 1.0),
    _f("seam_level_step", 0.32, {"action": "adjust_trim", "deck": "B", "delta_db": 1.6},
       {"seam": 0, "out": "A", "in": "B"}, 2.0),
    _f("fx_inaudible", 0.46, {"action": "raise_fill_level", "delta_db": 6.5, "deck": "A",
                              "param": "fills level_db (choose_fill / place_join_fill)"},
       {"deck": "A", "fx": "snare_roll fill"}, 3.0),
    _f("fx_dominant", 0.35, {"action": "lower_fill_level", "delta_db": -3.6, "deck": "A",
                             "param": "fx.sweep_for level (mix_last_bar) / mix.RISER_PEAK_REL"},
       {"deck": "A", "fx": "riser"}, 4.0),
    _f("intro_vocal_bleed", 0.5, {"action": "choose_other_donor", "deck": "C"}, {"deck": "C", "part": "intro"}, 5.0),
    _f("intro_loop_seam", 0.34, {"action": "choose_other_donor", "deck": "B"}, {"deck": "B", "part": "intro"}, 6.0),
    _f("join_energy_drop", 0.34, {"action": "smooth_join_level", "deck": "B"},
       {"deck": "B", "join": "chorus_copy->body"}, 7.0),
    _f("energy_drop", 0.4, {"action": "reorder", "deck": "C"}, {"seam": 1, "out": "B", "in": "C"}, 8.0),
    _f("key_clash", 0.45, {"action": "reduce_harmonic_overlap"}, {"seam": 1, "out": "B", "in": "C"}, 9.0),
]
REPORT = {"tracks": [{"name": "A", "donor_bar": 8, "donor_metrics": {"clean": True}},
                     {"name": "B", "donor_bar": 130, "donor_metrics": {"clean": True}},
                     {"name": "C", "donor_bar": 1, "bed_policy": "drums_bass",
                      "donor_metrics": {"clean": False, "bed_policy": "drums_bass"}}]}


def _acts(findings):
    from djai.lean.ears.revise import plan
    return plan({"findings": findings}, min_severity=0.2, max_actions=20)


def test_apply_actions_maps_findings_to_overrides():
    ov, applied, skipped = apply_actions({}, _acts(FINDINGS), _crit(5, FINDINGS), REPORT)
    assert ov["B"]["nudge_ms"] == 10.0 and ov["B"]["trim_db"] == 1.6
    assert ov["A"]["fill_db"] == 6.0 and ov["A"]["riser_db"] == -3.6        # step capped at 6 dB
    assert ov["B"]["donor_exclude"] == [130]
    assert ov["B"]["carry_db"] == -2.0 and ov["B"]["carry_bars"] == 2
    assert ov["C"] == {"key_rule": "force"}       # key clash -> drums + bass intro; no donor change
    ov3, ap3, _ = apply_actions(ov, _acts(FINDINGS[-1:]), _crit(5, FINDINGS), REPORT)
    assert ov3["C"]["clash_other_db"] == -40.0 and "overlap" not in ov3.get("_mix", {})
    reasons = {x["code"] for x in skipped}
    assert {"intro_vocal_bleed", "energy_drop"} <= reasons
    assert all(isinstance(a["key"], list) for a in applied + skipped)
    ov2, _, _ = apply_actions(ov, _acts(FINDINGS[:2]), _crit(5, FINDINGS), REPORT)
    assert ov2["B"]["nudge_ms"] == 20.0 and ov2["B"]["trim_db"] == 3.2 and ov["B"]["nudge_ms"] == 10.0


def test_revise_loop_keeps_best_and_never_retries_a_worse_change(tmp_path):
    scores = iter([5.0, 6.5, 6.0, 7.0])
    calls = []

    def render(rargs, overrides=None, cache=None):
        rargs.out.mkdir(parents=True, exist_ok=True)
        (rargs.out / "mix.wav").write_bytes(b"x" * 10)
        (rargs.out / "mix_report.json").write_text(json.dumps(REPORT))
        calls.append(json.loads(json.dumps(overrides)))
        return REPORT

    def critique(out_dir):
        s = next(scores)
        c = _crit(s, FINDINGS if s < 6.4 else FINDINGS[1:])
        (out_dir / "critique.json").write_text(json.dumps(c))
        return c

    args = argparse.Namespace(songs=["A.mp3", "B.mp3", "C.mp3"], work=tmp_path, out=tmp_path / "out",
                              revise=3, overlap=8, style="djedit")
    log = revise_render(args, critique=critique, render=render)
    assert [r["score"] for r in log["rounds"]] == [5.0, 6.5, 6.0, 7.0]
    assert [r["kept"] for r in log["rounds"]] == [True, True, False, True]
    assert log["best_round"] == 3 and log["best_score"] == 7.0 and log["first_score"] == 5.0
    out = tmp_path / "out"
    assert (out / "mix.wav").exists() and (out / "revise_log.json").exists()
    assert not (out / "round_3").exists()                       # promoted
    assert not (out / "round_2" / "mix.wav").exists() and (out / "round_2" / "critique.json").exists()
    # round 3 starts from round 1's overrides (round 2 was reverted) and does not
    # repeat round 2's changes
    r2 = {tuple(a["key"]) for a in log["rounds"][2]["actions"]}
    r3 = {tuple(a["key"]) for a in log["rounds"][3]["actions"]}
    assert r2 and not (r2 & r3)
    assert calls[0] == {}


def test_revise_loop_stops_on_pass(tmp_path):
    def render(rargs, overrides=None, cache=None):
        rargs.out.mkdir(parents=True, exist_ok=True)
        (rargs.out / "mix.wav").write_bytes(b"x")
        return REPORT
    args = argparse.Namespace(songs=["A.mp3"], work=tmp_path, out=tmp_path / "o", revise=3)
    log = revise_render(args, critique=lambda d: _crit(9.0, []), render=render)
    assert len(log["rounds"]) == 1 and log["best_score"] == 9.0


# --------------------------------------------------------------------- key rule
def test_key_rule_decision():
    from djai.lean.mix import Deck, key_rule

    def deck(cam, **ov):
        return Deck("x", np.zeros((10, 2), np.float32), np.zeros((10, 2), np.float32), [0, 5], 120.0, 4,
                    info={"camelot": cam, "overrides": ov})
    assert not key_rule(deck("8A"), deck("8B"))["apply"]          # relative major/minor
    assert not key_rule(deck("8A"), deck("9A"))["apply"]          # adjacent
    r = key_rule(deck("3A"), deck("9A"))
    assert r["apply"] and r["distance"] == 6
    assert not key_rule(deck("3A"), deck("9A", key_rule="off"))["apply"]
    assert key_rule(deck(None), deck("9A", key_rule="force"))["apply"]


def test_render_takes_intro_harmony_out_on_a_key_clash(tmp_path):
    """Two synthetic decks in clashing keys: the incoming intro's OTHER component
    is removed during the overlap and the song is untouched after it."""
    from djai.lean.mix import Deck, plan, render
    rate = 8000
    bar = 2 * rate

    def deck(name, cam, tone):
        nb = 30
        t = np.arange(nb * bar) / rate
        drums = np.zeros((nb * bar, 2), np.float32)
        drums[::rate // 2] = 0.5
        other = (0.2 * np.sin(2 * np.pi * tone * t))[:, None].repeat(2, 1).astype(np.float32)
        mix = drums + other
        d = Deck(name, mix, np.zeros_like(mix), [k * bar for k in range(nb + 1)], 120.0, 4,
                 info={"camelot": cam, "choruses": []},
                 intro_other=other[:8 * bar].copy())
        return d
    a, b = deck("A", "3A", 440.0), deck("B", "9A", 523.25)
    a.exit_bar = 20
    p = plan([a, b], overlap=8)
    rep = render([a, b], p, tmp_path, rate=rate)
    kr = b.info["key_rule"]
    assert kr["apply"] and kr["other_applied"] and kr["distance"] == 6
    tracks = np.load(tmp_path / "deck_tracks.npy")
    tb = tracks[1]
    o0 = int(round(rep["bar_bounds_s"][p["starts"][1]] * rate))
    def tone_pow(x, f):
        X = np.abs(np.fft.rfft(x)) ** 2
        k = int(round(f * len(x) / rate))
        return float(X[k - 2:k + 3].sum())
    ov_seg = tb[o0 + 2 * bar:o0 + 6 * bar]
    after = tb[o0 + 9 * bar:o0 + 13 * bar]
    boost = b.info["intro_fader_boost_db"]          # the fader ride lifts what is left of the bed
    ratio_db = 10 * np.log10(tone_pow(ov_seg, 523.25) / tone_pow(after, 523.25))
    assert ratio_db < kr["other_db"] + boost + 1.0 and ratio_db < -9.0
    a_out = a.info["key_rule_outgoing_mid_db"]
    assert a_out == -4.0


def test_carry_drums_beat_by_beat_follows_target_beats():
    bar = 2 * RATE
    drums = _clicks(8 * bar, RATE // 2, 0)
    out = np.zeros((6 * bar, 2), np.float32)
    J = 3 * bar
    src = [2 * bar + q * (RATE // 2) for q in range(5)]
    dst = [0, 22100, 44300, 66400, 88400]                  # target bar 0.2 % longer, uneven
    info = carry_drums(out, drums, J, (src[0], src[-1]), bar, RATE, gain_db=0.0, bars=1,
                       src_beats=src, dst_beats=dst)
    assert info["applied"]
    for q in range(1, 3):                                  # hits land on the target beats
        seg = np.abs(out[J + dst[q] - 50:J + dst[q] + 300]).max(axis=1)
        assert int(np.argmax(seg)) - 50 in range(0, 200)
    assert np.all(out[J + dst[-1]:] == 0)


def test_worse_round_retries_the_change_that_fixed_its_finding(tmp_path):
    """Round 1 applies two changes and gets worse, but the flam is gone: the nudge is
    retried alone in round 2, the other change is never tried again."""
    two = [FINDINGS[0], FINDINGS[5]]               # flam (B), loop seam (B)
    crits = iter([_crit(5.0, two), _crit(4.0, [FINDINGS[5]]), _crit(6.0, [FINDINGS[5]])])

    def render(rargs, overrides=None, cache=None):
        rargs.out.mkdir(parents=True, exist_ok=True)
        return REPORT
    args = argparse.Namespace(songs=["A.mp3", "B.mp3"], work=tmp_path, out=tmp_path / "o", revise=2)
    log = revise_render(args, critique=lambda d: next(crits), render=render)
    r1, r2 = log["rounds"][1], log["rounds"][2]
    assert not r1["kept"] and r1["retry_alone"] == [["nudge_incoming", "B"]]
    assert [a["code"] for a in r2["actions"]] == ["flam"] and r2["overrides"] == {"B": {"nudge_ms": 10.0}}
    assert r2["kept"] and log["best_score"] == 6.0


def test_donor_with_dead_air_is_not_used():
    stems, g = _song(sung=[])
    bar = 2 * SR8
    for k in range(1, 24, 4):                 # a stop in the 2nd bar of every phrase ...
        if k != 13:                           # ... except the phrase from bar 12
            for key in ("drums", "bass", "other"):
                stems[key][k * bar + bar // 4:(k + 1) * bar] = 0
    d = select_donor(stems, g, SR8)
    assert d["bar"] == 12 and d["metrics"]["gap_db"] <= 15.0


def test_loop_plans_past_actions_without_a_knob(tmp_path):
    unsupported = [_f("fx_tail_spill", 0.7, {"action": "cut_fx_tail", "deck": d}, {"deck": d}, t)
                   for d, t in (("A", 1.0), ("B", 2.0), ("C", 3.0), ("D", 4.0))]
    crits = iter([_crit(5.0, unsupported + [FINDINGS[1]]), _crit(6.0, unsupported)])

    def render(rargs, overrides=None, cache=None):
        rargs.out.mkdir(parents=True, exist_ok=True)
        return REPORT
    args = argparse.Namespace(songs=["A.mp3"], work=tmp_path, out=tmp_path / "o", revise=1)
    log = revise_render(args, critique=lambda d: next(crits), render=render)
    assert len(log["rounds"]) == 2 and log["rounds"][1]["overrides"] == {"B": {"trim_db": 1.6}}
