import numpy as np
from djai.harmony import harmonic_candidates


def test_major_minor_changes_and_unknown():
    times = np.arange(0, 4.1, .1)
    chroma = np.zeros((12, len(times)))
    chroma[[0, 4, 7], :20] = 1
    chroma[[9, 0, 4], 20:] = 1
    result = harmonic_candidates(times, chroma, np.full(len(times), -20))
    assert [r['label'] for r in result['intervals'][:2]] == ['C major', 'A minor']
    ambiguous = harmonic_candidates(times, np.ones_like(chroma), np.full(len(times), -20))
    assert all(r['label'] is None for r in ambiguous['intervals'])
    assert not harmonic_candidates(times, chroma, np.full(len(times), -100))['intervals']
