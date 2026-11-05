"""Synthetic behaviour of the transition-study detectors. These establish the signal logic only."""
import numpy as np
import pytest

from djai.lean.ears import transition_study as ts

RATE = ts.RATE


def harmonic(seconds: float, f0: float = 330.0, seed: int = 0) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    x = sum(np.sin(2 * np.pi * f0 * h * t) / h for h in range(1, 9))
    return x + 0.002 * np.random.default_rng(seed).standard_normal(len(t))


def scratched(seconds: float = 4.0, stroke_hz: float = 3.0) -> np.ndarray:
    """A held tone played back with a hand-like speed curve."""
    t = np.arange(int(seconds * RATE)) / RATE
    speed = 1.0 + 0.9 * np.sin(2 * np.pi * stroke_hz * t)
    phase = 2 * np.pi * 330.0 * np.cumsum(speed) / RATE
    return sum(np.sin(h * phase) / h for h in range(1, 9))


def test_scratch_detected_on_warped_tone():
    ev = ts.scratch_events(scratched())
    assert ev["passages"]
    assert ev["passages"][0]["strokes"] >= ts.SCRATCH_MIN_STROKES


def test_no_scratch_on_steady_notes():
    x = np.concatenate([harmonic(1.0, f) for f in (220, 247, 262, 294)])
    assert ts.scratch_events(x)["passages"] == []


def test_brake_detected_on_falling_pitch():
    t = np.arange(int(1.5 * RATE)) / RATE
    speed = np.clip(1.0 - t / 1.5, 0.05, 1.0)
    x = sum(np.sin(h * 2 * np.pi * 440.0 * np.cumsum(speed) / RATE) / h for h in range(1, 9))
    assert ts.scratch_events(x)["brakes"]


def test_loop_found_when_a_bar_repeats_exactly():
    rng = np.random.default_rng(1)
    beat_s = 0.5
    one = rng.standard_normal(int(beat_s * RATE * 4))
    x = np.concatenate((rng.standard_normal(len(one)), one, one, one, one))
    hits = [h for h in ts.loop_repeats(x, RATE, beat_s) if h["beats"] == 4.0]
    assert hits and hits[0]["repeats"] >= 3


def test_no_loop_in_noise():
    x = np.random.default_rng(2).standard_normal(RATE * 8)
    assert ts.loop_repeats(x, RATE, 0.5) == []


def test_song_presence_sees_both_songs_in_a_blend():
    a, b = harmonic(30.0, 220.0), harmonic(30.0, 311.0, seed=1)
    t = np.arange(len(a)) / RATE
    gain_a = np.where(t < 20.0, 1.0, 1e-4)      # A leaves at 20 s
    gain_b = np.where(t > 10.0, 1.0, 1e-4)      # B enters at 10 s
    V, tf, _ = ts.logfreq_power(a * gain_a + b * gain_b)
    L = ts.db(V)
    pa, pb, _, _ = ts.song_presence(L, tf < 8.0, tf > 22.0)
    mid = (tf > 12.0) & (tf < 18.0)
    assert pa[mid].mean() > ts.PRESENT and pb[mid].mean() > ts.PRESENT
    assert pb[tf < 8.0].mean() < ts.PRESENT < pa[tf < 8.0].mean()
    assert pa[tf > 22.0].mean() < ts.PRESENT < pb[tf > 22.0].mean()


def test_cut_sharpness_tells_a_cut_from_a_fade():
    a, b = harmonic(16.0, 220.0), harmonic(16.0, 311.0, seed=1)
    tt = np.arange(len(a)) / RATE
    Vc, tc, _ = ts.mel_power(np.where(tt < 8.0, a, b))
    fade = np.clip((tt - 4.0) / 8.0, 0.0, 1.0)
    Vf, tf, _ = ts.mel_power(a * (1 - fade) + b * fade)
    sc = ts.cut_sharpness(ts.db(Vc), tc, 8.0, 0.5, 2.0)
    sf = ts.cut_sharpness(ts.db(Vf), tf, 8.0, 0.5, 2.0)
    assert sc["width_beats"] <= ts.CUT_MAX_BEATS and abs(sc["cut_s"] - 8.0) < 0.1
    assert sf["width_beats"] > 2 * ts.CUT_MAX_BEATS


