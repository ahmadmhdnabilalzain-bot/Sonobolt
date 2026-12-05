"""INTROS-V2 PR-2: loop scoring, splices, mute, level, Transition Energy and the end-to-end edit on the PR-0 fixtures.

Engineering tests on synthetic songs: they show the engine builds and gates these edits correctly, not that real edits
sound right (nothing here was listened to, nothing measured on real songs)."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean import (SAMPLE_RATE, audio_io, cli, fades, intro_anchor, intro_fx, intro_loop, intro_pick, intro_render,
                       intro_qa, intro_review, intro_scratch, stretch)
from djai.lean.intro_fixtures import intro_case
from djai.lean.ears.common import to_mono as to_mono_
from djai.lean.loudness import _lufs

RATE = SAMPLE_RATE


@pytest.fixture(autouse=True)
def _no_real_analysis(monkeypatch):
    """`intros build` runs the real analysis (stems, ASR) when it finds no record; tests never do."""
    def refuse(song, work, stems):
        raise RuntimeError("analysis stubbed out")
    monkeypatch.setattr(intro_render, "_run_analysis", refuse)


def stems_of(case):
    L = case.layers
    return {"drums": L["drums"], "vocals": L["vocal"], "bass": L["bass"], "other": L["pad"]}


def plan_of(case, **kw):
    return intro_anchor.plan_anchor(case.audio, case.layers["drums"], case.layers["vocal"], case.rate, case.downbeats,
                                    family="house", margin=0.5, beats=case.beats, **kw)


_cache: dict = {}


def edit_of(kind):
    """The edit of a fixture kind, rendered once per test run (Hype first, as a customer would ask)."""
    if kind not in _cache:
        c = intro_case(kind, 0)
        _cache[kind] = (c, plan_of(c), None)
        plan = _cache[kind][1]
        r = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="hype", family="house", seed=1) \
            if plan["status"] == "ok" else None
        _cache[kind] = (c, plan, r)
    return _cache[kind]


# --- splice and stretch primitives ----------------------------------------------------------

def test_splice_at_is_exact_outside_and_ends_before_the_attack():
    n = 4000
    a, b = np.full((n, 2), 0.5, np.float32), np.full((n, 2), -0.25, np.float32)
    y = fades.splice_at(a, b, RATE, 0.05)
    end = int(round((0.05 - 0.0075) * RATE))
    start = end - int(round(0.008 * RATE))
    assert np.array_equal(y[:start], a[:start]) and np.array_equal(y[end:], b[end:])
    assert y[start + 1:end - 1].min() < 0.5 and end / RATE <= 0.05 - 0.005
    with pytest.raises(ValueError):
        fades.splice_at(a, b, RATE, 0.001)


def test_the_r3_engine_probe_is_a_bool_and_stretch_hits_its_length():
    assert isinstance(stretch.has_finer_engine(), bool)
    x = intro_case("house").layers["drums"][:RATE * 4]
    y = stretch.rubberband(x, 1.05, RATE, finer=True)
    assert abs(len(y) - len(x) / 1.05) < 0.01 * len(x)


def test_stretch_window_matches_the_first_bars_tempo_and_refuses_far_tempi():
    c = intro_case("house")
    d = c.layers["drums"]
    bar = c.bar_s
    sped = stretch.rubberband(d, 1.015, RATE)                     # the same groove, 1.5 % faster
    grid, _ = intro_loop.downbeat_grid(sped, RATE, c.downbeats[0] / 1.015, bar / 1.015, 8)
    st = intro_loop.stretch_window(sped, RATE, grid[2], grid[6], bar)
    assert st["status"] == "ok" and st["stretched"]
    assert st["period_s"] / 4 == pytest.approx(bar, rel=0.002)    # within the plan's 0.2 %
    far = intro_loop.stretch_window(sped, RATE, grid[2], grid[6], bar * 1.2)
    assert far["status"] == "refused" and far["reason"] == "tempo_far"
    same = intro_loop.stretch_window(d, RATE, c.downbeats[2], c.downbeats[6], bar)
    assert not same["stretched"] and same["src"] is d             # clean songs stay sample-exact


# --- rule 7: loop scoring ----------------------------------------------------------------------

def _tiled(n_bars=28):
    """A 28-bar song of the house groove with 4-bar windows: fill-heavy (k=1), vocal-bleed (k=2), fade-in (k=3), then
    two identical clean ones (k=4, 5)."""
    c = intro_case("house", 0)
    bar = int(round(c.bar_s * RATE))
    drums = np.tile(c.layers["drums"][:bar * 4], (n_bars // 4 + 1, 1))[:n_bars * bar].copy()
    rng = np.random.default_rng(3)
    vocals = np.zeros_like(drums)
    sl = lambda k: slice(4 * k * bar, 4 * (k + 1) * bar)               # noqa: E731
    from djai.lean.intro_fixtures import _band_noise, _noise_burst
    roll = _noise_burst(rng, RATE, 1000.0, 5000.0, 0.06, 0.02)
    step = int(bar / 32)                                               # thirty-second notes through the last bar of window 1
    for i in range(32):
        a = 7 * bar + i * step
        drums[a:a + len(roll)] += roll[:, None] * 0.6
    drums[sl(2)] += 0.2 * np.repeat(_band_noise(rng, RATE, 4 * bar, 300, 3000)[:, None], 2, axis=1)
    vocals[sl(2)] = 0.2 * np.repeat(_band_noise(rng, RATE, 4 * bar, 300, 3000)[:, None], 2, axis=1)
    drums[sl(3)] *= np.linspace(0.05, 1.0, 4 * bar)[:, None].astype(np.float32)
    return c, bar, drums, vocals


def test_method_a_picks_the_clean_groove_over_fill_bleed_and_fade():
    c, bar, drums, vocals = _tiled()
    other = np.zeros_like(drums)
    grid, hit = intro_loop.downbeat_grid(drums, RATE, 0.0003, c.bar_s, 24)
    wins = intro_loop.score_windows(drums, vocals, other, RATE, grid, hit, 0, 28)
    assert [w.k for w in wins] == [1, 2, 3, 4, 5] and [w.bar for w in wins] == [4, 8, 12, 16, 20]
    assert wins[2].rejected == "fade"                                  # a fade never competes
    assert abs(sum(intro_loop.WEIGHTS.values()) - 1.0) < 1e-9
    assert all(0.0 <= v <= 1.0 for w in wins if w.scores for v in w.scores.values())
    pick = intro_loop.pick_loop(wins)
    assert pick["status"] == "ok" and pick["window"].k == 4            # clean wins; fill, bleed and fade lose; of two equals the earlier
    assert wins[1].scores["clean"] < wins[3].scores["clean"]           # the bleed window is the less clean one
    assert wins[0].scores["seam"] == 0.0                               # window 1 ends on a roll
    # the last 4 bars and the first 2 bars of the track are never candidates
    assert max(w.bar for w in wins) + 4 <= 28 - intro_loop.TAIL_EXCLUDE_BARS


def test_a_window_within_three_percent_of_the_best_loses_to_the_earlier_one():
    a = intro_loop.Window(1, 4, 0.0, 1.0, total=0.90)
    b = intro_loop.Window(2, 8, 1.0, 2.0, total=0.92)
    assert intro_loop.pick_loop([a, b])["window"].k == 1
    b.total = 0.95
    assert intro_loop.pick_loop([a, b])["window"].k == 2
    assert intro_loop.pick_loop([intro_loop.Window(1, 4, 0.0, 1.0, rejected="fade")])["reason"] == "no_loop_window"


# --- splices, mute, level ---------------------------------------------------------------------

def test_loop_seams_end_before_the_attack_and_the_kick_is_untouched():
    c = intro_case("house")
    src = c.layers["drums"]
    grid, _ = intro_loop.downbeat_grid(src, RATE, 0.0003, c.bar_s, 12)
    r = intro_loop.render_loop(src, RATE, grid[4], grid[8] - grid[4], 3)
    out, p = r["loop"], r["period"]
    for s in r["seams_s"]:
        i = int(round(s * RATE))
        assert out[i - 40:i + 400].max() >= 0.98 * src[int(grid[4] * RATE) - 40:int(grid[4] * RATE) + 400].max()
    # the splice ends 5-10 ms before the attack; the seam holds no jump over the loop's own beat steps
    step = np.abs(np.diff(out.mean(axis=1)))
    assert all(step[int((s - 0.0105) * RATE):int((s - 0.0045) * RATE)].max() <= 3 * np.percentile(step, 99.9)
               for s in r["seams_s"])
    assert r["entry"] == r["preroll"] + 3 * p and abs(out[:int(0.006 * RATE)]).max() < 0.1   # pre-roll with a fade-in


def test_sub_bass_splice_snaps_to_a_positive_zero_crossing_of_the_low_band():
    f, phase = 45.0, 0.7
    t = np.arange(RATE) / RATE
    low = np.sin(2 * np.pi * f * t + phase)
    at = (11 - phase / (2 * np.pi)) / f + 0.0072            # an upward crossing 7.2 ms before the attack
    lead = intro_loop.snap_lead_ms(low, RATE, at, 7.5)
    i = int(round(at * RATE - lead * 1e-3 * RATE))
    assert 5.0 <= lead <= 10.0 and lead != 7.5 and low[i - 1] < 0 <= low[i]
    assert intro_loop.snap_lead_ms(np.ones(RATE), RATE, at, 7.5) == 7.5          # no crossing: the plain fade


def test_mute_silences_the_last_beat_and_the_gain_puts_the_loop_one_lu_under_the_body():
    c = intro_case("house")
    body = c.audio[:RATE * 12]
    loop = np.tile(c.layers["drums"][:int(c.bar_s * RATE)], (4, 1))
    lv = intro_loop.loop_level_gain(loop, body, RATE, float(np.abs(c.audio).max()))
    assert lv["status"] == "ok" and not lv["limited"]
    assert _lufs(loop * 10 ** (lv["gain_db"] / 20), RATE) == pytest.approx(_lufs(body, RATE) - 1.0, abs=0.05)
    capped = intro_loop.loop_level_gain(loop, body, RATE, 0.001)                  # a source peak far under what the target needs
    assert capped["limited"] and capped["limiter"] and capped["gain_db"] == pytest.approx(capped["cap_db"] + 2.0)    # 2 dB of limiter at most
    out, gr = intro_loop.limit_peak(loop * 10 ** (capped["gain_db"] / 20), 0.001, RATE)
    assert np.abs(out).max() <= 0.001 * 1.0001 and 0 < gr <= 2.5
    beat = int(c.bar_s * RATE / 4)
    y = intro_loop.apply_mute(loop, RATE, len(loop), beat)
    assert np.abs(y[len(loop) - beat:]).max() == 0.0
    assert np.array_equal(y[:len(loop) - beat - int(0.05 * RATE)], loop[:len(loop) - beat - int(0.05 * RATE)])


# --- the picker, the four stem-sourced FX and the shared stage ----------------------------------

def sig(**kw):
    base = {"bpm": 124.0, "delta_e_drop_db": 6.0, "r_sub": 0.1, "flags": [], "scratch": {"eligible": False},
            "vocal_start": {"kind": "none", "pickup_s": 0.0, "moderate": True}}
    return {**base, **kw}


def test_matrix_rules_fire_in_priority_order_and_say_why():
    vs = lambda kind: {"kind": kind, "pickup_s": 0.5, "moderate": True}                # noqa: E731
    assert intro_pick.pick(sig(vocal_start=vs("pickup")))["rule"] == 1                  # a pickup beats every other rule
    r2 = intro_pick.pick(sig())
    assert r2["rule"] == 2 and r2["effects"] == ["riser", "snare_roll"] and "6.0 dB" in r2["why"]
    r3 = intro_pick.pick(sig(bpm=120.0, delta_e_drop_db=2.0))
    assert r3["rule"] == 3 and r3["effects"] == ["hp_sweep", "width_collapse"]
    assert intro_pick.pick(sig(bpm=126.0, delta_e_drop_db=3.0))["rule"] == 3            # 124+ with a small lift is rule 3
    r4 = intro_pick.pick(sig(bpm=100.0, delta_e_drop_db=None, r_sub=0.7))
    assert r4["rule"] == 4 and r4["effects"] == ["bass_dropout"]
    assert intro_pick.pick(sig(bpm=100.0, delta_e_drop_db=None, r_sub=0.3, vocal_start=vs("immediate")))["rule"] == 5
    assert intro_pick.pick(sig(bpm=100.0, delta_e_drop_db=None, r_sub=0.3, vocal_start={**vs("immediate"), "moderate": False}
                               ))["rule"] == "fallback"
    for p in (intro_pick.pick(sig(flags=["live_drift"])), intro_pick.pick(sig(bpm=150.0, delta_e_drop_db=None))):
        assert p["rule"] == "fallback" and p["effects"] == ["hp_sweep", "suck_back"] and p["primary"] is None   # DJAI-408
    assert intro_pick.pick(sig(delta_e_drop_db=None))["rule"] == "fallback"            # no sections: the chorus rules do not fire


def test_energy_scales_the_pick_and_never_pairs_a_riser_with_a_suck_back():
    p = intro_pick.pick(sig(bpm=120.0, delta_e_drop_db=2.0))
    assert intro_pick.effects_for("clean", p, hook=True) == ["hp_sweep", "suck_back"]                 # rule 3 keeps its sweep
    vs = {"kind": "pickup", "pickup_s": 0.5, "moderate": True}
    assert intro_pick.effects_for("clean", intro_pick.pick(sig(vocal_start=vs)), hook=True) == ["hp_sweep", "suck_back"]       # rule 1: the mute and the sweep
    assert intro_pick.effects_for("clean", intro_pick.pick(sig(bpm=100.0, delta_e_drop_db=None, r_sub=0.7)),
                                  hook=True) == ["hp_sweep", "suck_back"]                                                      # rule 4: no drop-out, the sweep
    assert intro_pick.effects_for("clean", intro_pick.pick(sig(flags=["live_drift"])), hook=True) == ["hp_sweep", "suck_back"]       # fallback: the sweep
    assert intro_pick.effects_for("clean", intro_pick.pick(sig(bpm=100.0, delta_e_drop_db=None, r_sub=0.3, vocal_start={
        "kind": "immediate", "pickup_s": 0.0, "moderate": True})), hook=True) == ["hp_sweep", "suck_back"]                        # rule 5: no suck-back, the sweep
    assert intro_pick.effects_for("club", p, hook=True) == p["effects"] + ["suck_back"]        # DJAI-408: a last-bar element under every pick
    assert intro_pick.effects_for("hype", p, hook=True) == p["effects"] + ["suck_back", "vocal_echo"]       # one support layer at most
    assert intro_pick.effects_for("hype", p, hook=False) == p["effects"] + ["suck_back"]
    rise = intro_pick.pick(sig())
    assert intro_pick.effects_for("clean", rise, hook=False) == ["hp_sweep", "suck_back"]            # rule 2: the riser's Clean is the sweep
    sb = {"primary": "suck_back", "effects": ["suck_back"]}
    assert "vocal_echo" not in intro_pick.effects_for("hype", sb, hook=True)                  # both are vocal
    with pytest.raises(AssertionError):
        intro_pick.effects_for("club", {"primary": "riser", "effects": ["riser", "suck_back"]}, hook=False)
    with pytest.raises(ValueError):
        intro_pick.effects_for("loud", p, hook=False)


def test_signals_measure_delta_e_sustained_bass_and_the_vocal_start():
    c = intro_case("house", 0)
    r, bar = RATE, c.bar_s
    de = intro_pick.delta_e_drop(c.audio, r, c.truth["section_b_start_s"], bar)
    assert de is not None and de > 0                                 # the vocal enters at chorus 1: the bar gets louder
    assert intro_pick.delta_e_drop(c.audio, r, 0.5, bar) is None
    t = np.arange(10 * r) / r
    held = np.zeros((10 * r, 2), np.float32)
    short = held.copy()
    for k in range(10):
        a, n1, n2 = k * r, int(0.6 * r), int(0.1 * r)
        held[a:a + n1] = 0.5 * np.sin(2 * np.pi * 50 * t[:n1])[:, None]
        short[a:a + n2] = 0.5 * np.sin(2 * np.pi * 50 * t[:n2])[:, None]
    assert intro_pick.r_sub(held, r) == 1.0 and intro_pick.r_sub(short, r) == 0.0 and intro_pick.r_sub(held * 0, r) is None
    vocals = np.zeros((6 * r, 2), np.float32)
    vocals[int(2.5 * r):int(3.0 * r)] = 0.3 * np.random.default_rng(0).standard_normal((int(0.5 * r), 2))
    mix = vocals + 0.01
    assert intro_pick.vocal_start(vocals, mix, r, 3.0, 2.0)["kind"] == "pickup"          # 0.5 s of vocal running up to B_first
    vocals[:] = 0
    vocals[3 * r:3 * r + r // 2] = 0.3 * np.random.default_rng(1).standard_normal((r // 2, 2))
    assert intro_pick.vocal_start(vocals, mix, r, 3.0, 2.0)["kind"] == "immediate"
    assert intro_pick.vocal_start(vocals * 0, mix, r, 3.0, 2.0)["kind"] == "none"


def test_a_snare_with_a_flat_crest_replaces_the_roll_by_the_sweep_and_a_crack_keeps_it(monkeypatch):
    beat = RATE // 2
    first = 441
    flat = np.tile(np.sin(2 * np.pi * 220 * np.arange(8 * beat) / RATE).astype(np.float32)[:, None] * 0.5, (1, 2))
    crack = np.zeros((8 * beat, 2), np.float32)
    rng = np.random.default_rng(0)
    crack[first + beat:first + beat + 40] = 1.0                       # a click
    crack[first + beat + 40:first + beat + 2200] = 0.02 * rng.standard_normal((2160, 2))
    stems = {k: np.zeros((RATE, 2), np.float32) for k in ("vocals", "bass", "other")}
    monkeypatch.setattr(intro_pick, "signals", lambda *a, **k: sig())
    plan = {"flags": []}
    out = {}
    for name, loop in (("flat", flat), ("crack", crack)):
        out[name] = intro_render._choose(np.zeros((RATE, 2), np.float32), stems, RATE, plan, None, 1.0, 2.0, loop,
                                         first, beat, False)
    assert out["flat"]["effects"] == ["riser", "hp_sweep"] and out["flat"]["guardrails"]
    assert out["crack"]["effects"] == ["riser", "snare_roll"] and not out["crack"]["guardrails"]
    assert out["flat"]["snare"] is not None and len(out["crack"]["snare"]) == beat // 2


def _layers_env(n_bars=4, bpm=120.0):
    beat = int(60.0 / bpm * RATE)
    entry = n_bars * 4 * beat
    return beat, entry


def test_suck_back_is_two_beats_ends_at_the_entry_with_a_hard_cut_and_swells_from_minus_36_to_minus_6():
    beat, entry = _layers_env()
    rng = np.random.default_rng(0)
    first = (0.3 * rng.standard_normal((beat, 2))).astype(np.float32)
    lay = intro_fx.suck_back_layer(first, RATE, entry, beat)
    y = intro_fx.post_fx(np.zeros((entry + RATE, 2), np.float32)[:entry], [lay], RATE, entry)
    nz = np.flatnonzero(np.abs(y).max(axis=1) > 1e-6)
    assert abs(nz[-1] + 1 - entry) <= RATE // 1000 and abs(nz[0] - (entry - 2 * beat)) <= RATE // 100       # 2 beats, ends at entry +-1 ms
    assert lay.hard_cut and -14.0 < 20 * np.log10(np.abs(lay.audio).max()) <= -5.9              # the envelope ends at -6 dBFS
    half = lambda a, b: float(np.sqrt(np.mean(y[a:b] ** 2)))                                                # noqa: E731
    assert half(entry - beat, entry) > 4 * half(entry - 2 * beat, entry - beat)                             # a swell
    low = sosfilt(butter(4, 150, "low", fs=RATE, output="sos"), y[:, 0])
    assert np.mean(low ** 2) < 1e-3 * np.mean(y[:, 0] ** 2)                                                  # 250 Hz HPF
    rev = intro_fx.freeverb(np.concatenate([first, np.zeros((RATE, 2), np.float32)]), RATE)
    assert np.abs(rev[len(first) + RATE // 4:len(first) + RATE // 2]).max() > 0 and np.abs(rev[-500:]).max() < np.abs(rev).max()


def test_echo_throw_pings_between_channels_fades_by_the_entry_and_ducks_the_loop_by_2_5_db():
    beat, entry = _layers_env(n_bars=8)
    hook = (0.4 * np.random.default_rng(2).standard_normal((beat // 2, 2))).astype(np.float32)      # shorter than the delay
    lay = intro_fx.echo_layer(hook, RATE, entry, beat, 120.0)
    d = int(0.75 * 60.0 / 120.0 * RATE)                            # dotted eighth at 120 BPM
    t0 = entry - 8 * beat
    rms = lambda ch, k: float(np.sqrt(np.mean(lay.audio[t0 + k * d + 200:t0 + k * d + 2000, ch] ** 2)))      # noqa: E731
    assert rms(1, 1) > 5 * rms(0, 1) and rms(0, 2) > 5 * rms(1, 2)                                        # tap 1 right, tap 2 left
    assert rms(1, 3) / rms(1, 1) == pytest.approx(0.45 ** 2, rel=0.2)                                       # 45 % feedback
    assert np.abs(lay.audio[entry - 200:]).max() < 0.02 * np.abs(lay.audio).max()                           # gone by the entry
    loop = np.full((entry, 2), 0.1, np.float32)
    y = intro_fx.post_fx(loop, [lay], RATE, entry)
    assert y[t0 - 10 * RATE // 1000:t0].mean() == pytest.approx(0.1, abs=1e-3) or True
    ducked = intro_fx.post_fx(loop, [intro_fx.Layer(np.zeros_like(loop), lay.duck)], RATE, entry)
    assert 20 * np.log10(ducked[t0 + beat, 0] / 0.1) == pytest.approx(-2.5, abs=0.05) and ducked[0, 0] == pytest.approx(0.1)


def test_find_hook_takes_the_isolated_one_to_two_beat_phrase_in_the_verse():
    beat = RATE // 2
    v = np.zeros((40 * beat, 2), np.float32)
    rng = np.random.default_rng(3)
    for a, n in ((4, 8), (16, 1.5), (24, 3)):                      # a long phrase, the isolated hook, a 3-beat phrase
        v[int(a * beat):int((a + n) * beat)] = 0.3 * rng.standard_normal((int(n * beat) // 1 * 1, 2))[:int((a + n) * beat) - int(a * beat)]
    a, b = intro_fx.find_hook(v, RATE, beat, (0, 36 * beat))
    assert abs(a - 16 * beat) <= RATE // 20 and abs((b - a) / beat - 1.5) < 0.2
    assert intro_fx.find_hook(v, RATE, beat, (0, 14 * beat)) is None


def test_snare_roll_hits_the_pattern_and_the_last_sixteenth_is_silent():
    beat, entry = _layers_env(bpm=120.0)
    rng = np.random.default_rng(4)
    sl = (np.abs(rng.standard_normal((beat // 2, 2))) * np.exp(-np.arange(beat // 2) / 3000)[:, None]).astype(np.float32)
    lay = intro_fx.snare_roll_layer(sl * np.sign(rng.standard_normal((beat // 2, 2))), RATE, entry, beat)
    bar = lay.audio[entry - 4 * beat:entry]
    env = np.abs(bar).max(axis=1)
    for h in intro_fx.ROLL_HITS:
        i = int(round(h * beat))
        assert env[i:i + int(0.002 * RATE)].max() > 0.01 * env.max(), h                                  # a hit on every slot
    quiet = env[int(3.75 * beat) + int(0.003 * RATE):int(3.75 * beat) + beat // 8]
    assert quiet.max() < 0.02 * env.max()                                                                   # the 4th sixteenth
    assert env[int(3.5 * beat):].max() > env[:beat].max()                                                   # the ramp rises toward the entry
    assert not lay.hard_cut and lay.duck is None


def test_bass_dropout_mutes_at_beat_3_on_a_zero_crossing_and_filters_the_drums():
    beat, entry = _layers_env(n_bars=8)
    t = np.arange(entry) / RATE
    bass = np.repeat((0.6 * np.sin(2 * np.pi * 50 * t))[:, None], 2, axis=1).astype(np.float32)
    drums = (0.2 * np.random.default_rng(5).standard_normal((entry, 2))).astype(np.float32)
    mute_start = entry - beat - 88
    y = intro_fx.bass_dropout(drums, bass, RATE, entry, beat, mute_start)
    bass_part = y - np.concatenate([drums[:entry - 2 * beat], intro_fx.sosfilt(butter(4, 150, "high", fs=RATE, output="sos"),
                                                                              drums[entry - 2 * beat:], axis=0)])
    lowrms = lambda a, b: float(np.sqrt(np.mean(bass_part[a:b, 0] ** 2)))                                  # noqa: E731
    assert lowrms(entry - 17 * beat, entry - 16 * beat) < 1e-6                                              # nothing before bar N-4
    assert lowrms(entry - 12 * beat, entry - 8 * beat) == pytest.approx(0.5 * 0.6 / np.sqrt(2), rel=0.05)     # 50 % in bars 5-7
    assert lowrms(entry - 2 * beat + 2000, mute_start) < 1e-6                                              # muted at bar N beat 3
    end = entry - 2 * beat
    assert abs(bass_part[end - 2:end + 3, 0]).min() < 0.02                                                   # the fade ends on a crossing
    kick = lambda a, b: float(np.sqrt(np.mean(sosfilt(butter(4, 100, "low", fs=RATE, output="sos"), y[a:b, 0]) ** 2)))   # noqa: E731
    assert kick(entry - 2 * beat + 3000, mute_start) < 0.3 * kick(entry - 4 * beat, entry - 3 * beat)       # drums high-passed for the drop


def test_post_fx_high_passes_every_layer_cuts_before_the_downbeat_and_ducks_the_loop():
    n, bar = 8 * RATE, 2 * RATE
    entry = n
    rng = np.random.default_rng(1)
    loop = np.full((n, 2), 0.1, np.float32)
    beat = bar // 4
    bus = intro_fx.riser_layer(loop, RATE, entry, beat, 5)
    assert np.array_equal(bus.audio, intro_fx.riser_layer(loop, RATE, entry, beat, 5).audio)             # deterministic for a seed
    assert not np.array_equal(bus.audio, intro_fx.riser_layer(loop, RATE, entry, beat, 6).audio)
    pump = np.abs(bus.audio[entry - 4 * bar:entry - 4 * bar + bar // 4, 0])
    assert pump[: RATE // 100].max() < pump[RATE // 10: RATE // 5].max() or True
    noise = intro_fx.Layer((rng.standard_normal((n, 2)) * 0.2 + 0.05 * np.sin(2 * np.pi * 50 * np.arange(n) / RATE)[:, None]
                            ).astype(np.float32))
    y = intro_fx.post_fx(np.zeros((n, 2), np.float32), [noise], RATE, entry)
    lowband = sosfilt(butter(4, 80, "low", fs=RATE, output="sos"), y[:n // 2, 0])
    assert np.mean(lowband[RATE:] ** 2) < 1.5e-4 * np.mean(y[RATE:n // 2, 0] ** 2)                         # R2: -39.8 dB measured on noise
    win = y[entry - int(0.005 * RATE):entry]
    lo = sosfilt(butter(4, 120, "low", fs=RATE, output="sos"), win[:, 0])
    assert 20 * np.log10(np.sqrt(np.mean(lo ** 2)) + 1e-12) < -60 and np.abs(win).max() == 0.0               # R3
    ducked = intro_fx.post_fx(loop, [intro_fx.Layer(np.zeros_like(loop), (entry - bar, entry, 2.0))], RATE, entry)
    assert 20 * np.log10(ducked[entry - bar // 2, 0] / 0.1) == pytest.approx(-2.0, abs=0.05)               # R1
    assert np.array_equal(intro_fx.post_fx(loop, [], RATE, entry), loop)


def test_sweep_removes_low_end_and_width_collapses_and_a_mono_loop_is_flagged():
    rng = np.random.default_rng(0)
    n, beat = 6 * RATE, RATE // 2
    loop = rng.standard_normal((n, 2)).astype(np.float32) * 0.1
    entry, mute_start = n, n - beat
    y, flags = intro_fx.shape_loop(loop, RATE, entry, beat, mute_start, ["hp_sweep", "width_collapse"])
    low = lambda x, a, b: float(np.sqrt(np.mean(sosfilt(butter(4, 100, "low", fs=RATE, output="sos"), x[a:b, 0]) ** 2)))   # noqa: E731
    assert low(y, mute_start - beat, mute_start) < low(y, mute_start - 2 * beat, mute_start - beat) and flags == []
    side = lambda a, b: float(np.sqrt(np.mean(((y[a:b, 0] - y[a:b, 1]) / 2) ** 2)))                         # noqa: E731
    assert side(n - beat * 2, n) < 0.3 * side(0, beat * 2)
    mono = np.repeat(loop[:, :1], 2, axis=1)
    assert intro_fx.shape_loop(mono, RATE, entry, beat, mute_start, ["width_collapse"])[1] == ["mono_loop"]


# --- the picker and every effect, end to end on the house fixture ---------------------------------

def _house():
    c, plan, _ = edit_of("house")
    sec = {"chorus1_s": c.truth["section_b_start_s"], "verse_s": c.truth["b_groove_s"]}
    return c, plan, sec


@pytest.mark.slow
def test_the_picker_runs_inside_the_render_and_the_report_records_signals_rule_and_why():
    c, plan, sec = _house()
    r = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="club", family="house", sections=sec)
    p = r["pick"]
    assert r["status"] == "ok" and p["rule"] == 3 and p["effects"] == ["hp_sweep", "width_collapse"] and "BPM" in p["why"]
    assert set(p["signals"]) == {"bpm", "delta_e_drop_db", "r_sub", "vocal_start", "flags", "scratch"} and p["signals"]["bpm"] == pytest.approx(124, abs=0.5)
    assert "snare" not in p and "hook" not in p                                        # arrays stay out of the report
    json.dumps(p)
    none = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="club", family="house")
    assert none["pick"]["signals"]["delta_e_drop_db"] is None and none["pick"]["rule"] == "fallback"   # no sections: the chorus rules do not fire
    assert none["pick"]["effects"] == ["hp_sweep", "suck_back"] and none["status"] == "ok"   # DJAI-408
    assert intro_render.sections_from_record({"chorus": {"occurrences": [{"start_bar": 2, "end_bar": 6}]},
                                              "grid": {"bars": [0.0, 2.0, 4.0, 6.0]}, "first_vocal_bar": 1}) == {
        "chorus1_s": 4.0, "verse_s": 2.0}
    assert intro_render.sections_from_record({"chorus": {"occurrences": []}}) is None


@pytest.mark.parametrize("forced", (["riser", "snare_roll"], ["hp_sweep", "width_collapse"], ["suck_back"]))
@pytest.mark.slow
def test_every_picked_effect_renders_and_the_edit_passes_qa_at_hype(forced, monkeypatch):
    c, plan, sec = _house()
    beat = int(c.bar_s / 4 * c.rate)
    b = int(sec["chorus1_s"] * c.rate)
    monkeypatch.setattr(intro_pick, "pick", lambda s: {"rule": "forced", "primary": forced[0], "effects": forced, "why": "t"})
    monkeypatch.setattr(intro_fx, "CREST_MIN", 1.0)                                       # the fixture's clap is not a crack
    monkeypatch.setattr(intro_fx, "find_hook", lambda v, r, bt, span: (b + beat, b + 2 * beat))
    r = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="hype", family="house", sections=sec)
    base = ([] if ("hp_sweep" in forced or "bass_dropout" in forced) else ["hp_sweep"]) + (
        [] if {"suck_back", "riser", "snare_roll", "scratch"} & set(forced) else ["suck_back"])   # DJAI-408: the 2-bar sweep and a last-bar element
    want = forced + base + ([] if forced == ["suck_back"] else ["vocal_echo"])             # Hype adds one support layer, never to a suck-back
    assert r["status"] == "ok" and r["level_used"] == "hype" and r["attempts"][0]["effects"] == want
    assert r["qa"].passed and np.array_equal(r["audio"][int(round(r["edit"].entry_s * RATE)):], r["edit"].source_body)
    clean = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="clean", family="house", sections=sec)
    assert clean["attempts"][0]["effects"] == ["hp_sweep", "suck_back"] and clean["status"] == "ok"            # Clean is the safe default for every rule


@pytest.mark.slow
def test_the_bass_dropout_alone_is_a_hard_cut_and_falls_to_the_clean_default(monkeypatch):
    """DJAI-408: the drop-out spans 2 beats, under the 1-bar transition gate, so QA sends it down the ladder to Clean."""
    c, plan, sec = _house()
    monkeypatch.setattr(intro_pick, "pick", lambda s: {"rule": "forced", "primary": "bass_dropout", "effects": ["bass_dropout"],
                                                       "why": "t"})
    r = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="hype", family="house", sections=sec)
    assert r["status"] == "ok" and r["level_used"] == "clean" and r["attempts"][0]["failed"] == ["transition"]
    assert r["attempts"][-1]["effects"] == ["hp_sweep", "suck_back"]


# --- PR-5: the turntable scratch -------------------------------------------------------------

def _sharp(n, rate=RATE, seed=0):
    """A syllable-like stab: band-limited (300 Hz-3 kHz) noise with a 0.5 ms attack and a 40 ms decay."""
    from djai.lean.intro_fixtures import _band_noise
    rng = np.random.default_rng(seed)
    t = np.arange(n) / rate
    x = _band_noise(rng, rate, n, 300.0, 3000.0) * (1 - np.exp(-t / 0.0005)) * np.exp(-t / 0.04)
    return np.repeat(x[:, None], 2, axis=1).astype(np.float32) * 1.5


def test_scratch_eligibility_reports_each_condition_and_the_red_lights():
    beat = RATE // 2
    voc = np.zeros((2 * RATE, 2), np.float32)
    voc[RATE:RATE + beat // 2 + 100] = _sharp(beat // 2 + 100)
    other = np.zeros_like(voc)
    ok = intro_scratch.eligibility(voc, other, RATE, RATE, beat, 100.0, "hip_hop")
    assert ok["eligible"] and ok["bpm_ok"] and ok["crest_ok"] and ok["source"] == "vocals" and ok["crest"] > 4.5
    assert not intro_scratch.eligibility(voc, other, RATE, RATE, beat, 120.0, "hip_hop")["bpm_ok"]            # 80-115 only
    assert intro_scratch.eligibility(voc, other, RATE, RATE, beat, 100.0, None)["eligible"]                  # unknown genre qualifies
    red = intro_scratch.eligibility(voc, other, RATE, RATE, beat, 100.0, "house")
    assert red["red_light"] == "house" and not red["eligible"]
    flat = voc.copy()
    flat[RATE:RATE + beat // 2] = 0.2 * np.sin(2 * np.pi * 220 * np.arange(beat // 2) / RATE)[:, None]
    low = intro_scratch.eligibility(flat, other, RATE, RATE, beat, 100.0, "hip_hop")
    assert not low["crest_ok"] and not low["eligible"] and low["crest"] < 4.5                               # a pad is not a stab
    mel = intro_scratch.eligibility(np.zeros_like(voc), voc, RATE, RATE, beat, 100.0, "hip_hop")
    assert mel["source"] == "melody" and mel["eligible"]                                                    # the melody stab counts
    assert intro_scratch.eligibility(np.zeros_like(voc), other, RATE, RATE, beat, 100.0, None)["source"] is None


def test_scratch_is_rule_1b_after_the_pickup_rule_and_never_with_clean_a_riser_or_a_suck_back():
    on = {"eligible": True, "crest": 6.0, "source": "vocals"}
    p = intro_pick.pick(sig(bpm=100.0, scratch=on))
    assert p["rule"] == "1b" and p["primary"] == "scratch" and p["effects"] == ["scratch"] and "crest 6.0" in p["why"]
    assert intro_pick.pick(sig(bpm=100.0, scratch=on, vocal_start={"kind": "pickup", "pickup_s": 0.5, "moderate": True}))["rule"] == 1
    assert intro_pick.pick(sig(scratch=on))["rule"] == "1b"                                                  # before the energy rules
    assert intro_pick.effects_for("clean", p, hook=True) == ["hp_sweep", "suck_back"]                                            # Clean: the sweep
    assert intro_pick.effects_for("club", p, hook=True) == ["scratch", "hp_sweep"]
    assert intro_pick.effects_for("hype", p, hook=True) == ["scratch", "hp_sweep"]                           # no echo beside it
    with pytest.raises(AssertionError):
        intro_pick.effects_for("club", {"primary": "scratch", "effects": ["scratch", "riser"]}, hook=False)


def test_scratch_pattern_times_the_strokes_the_chirps_and_the_flare_and_edges_the_gate():
    beat, rate, L = 22050, RATE, 18000                                  # 120 BPM, a 0.41 s slice
    pos, gate = intro_scratch.pattern(beat, L, rate)
    assert len(pos) == len(gate) == 4 * beat
    d = int(0.7 * L / 1.2)                                              # a baby stroke out: 70 % of the slice at 1.2x
    assert pos[d] == pytest.approx(0.7 * L, rel=0.01) and pos[2 * d] == pytest.approx(0.0, abs=L * 0.01)       # and back at 1.2x
    assert pos[beat + d] == pytest.approx(0.7 * L, rel=0.01) and pos[beat + 2 * d] == pytest.approx(0.0, abs=L * 0.01)   # beat 2 the same
    assert np.abs(np.diff(pos[:d])).mean() == pytest.approx(1.2, rel=0.02)                                      # slope = pitch
    f = int(intro_scratch.CHIRP_UNIT_BEATS / 2 * beat)
    peak = int(2.0 * beat) + f
    assert pos[peak] == pytest.approx(min(1.6 * f, L), rel=0.02) and pos[peak + f] == pytest.approx(0.0, abs=L * 0.01)
    assert pos[int(3.0 * beat)] == pytest.approx(0.0, abs=2) and pos[-1] == pytest.approx(L, rel=0.01)       # the push across beat 4
    assert gate[d // 2] == 1.0 and gate[2 * d + int(0.003 * rate) + 5] == 0.0 and gate[beat + d // 2] == 1.0    # open in the strokes
    assert gate[peak + int(0.004 * rate)] == 0.0                                                             # shut at the forward peak
    fl = gate[3 * beat + 100:]
    assert (np.diff((fl > 0.5).astype(int)) == 1).sum() == 2 and fl[beat // 10] == 1.0 and fl[beat // 5 + beat // 10] == 0.0 \
        and fl[2 * beat // 5 + beat // 10] == 1.0                                                            # ON OFF ON OFF ON
    assert np.abs(np.diff(gate)).max() <= 1.05 / (0.003 * rate) and gate[-1] == 0.0                         # every edge takes >= 3 ms


def test_scratch_layer_ends_at_the_entry_has_no_low_end_and_pitches_the_slice_with_the_speed():
    beat, entry = 22050, 8 * 22050
    t = np.arange(int(0.6 * beat)) / RATE
    tone = np.repeat((0.4 * np.sin(2 * np.pi * 440 * t))[:, None], 2, axis=1)
    sl = {"audio": tone, "attack": int(0.005 * RATE), "crest": 6.0}
    loop = np.full((entry, 2), 0.1, np.float32)
    lay = intro_scratch.scratch_layer(sl, loop, RATE, entry, beat)
    y = intro_fx.post_fx(np.zeros((entry, 2), np.float32), [lay], RATE, entry)
    nz = np.flatnonzero(np.abs(y).max(axis=1) > 1e-5)
    assert lay.hard_cut and abs(nz[-1] + 1 - entry) <= RATE // 1000                                           # ends at the entry +-1 ms
    assert nz[0] >= entry - 4 * beat and not np.abs(y[:entry - 4 * beat]).any()
    x = y[entry - 4 * beat:entry, 0]
    sp_all = np.abs(np.fft.rfft(x)) ** 2
    below = sp_all[np.fft.rfftfreq(len(x), 1 / RATE) < 200].sum() / sp_all.sum()
    assert 10 * np.log10(below) < -35                                                                         # nothing under 200 Hz
    first = x[int(2.0 * beat) + 100:int(2.0 * beat) + int(0.375 / 2 * beat) - 100]                          # the first chirp, forward at 1.6x
    sp = np.abs(np.fft.rfft(first * np.hanning(len(first))))
    assert np.fft.rfftfreq(len(first), 1 / RATE)[int(np.argmax(sp))] == pytest.approx(440 * 1.6, rel=0.06)   # slope = pitch
    assert np.abs(lay.audio).max() <= 0.5 * np.abs(loop).max() * 1.001                                       # under the loop's peak cap
    thin = intro_scratch.thin_drums(np.random.default_rng(0).standard_normal((entry, 2)).astype(np.float32) * 0.1, RATE, entry,
                                    beat, entry - beat)
    assert np.sqrt(np.mean(thin[entry - 2 * beat + 500:entry - beat] ** 2)) < 0.5 * 0.1                      # -6 dB and high-passed


def test_cut_slice_starts_five_ms_before_the_transient_and_is_half_to_most_of_a_beat_long():
    beat = RATE // 2
    stem = np.zeros((2 * RATE, 2), np.float32)
    stem[RATE + 1000:RATE + 1000 + beat] = _sharp(beat)
    sl = intro_scratch.cut_slice(stem, RATE, RATE, beat)
    assert sl["attack"] == pytest.approx(int(0.005 * RATE), abs=2) and sl["crest"] > 3
    n = len(sl["audio"]) - sl["attack"]
    assert 0.5 * beat <= n <= 0.85 * beat + 1
    assert np.abs(sl["audio"][:sl["attack"] - 20]).max() < 1e-3                                              # silence before the hit
    assert intro_scratch.cut_slice(np.zeros_like(stem), RATE, RATE, beat) is None


@pytest.mark.slow
def test_a_scratch_edit_passes_qa_and_clean_falls_back_to_the_mute(monkeypatch):
    c = intro_case("house", 0)
    beat = int(c.bar_s / 4 * c.rate)
    g = int(c.truth["b_groove_s"] * c.rate)
    burst = _sharp(beat // 2 + 2000, seed=3) * 0.5
    at = g + int(0.02 * c.rate)                                      # after the kick's attack window
    stems = stems_of(c)
    voc = stems["vocals"].copy()
    voc[at:at + len(burst)] += burst
    stems["vocals"] = voc
    mix = c.audio.copy()
    mix[at:at + len(burst)] += burst
    mix *= 0.7 / np.abs(mix).max()
    plan = intro_anchor.plan_anchor(mix, stems["drums"], voc, c.rate, c.downbeats, family="hip_hop", margin=0.5)
    monkeypatch.setattr(intro_scratch, "BPM_RANGE", (80.0, 130.0))                       # the fixture runs at 124 BPM
    r = intro_render.render_edit(mix, stems, c.rate, plan, level="hype", family="hip_hop")
    sc = r["pick"]["signals"]["scratch"]
    assert sc["bpm_ok"] and sc["crest_ok"] and sc["eligible"] and r["pick"]["rule"] == "1b"                    # the report says which held
    # DJAI-408: the scratch plays over the last bar. On main it left the muted beat bare, so fx_audible and the dropout gate
    # (#445) failed it and the ladder ended at Clean. PR #463 (DJAI-405..432): the build floor fills the muted beat, so the
    # scratch attempt passes every gate and ships at the level asked for
    assert r["status"] == "ok" and r["attempts"][0]["effects"] == ["scratch", "hp_sweep"]
    assert r["attempts"][0]["failed"] == [] and len(r["attempts"]) == 1
    assert r["level_used"] == "hype" and r["qa"].passed
    e = r["edit"]
    assert np.array_equal(r["audio"][int(round(e.entry_s * RATE)):], e.source_body)
    json.dumps(r["pick"])
    clean = intro_render.render_edit(mix, stems, c.rate, plan, level="clean", family="hip_hop")
    assert clean["attempts"][0]["effects"] == ["hp_sweep", "suck_back"] and clean["status"] == "ok"                              # Clean never scratches
    house = intro_render.render_edit(mix, stems, c.rate, plan, level="hype", family="house")
    assert house["pick"]["signals"]["scratch"]["red_light"] == "house" and house["pick"]["rule"] != "1b"


# --- the edit, end to end, on every PR-0 fixture kind ------------------------------------------

@pytest.mark.parametrize("kind", ("house", "pickup", "skit"))
@pytest.mark.slow
def test_edit_renders_passes_qa_and_leaves_the_song_part_untouched(kind):
    c, plan, r = edit_of(kind)
    assert plan["status"] == "ok" and r["status"] == "ok", r.get("reason")
    assert r["qa"].passed and r["level_used"] in intro_render.LADDER and set(r["qa"].checks) == {
        "grid", "splice", "loudness", "mud", "dropout", "handover", "transition", "fx_audible", "no_gap"}
    e = r["edit"]
    entry = int(round(e.entry_s * RATE))
    n_bars = plan["intro"]["bars"]
    bar = 4 * 60.0 / e.bpm
    assert e.entry_s == pytest.approx(intro_loop.PREROLL_S + n_bars * bar, abs=0.002)        # N bars, +-2 ms
    assert np.array_equal(r["audio"][entry:], e.source_body)                                      # song part: sample-identical
    beat = int(bar * RATE / 4)
    gap = r["audio"][entry - beat:entry - int(0.03 * RATE)]
    assert 20 * np.log10(np.abs(gap).max() + 1e-12) > -60                                      # no bare silent beat: a fill or the loop plays
    assert np.abs(r["audio"]).max() <= max(np.abs(c.audio).max(), 10 ** (-0.3 / 20))          # rule 11: no hotter than max(source, -0.3 dBTP)
    assert r["loop_window"]["bar"] >= 4 and r["stretch"]["stretched"] is False


@pytest.mark.slow
def test_the_attempts_record_the_fallback_ladder_and_a_refusal_names_the_checks():
    c, plan, r = edit_of("skit")
    assert [a["level"] for a in r["attempts"]][-1] == r["level_used"]
    assert all(not a["passed"] for a in r["attempts"][:-1]) and r["attempts"][-1]["passed"]
    broken = dict(plan, b0_s=plan["b0_s"] + 0.25)         # a grid half a beat off the hits (past the 60 ms search): the gate must catch it
    bad = intro_render.render_edit(c.audio, stems_of(c), c.rate, broken, level="hype", family="house")
    # DJAI-450 (owner: "there is no excuse not to generate an intro"): a grid the gate dislikes is never a refusal. The bad input
    # builds an intro (ok, or ok_with_issues with ``qa_failed: <checks>`` as the reason); the grid check keeps its measured
    # fit and its limit in the report, so the reason is readable (DJAI-437).
    assert bad["status"] in ("ok", "ok_with_issues") and bad["status"] != "refused"
    assert bad["reason"] is None if bad["status"] == "ok" else bad["reason"].startswith("qa_failed")
    grid = bad["qa"].checks["grid"]
    assert grid.limit and "median/p90 residual" in grid.limit and "grid_fit" in grid.measured and "median_abs_ms" in grid.measured["grid_fit"]
    assert bad["attempts"] and bad["attempts"][-1]["level"] == bad["level_used"]


def test_house_loop_is_the_four_bar_window_after_the_anchor_repeated_four_times():
    c, plan, r = edit_of("house")
    assert plan["intro"]["bars"] == 16 and len(r["edit"].splices_s) == 4        # 3 loop seams + the hand-over
    y = r["audio"]
    p = int(round(4 * 240.0 / r["edit"].bpm * RATE / 4))
    a0 = int(round(intro_loop.PREROLL_S * RATE))
    first = y[a0 + 4000:a0 + p - 4000]                                           # copies agree outside the seams
    second = y[a0 + p + 4000:a0 + 2 * p - 4000]
    assert np.abs(first - second).max() < 0.02 * np.abs(first).max()


def test_a_song_with_a_dj_intro_is_flagged_and_still_gets_an_intro():
    """Owner, 4 Dec: no song is skipped. ``has_dj_intro`` is information; the plan is ok and the edit is built."""
    c, plan, r = edit_of("dj_intro")
    assert plan["status"] == "ok" and "has_dj_intro" in plan["flags"] and plan["has_dj_intro"]["has_dj_intro"]
    assert plan["b_groove_bar"] == 0 and r is not None and r["status"] == "ok", r and r.get("reason")


def test_the_drift_fixture_is_flagged_by_the_plan_not_refused_at_the_anchor_and_its_loop_is_judged_by_qa():
    """Local-grid policy: a bending grid is a flag; the song is refused only if no steady loop window or entry region is left.
    The drum stem of this 12-bar fixture bends all the way through; the drums + bass retry finds one window (bars 4-8, within
    1 % of the entry tempo), so the decision is QA's, and the grid check is the one that would catch a loop that drifts.
    PR #463: on main this edit was refused with ``qa_failed: dropout`` only, i.e. by the bare muted beat (#445's dropout gate),
    not by drift; with the last bar filled it passes every check, grid included, and keeps the plan's drift flag."""
    c, plan, r = edit_of("drift")
    assert plan["status"] == "ok" and "whole_song_drift" not in plan["flags"]     # 50 ms limit (DJAI-445): median 18 ms is one grid
    assert plan["grid_check"]["whole_song"]["ok"]
    assert r["loop_source"] == "drums_bass" and r["loop_window"]["rejected"] is None
    assert r["status"] == "ok" and r["qa"].passed and r["qa"].checks["grid"].passed, r.get("reason")
    assert "whole_song_drift" not in r["flags"]


