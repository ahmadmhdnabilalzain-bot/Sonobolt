import pytest
from djai.duration import allocate_frames


def test_exact_duration_inclusion_and_bounds():
    for target in range(30,111):
        plan = allocate_frames([40,40,40],[10,10,10],target,5)
        assert plan['actual_frames'] == target
        assert sum(plan['passage_frames'])-10 == target
        assert all(10 <= length <= 40 for length in plan['passage_frames'])
        assert plan['start_frames'][-1]+plan['passage_frames'][-1] == target


def test_infeasible_duration_and_triple_overlap_rejected():
    with pytest.raises(ValueError, match='Infeasible'):
        allocate_frames([40,40],[10,10],100,5)
    with pytest.raises(ValueError, match='accommodate'):
        allocate_frames([40,8,40],[5,5,5],30,5)