@pytest.mark.parametrize("measures,expected", [
    ({"overlap_bars": 0, "cut_width_beats": 0.6}, "quick_cut"),
    ({"overlap_bars": 16, "cut_width_beats": 8.0}, "long_blend"),
    ({"overlap_bars": 5, "cut_width_beats": 4.0}, "short_blend"),
    ({"overlap_bars": 0, "cut_width_beats": 0.6, "kick_gap_bars": 2, "entry_vs_peak_db": -1.0}, "drop_swap"),
    ({"overlap_bars": 0, "cut_width_beats": 0.6, "scratch_at_seam": 5}, "scratch_transition"),
    ({"overlap_bars": 2, "cut_width_beats": 3.0, "echo_out": True}, "echo_out"),
    ({"overlap_bars": 0, "cut_width_beats": 0.6, "filter_db": 20.0}, "filter_fade"),
])
def test_classify_names_the_technique(measures, expected):
    assert expected in [r["technique"] for r in ts.classify(measures)]


def test_classify_strength_is_bounded():
    for r in ts.classify({"overlap_bars": 32, "cut_width_beats": 12.0, "scratch_at_seam": 50}):
        assert 0.0 < r["strength"] <= 1.0


def test_aggregate_ranges_holds_only_quartiles():
    r = ts.aggregate_ranges([1.0, 2.0, None, 3.0, float("nan"), 4.0, 5.0])
    assert set(r) == {"n", "p10", "p25", "median", "p75", "p90"}
    assert r["n"] == 5 and r["median"] == 3.0
    assert ts.aggregate_ranges([None]) is None


def test_vocal_tail_reads_a_dry_stop_a_decay_and_an_echo():
    hop, beat = 0.01, 0.5
    assert ts.vocal_tail(np.full(300, -3.0), 0.0, hop, beat) is None
    dry = np.concatenate((np.full(5, -3.0), np.full(295, -70.0)))
    assert ts.vocal_tail(dry, 0.0, hop, beat)["tail_beats"] < 0.2
    plain = -0.2 * np.arange(300, dtype=float)
    r = ts.vocal_tail(plain, 0.0, hop, beat)
    assert r["tail_beats"] > 0.5 and not r["echo"]
    echo = plain + 8.0 * (np.arange(300) % 25 < 5)
    r = ts.vocal_tail(echo, 0.0, hop, beat)
    assert r["echo"] and r["echo_beats"] == 0.5


def test_filter_sweep_needs_a_steady_move():
    low = np.zeros(12)
    closing = np.concatenate((np.zeros(4), -6.0 * np.arange(1, 5), np.full(4, -24.0)))
    r = ts.filter_sweep(closing, low)
    assert r["filter_kind"] == "lowpass" and r["filter_db"] >= 20
    jumpy = 9.0 * (-1.0) ** np.arange(12)
    assert ts.filter_sweep(jumpy, low)["filter_kind"] is None


def test_transition_zone_is_empty_at_a_cut_and_covers_a_fade():
    pa = np.array([1, 1, 1, 1, 0, 0, 0, 0], float); pb = 1 - pa
    a, b = ts.transition_zone(pa, pb, 4)
    assert b - a == 0
    pa = np.array([1, 1, .8, .6, .5, .4, .2, 0, 0], float); pb = 1 - pa
    a, b = ts.transition_zone(pa, pb, 4)
    assert (a, b) == (3, 6)


def test_bar_edges_counts_bars_around_a_time():
    beats = np.arange(0, 200, 0.5)
    down = beats[::4]
    e = ts.bar_edges(beats, down, 100.0, before=4, after=4)
    assert len(e) == 9
    assert np.allclose(np.diff(e), 2.0)
    assert e[4] == 100.0


def test_reference_file_is_aggregates_only():
    import json
    from pathlib import Path
    path = Path(ts.__file__).with_name("reference_transitions.json")
    doc = json.loads(path.read_text(encoding="utf8"))
    assert doc["sample"]["seams"] > 100
    assert {"battle_routines", "club_quick_mix", "club_long_play"} <= set(doc["groups"])
    assert {r["id"] for r in doc["critic_rules"]} >= {"exit_low_end", "big_gap_drums", "zone_variety"}

    def walk(node, key=""):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, k)
        elif isinstance(node, list):
            assert len(node) <= 16, key               # no per-seam or per-bar series
            for v in node:
                walk(v, key)
    walk(doc)
    assert path.stat().st_size < 60_000