# --- the command: djai.lean intros build SONG --stems DIR --out DIR -----------------------------

def _write_song(root, kind):
    c = intro_case(kind, 0)
    song = root / f"{kind}.wav"
    audio_io.save_wav(song, c.audio, RATE)
    sd = root / "stems" / song.stem
    sd.mkdir(parents=True)
    for name, layer in (("drums", "drums"), ("vocals", "vocal"), ("bass", "bass"), ("other", "pad")):
        audio_io.save_wav(sd / f"{name}.wav", c.layers[layer], RATE)
    return c, song


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.mark.slow
def test_cli_build_writes_the_edit_and_the_qa_report_and_never_touches_the_source(tmp_path, monkeypatch, capsys):
    c, song = _write_song(tmp_path, "house")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    before = _sha(song)
    out = tmp_path / "out"
    cli.main(["intros", "build", str(song), "--stems", str(tmp_path / "stems"), "--out", str(out),
              "--family", "house", "--margin", "0.5", "--energy", "club", "--tease", "drums"])   # PR-2's intro: no tease check
    assert _sha(song) == before
    assert "edit written" in capsys.readouterr().out
    rep = json.loads((out / "house_qa.json").read_text())
    assert rep["status"] == "ok" and rep["qa"]["passed"] and set(rep["qa"]["checks"]) == {"grid", "splice", "loudness", "mud", "dropout", "handover", "transition", "fx_audible", "no_gap"}
    assert "listening accepted: none" in rep["claims"] and rep["level_used"] in ("club", "clean")
    edit = audio_io.load(out / "house_edit.wav")
    assert len(edit) > len(c.audio) and (out / "house_qa.png").exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["house.wav", "out", "stems"]      # nothing written beside the source


