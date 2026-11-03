"""Unit tests for the lean mixing pipeline (synthetic signals only).

These establish software behaviour (grid maths, exact copying, stretch lengths,
plan timing, gain ceiling arithmetic, boundary refinement), not musical quality.
"""
import shutil

import numpy as np
import pytest

from djai.lean.grid import build_grid, bar_frames
from djai.lean.mix import Deck, plan, split_bands, vocal_overlap
from djai.lean.sections import find_choruses, first_vocal_bar, refine_boundaries
from djai.lean.lyrics import normalize, bar_tokens

RATE = 44100


def test_regular_grid_extends_to_track_start_and_keeps_phase():
    period = 60 / 120
    beats = 7.3 + np.arange(200) * period + np.random.default_rng(0).normal(0, 0.003, 200)
    downbeats = beats[2::4]
    g = build_grid(beats, downbeats, duration=120.0)
    assert g.regular and abs(g.bpm - 120) < 0.05
    assert g.beats[0] < period            # extended back towards 0 s
    bars = g.bars
    # every bar start lands on one of the detected downbeats' grid positions
    assert np.min(np.abs(bars[:, None] - downbeats[None, :]), axis=0).max() < 0.02
    assert np.allclose(np.diff(bars), 4 * period, atol=1e-6)


def test_section_far_off_the_fit_is_not_hidden_as_outliers():
    beats = np.arange(400) * 0.5
    beats[100:140] += 0.12           # 10 % of beats a 16th note late
    g = build_grid(beats, beats[::4], duration=201.0)
    assert not g.regular


def test_double_time_detection_is_halved():
    beats = np.arange(800) * (60 / 166)
    g = build_grid(beats, beats[::4], duration=float(beats[-1] + 1))
    assert abs(g.bpm - 83) < 0.1 and g.bar_period > 2.5


def test_irregular_tempo_keeps_detected_beats():
    beats = np.cumsum(np.linspace(0.5, 0.4, 200))
    g = build_grid(beats, beats[::4], duration=float(beats[-1] + 1))
    assert not g.regular
    assert np.array_equal(g.beats, beats)


def test_bar_frames_are_integer_and_monotonic():
    beats = np.arange(400) * 0.5
    g = build_grid(beats, beats[::4], duration=200.0)
    f = bar_frames(g, RATE)
    assert f.dtype == np.int64 and np.all(np.diff(f) > 0)


def test_crossover_reconstructs_signal():
    x = np.random.default_rng(1).normal(0, 0.1, (RATE, 2)).astype(np.float32)
    low, high = split_bands(x, RATE)
    assert np.allclose(low + high, x, atol=1e-5)


def _deck(name, bpm, nbars, exit_bar=None):
    bar = int(round(RATE * 240 / bpm))
    frames = [k * bar for k in range(nbars + 1)]
    pcm = np.zeros((frames[-1], 2), np.float32)
    return Deck(name=name, mix=pcm, vocals=pcm.copy(), bar_frames=frames, bpm=bpm,
                beats_per_bar=4, exit_bar=exit_bar)


def test_plan_meets_at_midpoint_by_chorus2_and_returns_slowly():
    # DJAI-053 example: 130 -> 140 meets at 135
    a = _deck("a", 130, 80, 70)
    a.info["tempo_hold_bar"] = 54          # chorus 2 starts at prepared bar 54, exit 70
    b, c = _deck("b", 140, 90, 70), _deck("c", 132, 40)
    p = plan([a, b, c], overlap=8, ramp=16)
    t = p["tempo"]
    assert p["starts"] == [0, 62, 124]
    assert np.allclose(t[54:70], 135.0)                 # held from chorus 2 through the overlap
    assert np.all(np.diff(t[37:55]) >= 0) and t[37] == 130   # slow 16-bar rise before chorus 2
    g = p["starts"][1]
    assert np.allclose(t[g + 8:g + 8 + 16], np.sort(t[g + 8:g + 8 + 16]))  # b returns gradually
    assert abs(t[g + 30] - 140) < 1e-9
    assert np.allclose(t[124:132], 136.0)


def test_plan_refuses_more_than_10_bpm_apart():
    with pytest.raises(ValueError):
        plan([_deck("a", 120, 40, 32), _deck("b", 131, 40)])
    plan([_deck("a", 120, 40, 32), _deck("b", 130, 40)])


def test_vocal_overlap_counts_only_simultaneous_singing():
    n = RATE * 4
    t = np.arange(n) / RATE
    a = np.where(t < 2.0, 0.3 * np.sin(2 * np.pi * 300 * t), 0.0).astype(np.float32)
    b = np.where(t >= 1.5, 0.3 * np.sin(2 * np.pi * 500 * t), 0.0).astype(np.float32)
    ov = vocal_overlap([a, b], RATE)
    assert 0.4 <= ov["seconds"] <= 0.6


def test_normalize_handles_arabic_and_punctuation():
    assert normalize("Say,") == "say"
    assert normalize("أحبك") == normalize("احبك")


def test_bar_tokens_assign_by_word_start():
    words = [{"start": 0.1, "end": 0.4, "word": "oh", "p": 0.9},
             {"start": 2.1, "end": 2.4, "word": "yes", "p": 0.9},
             {"start": 2.2, "end": 2.3, "word": "noise", "p": 0.1}]
    toks = bar_tokens(words, np.array([0.0, 2.0, 4.0]))
    assert toks == [["oh"], ["yes"]]


