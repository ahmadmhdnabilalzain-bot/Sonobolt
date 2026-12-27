"""The parts of the acoustic model wrapper that need no model (DJAI-569)."""
import numpy as np
import pytest

from djai.lean.structure import acoustic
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


def test_every_language_model_is_pinned_and_licensed_for_use(tmp_path, monkeypatch):
    assert set(acoustic.LANGUAGE_MODELS) == {"ar", "de", "en", "es", "fr", "hi", "tr"}
    for spec in acoustic.LANGUAGE_MODELS.values():
        assert spec["licence"] in ("apache-2.0", "mit", "cc-by-4.0") and len(spec["commit"]) == 40
        assert all(len(sha) == 64 for sha in spec["files"].values()) and "pytorch_model.bin" in spec["files"]
    asked = []
    monkeypatch.setattr(acoustic, "fetch", lambda url, sha, dest: asked.append((url, dest)))
    assert acoustic.fetch_language("xx", tmp_path) is None and not asked
    assert acoustic.fetch_language("tr", tmp_path) == tmp_path / "w2v-tr" and len(asked) == 4
    assert all("708639f5" in url for url, _ in asked)


def test_a_row_the_model_does_not_give_reads_as_blank():
    wave = np.random.default_rng(0).normal(0, 0.1, RATE * 3).astype(np.float32)
    logp = acoustic._windowed(wave, lambda x: np.zeros((len(x) // 320 - 1, 4), np.float32), [0, 2])
    assert logp[-1, 0] == 0.0 and (logp[-1, 1:] < -20).all()
    assert np.exp(logp).sum(axis=1).max() <= 1.001
