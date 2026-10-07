import numpy as np
import pytest
import soundfile as sf

pytest.importorskip('allin1_infer')
from allin1_infer.spectrogram import build_spec_processor
from allin1_infer.stems import quantize_stem_to_madmom_mono_int16
from madmom_infer.audio.signal import Signal
import torch
from djai.structure_features import stem_spectrogram


@pytest.mark.parametrize('length,gain,antiphase',[(1,.2,False),(445,.2,False),(10007,.2,False),
                                               (88123,2.5,False),(16003,.8,True)])
def test_chunked_features_equal_full_upstream(tmp_path,length,gain,antiphase):
    audio=(np.random.default_rng(2).normal(0,gain,(length,2))).astype(np.float32)
    if antiphase:
        audio[:,1]=-audio[:,0]
    path=tmp_path/'stem.wav'
    sf.write(path,audio,44100,subtype='FLOAT')
    mono=quantize_stem_to_madmom_mono_int16(torch.from_numpy(audio.T.copy()))
    expected=np.asarray(build_spec_processor()(Signal(mono,sample_rate=44100)))
    result,metadata=stem_spectrogram(path,block_frames=7)
    assert result.shape == ((length+440)//441,81)
    # BLAS filter-matrix batching can differ by a few float32 rounding units.
    np.testing.assert_allclose(result,expected,rtol=0,atol=3e-7)
    assert metadata['sample_peak'] == float(abs(audio).max())
    assert metadata['feature_frames'] == len(result)
    if antiphase:
        assert not result.any()


@pytest.mark.parametrize('rate,channels,nonfinite',[(22050,2,False),(44100,1,False),(44100,2,True)])
def test_invalid_stems_rejected(tmp_path,rate,channels,nonfinite):
    audio=np.zeros((4410,channels),np.float32)
    if nonfinite:
        audio[4,0]=np.nan
    path=tmp_path/'stem.wav'
    sf.write(path,audio,rate,subtype='FLOAT')
    with pytest.raises(ValueError):
        stem_spectrogram(path)


@pytest.mark.parametrize('block',[0,-1,1.2,True])
def test_invalid_block_size(block):
    with pytest.raises(ValueError):
        stem_spectrogram('unused.wav',block)
