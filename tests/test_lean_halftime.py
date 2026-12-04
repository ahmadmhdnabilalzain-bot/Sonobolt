"""Half/double-time blends (mix.tempo_frames / plan / render): a ~70 BPM song mixed
with a ~140 BPM song in the fast frame -- one slow bar spans two fast bars, slow
downbeats on fast downbeats, midpoint tempo in the fast frame, overlap and ramps
counted in fast bars."""
import numpy as np
import pytest

from djai.lean.mix import (Deck, bar_beats, bar_bpm, cue_bar, double_bars, join_relation, plan,
                           render, tempo_frames, vbar)

RATE = 8000


def _deck(name, bpm, nbars, exit_bar=None, hold=None, clicks=False):
    bar = int(round(RATE * 240 / bpm))
    frames = [k * bar for k in range(nbars + 1)]
    pcm = np.zeros((frames[-1], 2), np.float32)
    if clicks:     # a click on every beat, louder on the downbeat
        beat = bar // 4
        for k in range(0, frames[-1] - 40, beat):
            pcm[k:k + 40] = 0.6 if (k // beat) % 4 == 0 else 0.3
    d = Deck(name=name, mix=pcm, vocals=np.zeros_like(pcm), bar_frames=frames, bpm=bpm,
             beats_per_bar=4, exit_bar=exit_bar, info={"choruses": []})
    if hold is not None:
        d.info["tempo_hold_bar"] = hold
    return d


def test_join_relation_prefers_direct_and_finds_half_double():
    assert join_relation(120, 128) == (8, "direct")
    assert join_relation(70, 138) == (2, "double")        # outgoing is the slow song
    assert join_relation(140, 72) == (4, "half")          # incoming is the slow song
    assert join_relation(85, 170)[1] == "double"
    assert join_relation(60, 140)[0] > 10                 # 120 vs 140: still refused
    with pytest.raises(ValueError):
        plan([_deck("a", 60, 40, 30), _deck("b", 140, 40)])


def test_double_bars_splits_on_beat_three_and_maps_native_bars():
    d = _deck("s", 72, 20, exit_bar=18)
    v = double_bars(d, 2, 2)
    assert len(v.bar_frames) == 2 * 20 + 1
    assert abs(2 * (v.bar_frames[1] - v.bar_frames[0]) - (d.bar_frames[1] - d.bar_frames[0])) <= 1
    assert all(v.bar_frames[vbar(v, k)] == d.bar_frames[k] for k in range(21))
    assert v.exit_bar == 36 and cue_bar(v) == 16
    assert bar_bpm(v, 3) == 144 and bar_beats(v, 3, RATE) == 4
    assert v.info is d.info and v.mix is d.mix         # shared: no audio copy


def test_halftime_incoming_overlap_is_8_fast_bars_on_slow_downbeats():
    a = _deck("fast", 140, 60, exit_bar=50, hold=34)
    b = _deck("slow", 72, 40)
    p = plan([a, b], overlap=8, ramp=16)
    vb = p["decks"][1]
    assert p["joins"][0]["mode"] == "half" and p["joins"][0]["slow_song"] == "slow"
    assert p["decks"][0] is a and vb.bar_scale[0] == 2
    first = p["spans"][1][0]
    assert first == 8 and cue_bar(vb) == 16              # overlap = native intro bars 4..7
    assert vb.bar_frames[first] == b.bar_frames[4]       # starts on a slow downbeat
    # 8 global (fast) bars of overlap, slow downbeats on overlap bars 1, 3, 5, 7
    g = p["starts"][1]
    assert g + 8 == 50
    slow_downbeats = [j for j in range(8) if (first + j) % 2 == 0]
    assert slow_downbeats == [0, 2, 4, 6]
    t = p["tempo"]
    assert np.allclose(t[34:50], 142.0)                 # midpoint of 140 and 2 x 72
    assert np.allclose(t[g + 8:g + 24], np.sort(t[g + 8:g + 24]))   # slow return to 144
    assert abs(t[g + 40] - 144) < 1e-9
    assert np.all(np.abs(np.diff(t)) / t[:-1] < 0.01)   # no frame jump anywhere


def test_halftime_outgoing_ramps_to_midpoint_by_chorus2():
    a = _deck("slow", 71, 40, exit_bar=34, hold=26)      # chorus 2 = native bars 26..34
    b = _deck("fast", 138, 60)
    p = plan([a, b], overlap=8, ramp=16)
    va = p["decks"][0]
    assert p["joins"][0]["mode"] == "double" and p["joins"][0]["meet_bpm"] == 140.0
    assert va.exit_bar == 68 and p["counts"][0] == 68
    t = p["tempo"]
    h = vbar(va, 26)
    assert h == 52 and np.allclose(t[h:68], 140.0)      # held from chorus 2 (fast frame)
    assert t[h - 17] == 142 and np.all(np.diff(t[h - 17:h + 1]) <= 0)
    # the overlap (last 8 fast bars) is the last 4 slow bars, phrase-aligned
    assert va.bar_frames[68 - 8] == a.bar_frames[30]
    assert np.allclose(t[60:68], 140.0)
    assert p["starts"][1] == 60


def test_slow_run_stays_in_fast_frame_and_direct_pairs_are_untouched():
    # 140 -> 72 -> 75 -> 150: both slow songs in the fast frame, no tempo jump
    ds = [_deck("a", 140, 60, 50, 34), _deck("b", 72, 50, 40, 30), _deck("c", 75, 50, 40, 30),
          _deck("d", 150, 60)]
    p = plan(ds, overlap=8)
    assert [j["mode"] for j in p["joins"]] == ["half", "direct", "double"]
    assert [bool(d.bar_scale) for d in p["decks"]] == [False, True, True, False]
    assert np.all(np.abs(np.diff(p["tempo"])) / p["tempo"][:-1] < 0.01)
    # a plain direct set is planned exactly as before (no re-barring)
    q = plan([_deck("x", 120, 60, 50), _deck("y", 124, 60)])
    assert all(d.bar_scale is None for d in q["decks"]) and q["joins"][0]["mode"] == "direct"


@pytest.mark.slow
def test_render_halftime_pair_lengths_and_downbeats(tmp_path):
    a = _deck("fast", 140, 40, exit_bar=30, hold=20, clicks=True)
    b = _deck("slow", 72, 30, clicks=True)
    p = plan([a, b], overlap=8, ramp=8)
    rep = render([a, b], p, tmp_path, rate=RATE)
    bb = np.array(rep["bar_bounds_s"])
    g = p["starts"][1]
    # 8 overlap bars of 4 beats at the 142 BPM meet tempo
    assert bb[g + 8] - bb[g] == pytest.approx(8 * 240 / 142.0, abs=8 / RATE)
    assert rep["beats_per_global_bar"][g:g + 8] == [4] * 8
    assert rep["tempo_frames"][0]["mode"] == "half"
    assert b.info["tempo_frame"]["body_bars_per_native_bar"] == 2   # written on the caller's deck
    # the slow song's loud downbeat clicks fall on every other fast downbeat
    # (bar 1 is under the 1-beat fade-in; deck_tracks rows are output-aligned)
    tr = np.load(tmp_path / "deck_tracks.npy")[1]
    pk = lambda j: float(np.abs(tr[int(round(bb[g + j] * RATE)) - 20:int(round(bb[g + j] * RATE)) + 60]).max())
    for j in (2, 4, 6):
        assert pk(j) > 1.6 * pk(j + 1) and pk(j) > 1.6 * pk(j - 1)


def test_half_double_needs_the_same_meter():
    waltz = _deck("waltz", 71.4, 40, exit_bar=30)
    waltz.beats_per_bar = 3
    with pytest.raises(ValueError, match="meter"):
        plan([waltz, _deck("fast", 140, 40)])
    from djai.lean.setplan import pair_feasible, pair_gap, transition_score
    P = lambda i, bpm, bpb=4: {"id": i, "bpm": bpm, "beats_per_bar": bpb, "energy": 0.5,
                               "camelot": "8A", "key_conf": 0.1}
    assert pair_gap(P("a", 72), P("b", 138)) == (6, "double") and pair_feasible(P("a", 72), P("b", 138))
    assert not pair_feasible(P("a", 71.4, 3), P("b", 140))
    t = transition_score(P("a", 72), P("b", 138))
    d = transition_score(P("a", 132), P("b", 138))
    assert t["feasible"] and t["bpm_mode"] == "double" and t["meet_bpm"] == 141
    assert d["parts"]["bpm"] > t["parts"]["bpm"]      # a direct join of the same gap is preferred


def test_three_beat_bars_split_into_two_three_beat_fast_bars():
    d = _deck("w", 70, 12, exit_bar=10)
    d.bar_frames = [int(k * RATE * 180 / 70) for k in range(13)]    # 3/4 bars
    d.beats_per_bar = 3
    v = double_bars(d, 2, 2)
    assert [bar_beats(v, k, RATE) for k in range(6)] == [3] * 6


# ---------------------------------------------------------------- entry / exit tempo

def _deck_tempos(name, tempos, exit_bar=None, hold=None):
    """Deck whose bar k is 4 beats at tempos[k] (a song that changes tempo)."""
    lens = [int(round(RATE * 240 / t)) for t in tempos]
    frames = [0] + list(np.cumsum(lens))
    pcm = np.zeros((frames[-1], 2), np.float32)
    bpm = float(np.median(tempos))
    d = Deck(name=name, mix=pcm, vocals=np.zeros_like(pcm), bar_frames=[int(f) for f in frames],
             bpm=bpm, beats_per_bar=4, exit_bar=exit_bar, info={"choruses": []})
    if hold is not None:
        d.info["tempo_hold_bar"] = hold
    return d


def test_join_uses_exit_and_entry_tempo_of_a_song_that_speeds_up():
    from djai.lean.mix import entry_exit_bpm
    # Tití-like: 103 BPM for the intro + 12 bars, then 111 to its exit (bar 44)
    titi = _deck_tempos("titi", [103.0] * 20 + [111.0] * 40, exit_bar=44, hold=36)
    bi, bo = entry_exit_bpm(titi, 8, RATE)
    assert abs(bi - 103) < 0.05 and abs(bo - 111) < 0.05
    prev = _deck("prev", 101.0, 60, exit_bar=50, hold=34)
    nxt = _deck("next", 120.0, 60)
    p = plan([prev, titi, nxt], overlap=8, ramp=16, rate=RATE)    # 120 - 111 = 9: allowed
    t = p["tempo"]
    g1, g2 = p["starts"][1], p["starts"][2]
    assert np.allclose(t[g1:g1 + 8], 102.0, atol=0.03)             # meet 101 / 103 (entry)
    assert np.allclose(t[g2:g2 + 8], 115.5, atol=0.03)             # meet 111 (exit) / 120
    j = p["joins"][1]
    assert j["exit_entry_bpm"][0] == pytest.approx(111, abs=0.05)
    # a single median tempo (103 or 111) could not pass both joins
    with pytest.raises(ValueError, match="exit"):
        plan([prev, _deck_tempos("t2", [103.0] * 60, exit_bar=44), nxt], rate=RATE)


@pytest.mark.slow
def test_native_bars_copied_and_song_tempo_change_kept_through_ramps(tmp_path):
    # tempo change at bar 30, inside the outgoing approach ramp (hold from bar 36)
    a = _deck_tempos("a", [110.0] * 30 + [114.0] * 20, exit_bar=46, hold=36)
    b = _deck("b", 118.0, 40)
    p = plan([a, b], overlap=8, ramp=16, rate=RATE)
    r = p["ratio"][0]
    assert np.all(r[:20] == 1.0) and np.all(np.isnan(r[38:46]))      # native solo, overlap at meet
    rep = render([a, b], p, tmp_path, rate=RATE)
    bb = np.round(np.array(rep["bar_bounds_s"]) * RATE).astype(int)
    lens = np.diff(bb)
    src = np.diff(a.bar_frames)
    assert np.all(np.abs(lens[:20] - src[:20]) <= 1)                 # native copy
    assert rep["tempo_ratio_per_global_bar"][:20] == [1.0] * 20
    # in the ramp the ratio moves smoothly: the 110 -> 114 step of the song survives
    k = 30
    assert lens[k - 1] / lens[k] == pytest.approx((114 / 110) * r[k] / r[k - 1], rel=2e-3)
    # the hold follows the song's own bars: ratio constant, tempo = own tempo x ratio
    assert np.allclose(r[36:38], r[36]) and rep["tempo_per_global_bar"][37] == pytest.approx(114 * r[37], rel=1e-3)


def test_planner_joins_exit_tempo_to_entry_tempo():
    from djai.lean.setplan import pair_feasible, pair_gap, plan_order, transition_score
    P = lambda i, b, bi, bo, e: {"id": i, "title": i, "bpm": b, "bpm_in": bi, "bpm_out": bo,
                                 "energy": e, "camelot": "8A", "key_conf": 0.1}
    titi, nxt, prev = P("titi", 107, 103, 111, 0.5), P("n", 120, 120, 120, 0.6), P("p", 101, 101, 101, 0.4)
    assert pair_gap(titi, nxt) == (9, "direct") and not pair_feasible(nxt, titi)   # 120 -> 103
    assert transition_score(prev, titi)["meet_bpm"] == 102
    orders = {tuple(plan_order([nxt, prev, titi], energy_shape="build")["order"]) for _ in range(3)}
    assert orders == {("p", "titi", "n")}                    # deterministic


# ---------------------------------------------------------------- DJ pitch report, intro ride

def _tone_deck(name, bpm, nbars, exit_bar=None, hold=None, lo=0.0, hi=0.0, other=None, cam=None):
    """Deck with a 60 Hz 'bass' (amplitude lo) and 3 kHz 'hats' (hi) on every beat."""
    bar = int(round(RATE * 240 / bpm))
    n = nbars * bar
    t = np.arange(n) / RATE
    x = (lo * np.sin(2 * np.pi * 60 * t) + hi * np.sin(2 * np.pi * 3000 * t)
         * (np.mod(t, 60 / bpm) < 0.05))[:, None].repeat(2, 1).astype(np.float32)
    info = {"choruses": [], **({"camelot": cam} if cam else {})}
    if hold is not None:
        info["tempo_hold_bar"] = hold
    d = Deck(name, x, np.zeros_like(x), [k * bar for k in range(nbars + 1)], float(bpm), 4,
             exit_bar=exit_bar, info=info, intro_other=other)
    return d


@pytest.mark.slow
def test_dj_pitch_is_continuous_through_handovers_and_flat_in_overlaps(tmp_path):
    ds = [_tone_deck("a", 120, 40, 32, 24, lo=0.1), _tone_deck("b", 128, 40, 32, 24, lo=0.1),
          _tone_deck("c", 122, 30, lo=0.1)]
    p = plan(ds, overlap=8, ramp=8, rate=RATE)
    rep = render(ds, p, tmp_path, rate=RATE)
    r = np.array(rep["tempo_ratio_per_global_bar"])
    assert np.all(np.abs(np.diff(r)) / r[:-1] < 0.01)
    for g in p["starts"][1:]:
        assert np.ptp(r[g:g + 8]) < 1e-9                              # no move inside an overlap
    pd = rep["tempo_ratio_per_deck"]
    assert pd[1]["pitch"][0] == pytest.approx(124 / 128) and pd[0]["pitch"][0] == 1.0


def test_intro_ride_lifts_a_quiet_drum_bed_to_target_without_lifting_its_bass(tmp_path):
    a = _tone_deck("loud", 120, 40, 32, 24, lo=0.3, hi=0.3)
    b = _tone_deck("quiet", 120, 30, lo=0.3, hi=0.01)       # intro: mostly bass, faint hats
    p = plan([a, b], overlap=8, rate=RATE)
    rep = render([a, b], p, tmp_path, rate=RATE)
    ride = b.info["intro_ride"]
    assert ride["boost_db"] > 9.0                            # more than the old 9 dB cap allowed
    tr = np.load(tmp_path / "deck_tracks.npy")
    g = p["starts"][1]
    bb = np.round(np.array(rep["bar_bounds_s"]) * RATE).astype(int)
    s0, s4 = bb[g], bb[g + 4]
    from djai.lean.mix import split_bands
    lo_b, _ = split_bands(tr[1, s0:s4][:, None].repeat(2, 1), RATE)
    native_lo = 0.3 / np.sqrt(2) * 10 ** (-12 / 20)          # bass stays on its -12 dB knob
    assert np.sqrt(np.mean(lo_b[:, 0] ** 2)) == pytest.approx(native_lo, rel=0.25)
    if ride["boost_db"] < ride["cap_db"] - 0.1:
        diff = 10 * np.log10(np.mean(tr[1, s0:s4] ** 2) / np.mean(tr[0, s0:s4] ** 2))
        assert diff == pytest.approx(-5.0, abs=1.0)


def test_key_clash_keeps_the_intro_top_end(tmp_path):
    n = 8 * int(round(RATE * 2))
    t = np.arange(n) / RATE
    other = (0.2 * np.sin(2 * np.pi * 440 * t) + 0.1 * np.sin(2 * np.pi * 3500 * t))[:, None] \
        .repeat(2, 1).astype(np.float32)
    a = _tone_deck("A", 120, 40, 32, 24, lo=0.2, hi=0.2, cam="3A")
    b = _tone_deck("B", 120, 30, lo=0.2, cam="9A", other=other)
    b.mix[:n] += other
    rep = render([a, b], plan([a, b], overlap=8, rate=RATE), tmp_path, rate=RATE)
    assert b.info["key_rule"]["other_applied"]
    tr = np.load(tmp_path / "deck_tracks.npy")[1]
    o0 = int(round(rep["bar_bounds_s"][rep["events"][-1]["global_bar"] + 1] * RATE))
    x = tr[o0:o0 + 2 * RATE]
    X = np.abs(np.fft.rfft(x)) ** 2
    pw = lambda f: X[int(f * len(x) / RATE) - 3:int(f * len(x) / RATE) + 4].sum()
    # harmony (440 Hz) at -20 dB, top end (3.5 kHz) at about -6 dB: (0.05 / 0.02)^2
    assert pw(3500) / pw(440) == pytest.approx(6.25, rel=0.3)


# ---------------------------------------------------------------- seam ride

def _noise_deck(name, bpm, nbars, body_db, intro_db=-20.0, exit_bar=None, hold=None, seed=0):
    bar = int(round(RATE * 240 / bpm))
    rng = np.random.default_rng(seed)
    x = rng.standard_normal((nbars * bar, 2)).astype(np.float32) * 0.05
    x[:8 * bar] *= 10 ** ((intro_db + 26) / 20)
    x[8 * bar:] *= 10 ** ((body_db + 26) / 20)            # 0.05 noise ~ -26 dBFS RMS
    info = {"choruses": [], **({"tempo_hold_bar": hold} if hold is not None else {})}
    return Deck(name, x, np.zeros_like(x), [k * bar for k in range(nbars + 1)], float(bpm), 4,
                exit_bar=exit_bar, info=info)


def _seam_render(a, b, tmp_path):
    p = plan([a, b], overlap=8, rate=RATE)
    rep = render([a, b], p, tmp_path, rate=RATE)
    tracks = np.load(tmp_path / "deck_tracks.npy")
    bb = np.round(np.array(rep["bar_bounds_s"]) * RATE).astype(int)
    return rep, p["starts"][1] + 8, tracks, bb


@pytest.mark.parametrize("step_db, cut", [(3.0, -2.3), (0.5, 0.0)])
def test_seam_ride_levels_the_handover_and_is_back_on_trim_quickly(tmp_path, step_db, cut):
    """Ridden to within SEAM_RIDE_LEAVE_LU, and the song is on its own level five bars after
    the handover (120 BPM), not at its first section's end."""
    a = _noise_deck("a", 120, 40, -20.0, exit_bar=32, hold=24)
    b = _noise_deck("b", 120, 30, -20.0 + step_db, seed=1)
    rep, h, tracks, bb = _seam_render(a, b, tmp_path)
    row = rep["seam_ride"][0]
    assert row["step_lu"] == pytest.approx(step_db, abs=0.6)
    assert row["gain_db"] == pytest.approx(cut, abs=0.6)
    rms = lambda g0, g1: 20 * np.log10(np.sqrt(np.mean(tracks[1][bb[g0]:bb[g1]] ** 2)))
    late = rms(h + 9, h + 12)
    assert rms(h, h + 3) - late == pytest.approx(cut, abs=0.6)
    if cut:
        assert row["hold_bars"] == pytest.approx(3.6, abs=0.1) and row["back_at_bar_after_handover"] == 5
    assert rms(h + 5, h + 9) - late == pytest.approx(0.0, abs=0.3)


@pytest.mark.parametrize("step_db, cut", [(7.0, -6.0), (10.0, -8.0)])
def test_deep_seam_ride_has_no_hold_and_comes_back_without_a_jump(tmp_path, step_db, cut):
    """The owner's notes of 5 Nov 2026: the old hold-then-one-bar return of a deep ride read as the volume
    going up after the transition. Bars 5-8 stay within ``handover_swell``'s 3 LU of bars 1-4."""
    a = _noise_deck("a", 120, 40, -20.0, exit_bar=32, hold=24)
    b = _noise_deck("b", 120, 30, -20.0 + step_db, seed=1)
    rep, h, tracks, bb = _seam_render(a, b, tmp_path)
    row = rep["seam_ride"][0]
    assert row["gain_db"] == pytest.approx(cut, abs=0.6) and row["hold_bars"] == 0.0
    assert row["back_at_bar_after_handover"] == int(np.ceil(abs(row["gain_db"]) / 0.5))
    rms = lambda g0, g1: 20 * np.log10(np.sqrt(np.mean(tracks[1][bb[g0]:bb[g1]] ** 2)))
    assert 1.0 < rms(h + 4, h + 8) - rms(h, h + 4) < 3.0
    assert rms(h + 17, h + 20) - rms(h, h + 2) > 0.6 * -cut          # it does get back


@pytest.mark.slow
def test_loud_chorus_over_a_quiet_tail_keeps_its_lift_and_a_clean_handover(tmp_path):
    """The critic's two readings. A deep ride lands a little over the outgoing song and returns slowly (the owner's
    notes of 5 Nov 2026), so the step reads over ``SEAM_LU`` but short of blocking, and the slow return spends
    part of the first chorus's lift: it must not turn into a fall."""
    from djai.lean.ears.loudness import SEAM_LU
    from djai.lean.mix import SEAM_IN_S, SEAM_OUT_S, _seam_lufs
    a = _noise_deck("a", 96, 40, -20.0, exit_bar=32, hold=24)
    b = _noise_deck("b", 96, 40, -17.0, seed=1)
    bar = b.bar_frames[1]
    b.mix[8 * bar:16 * bar] *= 10 ** (3.0 / 20)            # 8-bar chorus, 3 dB over the verse behind it
    b.info["djedit"] = {"plan": {"segments": [{"out_start_bar": 16}]}}
    rep, h, tracks, bb = _seam_render(a, b, tmp_path)
    x = tracks[0] + tracks[1]
    k = bb[h - 8]
    step = _seam_lufs(x[bb[h]:bb[h] + int(SEAM_IN_S * RATE)], RATE) - _seam_lufs(x[k - int(SEAM_OUT_S * RATE):k], RATE)
    assert abs(step) < SEAM_LU + 1.5
    lift = _seam_lufs(x[bb[h]:bb[h + 8]], RATE) - _seam_lufs(x[bb[h + 8]:bb[h + 16]], RATE)
    assert lift > -0.5


def test_seam_ride_lift_stays_under_the_peak_ceiling(tmp_path):
    a = _noise_deck("a", 120, 40, -14.0, exit_bar=32, hold=24)
    b = _noise_deck("b", 120, 30, -18.0, seed=1)               # 4 LU quieter, peaks ~ -4 dBFS
    p = plan([a, b], overlap=8, rate=RATE)
    rep = render([a, b], p, tmp_path, rate=RATE)
    row = rep["seam_ride"][0]
    assert row["applied"] and 1.0 < row["gain_db"] <= 4.0 and row["limiter_gr_db"] <= 3.05
    tr = np.load(tmp_path / "deck_tracks.npy")[1]               # mono of the ridden deck
    bb = np.round(np.array(rep["bar_bounds_s"]) * RATE).astype(int)
    h = p["starts"][1] + 8
    assert np.abs(tr[bb[h - 2]:bb[h + 8]]).max() <= 10 ** (-3.3 / 20) + 1e-4


# ---------------------------------------------------------------- DJAI-076 handover on the chorus end

def _chorus_deck(name, bpm, nbars, chorus=None, hi=0.3):
    """Hats-only deck (no bass: the bass knob does not touch it); ``chorus`` = native
    prepared bars (start, end) of the mix chorus, recorded as the DJ edit does."""
    d = _tone_deck(name, bpm, nbars, hi=hi)
    if chorus is not None:
        d.exit_bar = chorus[1]
        d.info["tempo_hold_bar"] = chorus[0]
        d.info["exit"] = {"prepared_bar": chorus[1], "style": "djedit"}
    return d


def _check_handover(rep, tmp_path, p, out_native, in_native, chorus_bars):
    h = rep["handovers"][0]
    assert h["rule"] == "chorus_end" and h["ok"] and h["on_outgoing_bar_lines"]
    assert abs(h["handover_minus_chorus_end_ms"]) <= 1.0
    assert abs(h["body_start_minus_handover_ms"]) <= 1.0
    assert -1.0 <= h["gone_minus_handover_ms"] <= 0.0          # nothing of it after the handover
    assert (h["overlap_native_bars_out"], h["overlap_native_bars_in"]) == (out_native, in_native)
    assert h["outgoing_chorus_native_bars"] == chorus_bars and h["overlap_is_outgoing_chorus_second_half"]
    assert h["fx_out_native_bars"] == 1.0                        # fade/echo/riser: its last own bar
    bb = np.array(rep["bar_bounds_s"])
    g = p["starts"][1]
    assert h["handover_s"] == pytest.approx(bb[g + 8], abs=1e-3)     # 8 fast bars after the intro starts
    assert h["fade_echo_riser_s"][1] == pytest.approx(h["handover_s"], abs=1e-4)
    tr = np.load(tmp_path / "deck_tracks.npy")
    k = int(round(h["handover_s"] * RATE))
    assert np.abs(tr[0, k:]).max() == 0.0                       # outgoing fully gone
    return h, bb, g, tr


@pytest.mark.slow
def test_slow_to_fast_handover_on_the_slow_chorus_end(tmp_path):
    # Kaza-like 72 BPM, 8-bar mix chorus (native 26..34) -> 140 BPM
    a = _chorus_deck("slow", 72, 40, chorus=(26, 34))
    b = _chorus_deck("fast", 140, 40)
    p = plan([a, b], overlap=8, ramp=8, rate=RATE)
    rep = render([a, b], p, tmp_path, rate=RATE)
    h, bb, g, tr = _check_handover(rep, tmp_path, p, out_native=4, in_native=8, chorus_bars=8)
    # its last 4 native bars = 8 fast bars; bass knob on slow downbeats (native bars -2, -1)
    va = p["decks"][0]
    assert va.bar_frames[p["counts"][0] - 8] == a.bar_frames[30]
    assert h["bass_swap_out_native_bars_before_end"] == [2.0, 1.0]
    assert h["bass_swap_s"] == pytest.approx([bb[g + 4], bb[g + 6]], abs=1e-4)
    # the fade/echo/riser span the slow song's whole last bar (2 fast bars)
    assert h["fade_echo_riser_s"][0] == pytest.approx(bb[g + 6], abs=1e-4)
    seg = lambda j0, j1: np.abs(tr[0, int(bb[j0] * RATE):int(bb[j1] * RATE)]).max()
    # already half down on the slow beat 3 that opens the last fast bar (a 1-fast-bar
    # fade would still be at full there)
    assert seg(g + 7, g + 8) < 0.6 * seg(g + 4, g + 6)


@pytest.mark.slow
def test_fast_to_slow_handover_with_a_4_native_bar_slow_intro(tmp_path):
    # Blah-Blah-Blah-like 140 BPM, 16-bar mix chorus (34..50) -> 72 BPM
    a = _chorus_deck("fast", 140, 60, chorus=(34, 50))
    b = _chorus_deck("slow", 72, 40)
    p = plan([a, b], overlap=8, ramp=8, rate=RATE)
    rep = render([a, b], p, tmp_path, rate=RATE)
    h, bb, g, tr = _check_handover(rep, tmp_path, p, out_native=8, in_native=4, chorus_bars=16)
    assert h["incoming_intro_native_bars"] == 8 and h["incoming_intro_native_bars_played"] == 4
    vb = p["decks"][1]
    assert vb.bar_frames[p["spans"][1][0]] == b.bar_frames[4]     # intro's second half, on a slow downbeat
    assert h["bass_swap_out_native_bars_before_end"] == [4.0, 2.0]
    assert h["fade_echo_riser_s"][0] == pytest.approx(bb[g + 7], abs=1e-4)   # one fast bar
    # the incoming body (native bar 8) starts exactly on the handover
    assert h["incoming_body_start_s"] == pytest.approx(h["handover_s"], abs=1e-3)


@pytest.mark.slow
def test_direct_pair_handover_fields(tmp_path):
    a = _chorus_deck("a", 124, 40, chorus=(16, 32))
    b = _chorus_deck("b", 128, 30)
    p = plan([a, b], overlap=8, rate=RATE)
    rep = render([a, b], p, tmp_path, rate=RATE)
    h, bb, g, _ = _check_handover(rep, tmp_path, p, out_native=8, in_native=8, chorus_bars=16)
    assert h["bass_swap_out_native_bars_before_end"] == [4.0, 2.0]
    assert rep["tempo_frames"][0]["overlap_native_bars_out"] == 8


def test_handover_off_the_chorus_end_is_refused(tmp_path):
    a = _chorus_deck("slow", 72, 40, chorus=(26, 34))
    a.info["exit"]["prepared_bar"] = 33          # exit bar disagrees with the chorus record
    with pytest.raises(AssertionError, match="DJAI-076"):
        render([a, _chorus_deck("fast", 140, 40)], plan([a, _chorus_deck("fast", 140, 40)], rate=RATE),
               tmp_path, rate=RATE)


def test_half_double_join_needs_an_even_overlap():
    with pytest.raises(ValueError, match="even overlap"):
        plan([_chorus_deck("fast", 140, 60, chorus=(34, 50)), _chorus_deck("slow", 72, 40)], overlap=7)
    plan([_chorus_deck("a", 120, 60, chorus=(34, 50)), _chorus_deck("b", 124, 40)], overlap=7)


# ---------------------------------------------------------------- tempo cut (DJAI-064)

def _hits_deck(name, bpm, nbars, exit_bar=None, hold=None, lag_ms=0.0, rate=44100, beats=4):
    """Noise bed + a decaying noise hit on every beat (2-9 kHz content for the beat
    phase), ``lag_ms`` behind the grid."""
    bar = int(round(rate * 60 * beats / bpm))
    frames = [k * bar for k in range(nbars + 1)]
    rng = np.random.default_rng(len(name) + int(bpm))
    pcm = 0.05 * rng.standard_normal((frames[-1], 2)).astype(np.float32)
    for k in range(int(lag_ms * rate / 1000), len(pcm) - 400, bar // beats):
        pcm[k:k + 300] += (rng.standard_normal((300, 2)) * np.exp(-np.arange(300) / 60)[:, None]).astype(np.float32)
    d = Deck(name=name, mix=pcm, vocals=np.zeros_like(pcm), bar_frames=frames, bpm=bpm,
             beats_per_bar=beats, exit_bar=exit_bar, info={"choruses": []})
    if hold is not None:
        d.info["tempo_hold_bar"] = hold
    return d


def test_tempo_cut_plan_has_no_overlap_and_no_ramp():
    a, b = _deck("a", 100, 40, 30, 20), _deck("b", 128, 40)
    with pytest.raises(ValueError):
        plan([a, b])                                    # blending 100 -> 128 is still refused
    p = plan([a, b], overlap=8, allow_cuts=True)
    assert p["cuts"] == [True] and p["join_overlap"] == [0]
    assert p["joins"][0]["mode"] == "cut" and p["joins"][0]["transition"] == "cut"
    assert p["spans"][1][0] == 4 and p["starts"][1] == 30      # drops in on intro bar 4, right at the cut
    t = p["tempo"]
    assert np.allclose(t[:30], 100.0) and np.allclose(t[30:], 128.0)   # nobody ramps
    # a blendable pair is planned exactly as before with cuts allowed
    q = plan([_deck("x", 120, 60, 50), _deck("y", 124, 60)], allow_cuts=True)
    assert q["cuts"] == [False] and q["join_overlap"] == [8]


def test_tempo_cut_frames_restart_after_the_cut():
    # 140 -> 72 (half) | cut | 100: the slow song is in the fast frame, the song after the cut native
    ds = [_deck("a", 140, 60, 50, 34), _deck("b", 72, 50, 40, 30), _deck("c", 100, 50)]
    p = plan(ds, overlap=8, allow_cuts=True)
    assert [j["mode"] for j in p["joins"]] == ["half", "cut"]
    assert p["decks"][1].bar_scale and p["decks"][2].bar_scale is None


@pytest.mark.slow
def test_render_tempo_cut_echo_out_sweep_then_clean_drop(tmp_path):
    from djai.lean.mix import SAMPLE_RATE as SR
    a = _hits_deck("a", 100, 40, 30, 20)
    b = _hits_deck("b", 128, 40, 30, 20, lag_ms=25.0)
    p = plan([a, b], overlap=8, allow_cuts=True, rate=SR)
    rep = render([a, b], p, tmp_path, rate=SR)
    (cut,) = rep["tempo_cuts"]
    assert rep["transitions"] == [{"from": "a", "to": "b", "transition": "cut"}]
    assert cut["overlap_bars"] == 0 and cut["incoming_from_native_intro_bar"] == 4
    k = int(round(cut["cut_s"] * SR))
    tr = np.load(tmp_path / "deck_tracks.npy")
    shift = int(round(b.info["beat_align"]["applied_shift_ms"] * SR / 1000))
    assert np.abs(tr[0, k:]).max() == 0.0                  # outgoing dry deck gone (effects: next test)
    assert np.abs(tr[1, :k + shift - 1]).max() == 0.0      # incoming silent before its downbeat
    # never two beats at once: the incoming hits are moved onto the outgoing grid
    assert abs(b.info["beat_align"]["applied_shift_ms"] + 25.0) <= 3.0
    # the high-pass sweep: the outgoing bass is gone over the last bar, not before
    from scipy.signal import butter, sosfilt
    lo = sosfilt(butter(4, 150, "low", fs=SR, output="sos"), tr[0])
    bar = int(round(SR * 240 / 100))
    early = float(np.sqrt(np.mean(lo[k - 6 * bar:k - 4 * bar] ** 2)))
    late = float(np.sqrt(np.mean(lo[k - bar // 2:k] ** 2)))
    assert late < 0.25 * early
    ev = [e for e in rep["events"] if e["event"] == "exit_after_chorus2"]
    assert ev[0]["transition"] == "cut" and ev[0]["overlap_start_s"] == ev[0]["output_s"]


@pytest.mark.slow
def test_tempo_cut_echo_and_riser_end_at_the_cut_in_the_mix(tmp_path):
    """DJAI-058: deck_tracks holds only the dry deck; echo and riser are summed straight
    into the mix. The incoming intro is silent up to its cue, so anything in the mix
    between the cut and the cue is an outgoing effect ringing on."""
    from djai.lean.mix import SAMPLE_RATE as SR, open_wav_frames
    a = _hits_deck("a", 100, 40, 30, 20)
    a.mix = 0.1 * a.mix                                    # both low, limiter idle: mix = deck + effects
    b = _hits_deck("b", 128, 40, 30, 20)
    b.mix = 0.1 * b.mix
    b.mix[:b.bar_frames[8]] = 0.0
    p = plan([a, b], overlap=8, allow_cuts=True, rate=SR)
    rep = render([a, b], p, tmp_path, rate=SR, master=False)
    k = int(round(rep["tempo_cuts"][0]["cut_s"] * SR))
    bar = int(round(SR * 240 / 100))
    mix = np.array(open_wav_frames(tmp_path / "mix.wav"))
    dry = np.load(tmp_path / "deck_tracks.npy")[0]
    assert len(mix) > k + 2 * bar                          # the mix goes on: the check below is not vacuous
    assert np.abs(mix[k:k + int(round(SR * 240 / 128))]).max() == 0.0
    # ... and the effects did sound over the last bar, before the cut
    effects = mix[k - bar:k].mean(axis=1) - dry[k - bar:k]
    assert np.sqrt(np.mean(effects ** 2)) > 1e-3
    assert np.abs(mix[k - 2 * bar:k - bar].mean(axis=1) - dry[k - 2 * bar:k - bar]).max() < 1e-5


@pytest.mark.slow
def test_direct_join_across_meters_is_a_tempo_cut(tmp_path):
    """120 BPM 4/4 into 122 BPM 3/4: a 3-beat bar on a 4-beat bar is a third of stretch."""
    from djai.lean.mix import SAMPLE_RATE as SR
    a = _hits_deck("a", 120, 30, 24, 12)
    w = _hits_deck("w", 122, 24, beats=3)
    p = plan([a, w], overlap=8, allow_cuts=True, rate=SR)
    j = p["joins"][0]
    assert p["cuts"] == [True] and p["join_overlap"] == [0]
    assert j["mode"] == "cut" and "meter" in j["reason"] and j["best_relation"] == "direct"
    rep = render([a, w], p, tmp_path, rate=SR)
    assert rep["transitions"][0]["transition"] == "cut"
    assert np.abs(np.load(tmp_path / "deck_tracks.npy")[1]).max() > 0.01       # both songs play


@pytest.mark.parametrize("bars, exit_bar, cuts", [
    (12, 12, [False, True]),          # 8-bar overlap in, 4 bars of song, then a cut
    (9, 9, [False, True]),            # 9 bars: room for one overlap only
])
def test_deck_too_short_for_its_overlaps_gets_cuts(bars, exit_bar, cuts):
    a, m, c = _deck("a", 120, 60, 50, 34), _deck("m", 122, bars, exit_bar), _deck("c", 124, 60)
    with pytest.raises(ValueError, match="only .* bars"):
        plan([a, m, c], overlap=8, rate=RATE)              # without cuts: still refused
    p = plan([a, m, c], overlap=8, allow_cuts=True, rate=RATE)
    assert p["cuts"] == cuts and p["counts"][1] > 0
    assert "too short" in next(j for j in p["joins"] if j["mode"] == "cut")["reason"]


def test_deck_long_enough_for_both_overlaps_stays_a_blend():
    a, m, c = _deck("a", 120, 60, 50, 34), _deck("m", 122, 17, 16), _deck("c", 124, 60)
    assert plan([a, m, c], overlap=8, allow_cuts=True, rate=RATE)["cuts"] == [False, False]


def test_short_deck_after_a_cut_in_counts_the_later_entry():
    # a tempo cut in starts the deck on intro bar 4: 10 bars leave 6, too few to blend out
    a, m, c = _deck("a", 90, 60, 50, 34), _deck("m", 122, 14, 10), _deck("c", 124, 60)
    assert plan([a, m, c], overlap=8, allow_cuts=True, rate=RATE)["cuts"] == [True, True]


@pytest.mark.slow
def test_short_deck_render_plays_all_three_songs(tmp_path):
    from djai.lean.mix import SAMPLE_RATE as SR
    ds = [_hits_deck("a", 120, 30, 24, 12), _hits_deck("m", 122, 12, 12), _hits_deck("c", 124, 20)]
    p = plan(ds, overlap=8, allow_cuts=True, rate=SR)
    rep = render(ds, p, tmp_path, rate=SR)
    assert [t["transition"] for t in rep["transitions"]] == ["blend", "cut"]
    assert all(np.abs(t).max() > 0.01 for t in np.load(tmp_path / "deck_tracks.npy"))


@pytest.mark.slow
def test_tempo_cut_reports_the_songs_own_bpm_not_the_bar_frame(tmp_path):
    # the 72 BPM songs are doubled for their blends; the client note must still read 72
    ds = [_deck("f", 144, 26, 24, 12, clicks=True), _deck("s", 72, 16, 14, clicks=True),
          _deck("c", 100, 24, 20, 10, clicks=True), _deck("t", 72, 16, 14, clicks=True),
          _deck("g", 144, 22, clicks=True)]
    p = plan(ds, overlap=8, allow_cuts=True, rate=RATE)
    assert [j["mode"] for j in p["joins"]] == ["half", "cut", "cut", "double"]
    rep = render(ds, p, tmp_path, rate=RATE)
    out_, in_ = rep["tempo_cuts"]
    assert (out_["exit_bpm"], out_["entry_bpm"]) == pytest.approx((72, 100), abs=0.5)
    assert (in_["exit_bpm"], in_["entry_bpm"]) == pytest.approx((100, 72), abs=0.5)


@pytest.mark.slow
def test_grid_phase_alignment_tightens_a_blend(tmp_path):
    from djai.lean.mix import SAMPLE_RATE as SR
    a = _hits_deck("a", 120, 40, 30, 20)
    b = _hits_deck("b", 124, 40, lag_ms=40.0)              # beyond the old 30 ms cap
    p = plan([a, b], overlap=8, rate=SR)
    render([a, b], p, tmp_path, rate=SR)
    ba = b.info["beat_align"]
    assert ba["method"] == "grid_phase" and abs(ba["applied_shift_ms"] + 40.0) <= 3.0


def test_hp_sweep_is_unity_at_the_start_and_cuts_the_bass_at_the_end():
    from djai.lean.mix import hp_sweep
    sr = 44100
    t = np.arange(4 * sr) / sr
    x = np.stack([np.sin(2 * np.pi * 80 * t)] * 2, axis=1).astype(np.float32) * 0.5
    y = hp_sweep(x, sr)
    head = slice(0, int(0.4 * sr))                     # from sample 0: the join is what matters
    assert np.allclose(y[head], x[head], atol=0.03)
    tail = slice(int(3.6 * sr), 4 * sr)
    assert np.sqrt(np.mean(y[tail] ** 2)) < 0.05 * np.sqrt(np.mean(x[tail] ** 2))


@pytest.mark.parametrize("phase", [0.0, 1.0, np.pi / 2, np.pi])
def test_hp_sweep_starts_without_a_click(phase):
    """80 Hz at 0.4 used to jump 0.09-0.13 on the first sweep sample (normal slope 0.005)."""
    from djai.lean.mix import hp_sweep
    sr = 44100
    t = np.arange(-1, 2 * sr) / sr
    s = np.stack([0.4 * np.sin(2 * np.pi * 80 * t + phase)] * 2, axis=1).astype(np.float32)
    y = hp_sweep(s[1:], sr)
    assert y[0, 0] == s[1, 0]
    joined = np.concatenate((s[:1], y[:int(0.1 * sr)]))     # the dry sample before, then the sweep
    assert np.abs(np.diff(joined[:, 0])).max() < 1.5 * 0.4 * 2 * np.pi * 80 / sr


def test_stems_are_realigned_to_the_mix():
    """Local HTDemucs stems of MP3s came out 1105 samples (the encoder delay) late:
    intro beds then sat 25 ms behind their own body (the 25-30 ms flams)."""
    from djai.lean.cli import align_stems
    rng = np.random.default_rng(0)
    sr = 44100
    parts = {k: (0.2 * rng.standard_normal((40 * sr, 2))).astype(np.float32) for k in ("drums", "bass", "other", "vocals")}
    mix = sum(parts.values())
    late = {k: np.concatenate((np.zeros((1105, 2), np.float32), v[:-1105])) for k, v in parts.items()}
    fixed, rec = align_stems(mix, late, sr)
    assert rec["applied"] and rec["lag_frames"] == 1105 and rec["corr"] > 0.9
    assert np.allclose(fixed["drums"][:-1105], parts["drums"][:-1105])
    same, rec0 = align_stems(mix, parts, sr)
    assert not rec0["applied"] and rec0["lag_frames"] == 0 and same is parts


# ---------------------------------------------------------------- tempo cut: the intro it drops into

def _noise(db, secs, seed=0, rate=44100):
    x = np.random.default_rng(seed).standard_normal((int(secs * rate), 2)).astype(np.float32)
    return x / np.sqrt(np.mean(x ** 2)) * 10 ** (db / 20)


def _ride_row(gain_db=0.0):
    return {"gain_db": gain_db}


def test_cut_intro_ride_lifts_the_bed_to_the_outgoing_level_and_lands_on_the_body():
    """A bed 6 LU under the outgoing song is what the floor hears after the cut, whatever
    the body behind it does: ridden up by the step, back on the body's fader at the cue."""
    from djai.lean.mix import _lufs, cut_intro_ride
    sr, hc, beat = 44100, 44100 * 8, 22050
    out = _noise(-20.0, 8.0)
    y = np.concatenate((_noise(-26.0, 8.0, seed=1), _noise(-20.0, 4.0, seed=2)))
    row = _ride_row()
    g = cut_intro_ride(out, y, None, hc, beat, row, sr)
    assert row["intro_gain_db"] == pytest.approx(6.0, abs=0.3) and row["intro_limiter_gr_db"] < 0.05
    assert _lufs((y * g[:, None])[:hc - beat], sr) == pytest.approx(_lufs(out, sr), abs=0.5)
    assert g[hc - 1] == pytest.approx(1.0, abs=0.01) and np.all(g[hc:] == 1.0)    # the body keeps its own level
    # a body ride (+2 dB) stays the body's: the intro lands on it
    body = np.full(len(y), 10 ** (2 / 20), np.float32)
    g = cut_intro_ride(out, y, body.copy(), hc, beat, _ride_row(2.0), sr)
    assert g[hc - 1] == pytest.approx(10 ** (2 / 20), abs=0.01) and g[hc + 100] == pytest.approx(10 ** (2 / 20))
    assert g[hc // 2] == pytest.approx(10 ** (6 / 20), abs=0.1)


def test_cut_intro_ride_leaves_a_level_bed_alone_and_keeps_its_peaks_in_budget():
    from djai.lean.mix import INTRO_LIMIT_MAX_DB, SEAM_RIDE_PEAK_DBFS, cut_intro_ride
    sr, hc, beat = 44100, 44100 * 8, 22050
    out = _noise(-14.0, 8.0)
    level = _noise(-14.5, 8.0, seed=1)
    assert cut_intro_ride(out, level, None, hc, beat, _ride_row(), sr) is None
    # hot hits: the bed cannot take the whole step, reduction stays inside the budget
    y = _noise(-22.0, 8.0, seed=2)
    y[::4410] = 10 ** (-6 / 20)
    row = _ride_row()
    g = cut_intro_ride(out, y, None, hc, beat, row, sr)
    assert 0.0 < row["intro_gain_db"] < 8.0 and row["intro_limiter_gr_db"] <= INTRO_LIMIT_MAX_DB + 0.05
    assert np.abs(y * g[:, None]).max() <= 10 ** (SEAM_RIDE_PEAK_DBFS / 20) + 1e-4
    # never quieter than it was
    assert g[:hc - beat].min() >= 1.0 - 1e-5


@pytest.mark.slow
def test_tempo_cut_leaves_no_silence_after_an_outgoing_deck_moved_off_the_grid(tmp_path):
    """The blend before a cut moves its deck earlier to line up the hits, so that deck ends
    before the plan grid's cut: the next song must start there, not on the grid."""
    from djai.lean.mix import SAMPLE_RATE as SR
    a = _hits_deck("a", 120, 40, 30, 20)
    b = _hits_deck("b", 124, 50, 40, 30, lag_ms=25.0)
    c = _hits_deck("c", 170, 30)
    p = plan([a, b, c], overlap=8, allow_cuts=True, rate=SR)
    assert p["cuts"] == [False, True]
    rep = render([a, b, c], p, tmp_path, rate=SR)
    assert b.info["beat_align"]["applied_shift_ms"] <= -20.0        # the premise: b did move earlier
    k = round(rep["tempo_cuts"][0]["cut_s"] * SR)
    assert k < round(rep["bar_bounds_s"][p["starts"][2]] * SR)
    tr = np.load(tmp_path / "deck_tracks.npy")[2]
    assert np.flatnonzero(tr)[0] <= k + 1                           # c sounds from the cut on (fade-in: frame 0 is 0)


@pytest.mark.slow
@pytest.mark.parametrize("bpm_a, bpm_b, beats", [(120, 124, 4), (72, 138, 4)], ids=["direct", "half_time"])
def test_lift_guard_judges_the_finished_join_on_the_grid_bars(tmp_path, bpm_a, bpm_b, beats):
    """The critic hears the join after the overlap ride, against the global grid's bars (a slow
    song's native bar is 2 of them): the guard must read the same number, or it passes what the
    critic calls dominant (+3.8 dB against a guarded -0.4 dB on the 38 -> 32 half-time join)."""
    from djai.lean.mix import SAMPLE_RATE as SR, _novelty, open_wav_frames
    a = _hits_deck("a", bpm_a, 40, 30, 20)
    b = _hits_deck("b", bpm_b, 40)
    a.mix, b.mix = 0.3 * a.mix, 0.3 * b.mix                    # master limiter idle
    rep = render([a, b], plan([a, b], overlap=8, rate=SR), tmp_path, rate=SR, master=False)
    assert rep["master"]["overlap_rides"][0]["max_cut_db"] > 1.0        # the ride did move
    row = rep["master"]["join_lift_guard"][0]
    bb = np.round(np.array(rep["bar_bounds_s"]) * SR).astype(int)
    end = round(row["end_s"] * SR)
    g = int(np.searchsorted(bb, end - 200)) - 1
    bar = int(bb[g + 1] - bb[g])
    mix = np.array(open_wav_frames(tmp_path / "mix.wav"))
    r = [_novelty(mix, end, w, bar, SR) for w in (bar // beats, bar // (2 * beats))]
    heard = max(max(x["fullband_db"], x["phone_fullband_db"]) for x in r if x)
    assert heard == pytest.approx(row["after_db"], abs=1.0)


# ---------------------------------------------------------------- the handover as the ear compares it

@pytest.mark.slow
def test_seam_ride_judges_the_bars_the_song_leaves_through(tmp_path):
    """An integrated reading hides a song falling 6 LU in its last bars, and the next song jumps."""
    a = _noise_deck("a", 120, 40, -14.0, exit_bar=32, hold=24)
    bar = a.bar_frames[1]
    a.mix[bar * (32 - 8 - 5):] *= 10 ** (-6.0 / 20)            # the 5 bars before the overlap and on
    b = _noise_deck("b", 120, 30, -14.0, seed=1)
    rep = render([a, b], plan([a, b], overlap=8, rate=RATE), tmp_path, rate=RATE)
    row = rep["seam_ride"][0]
    assert row["step_lu"] == pytest.approx(6.0, abs=0.6)
    assert row["gain_db"] == pytest.approx(-5.3, abs=0.6)


def _groove(bar, bars, beats=4, seed=0):
    """Stereo noise hit on every beat, unit-free: bars repeat, nothing is new."""
    rng = np.random.default_rng(seed)
    x = 0.02 * rng.standard_normal((bar * bars, 2)).astype(np.float32)
    hit = (0.2 * rng.standard_normal((800, 2)) * np.exp(-np.arange(800) / 200)[:, None]).astype(np.float32)
    for k in range(0, len(x) - 800, bar // beats):
        x[k:k + 800] += hit
    return x


def _guard(deck, end, bar, beats, riser=None):
    from djai.lean.mix import _lift_guard
    win = (end - bar // beats - 4410, np.array(deck[end - bar // beats - 4410:end]), end)
    out = np.array(deck)
    return _lift_guard(out, 0, end, bar, beats, 44100, riser, win), out


def test_lift_guard_dips_only_the_half_beat_that_is_over_and_ends_before_the_one():
    bar, beats = 88200, 4
    beat = bar // beats
    deck = _groove(bar, 6)
    end = bar * 5
    deck[end - beat // 2:end] += (0.025 * np.random.default_rng(4).standard_normal((beat // 2, 2))).astype(np.float32)
    row, out = _guard(deck, end, bar, beats)
    assert row["incoming_dip_db"] > 0
    assert np.array_equal(out[:end - beat // 2], deck[:end - beat // 2])       # the first half beat stands
    # a level step on the downbeat clicks: the fader is back at unity on the last frames
    assert np.abs(out[end - 3:end] - deck[end - 3:end]).max() < 0.1 * np.abs(deck[end - 3:end]).max() + 1e-3
    assert np.abs(out[end - 400:end - 300] / deck[end - 400:end - 300]).max() < 0.99   # ... and only then


def test_lift_guard_leaves_a_riser_audible_and_stops_dipping_what_it_cannot_help():
    from djai.lean.mix import RISER_KEEP_DB, SAMPLE_RATE as SR, _novelty
    bar, beats = 88200, 4
    beat = bar // beats
    bed = _groove(bar, 6)
    end = bar * 5
    deck = np.array(bed)
    add = (0.3 * np.random.default_rng(3).standard_normal((beat, 2))).astype(np.float32)   # far over the limit
    mix = np.array(deck)
    mix[end - beat:end] += add
    from djai.lean.mix import _lift_guard
    silent_deck = (end - beat - 4410, np.zeros((beat + 4410, 2), np.float32), end)        # the deck adds nothing
    row = _lift_guard(mix, 0, end, bar, beats, SR, (end - beat, add), silent_deck)
    assert row["incoming_dip_db"] == 0.0 and row["riser_cut_db"] > 0
    n = _novelty(mix, end, beat, bar, SR)
    assert min(n["region_snr_db"], n["phone_region_snr_db"]) >= RISER_KEEP_DB


def test_lift_guard_brings_a_riser_back_when_the_dip_took_what_it_leaned_on():
    """Placed over the deck's own lift it read as audible; dip the lift and it must still be."""
    from djai.lean.mix import _lift_guard, _novelty
    bar, beats = 88200, 4
    beat = bar // beats
    deck = _groove(bar, 6)
    end = bar * 5
    rng = np.random.default_rng(5)
    deck[end - beat:end] += (0.025 * rng.standard_normal((beat, 2))).astype(np.float32)       # the deck's lift
    win = (end - beat - 4410, np.array(deck[end - beat - 4410:end]), end)
    from scipy.signal import butter, sosfilt
    band = butter(4, (4400, 6400), "band", fs=44100, output="sos")
    add = sosfilt(band, 0.004 * rng.standard_normal((beat, 2)), axis=0).astype(np.float32)    # a quiet riser
    mix = np.array(deck)
    mix[end - beat:end] += add
    row = _lift_guard(mix, 0, end, bar, beats, 44100, (end - beat, add), win)
    assert row["incoming_dip_db"] > 0 and row["riser_cut_db"] < 0                             # raised
    n = _novelty(mix, end, beat, bar, 44100)
    assert min(n["region_snr_db"], n["phone_region_snr_db"]) > 0.0                            # the critic's line
    assert row["after_db"] <= 0.5
