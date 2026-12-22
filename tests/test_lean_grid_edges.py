"""Tempo/beat grid edge cases (DJAI-491): beatless ends, beat and tempo breaks, exact tempo, half/double.

Synthetic beat lists on the tracker's 20 ms frames, with jitter, missed and double-time detections. They prove
the grid rules, not behaviour on real songs.
"""
import numpy as np
import pytest

from djai.lean import grid as G
from djai.lean.analysis import beat_grid as BG


def _det(true, jitter=0.004, seed=0, miss=(), double=()):
    """Frame-quantised detections: ``miss`` indices dropped, ``double`` indices get an extra half-beat hit."""
    true = np.asarray(true, float)
    t = true + np.random.default_rng(seed).normal(0, jitter, len(true))
    extra = [0.5 * (true[i] + true[i + 1]) for i in double]
    t = np.sort(np.concatenate((np.delete(t, list(miss)), extra)))
    return np.round(t * 50) / 50


def _off_ms(grid_beats, true):
    """Distance of every true beat to the nearest grid beat, ms."""
    return 1000 * np.abs(np.asarray(grid_beats)[:, None] - np.asarray(true)[None, :]).min(axis=0)


# --- beatless opening and ending -------------------------------------------------------

@pytest.mark.parametrize("mode", ["keep", "curve", "auto"])
def test_long_beatless_ends_are_filled_in_phase_with_low_confidence(mode):
    p = 0.5
    true = 45.0 + np.arange(200) * p                        # 45 s without beats, then 40 s more at the end
    det = _det(true, miss=(50, 51), double=(90,))
    downs, dur = true[::4], float(true[-1] + 40)
    g0 = G.build_grid(det, downs, dur)
    g, _ = G.refine_grid(g0, det, downs, mode=mode)
    full = np.arange(0, dur, p)
    assert g.beats[0] <= p + 0.05 and dur - g.beats[-1] <= p + 0.05
    assert len(g.beats) in (len(full) - 1, len(full), len(full) + 1)
    assert _off_ms(g.beats, full[1:-1]).max() < 40
    assert _off_ms(g.bars, true[[0, 40, 80]]).max() < 30    # bar phase unchanged
    assert _off_ms(g.bars, np.arange(1.0, 43, 2.0)).max() < 40   # and carried back through the intro
    conf = np.asarray(g.bar_confidence)
    outside = (g.bars < true[0] - 2) | (g.bars > true[-1] + 0.5)
    assert outside.sum() > 30 and conf[outside].max() < 0.5 and np.median(conf[~outside]) > 0.7
    assert g.tempo_bpm is None or len(g.tempo_bpm) == len(g.beats)


def test_build_grid_can_extend_a_detections_grid_itself():
    a = 40.0 + np.arange(60) * 0.6
    true = np.r_[a, a[-1] + 0.5 * np.arange(1, 90)]
    det = _det(true)
    plain = G.build_grid(det, det[::4], float(true[-1] + 35))
    ext = G.build_grid(det, det[::4], float(true[-1] + 35), extend_edges=True)
    assert not plain.regular and plain.beats[0] > 39            # default unchanged
    assert ext.beats[0] < 0.6 and ext.beats[-1] > true[-1] + 34
    assert np.allclose(ext.bars[np.argmin(np.abs(ext.bars - plain.bars[0]))], plain.bars[0])
    assert ext.phase_votes[ext.bar_beat_index] == max(ext.phase_votes)


# --- beat break and tempo break -------------------------------------------------------

def _break(kind):
    if kind == "pause":                                     # 2.4 beats between the last and first beat
        a = 1.0 + np.arange(100) * 0.5
        return a, a[-1] + 1.2 + np.arange(120) * 0.5
    a = 1.0 + np.arange(100) * 0.6                          # 100 -> 128 BPM, change on a beat
    return a, a[-1] + np.arange(1, 121) * 60 / 128


