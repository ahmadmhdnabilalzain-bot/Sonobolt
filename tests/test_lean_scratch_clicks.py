"""The click detector, and every demo type through it (v2: the owner heard popping in v1). A demo passes when its mix has no
click spike that the music alone (same beat or songs, room and gain, no scratch) does not have."""
import numpy as np
import pytest

from djai.lean import scratch_bus as B
from djai.lean import scratch_demo as D
from djai.lean import scratch_transitions as X
from djai.lean import scratch_ttm as S

SR = S.SR


def test_the_detector_finds_clicks_and_ignores_the_clean_beat():
    loop = D.drum_loop(2)
    assert len(D.click_spikes(loop)) <= 2
    dirty = loop.copy()
    for t in (0.2, 0.45, 2.7, 3.9):
        dirty[int(t * SR), :] += 0.05                     # one-sample steps of 0.05: what a bad edge does
    found = D.new_clicks(dirty, loop)
    assert len(found) == 4 and all(min(abs(f - t) for t in (0.2, 0.45, 2.7, 3.9)) < 0.002 for f in found)
    bed = loop + B.crackle(len(loop), -45.0)                # v1's crackle bed: the popping the owner heard
    assert len(D.new_clicks(bed, loop)) > 20
    quiet = loop.copy()
    quiet[int(SR), :] += 10 ** (-90 / 20)                   # under the audibility floor
    assert D.new_clicks(quiet, loop) == []


@pytest.mark.parametrize("name", sorted(S.TECHNIQUES))
def test_every_technique_demo_is_click_free(name):
    _, _, info, _ = D.technique_clip(S.TECHNIQUES[name](32))
    assert info["new_clicks"] == 0
    assert -6.0 <= info["scratch_vs_beat_db"] <= -3.0      # inside the groove, not on top of it
    assert info["true_peak_db"] <= -1.0


def test_the_routine_is_click_free():
    _, _, info, _ = D.technique_clip(D._routine())
    assert info["new_clicks"] == 0


@pytest.fixture(scope="module")
def songs():
    loop = D.drum_loop(3)
    return dict(a=D.song("A", 96, 3), a_outro=D.song("A", 96, 3, outro_last=True), b=D.song("B", 96, 3, intro_bars=1),
                b125=D.song("B", 125, 3), drums=X.Song(0.7 * loop / np.abs(loop).max(), 96, 0.0, "drums"))


CASES = {
    "flourish": lambda s: X.power_in(s["drums"], 2, s["b"], from_beat=1, throw=True, context_bars=1, b_bars=1),
    "power_in": lambda s: X.power_in(s["a_outro"], 2, s["b"], context_bars=1, b_bars=1),
    "power_in_busy": lambda s: X.power_in(s["a"], 2, s["b"], context_bars=1, b_bars=1),
    "cut_bridge": lambda s: X.cut_bridge(s["a"], 2, s["b125"], context_bars=1, b_bars=1),
    "tape_stop": lambda s: X.tape_stop(s["a"], 2, s["b"], context_bars=1, b_bars=1),
    "throw_fade": lambda s: X.throw_fade(s["a_outro"], 2, s["b"], context_bars=1, b_bars=1),
    "backspin_125": lambda s: X.backspin(s["a"], 2, s["b125"], context_bars=1, b_bars=1),
    "backspin_96": lambda s: X.backspin(s["a"], 2, s["b"], context_bars=1, b_bars=1),
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_every_transition_demo_is_click_free(songs, case):
    tr = CASES[case](songs)
    assert D.new_clicks(tr.audio, D._music_parts(tr)) == []
