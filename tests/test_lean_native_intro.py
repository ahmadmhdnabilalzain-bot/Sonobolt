"""Native intro (``djai.lean.native_intro``): the song's own 8 instrumental bars before the
first sung bar replace the generated intro; missing kicks are the song's own kick loop,
a riser ends the last half bar. Synthetic numpy audio, stubbed analysis: no models, no
real files."""
from __future__ import annotations

import types
from pathlib import Path

import numpy as np
import pytest

from djai.lean import SAMPLE_RATE, cli, native_intro as ni
from djai.lean.mix import Deck

RATE = SAMPLE_RATE
BAR = 2 * RATE                  # 2 s bars (120 bpm in 4/4): a 16th slot is 125 ms
SLOT = BAR // 16
KICK_LEN = RATE // 10
FLOOR = (0, 4, 8, 12)           # four on the floor, by slot
N_BARS = 24


def kick_wave():
    t = np.arange(KICK_LEN) / RATE
    return (0.8 * np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.03)).astype(np.float32)


def song(n_bars=N_BARS, *, vocal=None, drums_off=(), silent=(), kicks=None, seed=1, period=None, gain=None,
         burst=()):
    """(mix, vocals, drums, bar_frames). ``vocal``: {bar: amplitude} of the vocal stem (0.3 =
    loud singing, 0.03 = -20 dB bleed). ``kicks``: {bar: slots} of 60 Hz kicks in the drum stem
    (default: four on the floor in every bar); the drums also carry high-pass noise (hats).
    Bars in ``drums_off`` have no drums at all, bars in ``silent`` are silent in every stem.
    ``period``: the hats / harmony noise repeats every ``period`` bars (+ 1 % unique noise per bar: copies stay
    identifiable) so a loop-phase fill looks like a repeat; ``gain``: {bar: factor} on the mix of that bar;
    ``burst``: [(first frame, last frame, amplitude)] extra vocal-stem noise (a pickup, a tag)."""
    rng = np.random.default_rng(seed)
    n = n_bars * BAR
    hats = (0.2 * np.diff(rng.standard_normal((n, 2)), axis=0, prepend=0.0)).astype(np.float32)
    other = (0.1 * rng.standard_normal((n, 2))).astype(np.float32)
    if period:
        tile_h = [0.2 * np.diff(rng.standard_normal((BAR, 2)), axis=0, prepend=0.0) for _ in range(period)]
        tile_o = [0.1 * rng.standard_normal((BAR, 2)) for _ in range(period)]
        for b in range(n_bars):
            sl = slice(b * BAR, (b + 1) * BAR)
            hats[sl] = tile_h[b % period] + 0.002 * rng.standard_normal((BAR, 2))
            other[sl] = tile_o[b % period] + 0.001 * rng.standard_normal((BAR, 2))
    voc = rng.standard_normal((n, 2)).astype(np.float32)
    amp = np.zeros(n_bars, np.float32)
    for b, a in (vocal or {}).items():
        amp[b] = a
    voc *= np.repeat(amp, BAR)[:, None]
    for f0, f1, a in burst:
        voc[f0:f1] += (a * rng.standard_normal((f1 - f0, 2))).astype(np.float32)
    drums = hats
    kw = kick_wave()
    for b, slots in (kicks if kicks is not None else {b: FLOOR for b in range(n_bars)}).items():
        for j in slots:
            a = b * BAR + j * SLOT
            drums[a:a + KICK_LEN] += kw[:, None]
    for b in drums_off:
        drums[b * BAR:(b + 1) * BAR] = 0.0
    for b in silent:
        for x in (drums, other, voc):
            x[b * BAR:(b + 1) * BAR] = 0.0
    mix = drums + other + voc
    for b, f in (gain or {}).items():
        mix[b * BAR:(b + 1) * BAR] *= np.float32(f)
    return mix, voc, drums, [i * BAR for i in range(n_bars + 1)]


def sung(first, last=N_BARS - 1, amp=0.3):
    return {b: amp for b in range(first, last + 1)}


def loop(pattern, first=0, last=N_BARS - 1):
    """kicks dict: bar b gets pattern[(b - first) % len(pattern)] for first <= b <= last."""
    return {b: pattern[(b - first) % len(pattern)] for b in range(first, last + 1)}


def find(s, **kw):
    mix, voc, drums, bars = s
    return ni.find_native_intro(voc, mix, drums, bars, RATE, **{"grid_regular": True, **kw})


def hit_slots(drums, bars, lo, hi):
    """Detected kick slots per bar lo..hi-1 of a drum-like signal."""
    h = ni.kick_hits(ni.kick_slots(drums, bars, RATE))
    return [sorted(int(j) for j in np.flatnonzero(h[b])) for b in range(lo, hi)]


# ------------------------------------------------------------------ find_native_intro

def test_finds_the_eight_bars_before_the_first_vocal():
    r = find(song(vocal=sung(8)))
    assert r["start_bar"] == 0 and r["end_bar"] == 8
    assert r["max_vocal_rel_db"] <= ni.VOCAL_CLEAN_REL_DB and r["drum_bars"] == 8
    assert r["min_mix_rel_db"] > ni.MIN_BAR_REL_DB
    assert r["start_s"] == 0.0 and r["end_s"] == round(8 * BAR / RATE, 3)
    assert r["kick_bars_found"] == list(range(8)) and r["kick_bars_added"] == []


def test_speech_at_the_start_then_instrumental_starts_after_it():
    r = find(song(vocal={0: 0.3, 1: 0.3, **sung(10)}))
    assert (r["start_bar"], r["end_bar"]) == (2, 10)


def test_vocal_bleed_at_minus_20_db_inside_the_window_is_refused():
    assert find(song(vocal={3: 0.03, **sung(8)})) is None


def test_silent_bar_in_the_window_is_refused():
    assert find(song(vocal=sung(8), silent=(4,))) is None


def test_window_without_drums_is_refused_but_one_missing_drum_bar_is_tolerated():
    why = {}
    assert find(song(vocal=sung(8), drums_off=range(0, 8)), why=why) is None
    assert "drums present in only 0" in why["reason"]
    r = find(song(vocal=sung(8), drums_off=(3,)))
    assert r["drum_bars"] == 7 and r["kick_bars_added"] == [3]        # kick bar 3 comes from the loop
    assert find(song(vocal=sung(8), drums_off=(3, 5))) is None


def test_only_six_clean_bars_before_the_vocal_is_refused():
    assert find(song(vocal=sung(6))) is None


def test_irregular_grid_is_refused():
    why = {}
    assert find(song(vocal=sung(8)), grid_regular=False, why=why) is None and why["reason"] == "irregular bar grid"


def test_no_sustained_vocal_after_the_window_is_refused():
    assert find(song(vocal={0: 0.3, 1: 0.3})) is None              # nothing sung after
    assert find(song(vocal={10: 0.3})) is None                      # a stray one-bar tag
    assert find(song(vocal={8: 0.3, 11: 0.3})) is None              # entry + only 1 of the next 3


def test_entry_needs_two_of_the_next_three_bars_active():
    assert find(song(vocal={8: 0.3, 10: 0.3, 11: 0.3, 12: 0.3})) is not None
    assert find(song(vocal={8: 0.3, 9: 0.3, 11: 0.3, 12: 0.3})) is not None
    assert find(song(vocal={8: 0.3, 12: 0.3, 13: 0.3, 14: 0.3})) is None