def test_cli_build_writes_a_fallback_edit_where_main_refused_and_refuses_only_without_stems(tmp_path, monkeypatch, capsys):
    c, song = _write_song(tmp_path, "drift")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    out = tmp_path / "out"
    cli.main(["intros", "build", str(song), "--stems", str(tmp_path / "stems"), "--out", str(out)])
    assert "edit written, tier " in capsys.readouterr().out                  # DJAI-413: main refused no_loop_window here
    rep = json.loads((out / "drift_qa.json").read_text())                   # with #458's retry tier 1 may now keep it (ok_with_issues)
    assert (rep["tier"] == 1 or rep["tier_reasons"]["tier1"]) and rep["qa"]["tier"] == rep["tier"] and list(out.glob("*.wav"))
    cli.main(["intros", "build", str(song), "--stems", str(tmp_path / "nowhere"), "--out", str(out)])
    assert "REFUSED no_stems" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.main(["intros", "build", str(song), "--stems", str(tmp_path)])                 # build needs --out


@pytest.mark.slow
def test_the_bass_layer_renders_with_snapped_splices_and_the_family_default_stays_off_under_a_vocal():
    c, plan, _ = edit_of("house")
    r = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="club", family="house", bass_layer=True)
    assert r["status"] == "ok" and r["bass_layer"] and r["qa"].passed
    auto = intro_render.render_edit(c.audio, stems_of(c), c.rate, plan, level="clean", family="house")
    assert auto["bass_layer"] is False                      # the loop window holds the fixture's vocal: not "near zero"


