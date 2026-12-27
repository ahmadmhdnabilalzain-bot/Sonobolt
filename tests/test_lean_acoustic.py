"""The parts of the acoustic model wrapper that need no model (DJAI-569)."""
import numpy as np
import pytest

from djai.lean.structure.acoustic import RATE, Emissions, columns, fuse, spell, windows

VOCABULARY = {c: i for i, c in enumerate(" abcdefghijklmnopqrstuvwxyz'ابتمنه", start=4)}


def test_spelling_drops_punctuation_and_unknown_marks():
    assert "".join(spell("Héllo,  WORLD!", VOCABULARY)) == "hello world"
    assert "".join(spell("... !", VOCABULARY)) == ""
    assert "".join(spell("مَن", VOCABULARY)) == "من"


def test_columns_keep_the_probability_over_the_whole_vocabulary():
    logits = np.array([[0.0, 1.0, 2.0, 5.0]], np.float32)
    got = columns(logits.copy(), [0, 2])
    full = logits[0] - np.log(np.exp(logits[0]).sum())
    np.testing.assert_allclose(got[0], [full[0], full[2], full[3]], rtol=1e-5)     # the last: the best of the rest
    assert got[0].max() == pytest.approx(full.max(), abs=1e-6)


def test_windows_tile_the_recording():
    for seconds in (1, 24, 25, 25.2, 61, 240):
        samples = int(seconds * RATE)
        spans = windows(samples)
        assert spans[0][0] == 0 and spans[-1][1] == samples
        assert all(a[1] == b[0] for a, b in zip(spans, spans[1:]))
        assert all(0 <= a <= lo < hi <= b <= samples and b - a >= min(samples, RATE) for lo, hi, a, b in spans)


def test_fusing_keeps_the_characters_both_know():
    a = Emissions(np.array([[-1.0, -2.0, -3.0, -9.0]] * 3), {"a": 1, "b": 2})
    b = Emissions(np.array([[-3.0, -4.0, -5.0]] * 2), {"b": 1})
    got = fuse(a, b)
    assert got.column == {"b": 1}
    np.testing.assert_allclose(got.logp, [[-2.0, -3.5, -7.0]] * 2)