def test_entry_later_than_the_search_limit_is_refused(monkeypatch):
    s = song(vocal=sung(14))
    assert find(s) is not None
    monkeypatch.setattr(ni, "MAX_ENTRY_BAR", 12)
    assert find(s) is None


def test_a_song_with_no_vocal_stem_content_is_refused():
    assert find(song(vocal={})) is None


# ------------------------------------------------------------------ kicks: detection and loop

def test_kick_slots_read_the_kicks_where_they_sit_and_nowhere_else():
    mix, voc, drums, bars = song(kicks={**loop([(0, 6)]), 3: ()})
    got = hit_slots(drums, bars, 0, 6)
    assert got == [[0, 6], [0, 6], [0, 6], [], [0, 6], [0, 6]]


def test_kick_loop_length_is_the_shortest_repeating_one():
    def L(pattern):
        d = song(kicks=loop(pattern))[2]
        h = ni.kick_hits(ni.kick_slots(d, [i * BAR for i in range(N_BARS + 1)], RATE))
        return ni.find_kick_loop(h, 8)[0]
    A, B = (0, 4, 8, 12), (0, 6, 8, 14)
    assert L([A])["loop_bars"] == 1
    assert L([A, B])["loop_bars"] == 2
    drop = L([A, A, A, (0, 4, 8)])
    assert drop["loop_bars"] == 4 and drop["min_similarity"] == 1.0   # the dropped kick is part of the loop


def test_irregular_kicks_have_no_loop():
    rng = np.random.default_rng(3)
    kicks = {b: tuple(sorted(rng.choice(16, 4, replace=False))) for b in range(N_BARS)}
    d = song(kicks=kicks)[2]
    h = ni.kick_hits(ni.kick_slots(d, [i * BAR for i in range(N_BARS + 1)], RATE))
    loop_, why = ni.find_kick_loop(h, 8)
    assert loop_ is None and "no repeating kick loop" in why


# ------------------------------------------------------------------ build_native_intro

def built(vocal, bpb=4, seed=5, **kw):
    mix, voc, drums, bars = song(vocal=vocal, **kw)
    r = ni.find_native_intro(voc, mix, drums, bars, RATE, grid_regular=True)
    pcm, tl = ni.build_native_intro(mix, voc, drums, bars, r, RATE, bpb, seed=seed)
    return mix, voc, drums, bars, r, pcm, tl


def added(pcm, mix, bar_lo, bar_hi, a=0):
    """What the builder put on top of the source (kick layer [+ riser]) over bars lo..hi-1."""
    return pcm["mix"][bar_lo * BAR:bar_hi * BAR] - mix[a + bar_lo * BAR:a + bar_hi * BAR]


def test_timeline_has_the_vocal_entry_at_bar_8_and_native_markers():
    mix, voc, drums, bars, r, pcm, tl = built(sung(8))
    assert tl["intro_kind"] == "native" and tl["intro_bars"] == 8
    assert tl["bar_frames"][0] == 0 and tl["bar_frames"][8] == 8 * BAR
    assert tl["cue_bar_source"] == 8 and tl["cue_frame_source"] == 8 * BAR
    assert tl["prefix_frames"] == 0 and tl["pickup_frames"] == 0 and tl["dropped_frames"] == 0
    assert tl["donor"]["bar"] is None and tl["donor"]["frames"] == [] and tl["bed_other_prefix"] is None
    assert len(tl["bar_frames"]) == len(bars) - r["start_bar"]
    assert np.abs(pcm["vocals"][tl["bar_frames"][8]:tl["bar_frames"][9]]).max() > 0.1   # first sung bar
    assert np.abs(pcm["vocals"][:8 * BAR]).max() == 0.0                                  # clean intro


def test_start_after_speech_drops_the_lead_in_and_rebases_bars():
    mix, voc, drums, bars, r, pcm, tl = built({0: 0.3, 1: 0.3, **sung(10)})
    assert r["start_bar"] == 2
    assert tl["dropped_frames"] == 2 * BAR and tl["cue_bar_source"] == 10
    assert tl["cue_frame_source"] == 10 * BAR and tl["bar_frames"][8] == 8 * BAR
    assert len(pcm["mix"]) == len(mix) - 2 * BAR
    a = 2 * BAR
    assert np.array_equal(pcm["mix"][:BAR], mix[a:a + BAR])          # untouched far from the riser


def test_audio_is_sample_identical_except_the_riser_in_the_last_half_bar():
    mix, voc, drums, bars, r, pcm, tl = built(sung(8))
    cue, half = tl["bar_frames"][8], BAR // 2
    out = pcm["mix"]
    assert tl["kick"]["added"] == [] and r["kick_bars_added"] == []     # kicks everywhere: none added
    assert np.array_equal(out[:cue - half], mix[:cue - half])        # intro before the half bar
    assert np.array_equal(out[cue:], mix[cue:])                      # body: sample-identical
    assert np.array_equal(pcm["vocals"], voc)                        # vocal stem untouched
    assert np.any(out[cue - half:cue] != mix[cue - half:cue])        # the riser is there
    rz = tl["riser"]
    assert (rz["start_frame"], rz["end_frame"], rz["frames"]) == (cue - half, cue, half)


