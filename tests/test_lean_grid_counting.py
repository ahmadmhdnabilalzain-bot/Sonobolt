"""A tracker that changes the level it counts at (compound metre) must not read as a tempo change."""
import numpy as np
import pytest

from djai.lean import grid as G

LONG, SHORT = 60 / 88, 60 / 132          # 2 and 3 beats of one 1.364 s bar
BAR = 3 * SHORT


def _refine(beats: np.ndarray, downbeats: np.ndarray, duration: float):
    return G.refine_grid(G.build_grid(beats, downbeats, duration), beats, downbeats)


@pytest.mark.parametrize(("tail_period", "down_step"), [
    (SHORT / 2, BAR / 2),     # eighth notes, downbeats every half bar: as Beat This marks synth six_eight_02
    (SHORT, BAR),             # quarter notes, one downbeat a bar
])
def test_counting_change_keeps_one_tempo(tail_period, down_step):
    head = LONG * np.arange(40)                                       # 20 bars felt in two
    beats = np.concatenate((head, 20 * BAR + tail_period * np.arange(192)))
    downbeats = np.concatenate((BAR * np.arange(20), np.arange(20 * BAR, beats[-1], down_step)))

    g, _ = _refine(beats, downbeats, float(beats[-1]) + 1)

    assert not g.anchors
    if down_step < BAR:       # with quarter notes build_grid counts 66 BPM, two bars in one: not this rule's job
        assert g.bpm == pytest.approx(132, rel=0.01)
        assert np.median(np.diff(g.bars)) == pytest.approx(BAR, rel=0.01)


# in 3/4 the 132 BPM bar is under 1.5 s, so the grid counts every other beat there (existing rule)
@pytest.mark.parametrize(("beats_per_bar", "bpm"), [(3, [88, 66]), (4, [88, 132])])
def test_real_three_to_two_tempo_change_is_still_split(beats_per_bar, bpm):
    head = LONG * np.arange(48)
    tail = head[-1] + LONG + SHORT * np.arange(96)
    beats = np.concatenate((head, tail))
    downbeats = np.concatenate((head[::beats_per_bar], tail[::beats_per_bar]))

    g, _ = _refine(beats, downbeats, float(beats[-1]) + 1)

    assert [round(a["bpm"]) for a in g.anchors] == bpm