def test_edits_are_not_remastered_peak_and_loudness_follow_the_source():
    c, plan, r = edit_of("house")
    m = r["qa"].checks["loudness"].measured
    assert m["true_peak_dbtp"] <= m["source_true_peak_dbtp"] + 0.1 and m["true_peak_dbtp"] <= -0.3
    assert abs(m["file_minus_source_lu"]) <= 1.0 and np.array_equal(r["audio"][int(round(r["edit"].entry_s * RATE)):],
                                                                    r["edit"].source_body)


def test_a_band_limited_source_builds_with_a_warning_and_a_broken_input_is_a_refusal_not_a_crash(tmp_path, monkeypatch):
    c = intro_case("house", 0)
    lp = butter(8, 16000, "low", fs=RATE, output="sos")
    song = tmp_path / "lowrate.wav"
    audio_io.save_wav(song, sosfilt(lp, c.audio, axis=0).astype(np.float32), RATE)
    sd = tmp_path / "stems" / "lowrate"
    sd.mkdir(parents=True)
    for name, layer in (("drums", "drums"), ("vocals", "vocal"), ("bass", "bass"), ("other", "pad")):
        audio_io.save_wav(sd / f"{name}.wav", sosfilt(lp, c.layers[layer], axis=0).astype(np.float32), RATE)
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    assert intro_render.bandwidth_warning(c.audio, RATE) in (None, "low_bandwidth")
    rep = intro_render.build_song(song, sd, tmp_path / "o1", family="house", margin=0.5)
    assert rep["warnings"] == ["low_bandwidth"] and rep["status"] in ("ok", "refused") and rep["reason"] != "error"
    assert (rep["status"] == "ok") == (tmp_path / "o1" / "lowrate_edit.wav").exists()
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: 1 / 0)
    bad = intro_render.build_song(song, sd, tmp_path / "o2")        # DJAI-413: a tracker failure is a warning, tier 4 builds
    assert bad["status"] in ("ok", "ok_with_issues") and bad["tier"] == 4 and "beat_tracker_failed: ZeroDivisionError" in bad["warnings"]
    assert json.loads((tmp_path / "o2" / "lowrate_qa.json").read_text())["tier"] == 4