@pytest.mark.parametrize("kind", ["pause", "step"])
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_break_gives_two_exact_constant_grids(kind, seed):
    a, b = _break(kind)
    true = np.r_[a, b]
    det = _det(true, seed=seed, miss=(30, 150, 151), double=(60, 61))
    dur = float(true[-1] + 1)
    g0 = G.build_grid(det, det[::4], dur)
    g, info = G.refine_grid(g0, det, det[::4], onsets=true)
    assert not g.regular and g.method == "tempo_curve" and len(g.anchors) == 2
    second = g.anchors[1]
    assert abs(second["start_s"] - b[0]) < 0.015             # the change is on a beat
    assert g.beats[second["start_beat"]] == pytest.approx(second["start_s"], abs=1e-3)
    assert _off_ms(g.beats, true).max() < 15
    for part, bpm in ((g.beats[:second["start_beat"]], 60 / (a[1] - a[0])),
                      (g.beats[second["start_beat"]:], 60 / (b[1] - b[0]))):
        assert np.ptp(np.diff(part)) < 1e-9                  # no ramp, no drift inside a piece
        assert abs(60 / np.diff(part)[0] - bpm) < 0.05
    assert np.diff(g.beats).min() > 0.45 * min(a[1] - a[0], b[1] - b[0])
    final, dec = BG.decide(g0, det, det[::4], g, info, onsets=true)
    assert dec["mode"] == "dynamic" and "2 anchors" in dec["mode_reason"] and final.anchors == g.anchors
    tm = BG.tempo_map(final.beats, final.tempo_bpm, final.bpm, anchors=final.anchors)
    assert [e["start_beat"] for e in tm] == [0, second["start_beat"]]
    again = G.Grid.from_json(g.to_json())
    assert again.anchors == g.anchors
    old = g.to_json()
    old.pop("anchors")
    assert G.Grid.from_json(old).anchors is None


def test_continuously_moving_tempo_is_not_cut_into_pieces():
    n = 400
    for bpm in (84 + 2 * np.sin(np.linspace(0, 3 * np.pi, n)),   # live drummer
                np.linspace(100, 103, n),                        # slow ramp
                np.linspace(120, 135, n)):                       # fast ramp
        true = 2.0 + np.r_[0.0, np.cumsum(60 / bpm[:-1])]
        assert G.piecewise_segments(_det(true)) is None


def test_steady_track_with_a_double_time_passage_is_one_piece():
    true = 1.0 + np.arange(300) * 0.5
    assert G.piecewise_segments(_det(true, double=range(100, 160), miss=(10, 200, 201))) is None


# --- exact tempo ------------------------------------------------------------------------

@pytest.mark.parametrize("bpm", [63.3, 90.0, 99.97, 120.02, 127.7, 128.0, 140.45, 148.7])
def test_tempo_of_a_30_s_clip_is_within_0_05_bpm(bpm):
    true = np.arange(0.37, 29.9, 60 / bpm)
    for jitter in (0.0, 0.002):
        det = _det(true, jitter=jitter, seed=int(bpm * 10))
        g = G.build_grid(det, det[::4], 30.0)
        assert g.regular and abs(g.bpm - bpm) <= 0.05, (jitter, g.bpm)
        locked, _ = BG.lock_static(g, det)
        assert abs(locked.bpm - bpm) <= 0.05                 # 127.7 stays 127.7: nothing is snapped


def test_exact_fit_still_applies_after_the_hot_start_shift():
    true = np.arange(0.37, 29.9, 60 / 149.3)
    det = _det(true, jitter=0.0)
    a, b = G.build_grid(det, det[::4], 30.0), G.build_grid(det + 0.01, det[::4] + 0.01, 30.0)
    assert b.bpm == pytest.approx(a.bpm, abs=1e-6)


def test_clip_that_rounds_onto_another_tempo_cannot_be_told_apart():
    """Stated limit: 30 s at 149.91 BPM can give exactly the 20 ms frames of 150 BPM; no estimator separates them."""
    k = np.arange(60)
    slow = np.round((0.3701 + k * 60 / 149.91) * 50) / 50
    assert np.array_equal(slow, np.round((0.376 + k * 0.4) * 50) / 50)


def test_quantised_fit_leaves_unexplainable_or_unquantised_times_alone():
    k = np.arange(40.0)
    t = 0.3 + 0.4987 * k
    assert G.quantised_fit(t, k, 0.4988, 0.3) == (0.4988, 0.3)          # not on frames
    noisy = np.round((t + np.random.default_rng(0).normal(0, 0.015, 40)) * 50) / 50
    assert G.quantised_fit(noisy, k, 0.4988, 0.3) == (0.4988, 0.3)      # no line within +-10 ms


# --- half / double ----------------------------------------------------------------------

@pytest.mark.parametrize("bpm", [60, 65, 70, 90, 128, 150, 159])
def test_tempo_from_60_to_159_is_neither_halved_nor_doubled(bpm):
    true = np.arange(0.4, 60, 60 / bpm)
    det = _det(true)
    assert abs(G.build_grid(det, det[::4], 61.0).bpm - bpm) < 0.05


@pytest.mark.parametrize("bpm", [170, 174, 180])
def test_fast_tempo_is_kept_when_the_guard_is_lowered(bpm):
    """The default ``min_bar_s`` counts these at half tempo (existing convention, see test_lean_grid)."""
    true = np.arange(0.4, 60, 60 / bpm)
    det = _det(true)
    assert abs(G.build_grid(det, det[::4], 61.0).bpm - bpm / 2) < 0.05
    assert abs(G.build_grid(det, det[::4], 61.0, min_bar_s=1.3).bpm - bpm) < 0.05