def test_riser_alone_peaks_four_db_under_the_song_peak_and_ends_on_the_cue():
    mix, voc, drums, bars, r, pcm, tl = built(sung(8))
    cue, half = tl["bar_frames"][8], BAR // 2
    riser = pcm["mix"][cue - half:cue] - mix[cue - half:cue]
    rel = 20 * np.log10(np.abs(riser).max() / np.abs(mix).max())
    assert ni.RISER_MIN_REL_DB <= rel <= ni.RISER_MAX_REL_DB
    assert rel == pytest.approx(ni.RISER_TARGET_REL_DB, abs=0.1)
    assert tl["riser"]["riser_peak_rel_db"] == pytest.approx(rel, abs=0.1)
    assert np.abs(riser[-8:]).max() < 0.02 * np.abs(riser).max()     # fades out on the last frames
    assert np.abs(riser[:half // 20]).max() < 0.5 * np.abs(riser).max()   # builds up: starts quiet


def test_riser_gain_clamps_the_target_to_the_band():
    x = np.ones((10, 2), np.float32)
    for want, got in ((-1.0, ni.RISER_MAX_REL_DB), (-9.0, ni.RISER_MIN_REL_DB), (-4.0, -4.0)):
        y, rel = ni.riser_gain(x, 1.0, want)
        assert rel == got and float(np.abs(y).max()) == pytest.approx(10 ** (got / 20), rel=1e-5)


def test_riser_is_deterministic_for_a_seed_and_a_rising_family():
    assert ni.pick_riser(7).name == ni.pick_riser(7).name
    assert ni.pick_riser(7).family == ni.RISER_FAMILY and ni.pick_riser(7).anchor == "end"
    a = built(sung(8), seed=3)[5]["mix"]
    assert np.array_equal(a, built(sung(8), seed=3)[5]["mix"])


def test_half_bar_follows_the_meter_in_beats(monkeypatch):
    from djai.lean import fx
    seen = []
    orig = fx.render_fx

    def spy(preset, frames, rate, seed=0, *, beats=4.0, root_hz=None):
        seen.append((frames, beats))
        return orig(preset, frames, rate, seed, beats=beats, root_hz=root_hz)
    monkeypatch.setattr(fx, "render_fx", spy)
    built(sung(8), bpb=3)
    assert seen == [(BAR // 2, 1.5)]


# ------------------------------------------------------------------ the added kicks follow the song's own loop

def intro_kicks(**kw):
    """Build a native intro whose window has no kicks and whose song loops ``kicks``."""
    return built(sung(8), **kw)


def expect_layer(drums, bars, src_bar):
    return ni.kick_layer(drums, bars, src_bar, RATE)


def test_window_without_kicks_gets_the_songs_own_kick_layer_only_there():
    A = (0, 4, 8, 12)
    mix, voc, drums, bars, r, pcm, tl = intro_kicks(kicks=loop([A], first=8))
    assert r["kick_bars_found"] == [] and r["kick_bars_added"] == list(range(8))
    assert r["kick_reference_bar"] == 8 and r["kick_loop_bars"] == 1
    assert [d["intro_bar"] for d in tl["kick"]["added"]] == list(range(8))
    for k in range(7):                                         # bar 7 also carries the riser in its 2nd half
        got = added(pcm, mix, k, k + 1)
        assert np.allclose(got, expect_layer(drums, bars, 8), atol=1e-6)
        assert hit_slots(got, [i * BAR for i in range(2)], 0, 1) == [[0, 4, 8, 12]]
    half = BAR // 2
    assert np.allclose(added(pcm, mix, 7, 8)[:half], expect_layer(drums, bars, 8)[:half], atol=1e-6)
    cue = tl["bar_frames"][8]
    assert np.array_equal(pcm["mix"][cue:], mix[cue:])         # bars after the cue identical
    assert tl["riser"]["riser_peak_rel_db"] == pytest.approx(ni.RISER_TARGET_REL_DB, abs=0.1)
    layer = expect_layer(drums, bars, 8)
    ref = np.abs(layer).max()
    assert 0.5 < ref <= 0.9                                   # the kick's own level (0.8 in the stem), gain 1
    assert abs(layer[0]).max() == 0.0 and abs(layer[-1]).max() < 1e-3      # equal-power edge fades


def test_two_bar_alternation_is_reproduced_in_the_right_phase():
    A, B = (0, 4, 8, 12), (0, 6, 8, 14)
    mix, voc, drums, bars, r, pcm, tl = intro_kicks(kicks=loop([A, B], first=9))   # bar 9 = A, 10 = B, ...
    assert r["kick_loop_bars"] == 2 and r["kick_reference_bar"] == 9
    # intro bar k replaces source bar k: loop position (k - 9) mod 2 -> k even = B, k odd = A
    assert [src for _, src in r["kick_source_bars"]] == [10, 9, 10, 9, 10, 9, 10, 9]
    got = [hit_slots(added(pcm, mix, k, k + 1), [0, BAR], 0, 1)[0] for k in range(7)]
    assert got == [list(B), list(A)] * 3 + [list(B)]


def test_syncopated_pattern_is_reproduced_exactly_with_nothing_on_beat_three():
    S = (0, 6)                                              # beat 1 and the "and" of 2
    mix, voc, drums, bars, r, pcm, tl = intro_kicks(kicks=loop([S], first=8))
    for k in range(7):
        assert hit_slots(added(pcm, mix, k, k + 1), [0, BAR], 0, 1) == [[0, 6]]    # none on slot 8 (beat 3)


def test_four_bar_phrase_keeps_its_dropped_kick():
    P, D = (0, 4, 8, 12), (0, 4, 8)
    mix, voc, drums, bars, r, pcm, tl = intro_kicks(kicks=loop([P, P, P, D], first=8))
    assert r["kick_loop_bars"] == 4
    got = [hit_slots(added(pcm, mix, k, k + 1), [0, BAR], 0, 1)[0] for k in range(7)]
    assert got == [list(P), list(P), list(P), list(D), list(P), list(P), list(P)]   # bars 3 (and 7) drop


def test_partial_kicks_fill_only_the_missing_bars_and_leave_the_others_untouched():
    kicks = {**loop([(0, 4, 8, 12)], first=0, last=3), **loop([(0, 4, 8, 12)], first=8)}
    mix, voc, drums, bars, r, pcm, tl = intro_kicks(kicks=kicks)
    assert r["kick_bars_found"] == [0, 1, 2, 3] and r["kick_bars_added"] == [4, 5, 6, 7]
    assert np.array_equal(pcm["mix"][:4 * BAR], mix[:4 * BAR])             # bars with kicks: untouched
    for k in (4, 5, 6):
        assert np.allclose(added(pcm, mix, k, k + 1), expect_layer(drums, bars, 8), atol=1e-6)


def test_missing_kicks_and_no_loop_anywhere_falls_back():
    why = {}
    assert find(song(vocal=sung(8), kicks={}), why=why) is None
    assert why["reason"].startswith("kick pattern unreliable")
    rng = np.random.default_rng(4)
    messy = {b: tuple(sorted(rng.choice(16, 4, replace=False))) for b in range(8, N_BARS)}
    why = {}
    assert find(song(vocal=sung(8), kicks=messy), why=why) is None
    assert "no repeating kick loop" in why["reason"]


def test_a_period_three_kick_pattern_has_no_loop_of_1_2_or_4_bars_so_it_falls_back():
    kicks = {b: ((0, 4, 8, 12) if b % 3 else (0, 5)) for b in range(8, N_BARS)}
    assert find(song(vocal=sung(8), kicks=kicks)) is None                   # period-3 pattern: no 1/2/4 loop


# ------------------------------------------------------------------ build_deck wiring

def grid_of_bars(n, bpb=4, regular=True):
    return types.SimpleNamespace(bars=np.arange(n + 1) * (BAR / RATE), regular=regular, beats_per_bar=bpb,
                                 bar_period=BAR / RATE, bpm=60.0 * bpb * RATE / BAR)


def stub_cli(monkeypatch, vocal, *, regular=True, calls=None, bed_level=0.0, cue=5, **song_kw):
    """``cue``: the analysis' first-vocal bar (the engine's cue); a native window must end exactly on it."""
    calls = {} if calls is None else calls
    mix, voc, drums, bars = song(vocal=vocal, **song_kw)
    n = len(bars) - 1
    rec = {"first_vocal_bar": cue, "vocal_entry": {"onset_s": 1.0}, "chorus": {"occurrences": []},
           "stems": {"paths": {k: f"{k}.wav" for k in ("drums", "vocals")}, "alignment": None}}
    monkeypatch.setattr(cli, "analyze", lambda *a, **k: rec)
    monkeypatch.setattr(cli, "grid_of", lambda r: grid_of_bars(n, regular=regular))
    monkeypatch.setattr(cli, "load", lambda p: mix)
    monkeypatch.setattr(cli, "load_stems", lambda paths, n_: {"drums": drums, "vocals": voc})
    monkeypatch.setattr(cli, "beat_check", lambda deck, rate: {})

    def prepare(m, stems, grid, cue, rate, donor_phase_bar=0, **kw):
        calls["prepare"] = {"cue": cue, "donor_phase_bar": donor_phase_bar, "kw": kw}
        body = m[int(grid.bars[cue] * rate):]
        pre = np.full((8 * BAR, 2), bed_level * float(np.abs(m).max()), np.float32)   # bed_level x the song peak
        tl = {"bar_frames": [i * BAR for i in range(9)] + [8 * BAR + (i + 1) * BAR for i in range(n - cue)],
              "pickup_frames": 7, "cue_bar_source": cue, "donor": {"bar": 3, "frames": [0, 4 * BAR],
                                                                     "metrics": {"vocal_rel_db": -40.0}},
              "bed": np.ones((BAR, 2), np.float32), "bed_effect": np.zeros((BAR, 2), np.float32),
              "bed_offsets": [0, BAR // 4, BAR // 2, 3 * BAR // 4, BAR], "bed_other_prefix": None}
        both = np.concatenate((pre, body))
        return {"mix": both, "vocals": np.zeros_like(both)}, tl
    monkeypatch.setattr(cli, "prepare_track", prepare)
    return mix, voc, calls


def test_build_deck_uses_the_native_intro_when_the_song_has_one(monkeypatch):
    calls = {}
    mix, voc, _ = stub_cli(monkeypatch, {0: 0.3, 1: 0.3, **sung(10)}, calls=calls, cue=10)
    deck, rec = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", intro_riser=True, native_intro=True)
    assert "prepare" not in calls                                   # generated intro not built
    assert deck.info["intro_kind"] == "native"
    info = deck.info["native_intro"]
    assert info["start_bar"] == 2 and info["end_bar"] == 10 and info["dropped_s"] == round(2 * BAR / RATE, 3)
    assert info["kick_bars_found"] == list(range(8)) and info["kick_bars_added"] == []
    assert info["kick_reference_bar"] is None and info["kick"]["added"] == []
    assert info["riser"]["kind"] and info["riser"]["applied_rel_db"] == ni.RISER_TARGET_REL_DB
    assert deck.info["cue_bar"] == 10 and deck.info["pickup_frames"] == 0 and deck.info["donor_bar"] is None
    assert deck.bar_frames[0] == 0 and deck.bar_frames[8] == 8 * BAR
    assert np.array_equal(deck.mix[8 * BAR:], mix[10 * BAR:])        # body sample-identical to the source
    assert "bed_vocal_bleed_db" not in deck.info["quality"] and deck.intro_other is None
    assert "native_intro_skipped" not in deck.info


def test_native_deck_outro_still_gets_the_generated_bed_of_the_donor(monkeypatch):
    calls = {}
    stub_cli(monkeypatch, sung(8), calls=calls, cue=8)
    cli.analyze(None, None)["chorus"]["occurrences"] = [{"start_bar": 10, "end_bar": 14},
                                                        {"start_bar": 16, "end_bar": 20}]
    seen = {}
    monkeypatch.setattr(cli, "add_outro", lambda deck, timeline, src, rate: seen.update(tl=timeline, src=src))
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=False, style="outro", native_intro=True)
    assert deck.info["intro_kind"] == "native" and seen["src"] == 20
    assert seen["tl"]["intro_kind"] == "native" and seen["tl"]["cue_bar_source"] == 8     # bar mapping: native
    assert seen["tl"]["bed"] is not None and seen["tl"]["bed_offsets"]                    # the bed: generated
    assert calls["prepare"]["cue"] == 8 and deck.info["outro_bed_donor_bar"] == 3
    assert deck.info["tempo_hold_bar"] == 16                              # source bar 16 = prepared bar 8 + (16 - 8)


def test_build_deck_records_added_kicks(monkeypatch):
    stub_cli(monkeypatch, sung(8), kicks=loop([(0, 6)], first=8), cue=8)
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True)
    info = deck.info["native_intro"]
    assert info["kick_bars_added"] == list(range(8)) and info["kick_reference_bar"] == 8
    assert [a["source_bar"] for a in info["kick"]["added"]] == [8] * 8


def test_build_deck_falls_back_to_the_generated_intro_when_there_is_none(monkeypatch):
    calls = {}
    stub_cli(monkeypatch, sung(3), calls=calls, cue=3)                # only 3 bars before the cue (< MIN_NATIVE_BARS)
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True)
    assert calls["prepare"]["cue"] == 3 and calls["prepare"]["donor_phase_bar"] == 3
    assert deck.info["intro_kind"] == "generated" and "native_intro" not in deck.info
    assert deck.info["native_intro_skipped"].startswith("engine cue bar 3")
    assert deck.info["cue_bar"] == 3 and deck.info["pickup_frames"] == 7 and deck.info["donor_bar"] == 3
    assert deck.info["vocal_entry"] == {"onset_s": 1.0}
    assert "bed_vocal_bleed_db" in deck.info["quality"]


def test_build_deck_falls_back_and_says_why_when_the_kick_loop_cannot_be_established(monkeypatch):
    calls = {}
    stub_cli(monkeypatch, sung(8), kicks={}, calls=calls, cue=8)
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True)
    assert calls["prepare"]["cue"] == 8
    assert deck.info["intro_kind"] == "generated"
    assert "kick pattern unreliable" in deck.info["native_intro_skipped"]


def test_native_intro_false_reproduces_the_generated_path(monkeypatch):
    calls = {}
    stub_cli(monkeypatch, sung(8), calls=calls)                       # a qualifying song
    monkeypatch.setattr(cli, "find_native_intro", lambda *a, **k: pytest.fail("must not be consulted"))
    off, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=False)
    assert calls["prepare"]["cue"] == 5
    assert off.info["intro_kind"] == "generated" and "native_intro" not in off.info
    assert "native_intro_skipped" not in off.info
    assert off.info["donor_bar"] == 3 and off.info["pickup_frames"] == 7 and off.info["cue_bar"] == 5


def test_irregular_grid_keeps_the_generated_path(monkeypatch):
    calls = {}
    stub_cli(monkeypatch, sung(8), regular=False, calls=calls)
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True)
    assert deck.info["intro_kind"] == "generated" and calls["prepare"]["cue"] == 5
    assert deck.info["native_intro_skipped"] == "irregular bar grid"