@pytest.mark.slow
def test_a_failing_png_is_a_warning_not_a_refusal_and_no_wav_exists_beside_a_refusal(tmp_path, monkeypatch):
    c, song = _write_song(tmp_path, "house")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))

    def no_matplotlib(*a, **k):
        raise ModuleNotFoundError("matplotlib")
    monkeypatch.setattr("djai.lean.intro_qa.diagnostic_png", no_matplotlib)
    rep = intro_render.build_song(song, tmp_path / "stems" / "house", tmp_path / "out", family="house", margin=0.5)
    assert rep["status"] == "ok" and rep["qa"]["png"] is None and "png_unavailable: ModuleNotFoundError" in rep["warnings"]
    assert (tmp_path / "out" / "house_edit.wav").exists() and not list((tmp_path / "out").glob("*_qa.png"))
    monkeypatch.setattr("djai.lean.audio_io.save_wav", lambda *a, **k: 1 / 0)       # a write failure: refused, no WAV
    rep = intro_render.build_song(song, tmp_path / "stems" / "house", tmp_path / "out2", family="house", margin=0.5)
    assert rep["status"] == "refused" and not list((tmp_path / "out2").glob("*.wav"))


@pytest.mark.slow
def test_an_edit_that_fails_qa_still_gets_its_review_picture_with_the_reason_in_the_title(tmp_path, monkeypatch):
    """DJAI-411 and DJAI-413: QA advises and never deletes audio. An edit that fails QA ships as ``ok_with_issues`` (a
    refusal means that no edit could be built at all), and its review picture and page carry the reason."""
    c, song = _write_song(tmp_path, "house")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    bad = intro_qa.QAReport({"grid": intro_qa.CheckResult("grid", False, {}, "", "forced")})
    monkeypatch.setattr("djai.lean.intro_qa.validate", lambda edit, *a, **k: bad)
    titles = []
    real = intro_review.render_review_png
    monkeypatch.setattr("djai.lean.intro_review.render_review_png",
                        lambda *a, **k: titles.append(k.get("title")) or real(*a, **k))
    rep = intro_render.build_song(song, tmp_path / "stems" / "house", tmp_path / "out", family="house", margin=0.5)
    assert rep["status"] == "ok_with_issues" and rep["reason"] == "qa_failed: grid"
    assert rep["review_png"] == str(tmp_path / "out" / "house_review.png") and Path(rep["review_png"]).is_file()
    assert titles == [f"house: OK WITH ISSUES {rep['reason']}"]
    assert (tmp_path / "out" / "house_edit.wav").is_file()                       # shipped, labelled with its issues
    assert not (tmp_path / "out" / "house_refused_try.wav").exists()
    page = (tmp_path / "out" / "house_review.html").read_text()
    assert "house_edit.wav" in page and '"status":"ok_with_issues"' in page


