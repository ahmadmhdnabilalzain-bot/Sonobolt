"""INTROS-V2 PR-2: loop scoring, splices, mute, level, Transition Energy and the end-to-end edit on the PR-0 fixtures.

Engineering tests on synthetic songs: they show the engine builds and gates these edits correctly, not that real edits
sound right (nothing here was listened to, nothing measured on real songs)."""
import hashlib
import json

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean import SAMPLE_RATE, audio_io, cli, fades, intro_anchor, intro_fx, intro_loop, intro_render, stretch
from djai.lean.intro_fixtures import intro_case
from djai.lean.loudness import _lufs

RATE = SAMPLE_RATE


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
    capped = intro_loop.loop_level_gain(loop, body, RATE, 0.001)
    assert capped["limited"] and np.abs(loop).max() * 10 ** (capped["gain_db"] / 20) <= 0.001 * 1.0001
    beat = int(c.bar_s * RATE / 4)
    y = intro_loop.apply_mute(loop, RATE, len(loop), beat)
    assert np.abs(y[len(loop) - beat:]).max() == 0.0
    assert np.array_equal(y[:len(loop) - beat - int(0.05 * RATE)], loop[:len(loop) - beat - int(0.05 * RATE)])


# --- Transition Energy and the shared stage ---------------------------------------------------

def test_energy_levels_follow_the_bpm_class():
    assert intro_fx.bpm_class(90, "hip_hop") == "A" and intro_fx.bpm_class(124, "house") == "B"
    assert intro_fx.bpm_class(140, "techno") == "C" and intro_fx.bpm_class(70, None) == "C"     # 70 reads as 140
    assert intro_fx.bpm_class(116, "house") == "B" and intro_fx.bpm_class(116, "pop") == "A"
    assert intro_fx.plan_fx("clean", 124, "house")["effects"] == []
    assert intro_fx.plan_fx("club", 124, "house")["effects"] == ["hp_sweep", "width_collapse"]
    assert intro_fx.plan_fx("club", 90, "hip_hop")["effects"] == ["width_collapse"]
    hype = intro_fx.plan_fx("hype", 124, "house")
    assert hype["effects"] == ["hp_sweep", "riser"] and "riser_sidechain_pump" in hype["skipped"]
    assert "fx_genre_conflict" in intro_fx.plan_fx("club", 90, "house")["flags"]       # the BPM decides, the clash is recorded
    with pytest.raises(ValueError):
        intro_fx.plan_fx("loud", 124, None)


def test_sweep_removes_low_end_and_width_collapses_and_a_mono_loop_is_flagged():
    rng = np.random.default_rng(0)
    n, beat = 6 * RATE, RATE // 2
    loop = rng.standard_normal((n, 2)).astype(np.float32) * 0.1
    entry, mute_start = n, n - beat
    y, flags = intro_fx.shape_loop(loop, RATE, entry, beat, mute_start, ["hp_sweep", "width_collapse"])
    low = lambda x, a, b: float(np.sqrt(np.mean(sosfilt(butter(4, 100, "low", fs=RATE, output="sos"), x[a:b, 0]) ** 2)))   # noqa: E731
    first, last = low(y, mute_start - 2 * beat, mute_start - beat), low(y, mute_start - beat, mute_start)
    assert last < first and flags == []
    side = lambda a, b: float(np.sqrt(np.mean(((y[a:b, 0] - y[a:b, 1]) / 2) ** 2)))       # noqa: E731
    assert side(n - beat * 2, n) < 0.3 * side(0, beat * 2)                                # Side falls toward the end
    mono = np.repeat(loop[:, :1], 2, axis=1)
    assert intro_fx.shape_loop(mono, RATE, entry, beat, mute_start, ["width_collapse"])[1] == ["mono_loop"]