def test_djedit_style_never_consults_the_native_intro(monkeypatch):
    stub_cli(monkeypatch, sung(8))
    monkeypatch.setattr(cli, "find_native_intro", lambda *a, **k: pytest.fail("must not be consulted"))
    z = np.zeros((BAR, 2), np.float32)
    monkeypatch.setattr(cli.djedit, "build_edit_deck",
                        lambda *a, **k: (Deck(name="s", mix=z, vocals=z, bar_frames=[0, BAR], bpm=120.0,
                                              beats_per_bar=4), {}))
    monkeypatch.setattr(cli, "edit_quality", lambda *a, **k: {})
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="djedit")
    assert "intro_kind" not in deck.info


def test_edit_quality_tolerates_a_native_timeline(monkeypatch):
    monkeypatch.setattr(cli, "beat_check", lambda deck, rate: {})
    mix, voc, drums, bars = song(vocal=sung(8))
    found = ni.find_native_intro(voc, mix, drums, bars, RATE, grid_regular=True)
    pcm, tl = ni.build_native_intro(mix, voc, drums, bars, found, RATE, 4)
    deck = Deck(name="s", mix=pcm["mix"], vocals=pcm["vocals"], bar_frames=tl["bar_frames"], bpm=120.0,
                beats_per_bar=4, info={"cue_bar": 8})
    q = cli.edit_quality(deck, tl, {"vocals": voc}, grid_of_bars(N_BARS), RATE)
    assert q["pickup_s"] == 0.0 and "bed_vocal_bleed_db" not in q and "intro_join_db" in q


# ------------------------------------------------------------------ the riser on every intro (generated too)

