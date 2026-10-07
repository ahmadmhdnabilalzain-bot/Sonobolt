import numpy as np
import pytest
import soundfile as sf
from djai.htdemucs_worker import mono_statistics,stream_predictions


@pytest.mark.parametrize('length',[1,7,10,11,19,23,40])
def test_upstream_centered_tail_and_triangle_reconstruct_identity(length):
    audio=np.random.default_rng(2).normal(size=(2,length)).astype(np.float32)
    result=list(stream_predictions(lambda s,n:audio[:,s:s+n],
                lambda x:np.repeat(x[None,:,:]/4,4,axis=0),frames=length,window=10,hop=7))
    stems=np.concatenate([x[1] for x in result],axis=-1)
    assert stems.shape==(4,2,length)
    np.testing.assert_allclose(stems.sum(axis=0),audio,atol=2e-7)


def test_streaming_global_statistics_stereo_and_multiple_blocks(tmp_path):
    audio=np.random.default_rng(3).normal(.2,.4,(150000,2)).astype(np.float32)
    path=tmp_path/'audio.wav'
    sf.write(path,audio,44100,subtype='FLOAT')
    with sf.SoundFile(path) as reader:
        mean,std=mono_statistics(reader)
    mono=audio.mean(axis=1).astype(np.float64)
    assert mean==pytest.approx(mono.mean(),abs=1e-12)
    assert std==pytest.approx(mono.std(ddof=1),abs=1e-12)


def test_invalid_prediction_rejected():
    with pytest.raises(ValueError,match='prediction'):
        list(stream_predictions(lambda s,n:np.zeros((2,n)),lambda x:np.full((4,2,10),np.nan),
                                frames=11,window=10,hop=7))