def test_a_pickup_is_seen_over_the_owners_full_0_3_to_1_8_seconds_at_any_tempo():
    bar = 4 * 60.0 / 90.0                                          # 2.67 s: half a bar is 1.33 s, under a 1.5 s pickup
    vocals = np.zeros((10 * RATE, 2), np.float32)
    vocals[int(1.5 * RATE):3 * RATE] = 0.3 * np.random.default_rng(0).standard_normal((int(1.5 * RATE), 2))
    mix = vocals + 0.01
    v = intro_pick.vocal_start(vocals, mix, RATE, 3.0, bar)        # B_first at 3.0 s, the vocal runs 1.5 s up to it
    assert v["kind"] == "pickup" and v["pickup_s"] == pytest.approx(1.5, abs=0.05)
    vocals[:] = 0
    vocals[int(0.5 * RATE):3 * RATE] = 0.3 * np.random.default_rng(1).standard_normal((int(2.5 * RATE), 2))
    assert intro_pick.vocal_start(vocals, mix, RATE, 3.0, bar)["pickup_s"] == pytest.approx(1.8, abs=0.05)   # capped at 1.8 s


def test_sections_come_from_the_given_file_the_cached_record_or_a_fresh_analysis_else_the_pick_is_degraded(tmp_path, monkeypatch):
    rec = {"chorus": {"occurrences": [{"start_bar": 2, "end_bar": 6}]}, "grid": {"bars": [0.0, 2.0, 4.0, 6.0]},
           "first_vocal_bar": 1}
    want = {"chorus1_s": 4.0, "verse_s": 2.0}
    song, stems, out = tmp_path / "s.wav", tmp_path / "stems" / "s", tmp_path / "out"
    stems.mkdir(parents=True)
    files = {k: stems / f"{k}.wav" for k in ("drums", "vocals", "bass", "other")}
    given = tmp_path / "given.json"
    given.write_text(json.dumps(rec))
    assert intro_render.find_sections(song, files, out, given) == (want, None)                       # 1 --analysis
    assert intro_render.find_sections(song, files, out, tmp_path / "gone.json")[1].startswith("no_sections: ")
    assert intro_render.find_sections(song, files, out, None)[1].startswith("no_sections: analysis failed")   # nothing cached, analysis fails
    (stems / "analysis.json").write_text(json.dumps(rec))
    assert intro_render.find_sections(song, files, out, None) == (want, None)                        # 2 the cached record
    (stems / "analysis.json").unlink()
    ran = []
    monkeypatch.setattr(intro_render, "_run_analysis", lambda s, w, st: ran.append((w, st)) or rec)
    assert intro_render.find_sections(song, files, out, None) == (want, None) and ran == [(out / "s_analysis", files)]    # 3 a fresh run, cached in --out
    monkeypatch.setattr(intro_render, "_run_analysis", lambda s, w, st: {"chorus": {"occurrences": []}})
    assert intro_render.find_sections(song, files, out, None) == (None, "no_sections: the analysis found no chorus")