def test_generated_intro_gets_the_riser_in_the_last_half_bar_only(monkeypatch):
    mix, _, _ = stub_cli(monkeypatch, sung(3), cue=3)                  # no native passage: generated path
    on, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", intro_riser=True, native_intro=True)
    off, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", intro_riser=False, native_intro=True)
    cue, half = 8 * BAR, BAR // 2
    assert on.info["intro_kind"] == "generated"
    assert np.array_equal(off.mix[:cue], np.zeros((cue, 2), np.float32))           # previous output: the stub's bed
    assert np.array_equal(on.mix[:cue - half], off.mix[:cue - half])               # before the half bar: identical
    assert np.array_equal(on.mix[cue:], off.mix[cue:])                             # body after the cue: identical
    assert np.array_equal(off.mix[cue:], mix[3 * BAR:])
    riser = on.mix[cue - half:cue] - off.mix[cue - half:cue]
    rel = 20 * np.log10(np.abs(riser).max() / np.abs(mix).max())
    assert ni.RISER_MIN_REL_DB <= rel <= ni.RISER_MAX_REL_DB and rel == pytest.approx(ni.RISER_TARGET_REL_DB, abs=0.1)
    assert np.abs(riser[-8:]).max() < 0.02 * np.abs(riser).max()                   # ends on the cue
    rec = on.info["intro_riser"]
    assert (rec["half_bar_start_frame"], rec["end_frame"]) == (cue - half, cue) and rec["kind"]
    assert rec["peak_rel_db"] == pytest.approx(rel, abs=0.1)
    assert "intro_riser" not in off.info and np.array_equal(np.array(off.vocals), np.array(on.vocals))


def test_riser_alone_lands_at_minus_four_db_even_over_a_bed_as_loud_as_the_song():
    """Real songs: the generated bed alone peaks near the song peak (a cap on the SUM silenced the riser)."""
    peak, half = 1.5, BAR // 2                              # hot original: peak above full scale is fine
    pm = np.zeros((BAR, 2), np.float32)
    pm[-half:] = 0.97 * peak                                # bed + roll at the song's own level
    before = pm.copy()
    rec = ni.add_intro_riser(pm, BAR, half, RATE, 4, peak, 3)
    riser = pm[-half:] - before[-half:]
    assert 20 * np.log10(np.abs(riser).max() / peak) == pytest.approx(ni.RISER_TARGET_REL_DB, abs=0.1)
    assert rec["peak_rel_db"] == pytest.approx(ni.RISER_TARGET_REL_DB, abs=0.1) and rec["riser_peak_db"] > -240
    assert rec["sum_peak_rel_db"] > 0 and "source mix" in rec["song_peak_is"]       # the sum is information only
    assert np.array_equal(pm[:-half], before[:-half])


def test_generated_intro_riser_survives_a_loud_bed(monkeypatch):
    mix, _, _ = stub_cli(monkeypatch, sung(3), bed_level=1.0, cue=3)
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", intro_riser=True, native_intro=True)
    rec = deck.info["intro_riser"]
    assert rec["riser_peak_rel_db"] == pytest.approx(ni.RISER_TARGET_REL_DB, abs=0.1) and rec["riser_peak_db"] > -240
    cue, half = 8 * BAR, BAR // 2
    assert np.abs(deck.mix[cue - half:cue] - np.float32(np.abs(mix).max())).max() > 0       # riser really added


def test_native_intro_records_the_same_riser_and_can_switch_it_off(monkeypatch):
    mix, _, _ = stub_cli(monkeypatch, sung(8), cue=8)
    on, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", intro_riser=True, native_intro=True)
    assert on.info["intro_riser"] is on.info["native_intro"]["riser"]
    off, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", intro_riser=False, native_intro=True)
    assert off.info["intro_kind"] == "native" and "intro_riser" not in off.info
    assert np.array_equal(off.mix, mix)                    # kicks everywhere, no riser: the source, sample for sample
    assert np.array_equal(on.mix[:8 * BAR - BAR // 2], mix[:8 * BAR - BAR // 2]) and np.array_equal(on.mix[8 * BAR:], mix[8 * BAR:])


def test_djedit_style_has_no_intro_riser(monkeypatch):
    stub_cli(monkeypatch, sung(8))
    z = np.zeros((BAR, 2), np.float32)
    monkeypatch.setattr(cli.djedit, "build_edit_deck",
                        lambda *a, **k: (Deck(name="s", mix=z, vocals=z, bar_frames=[0, BAR], bpm=120.0,
                                              beats_per_bar=4), {}))
    monkeypatch.setattr(cli, "edit_quality", lambda *a, **k: {})
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="djedit")
    assert "intro_riser" not in deck.info and np.array_equal(deck.mix, z)


# ------------------------------------------------------------------ regressions from real songs (Demucs stems)

def spans(*bars):
    """ASR word spans (s) covering the given bars."""
    return [(b * BAR / RATE + 0.1, (b + 1) * BAR / RATE - 0.1) for b in bars]


def test_an_asr_word_inside_the_window_refuses_it_even_when_the_stem_is_silent():
    """Men_Gheir_Kalam / Nano: spoken voice-overs ('subscribe to the channel', 'music') in the music."""
    s = song(vocal=sung(8))
    assert find(s)["start_bar"] == 0
    why = {}
    assert find(s, word_spans=spans(3), why=why) is None                  # voice-over in bar 3
    assert find(s, word_spans=spans(15, 16)) is not None                  # words after the entry are fine
    assert find(s, word_spans=[]) is not None and find(s, word_spans=None) is not None


def test_asr_word_spans_reads_the_work_dir(tmp_path):
    assert ni.asr_word_spans(tmp_path) is None
    (tmp_path / "asr.json").write_text('{"words": [{"start": 1.0, "end": 1.5, "word": "a"}]}')
    assert ni.asr_word_spans(tmp_path) == [(1.0, 1.5)]
    (tmp_path / "asr_mvsep.json").write_text('{"words": [{"start": 2.0, "end": 2.5, "word": "b"}]}')
    assert ni.asr_word_spans(tmp_path) == [(2.0, 2.5)]                    # same precedence as analyze


def test_demucs_like_leakage_is_clean_but_a_faint_voice_tail_is_not():
    """Measured on 4 songs: true instrumental bars sit 45-65 dB under the singing p90 (Heseeny 54-62, Men_Gheir_Kalam
    58-64), while a reverb tail / ghost voice sits at -27..-31 (Nano bar 17) and ad-libs at -14..-19: -30 separates them."""
    leak = song(vocal={**{b: 0.3 * 10 ** (-45 / 20) for b in range(8)}, **sung(8)})      # -45 dB leakage in the window
    assert find(leak)["start_bar"] == 0
    tail = song(vocal={0: 0.3 * 10 ** (-27 / 20), **{b: 0.3 * 10 ** (-45 / 20) for b in range(1, 8)}, **sung(8)})
    assert find(tail) is None                                              # one bar at -27 dB (a voice tail): not clean


def test_kick_loop_is_found_across_a_long_drumless_vocal_section_and_a_break():
    """Heseeny: groove bars 8-14, 17 drumless vocal bars, the groove returns at bar 32 after a kickless bar 31."""
    four = {b: FLOOR for b in range(1, 8)}                                 # window bars 1-7 have kicks, bar 0 is ambient
    four.update({b: FLOOR for b in range(25, 31)})
    four.update({b: FLOOR for b in range(32, 40)})                         # bar 31: kickless break
    s = song(n_bars=40, vocal=sung(8, 39), kicks=four)
    r = find(s)
    assert r["kick_bars_found"] == list(range(1, 8)) and r["kick_bars_added"] == [0]
    assert r["kick_reference_bar"] >= 32 and r["kick_loop_bars"] == 1


def test_a_long_gap_is_fine_for_a_one_bar_loop_but_not_for_a_phase_dependent_one():
    A, B = (0, 4, 8, 12), (0, 6, 8, 14)
    kicks = {b: FLOOR for b in range(1, 8)}
    kicks.update({b: (A, B)[(b - 32) % 2] for b in range(32, 40)})        # 2-bar alternation, 24 bars after the entry
    why = {}
    assert find(song(n_bars=40, vocal=sung(8, 39), kicks=kicks), why=why) is None
    assert "kick pattern unreliable" in why["reason"]
    near = {b: FLOOR for b in range(1, 8)}
    near.update({b: (A, B)[(b - 8) % 2] for b in range(8 + 2, 24)})       # alternation starting 2 bars after the entry
    r = find(song(n_bars=24, vocal=sung(8), kicks=near))
    assert r is not None and r["kick_loop_bars"] == 2


# ------------------------------------------------------------------ the window must end on the engine's cue

def test_required_end_bar_accepts_the_eight_clean_bars_right_before_the_cue():
    s = song(vocal=sung(8))
    r = find(s, required_end_bar=8)
    assert (r["start_bar"], r["end_bar"]) == (0, 8)
    r = find(song(vocal={0: 0.3, 1: 0.3, **sung(10)}), required_end_bar=10)
    assert (r["start_bar"], r["end_bar"]) == (2, 10)


def test_wordless_vocalise_before_the_worded_cue_refuses_the_window():
    """Heseeny: a drumless wordless vocalise (bars 8-15) before the first worded entry (cue 16)."""
    s = song(vocal=sung(8))
    assert find(s)["end_bar"] == 8                                   # earliest-window mode would take the vocalise entry
    why = {}
    assert find(s, required_end_bar=16, word_spans=spans(*range(16, 24)), why=why) is None
    assert "engine cue bar 16" in why["reason"] and "first rejecting bar 15" in why["reason"]


def test_required_end_bar_reports_the_other_refusals_precisely():
    why = {}
    assert find(song(vocal=sung(8), drums_off=range(0, 8)), required_end_bar=8, why=why) is None
    assert "engine cue bar 8" in why["reason"] and "drums" in why["reason"]
    why = {}
    assert find(song(vocal=sung(8), silent=(6,)), required_end_bar=8, why=why) is None
    assert "first rejecting bar 6" in why["reason"] and "near-silent" in why["reason"]
    why = {}
    assert find(song(vocal=sung(8)), required_end_bar=3, why=why) is None and "fewer than 4 bars" in why["reason"]
    why = {}
    assert find(song(vocal=sung(8), kicks={}), required_end_bar=8, why=why) is None
    assert why["reason"].startswith("engine cue bar 8: kick pattern unreliable")


def test_build_deck_passes_the_engine_cue_and_refuses_an_earlier_vocal_entry(monkeypatch):
    calls = {}
    stub_cli(monkeypatch, sung(8), calls=calls, cue=16)             # stem vocal from bar 8, the engine's cue is bar 16
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True)
    assert deck.info["intro_kind"] == "generated" and calls["prepare"]["cue"] == 16
    assert deck.info["native_intro_skipped"].startswith("engine cue bar 16: ")


