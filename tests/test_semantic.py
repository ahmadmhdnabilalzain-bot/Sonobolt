import numpy as np
from djai.semantic import section_candidates


def test_uncertainty_and_chorus_occurrences():
    scores=np.array([[.9]*20+[.1]*10+[.9]*10,[.1]*20+[.9]*10+[.1]*10])
    rows=section_candidates(scores,[10,20,30],['chorus','verse'],10,4)
    assert [r['candidate_occurrence_number'] for r in rows] == [1,1,1,2]
    assert rows[-1]['end_seconds'] == 4
    assert section_candidates(np.full((2,10),.5),[],['verse','chorus'],10,1)[0]['candidate_label'] is None