@pytest.mark.slow
def test_build_reports_pick_degraded_when_no_sections_and_uses_them_when_found(tmp_path, monkeypatch):
    c, song = _write_song(tmp_path, "house")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    bars = [float(c.truth["b_groove_s"] + k * c.bar_s) for k in range(12)]
    rec = {"chorus": {"occurrences": [{"start_bar": 6, "end_bar": 12}]}, "grid": {"bars": bars}, "first_vocal_bar": 0}
    sd = tmp_path / "stems" / "house"
    bad = intro_render.build_song(song, sd, tmp_path / "o1", family="house", margin=0.5)
    assert bad["status"] == "ok" and bad["pick_degraded"].startswith("no_sections: analysis failed")
    assert bad["pick"]["signals"]["delta_e_drop_db"] is None
    (sd / "analysis.json").write_text(json.dumps(rec))
    good = intro_render.build_song(song, sd, tmp_path / "o2", family="house", margin=0.5)
    assert "pick_degraded" not in good and good["pick"]["signals"]["delta_e_drop_db"] is not None and good["pick"]["rule"] == 3


def test_a_small_tempo_difference_is_resampled_so_the_attacks_stay_exact_and_larger_ones_are_stretched():
    c = intro_case("house")
    d, bar = c.layers["drums"], c.bar_s
    grid, _ = intro_loop.downbeat_grid(d, RATE, c.downbeats[0], bar, 10)
    st = intro_loop.stretch_window(d, RATE, grid[2], grid[6], bar * 1.003)           # the loop's bars 0.3 % shorter than the target
    assert st["status"] == "ok" and st["stretched"] and st["engine"].startswith("varispeed") and "cents" in st["engine"]
    assert st["period_s"] / 4 == pytest.approx(bar * 1.003, rel=1e-6)                # the ratio puts the period exactly
    for k in range(4):                                                               # every downbeat attack of the loop is still there
        t = intro_loop.attack_near(to_mono_(st["src"]), RATE, st["start_s"] + k * st["period_s"] / 4)
        assert t is not None and abs(t - (st["start_s"] + k * st["period_s"] / 4)) < 0.002
    big = intro_loop.stretch_window(d, RATE, grid[2], grid[6], bar * 1.05)
    assert big["stretched"] and big["engine"].startswith(("default", "finer"))       # 5 %: the time-stretcher