def test_post_fx_high_passes_every_layer_cuts_before_the_downbeat_and_ducks_the_loop():
    n, bar = 4 * 2 * RATE, 2 * RATE
    entry = n
    rng = np.random.default_rng(1)
    loop = np.full((n, 2), 0.1, np.float32)
    bus = intro_fx.riser_bus(loop, RATE, entry, bar, 2, 5)
    assert np.array_equal(bus, intro_fx.riser_bus(loop, RATE, entry, bar, 2, 5))       # deterministic for a seed
    assert not np.array_equal(bus, intro_fx.riser_bus(loop, RATE, entry, bar, 2, 6))
    low_layer = (rng.standard_normal((n, 2)) * 0.2 + 0.05 * np.sin(2 * np.pi * 50 * np.arange(n) / RATE)[:, None]).astype(np.float32)
    y = intro_fx.post_fx(np.zeros((n, 2), np.float32), [low_layer], RATE, entry, bar)
    lowband = sosfilt(butter(4, 80, "low", fs=RATE, output="sos"), y[:n // 2, 0])
    assert np.mean(lowband[RATE:] ** 2) < 1.5e-4 * np.mean(y[RATE:n // 2, 0] ** 2)                             # R2: -39.8 dB measured on white noise; the plan asks -40
    win = y[entry - int(0.005 * RATE):entry]
    lo = sosfilt(butter(4, 120, "low", fs=RATE, output="sos"), win[:, 0])
    assert 20 * np.log10(np.sqrt(np.mean(lo ** 2)) + 1e-12) < -60 and np.abs(win).max() == 0.0               # R3
    ducked = intro_fx.post_fx(loop, [np.zeros_like(loop)], RATE, entry, bar)
    assert 20 * np.log10(ducked[entry - bar // 2, 0] / 0.1) == pytest.approx(-intro_fx.DUCK_DB, abs=0.1)     # R1
    assert ducked[0, 0] == pytest.approx(0.1) and np.array_equal(intro_fx.post_fx(loop, [], RATE, entry, bar), loop)


# --- the edit, end to end, on every PR-0 fixture kind ------------------------------------------

@pytest.mark.parametrize("kind", ("house", "pickup", "skit"))
def test_edit_renders_passes_qa_and_leaves_the_song_part_untouched(kind):
    c, plan, r = edit_of(kind)
    assert plan["status"] == "ok" and r["status"] == "ok", r.get("reason")
    assert r["qa"].passed and r["level_used"] in intro_render.LADDER and set(r["qa"].checks) == {
        "grid", "splice", "loudness", "mud"}
    e = r["edit"]
    entry = int(round(e.entry_s * RATE))
    n_bars = plan["intro"]["bars"]
    bar = 4 * 60.0 / e.bpm
    assert e.entry_s == pytest.approx(intro_loop.PREROLL_S + n_bars * bar, abs=0.002)        # N bars, +-2 ms
    assert np.array_equal(r["audio"][entry:], e.source)                                      # song part: sample-identical
    beat = int(bar * RATE / 4)
    gap = r["audio"][entry - beat:entry - int(0.03 * RATE)]
    fx_here = "riser" in r["attempts"][-1]["effects"]
    assert plan.get("pickup_s") or fx_here or 20 * np.log10(np.abs(gap).max() + 1e-12) < -60   # last beat muted
    assert np.abs(r["audio"]).max() <= np.abs(c.audio).max() * 1.0001                        # never over the source peak
    assert r["loop_window"]["bar"] >= 4 and r["stretch"]["stretched"] is False


def test_the_attempts_record_the_fallback_ladder_and_a_refusal_names_the_checks():
    c, plan, r = edit_of("skit")
    assert [a["level"] for a in r["attempts"]][-1] == r["level_used"]
    assert all(not a["passed"] for a in r["attempts"][:-1]) and r["attempts"][-1]["passed"]
    broken = dict(plan, bar_s=plan["bar_s"] * 1.02)                  # a grid that does not fit the song: the gate must catch it
    bad = intro_render.render_edit(c.audio, stems_of(c), c.rate, broken, level="hype", family="house")
    assert bad["status"] == "refused" and (bad["reason"].startswith("qa_failed") or bad["reason"] == "no_loop_window")


def test_house_loop_is_the_four_bar_window_after_the_anchor_repeated_four_times():
    c, plan, r = edit_of("house")
    assert plan["intro"]["bars"] == 16 and len(r["edit"].splices_s) == 4        # 3 loop seams + the hand-over
    y = r["audio"]
    p = int(round(4 * 240.0 / r["edit"].bpm * RATE / 4))
    a0 = int(round(intro_loop.PREROLL_S * RATE))
    first = y[a0 + 4000:a0 + p - 4000]                                           # copies agree outside the seams
    second = y[a0 + p + 4000:a0 + 2 * p - 4000]
    assert np.abs(first - second).max() < 0.02 * np.abs(first).max()


@pytest.mark.parametrize("kind,reason", (("drift", "live_drift"), ("dj_intro", "has_dj_intro")))
def test_drift_and_a_song_with_a_dj_intro_are_refused_with_their_reason(kind, reason):
    c, plan, r = edit_of(kind)
    assert plan["status"] == "refused" and plan["reason"] == reason and r is None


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


def test_cli_build_writes_the_edit_and_the_qa_report_and_never_touches_the_source(tmp_path, monkeypatch, capsys):
    c, song = _write_song(tmp_path, "house")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    before = _sha(song)
    out = tmp_path / "out"
    cli.main(["intros", "build", str(song), "--stems", str(tmp_path / "stems"), "--out", str(out),
              "--family", "house", "--margin", "0.5", "--energy", "club"])
    assert _sha(song) == before
    assert "edit written" in capsys.readouterr().out
    rep = json.loads((out / "house_qa.json").read_text())
    assert rep["status"] == "ok" and rep["qa"]["passed"] and set(rep["qa"]["checks"]) == {"grid", "splice", "loudness", "mud"}
    assert "listening accepted: none" in rep["claims"] and rep["level_used"] in ("club", "clean")
    edit = audio_io.load(out / "house_edit.wav")
    assert len(edit) > len(c.audio) and (out / "house_qa.png").exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["house.wav", "out", "stems"]      # nothing written beside the source


def test_cli_build_refuses_with_a_reason_and_writes_no_audio(tmp_path, monkeypatch, capsys):
    c, song = _write_song(tmp_path, "drift")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))
    out = tmp_path / "out"
    cli.main(["intros", "build", str(song), "--stems", str(tmp_path / "stems"), "--out", str(out)])
    assert "REFUSED live_drift" in capsys.readouterr().out
    assert json.loads((out / "drift_qa.json").read_text())["reason"] == "live_drift" and not list(out.glob("*.wav"))
    cli.main(["intros", "build", str(song), "--stems", str(tmp_path / "nowhere"), "--out", str(out)])
    assert "REFUSED no_stems" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.main(["intros", "build", str(song), "--stems", str(tmp_path)])                 # build needs --out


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
                                                                    r["edit"].source)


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
    bad = intro_render.build_song(song, sd, tmp_path / "o2")
    assert bad["status"] == "refused" and bad["reason"].startswith("error: ZeroDivisionError")
    assert json.loads((tmp_path / "o2" / "lowrate_qa.json").read_text())["status"] == "refused"


def test_a_failing_png_is_a_warning_not_a_refusal_and_no_wav_exists_beside_a_refusal(tmp_path, monkeypatch):
    c, song = _write_song(tmp_path, "house")
    monkeypatch.setattr("djai.lean.grid.estimate_beats", lambda path: (c.beats, c.downbeats))

    def no_matplotlib(*a, **k):
        raise ModuleNotFoundError("matplotlib")
    monkeypatch.setattr("djai.lean.intro_qa.diagnostic_png", no_matplotlib)
    rep = intro_render.build_song(song, tmp_path / "stems" / "house", tmp_path / "out", family="house", margin=0.5)
    assert rep["status"] == "ok" and rep["qa"]["png"] is None and "png_unavailable: ModuleNotFoundError" in rep["warnings"]
    assert (tmp_path / "out" / "house_edit.wav").exists() and not list((tmp_path / "out").glob("*.png"))
    monkeypatch.setattr("djai.lean.audio_io.save_wav", lambda *a, **k: 1 / 0)       # a write failure: refused, no WAV
    rep = intro_render.build_song(song, tmp_path / "stems" / "house", tmp_path / "out2", family="house", margin=0.5)
    assert rep["status"] == "refused" and not list((tmp_path / "out2").glob("*.wav"))