def _synthetic_song():
    """Verse (unique words, chord A) / chorus (repeated words, chord B), x2."""
    rng = np.random.default_rng(3)
    chroma_a = np.zeros(48); chroma_a[[0, 16, 28, 40]] = 1
    chroma_b = np.zeros(48); chroma_b[[5, 21, 33, 45]] = 1
    layout = ["i"] * 4 + ["v"] * 16 + ["c"] * 8 + ["v"] * 16 + ["c"] * 8 + ["o"] * 4
    feats, tokens, mix_db, vocal = [], [], [], []
    chorus_words = [["say", "it", "right"], ["say", "it", "all"], ["oh", "you", "dont"],
                    ["mean", "it", "now"]] * 2
    ci = 0
    for k, kind in enumerate(layout):
        base = chroma_b if kind == "c" else chroma_a
        feats.append(base + rng.normal(0, 0.05, 48))
        if kind == "c":
            tokens.append(chorus_words[ci % 8]); ci += 1
            mix_db.append(-9.0)
        elif kind == "v":
            tokens.append([f"w{k}a", f"w{k}b", f"w{k}c"]); mix_db.append(-12.0)
        else:
            tokens.append([]); mix_db.append(-15.0)
        vocal.append(kind in "vc")
    f = np.array(feats)
    f /= np.linalg.norm(f, axis=1, keepdims=True)
    return {"chroma": f, "mix_db": np.array(mix_db), "vocal_db": np.zeros(len(layout)),
            "vocal_active": np.array(vocal), "nbars": len(layout)}, tokens


def test_chorus_search_prefers_repeated_words_and_snaps_to_phrases():
    feat, tokens = _synthetic_song()
    cue = first_vocal_bar(feat)
    assert cue == 4
    ch = refine_boundaries(find_choruses(feat, tokens), feat, tokens, phrase_anchor=cue)
    occ = [(o["start_bar"], o["end_bar"]) for o in ch["occurrences"]]
    assert occ == [(20, 28), (44, 52)]
    assert ch["evidence"] == "chroma_lyrics_energy"


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg with rubberband")
def test_warp_copies_native_bars_and_stretches_to_exact_lengths():
    from djai.lean.stretch import warp
    t = np.arange(RATE * 8) / RATE
    src = np.stack([np.sin(2 * np.pi * 220 * t)] * 2, axis=1).astype(np.float32) * 0.2
    bounds = [0, RATE * 2, RATE * 4, RATE * 6, RATE * 8]
    lens = [RATE * 2, RATE * 2, int(RATE * 2 * 0.99), int(RATE * 2 * 0.99)]
    try:
        y = warp(src, bounds, lens, RATE)
    except Exception as exc:  # FFmpeg built without librubberband
        pytest.skip(f"rubberband unavailable: {exc}")
    assert len(y) == sum(lens)
    assert np.array_equal(y[:RATE * 2], src[:RATE * 2])


def test_sustain_exit_moves_past_a_held_note_but_not_into_a_new_line():
    from djai.lean.sections import sustain_exit
    bars = np.arange(0, 20, 2.0)
    t = np.arange(int(20 * RATE)) / RATE
    tone = 0.3 * np.sin(2 * np.pi * 300 * t)
    held = np.where((t > 5) & (t < 8.6), tone, 0.0)            # crosses bar 4 (8 s), ends 8.6 s
    v = np.stack([held, held], axis=1).astype(np.float32)
    bar, info = sustain_exit(v, bars, 4, RATE, active_db=-30)
    assert bar == 5 and info["extended_bars"] == 1
    sung = np.where((t > 5) & (t < 12), tone, 0.0)              # keeps singing through bar 4
    v2 = np.stack([sung, sung], axis=1).astype(np.float32)
    bar2, _ = sustain_exit(v2, bars, 4, RATE, active_db=-30)
    assert bar2 == 4


def test_plan_starts_incoming_deck_so_cue_lands_on_outgoing_exit():
    a, b = _deck("a", 120, 60, 50), _deck("b", 120, 60)
    for ov in (4, 6, 8):
        p = plan([a, b], overlap=ov)
        first_b, _ = p["spans"][1]
        assert first_b == 8 - ov
        # incoming cue (prepared bar 8) = global bar starts[1] + ov = outgoing exit (50)
        assert p["starts"][1] + (8 - first_b) == 50


def test_plan_rejects_exit_too_close_to_entry():
    with pytest.raises(ValueError):
        plan([_deck("a", 120, 60, 50), _deck("b", 120, 12, 12), _deck("c", 120, 40)])


def test_peak_limiter_holds_ceiling_and_keeps_quiet_parts():
    from djai.lean.limiter import limit
    t = np.arange(RATE * 2) / RATE
    x = (0.1 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    x[RATE // 2:RATE // 2 + 200] = 0.9                      # a drum spike
    mix = np.stack([x, x], axis=1)
    m2, v2, info = limit(mix, mix * 0.5, 0.3, RATE)
    assert np.abs(m2).max() <= 0.3 + 1e-6
    assert np.allclose(m2[RATE + 5000:RATE + 6000], mix[RATE + 5000:RATE + 6000], rtol=2e-3, atol=1e-5)
    assert np.allclose(v2, m2 * 0.5, atol=1e-6)
    assert info["max_gain_reduction_db"] > 9