# ------------------------------------------------------------------ fills, seam, pickup, speech-first cue

A_PAT, B_PAT, D_PAT = (0, 4, 8, 12), (0, 6, 8, 14), (0, 4, 8)
EASE = int(0.003 * RATE) + 2                     # the direct-mode seam eases the passage head over 3 ms


def req(s, cue, **kw):
    return find(s, required_end_bar=cue, **kw)


def build(s, found, *, riser=False, bpb=4):
    mix, voc, drums, bars = s
    return ni.build_native_intro(mix, voc, drums, bars, found, RATE, bpb, riser=riser)


def word(f0, f1):
    return (f0 / RATE, f1 / RATE)


def test_seven_bar_passage_becomes_an_eight_bar_intro_with_one_fill_bar():
    s = song(period=1, vocal={0: 0.3, **sung(8)})
    mix, voc, drums, bars = s
    r = req(s, 8)
    assert (r["start_bar"], r["end_bar"], r["passage_bars"], r["fill_bars"]) == (1, 8, 7, 1)
    assert r["loop_bars"] == 1 and r["loop_source"] == "kick" and r["fill_source_bars"] == [1]
    pcm, tl = build(s, r)
    assert tl["bar_frames"][1] == BAR and tl["bar_frames"][8] == 8 * BAR and tl["cue_bar_source"] == 8
    assert tl["fill_bars"] == 1 and tl["passage_bars"] == 7 and tl["dropped_frames"] == BAR
    assert np.array_equal(pcm["mix"][:BAR], mix[bars[1]:bars[2]])              # the fill is the song's own audio
    assert np.array_equal(pcm["vocals"][:BAR], voc[bars[1]:bars[2]])           # ... and the vocal stem stays aligned
    assert np.array_equal(pcm["mix"][BAR + EASE:], mix[bars[1] + EASE:])       # passage + body: sample-identical
    assert np.array_equal(pcm["vocals"][BAR:], voc[bars[1]:])
    assert tl["seam"]["mode"] == "direct" and tl["seam"]["audible"] is False and tl["seam"]["seam_bar"] == 1


def test_fill_follows_the_loop_phase_for_a_two_bar_loop():
    s = song(period=2, vocal={0: 0.3, **sung(8)}, kicks=loop([A_PAT, B_PAT], first=1))
    mix, _, _, bars = s
    r = req(s, 8)
    assert r["passage_bars"] == 7 and r["loop_bars"] == 2 and r["loop_source"] == "kick"
    assert r["fill_source_bars"] == [2]                                         # the bar before P0 in a 2-bar loop is P1
    pcm, tl = build(s, r)
    assert np.array_equal(pcm["mix"][:BAR], mix[bars[2]:bars[3]])


def test_fill_follows_the_loop_phase_for_a_four_bar_phrase_with_a_dropped_kick():
    s = song(period=4, vocal={0: 0.3, 1: 0.3, **sung(8)}, kicks=loop([A_PAT, A_PAT, A_PAT, D_PAT], first=2))
    mix, _, _, bars = s
    r = req(s, 8)
    assert (r["start_bar"], r["passage_bars"], r["fill_bars"], r["loop_bars"]) == (2, 6, 2, 4)
    assert r["fill_source_bars"] == [4, 5]                                      # P2, P3 (P3 is the dropped-kick bar)
    pcm, tl = build(s, r)
    assert np.array_equal(pcm["mix"][:BAR], mix[bars[4]:bars[5]])
    assert np.array_equal(pcm["mix"][BAR:2 * BAR], mix[bars[5]:bars[6]])
    assert np.array_equal(pcm["mix"][2 * BAR + EASE:], mix[bars[2] + EASE:])
    assert tl["bar_frames"][2] == 2 * BAR and tl["bar_frames"][8] == 8 * BAR


