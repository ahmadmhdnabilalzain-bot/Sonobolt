"""The before/after comparison of two scoreboard runs: what counts as worse."""
import pytest

from tools.analysis import compare_runs as C


def song(sid, **scores):
    return {"dataset": "d", "id": sid, "split": "tune", "scores": scores}


def test_worse_respects_direction_size_and_margin():
    old = [song("a", beat_f70=0.9, grid_offset_ms=-12.0, tempo_half_double=0.0, key_exact=1.0, grid_drift_ms=1.0)]
    new = [song("a", beat_f70=0.89, grid_offset_ms=1.0, tempo_half_double=1.0, key_exact=None, grid_drift_ms=9.0)]
    got = {r["metric"] for r in C.worse(old, new)}
    # -12 -> 1 ms is an improvement by size; 0.01 of F is under the margin; a lost value counts as worse
    assert got == {"tempo_half_double", "key_exact", "grid_drift_ms"}


def test_runs_over_different_songs_are_refused():
    with pytest.raises(ValueError, match="different songs"):
        C.worse([song("a")], [song("b")])