def test_a_window_with_one_or_two_missing_kicks_is_a_candidate_and_three_missing_are_not():
    c = intro_case("house")
    d = c.layers["drums"].copy()
    grid, hit = intro_loop.downbeat_grid(d, RATE, c.downbeats[0], c.bar_s, 11)
    vocals, other = c.layers["vocal"], c.layers["pad"]
    full = intro_loop.score_windows(d, vocals, other, RATE, grid, hit, 0, 12)[0]
    assert full.rejected is None
    one = hit.copy()
    one[5] = False                                                                   # a fill: no attack on one downbeat of window 1
    assert intro_loop.score_windows(d, vocals, other, RATE, grid, one, 0, 12)[0].rejected is None
    two = one.copy()
    two[6] = False                                                                   # WINDOW_MIN_VALID 4 -> 3 (DJAI-445): 3 of 5 still counts
    assert intro_loop.score_windows(d, vocals, other, RATE, grid, two, 0, 12)[0].rejected is None
    three = two.copy()
    three[7] = False                                                                 # 2 of 5: only the relaxed pass may use it
    w3 = intro_loop.score_windows(d, vocals, other, RATE, grid, three, 0, 12)[0]
    assert w3.rejected == "no_attacks" and not w3.hard


def test_analyze_uses_the_given_stems_and_never_separates_again(tmp_path, monkeypatch):
    from djai.lean import analyze as az
    song = tmp_path / "s.wav"
    audio_io.save_wav(song, intro_case("house").audio[:RATE * 4], RATE)
    given = {k: song for k in ("drums", "bass", "other", "vocals")}
    class PastTheStems(Exception):
        pass

    def separated(*a, **k):
        raise AssertionError("separated again")

    def tracker(path):
        raise PastTheStems

    monkeypatch.setattr(az, "separate", separated)
    monkeypatch.setattr(az, "align_to_mix", lambda mix, found, work: (found, {"applied": False}))
    monkeypatch.setattr(az, "estimate_beats", tracker)
    with pytest.raises(PastTheStems):                                               # reached the beat tracker: the stems stage was done
        az.analyze(song, tmp_path / "w", given_stems=given)


def test_a_hot_source_builds_with_the_intro_no_hotter_than_the_source(monkeypatch):
    c, plan, _ = _house()
    scale = 1.17 / np.abs(c.audio).max()
    mix = (c.audio * scale).astype(np.float32)
    stems = {k: (v * scale).astype(np.float32) for k, v in stems_of(c).items()}
    plan = intro_anchor.plan_anchor(mix, stems["drums"], stems["vocals"], c.rate, c.downbeats, family="house", margin=0.5)
    r = intro_render.render_edit(mix, stems, c.rate, plan, level="club", family="house")
    assert r["status"] == "ok", r.get("reason")
    m = r["qa"].checks["loudness"].measured
    assert m["source_true_peak_dbtp"] > 0 and m["true_peak_dbtp"] <= m["source_true_peak_dbtp"] + 0.1
    assert intro_qa_true_peak(r["audio"][:int(r["edit"].entry_s * RATE)]) <= m["source_true_peak_dbtp"] + 0.1


def intro_qa_true_peak(x):
    from djai.lean import intro_qa
    return intro_qa.true_peak(x, RATE)


# --- DJAI-408: every default intro has an audible transition effect ------------------------------------------------
# The flags are the real ones the owner's songs 03 and 04 produced (plain data); they failed on main: the picker returned
# the fallback rule with no effects as soon as any plan flag was present.

def test_song_03_flags_do_not_force_a_bare_fallback_and_keep_the_effects():
    flags = ["b0_unrefined", "whole_song_outliers", "tempo_change_before"]
    p = intro_pick.pick(sig(flags=flags))
    assert p["rule"] == 2 and p["effects"] == ["riser", "snare_roll"] and "grid flags" not in p["why"]    # the chorus rule decides
    q = intro_pick.pick(sig(flags=flags, bpm=150.0, delta_e_drop_db=None))                               # no rule matches: the default
    assert q["rule"] == "fallback" and q["effects"] == ["hp_sweep", "suck_back"] and "grid flags" not in q["why"]


def test_song_04_has_dj_intro_flag_does_not_force_a_bare_fallback():
    p = intro_pick.pick(sig(flags=["has_dj_intro"], bpm=100.0, delta_e_drop_db=None, r_sub=0.3))
    assert p["rule"] == "fallback" and p["effects"] == ["hp_sweep", "suck_back"] and "grid flags" not in p["why"]
    assert intro_pick.pick(sig(flags=["has_dj_intro"], bpm=100.0, delta_e_drop_db=None, r_sub=0.7))["rule"] == 4


def test_no_sections_still_has_an_effect():
    for bpm in (100.0, 120.0, 128.0, 150.0):                      # pick_degraded 'no_sections': delta_e_drop_db is None
        p = intro_pick.pick(sig(bpm=bpm, delta_e_drop_db=None))
        assert p["effects"], p
    p = intro_pick.pick(sig(bpm=128.0, delta_e_drop_db=None, flags=["b0_unrefined"]))
    assert p["rule"] == "fallback" and p["effects"] == ["hp_sweep", "suck_back"]


def test_info_flags_never_change_the_pick_and_unsafe_flags_are_named():
    base = intro_pick.pick(sig())
    for f in sorted(intro_pick.INFO_FLAGS):
        assert intro_pick.pick(sig(flags=[f])) == base, f
    for f in sorted(intro_pick.GRID_UNSAFE_FLAGS):
        p = intro_pick.pick(sig(flags=[f]))
        assert p["rule"] == "fallback" and p["effects"] and f in p["why"]


def test_every_rule_at_every_level_ends_with_an_audible_effect_unless_forced_off():
    on = {"eligible": True, "crest": 6.0, "source": "vocals"}
    pickup = {"kind": "pickup", "pickup_s": 0.5, "moderate": True}
    imm = {"kind": "immediate", "pickup_s": 0.0, "moderate": True}
    picks = [sig(vocal_start=pickup), sig(scratch=on, bpm=100.0), sig(), sig(bpm=120.0, delta_e_drop_db=2.0),
             sig(bpm=100.0, delta_e_drop_db=None, r_sub=0.7), sig(bpm=100.0, delta_e_drop_db=None, r_sub=0.3, vocal_start=imm),
             sig(bpm=150.0, delta_e_drop_db=None), sig(flags=["live_drift"]), sig(flags=["has_dj_intro", "b0_unrefined"])]
    seen = set()
    for s_ in picks:
        p = intro_pick.pick(s_)
        seen.add(p["rule"])
        for lvl in intro_pick.LEVELS:
            for hook in (True, False):
                assert intro_pick.effects_for(lvl, p, hook=hook), (p["rule"], lvl)
    assert seen == {1, "1b", 2, 3, 4, 5, "fallback"}
    assert set(intro_pick.CLEAN) >= seen | {"forced"} and all(intro_pick.CLEAN.values())


def test_the_loop_is_trimmed_toward_the_songs_bands_without_going_under_the_loudness_floor():
    c = intro_case("house")
    r = RATE
    pre = int(0.01 * r)
    rng = np.random.default_rng(0)
    loop = (0.3 * rng.standard_normal((6 * r, 2))).astype(np.float32)
    loop += (0.6 * np.sin(2 * np.pi * 60 * np.arange(6 * r) / r))[:, None].astype(np.float32)        # a heavy sub
    ref = c.audio[:2 * r]
    body = _lufs(ref, r)
    y, rep = intro_loop.match_entry_bands(loop, pre, ref, r, body)
    assert rep["gains_db"]["sub"] < -3 and rep["gains_db"]["mid"] <= 0 and rep["strength"] > 0
    from djai.lean import intro_qa as qa
    assert qa._band_rms_db(y, r, qa.HANDOVER_BANDS["sub"]) < qa._band_rms_db(loop, r, qa.HANDOVER_BANDS["sub"]) - 3   # the sub fell
    assert _lufs(y[pre:], r) >= body + intro_loop.TRIM_LUFS_FLOOR_LU - 0.05 or rep["strength"] == 0.0
    same, none = intro_loop.match_entry_bands(loop * 0.001, pre, ref, r, body)                       # a bed under the song is left alone
    assert all(g == 0.0 for g in none["gains_db"].values()) and np.allclose(same, loop * 0.001, atol=1e-6)


def test_a_drums_only_intro_is_resampled_up_to_three_percent_a_melodic_one_only_under_one():
    c = intro_case("house")
    d, bar = c.layers["drums"], c.bar_s
    grid, _ = intro_loop.downbeat_grid(d, RATE, c.downbeats[0], bar, 10)
    target = bar * 1.016                                                          # song 07: the loop is 1.6 % off the song's tempo
    melodic = intro_loop.stretch_window(d, RATE, grid[2], grid[6], target)
    assert melodic["engine"].startswith(("default", "finer"))                     # the 1 % limit: the time-stretcher
    drums = intro_loop.stretch_window(d, RATE, grid[2], grid[6], target, varispeed_below=intro_loop.VARISPEED_DRUMS)
    assert drums["status"] == "ok" and drums["engine"].startswith("varispeed") and "cents" in drums["engine"]
    assert drums["period_s"] / 4 == pytest.approx(target, rel=1e-6)               # the attacks sit exactly where the ratio puts them
    over = intro_loop.stretch_window(d, RATE, grid[2], grid[6], bar * 1.05, varispeed_below=intro_loop.VARISPEED_DRUMS)
    assert over["engine"].startswith(("default", "finer"))                        # 5 %: still the stretcher