def test_preroll_seam_keeps_the_passage_sample_identical():
    s = song(period=4)
    mix, voc, drums, bars = s
    found = {"start_bar": 2, "end_bar": 8, "passage_bars": 6, "fill_bars": 2, "loop_bars": 4,
             "fill_source_bars": [4, 5], "singing_ref_db": -10.0, "kick_source_bars": [],
             "kick_bars_found": list(range(8)), "pickup": None}
    pcm, tl = ni.build_native_intro(mix, voc, drums, bars, found, RATE, 4, riser=False)
    xf = int(round(BAR * ni.LOOP_XFADE_BEATS / 4))
    assert tl["seam"]["mode"] == "preroll" and tl["seam"]["frames"] == xf and xf == BAR // 16
    assert np.array_equal(pcm["mix"][2 * BAR:], mix[bars[2]:])                  # nothing of the passage is touched
    assert np.array_equal(pcm["mix"][:BAR], mix[bars[4]:bars[5]])
    assert np.array_equal(pcm["mix"][BAR:2 * BAR - xf], mix[bars[5]:bars[6] - xf])
    assert np.any(pcm["mix"][2 * BAR - xf:2 * BAR] != mix[bars[6] - xf:bars[6]])      # the short crossfade
    assert tl["seam"]["audible"] is False


def test_three_bar_passage_is_refused():
    why = {}
    assert req(song(vocal={**{b: 0.3 for b in range(5)}, **sung(8)}), 8, why=why) is None
    assert "only 3 clean bars" in why["reason"]


def test_harsh_fill_seam_is_refused():
    rng = np.random.default_rng(5)
    kicks = {b: tuple(sorted(int(x) for x in rng.choice(16, 4, replace=False))) for b in range(N_BARS)}
    s = song(period=4, vocal={0: 0.3, **sung(8)}, kicks=kicks, gain={4: 8.0})         # the fill copies a bar 18 dB louder
    r = req(s, 8)
    assert r["loop_source"] == "default" and r["fill_source_bars"] == [4]
    with pytest.raises(ni.NativeIntroRefused, match="seam audible"):
        build(s, r)


def test_a_decaying_reverb_tail_bar_is_not_clean_and_ends_the_run():
    def lvl(x):
        return 0.3 * 10 ** (x / 20)
    s = song(vocal={0: lvl(-22), 1: lvl(-27), 2: lvl(-34), **sung(8)})
    r = req(s, 8)
    assert (r["start_bar"], r["passage_bars"], r["fill_bars"]) == (2, 6, 2)           # bar 1 (-27 dB) stays out


# ---- pickup in the last half bar before the entry

def pickup_song(amp=0.3, start=0.6, end=1.0, **kw):
    return song(burst=[(int(7 * BAR + start * BAR), int(7 * BAR + end * BAR), amp)], vocal=sung(8), **kw)


def test_a_word_starting_in_the_last_half_bar_and_running_on_is_a_pickup():
    s = pickup_song()
    r = req(s, 8, word_spans=[word(7.6 * BAR, 8.2 * BAR)])
    assert (r["start_bar"], r["passage_bars"]) == (0, 8) and r["pickup"]["kind"] == "word"
    assert r["pickup"]["frames"] == pytest.approx(0.4 * BAR, abs=2) and r["pickup"]["ms"] == pytest.approx(800, abs=1)
    assert r["pickup"]["rel_db"] > ni.VOCAL_CLEAN_REL_DB
    mix, voc, _, bars = s
    pcm, tl = build(s, r)
    n = r["pickup"]["frames"]
    assert np.array_equal(pcm["mix"][bars[8] - n:bars[8]], mix[bars[8] - n:bars[8]])         # the pickup is not cut or faded
    assert np.array_equal(pcm["vocals"][bars[8] - n:bars[8]], voc[bars[8] - n:bars[8]])
    assert tl["pickup_frames"] == n and tl["pickup"]["prepared_start_frame"] == bars[8] - n
    assert req(s, 8)["pickup"]["kind"] == "stem"                                                # no ASR: found on the stem
    assert req(song(vocal=sung(8)), 8)["pickup"] is None


def test_the_same_word_in_the_first_half_of_the_final_bar_refuses_the_window():
    s = pickup_song(start=0.1, end=0.4)
    why = {}
    assert req(s, 8, word_spans=[word(7.1 * BAR, 8.2 * BAR)], why=why) is None
    assert "first rejecting bar 7" in why["reason"]


def test_a_stray_tag_in_the_last_half_bar_that_stops_before_the_entry_is_refused():
    s = song(burst=[(int(7.6 * BAR), int(7.9 * BAR), 0.3)], vocal=sung(9))
    why = {}
    assert req(s, 8, why=why) is None and "first rejecting bar 7" in why["reason"]


def test_an_asr_word_in_an_earlier_window_bar_still_rejects_that_part():
    s = pickup_song()
    r = req(s, 8, word_spans=[word(7.6 * BAR, 8.2 * BAR), word(3.2 * BAR, 3.4 * BAR)])
    assert r["pickup"] is not None and (r["start_bar"], r["passage_bars"], r["fill_bars"]) == (4, 4, 4)


def test_riser_is_lowered_to_the_band_edge_over_a_weak_pickup_and_flagged_when_it_still_masks():
    weak = pickup_song(amp=0.02)
    _, tl = build(weak, req(weak, 8), riser=True)
    rz = tl["riser"]
    assert rz["lowered_for_pickup"] is True and rz["applied_rel_db"] == ni.RISER_MIN_REL_DB
    assert rz["riser_peak_rel_db"] == pytest.approx(ni.RISER_MIN_REL_DB, abs=0.1) and rz["pickup_masked"] is True
    strong = pickup_song(amp=0.3)
    _, tl = build(strong, req(strong, 8), riser=True)
    rz = tl["riser"]
    assert rz["lowered_for_pickup"] is False and rz["pickup_masked"] is False
    assert rz["riser_peak_rel_db"] == pytest.approx(ni.RISER_TARGET_REL_DB, abs=0.1) and "riser_minus_pickup_db" in rz


# ---- speech-first songs: the effective cue

def speech_first(**kw):
    vocal = {**{b: 0.3 for b in range(6)}, **sung(13)}
    words = spans(*range(6)) + spans(*range(13, N_BARS))
    return song(drums_off=range(6), kicks=loop([A_PAT], first=6), vocal=vocal, **kw), words


def test_effective_cue_is_the_first_sustained_worded_vocal_after_the_groove_starts():
    s, words = speech_first()
    mix, voc, drums, bars = s
    cue, info = ni.effective_cue(voc, drums, bars, RATE, words, 0)
    assert cue == 13 and info["first_groove_bar"] == 6 and info["analysis_cue"] == 0
    r = req(s, cue, word_spans=words)
    assert (r["start_bar"], r["passage_bars"], r["fill_bars"]) == (6, 7, 1)               # speech bar 5 ends the run
    assert ni.effective_cue(voc, drums, bars, RATE, words, 8)[0] == 8                     # cue already in the groove
    assert ni.effective_cue(voc, drums, bars, RATE, None, 0)[0] == 0                      # no ASR: unchanged
    assert ni.effective_cue(voc, drums, bars, RATE, words[:6], 0)[0] == 0                 # no sung entry after the groove


