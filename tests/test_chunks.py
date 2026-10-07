import numpy as np
import pytest
from djai.chunks import separate_chunks


@pytest.mark.parametrize('length', [1, 7, 10, 11, 29, 100])
def test_overlap_add_preserves_exact_samples_and_channels(length):
    audio = np.arange(length*2, dtype=np.float32).reshape(2, length)/100
    def read(start, count):
        return audio[:, start:start+count]
    def predict(chunk):
        return np.stack([chunk*.25, chunk*.75])
    rows = list(separate_chunks(read, predict, frames=length, channels=2, window=10, hop=7, sources=2))
    result = np.concatenate([r[1] for r in rows], axis=-1)
    assert result.shape == (2, 2, length)
    np.testing.assert_allclose(result.sum(axis=0), audio, atol=1e-6)
    np.testing.assert_allclose(result[0], audio*.25, atol=1e-6)


def test_nonfinite_model_output_rejected():
    with pytest.raises(ValueError, match='nonfinite'):
        list(separate_chunks(lambda s,n: np.zeros((2,n)), lambda c: np.full((4,2,10), np.nan),
                             frames=10, channels=2, window=10, hop=7, sources=4))