def test_a_pickup_never_moves_the_effective_cue_earlier():
    s, words = speech_first(burst=[(int(12.6 * BAR), 13 * BAR, 0.3)])
    mix, voc, drums, bars = s
    words = words + [word(12.6 * BAR, 13.2 * BAR)]
    assert ni.effective_cue(voc, drums, bars, RATE, words, 0)[0] == 13                    # not 12, the pickup bar
    r = req(s, 13, word_spans=words)
    assert r["pickup"]["kind"] == "word" and (r["start_bar"], r["passage_bars"]) == (6, 7)


def test_build_deck_uses_the_effective_cue_and_the_pickup_for_a_speech_first_song(monkeypatch):
    words = (spans(*range(6)) + spans(*range(13, N_BARS)) + [word(12.6 * BAR, 13.2 * BAR)])
    calls = {}
    stub_cli(monkeypatch, {**{b: 0.3 for b in range(6)}, **sung(13)}, calls=calls, cue=0, drums_off=range(6),
             kicks=loop([A_PAT], first=6), burst=[(int(12.6 * BAR), 13 * BAR, 0.3)], period=1)
    monkeypatch.setattr(cli, "asr_word_spans", lambda work: words)
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True)
    n = deck.info["native_intro"]
    assert "prepare" not in calls and deck.info["intro_kind"] == "native" and deck.info["cue_bar"] == 13
    assert n["cue"]["effective_cue"] == 13 and n["cue"]["analysis_cue"] == 0 and (n["passage_bars"], n["fill_bars"]) == (7, 1)
    assert deck.info["pickup_frames"] == n["pickup"]["frames"] > 0 and n["seam"]["audible"] is False
    assert n["dropped_s"] == round(6 * BAR / RATE, 3)


def test_native_path_falls_back_with_the_analysis_cue_when_nothing_qualifies(monkeypatch):
    calls = {}
    stub_cli(monkeypatch, {**{b: 0.3 for b in range(6)}, **sung(13)}, calls=calls, cue=0, kicks={})
    monkeypatch.setattr(cli, "asr_word_spans", lambda work: spans(*range(6)) + spans(*range(13, N_BARS)))
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True)
    assert deck.info["intro_kind"] == "generated" and calls["prepare"]["cue"] == 0 and deck.info["cue_bar"] == 0
    assert deck.info["native_intro_skipped"].startswith("engine cue bar 0") and "native_intro_cue" not in deck.info


def test_a_refused_seam_falls_back_to_the_generated_intro_on_the_analysis_cue(monkeypatch):
    calls = {}
    rng = np.random.default_rng(5)
    kicks = {b: tuple(sorted(int(x) for x in rng.choice(16, 4, replace=False))) for b in range(6, N_BARS)}
    stub_cli(monkeypatch, {**{b: 0.3 for b in range(6)}, **sung(13)}, calls=calls, cue=0, drums_off=range(6),
             kicks=kicks, period=4, gain={9: 50.0})
    monkeypatch.setattr(cli, "asr_word_spans", lambda work: spans(*range(6)) + spans(*range(13, N_BARS)))
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True)
    assert deck.info["intro_kind"] == "generated" and calls["prepare"]["cue"] == 0
    assert "seam audible" in deck.info["native_intro_skipped"]
    assert deck.info["native_intro_cue"]["effective_cue"] == 13


# ------------------------------------------------------------------ opt-in, error fallback, no aliasing

def test_native_intro_is_opt_in_for_every_caller_that_does_not_ask(monkeypatch):
    import inspect
    assert inspect.signature(cli.build_deck).parameters["native_intro"].default is False
    calls = {}
    stub_cli(monkeypatch, sung(8), calls=calls, cue=8)               # a song that would qualify
    monkeypatch.setattr(cli, "find_native_intro", lambda *a, **k: pytest.fail("must not be consulted"))
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus")
    assert deck.info["intro_kind"] == "generated" and calls["prepare"]["cue"] == 8
    assert "native_intro_skipped" not in deck.info


def test_a_malformed_word_span_falls_back_to_the_generated_intro(monkeypatch):
    calls = {}
    stub_cli(monkeypatch, sung(8), calls=calls, cue=8)
    monkeypatch.setattr(cli, "asr_word_spans", lambda work: [("start", "end")])
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True)
    assert deck.info["intro_kind"] == "generated" and calls["prepare"]["cue"] == 8
    assert deck.info["native_intro_skipped"] == "native intro error: ValueError"      # the type only, no paths


def test_a_grid_without_bars_falls_back_to_the_generated_intro(monkeypatch):
    calls = {}
    stub_cli(monkeypatch, sung(8), calls=calls, cue=0)
    monkeypatch.setattr(cli, "grid_of", lambda r: grid_of_bars(0))
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True)
    assert deck.info["intro_kind"] == "generated" and calls["prepare"]["cue"] == 0
    assert deck.info["native_intro_skipped"]                                        # an error type or a refusal reason


def test_native_decks_share_no_memory_with_the_stems_and_leave_them_unmodified(monkeypatch):
    mix, voc, drums, bars = song(vocal=sung(8))
    mix0, voc0 = mix.copy(), voc.copy()
    found = ni.find_native_intro(voc, mix, drums, bars, RATE, grid_regular=True, required_end_bar=8)
    assert found["fill_bars"] == 0
    pcm, _ = ni.build_native_intro(mix, voc, drums, bars, found, RATE, 4, riser=True)
    assert pcm["mix"].dtype == np.float32 and pcm["vocals"].dtype == np.float32
    assert not np.shares_memory(pcm["vocals"], voc) and not np.shares_memory(pcm["mix"], mix)
    assert np.array_equal(mix, mix0) and np.array_equal(voc, voc0)                  # riser and kicks never touch the source
    pcm["vocals"][:10] = 123.0
    assert np.array_equal(voc, voc0)
    s2 = song(period=1, vocal={0: 0.3, **sung(8)})
    f2 = ni.find_native_intro(s2[1], s2[0], s2[2], s2[3], RATE, grid_regular=True, required_end_bar=8)
    p2, _ = ni.build_native_intro(s2[0], s2[1], s2[2], s2[3], f2, RATE, 4)
    assert f2["fill_bars"] == 1 and not np.shares_memory(p2["vocals"], s2[1]) and p2["vocals"].dtype == np.float32


def test_build_deck_leaves_the_source_arrays_unmodified(monkeypatch):
    mix, voc, _ = stub_cli(monkeypatch, sung(8), cue=8)
    mix0, voc0 = mix.copy(), voc.copy()
    deck, _ = cli.build_deck(Path("s.mp3"), Path("w"), last=True, style="chorus", native_intro=True, intro_riser=True)
    assert deck.info["intro_kind"] == "native" and deck.vocals.dtype == np.float32
    assert not np.shares_memory(deck.vocals, voc) and not np.shares_memory(deck.mix, mix)
    assert np.array_equal(mix, mix0) and np.array_equal(voc, voc0)


def test_the_finder_accepts_mono_arrays_but_the_builder_wants_stereo():
    mix, voc, drums, bars = song(vocal=sung(8))
    r = ni.find_native_intro(voc[:, 0], mix[:, 0], drums[:, 0], bars, RATE, grid_regular=True, required_end_bar=8)
    assert r is not None and (r["start_bar"], r["passage_bars"]) == (0, 8) and r["kick_bars_added"] == []
    with pytest.raises(ValueError, match="stereo"):
        ni.build_native_intro(mix[:, 0], voc[:, 0], drums[:, 0], bars, r, RATE, 4)
