"""Staged tests; do not execute while frozen model experiment is active."""
import numpy as np
import pytest
import torch
import soundfile as sf
from djai.veracity_network import magnitude_spectrum,build_network,predict_logits

from djai import veracity_streaming as m

@pytest.mark.parametrize('length',[513,630,2205,2371,8000])
def test_global_spectrum_edges_and_seams(length):
 rng=np.random.default_rng(3);audio=rng.normal(0,.1,length).astype(np.float32)
 audio[length//2]=.9
 expected=magnitude_spectrum(audio);calls=[]
 def reader(a,b):
  assert 0<=a<b<=length;calls.append((a,b));return audio[a:b]
 for i in range(0,len(expected),3):
  end=min(len(expected),i+3)
  observed=m.spectrum_frames(reader,length,i-57,end+57)
  target=torch.nn.functional.pad(expected,(0,0,57,57))[i:end+114]
  torch.testing.assert_close(observed,target,rtol=1e-6,atol=1e-6)
 assert max(b-a for a,b in calls)<=146*315+1024

def test_network_stream_parity_and_cancel(tmp_path):
 torch.set_num_threads(2);torch.manual_seed(7)
 audio=np.sin(np.arange(2205,dtype=np.float32)*.1).astype(np.float32)
 path=tmp_path/'source.wav';sf.write(path,audio,22050,subtype='FLOAT');model=build_network()
 actual=m.stream_logits(model,path,output_chunk_frames=3)
 np.testing.assert_allclose(actual,predict_logits(model,audio,batch_size=3),rtol=1e-5,atol=1e-6)
 def cancel(info):raise RuntimeError('cancel')
 with pytest.raises(RuntimeError,match='cancel'):m.stream_logits(model,path,progress=cancel)

@pytest.mark.parametrize('length',[1,2,55,56,57,1111])
def test_median_global_halos(length):
 rng=np.random.default_rng(6);scores=rng.random(length,dtype=np.float32)
 expected=np.partition(np.lib.stride_tricks.sliding_window_view(np.pad(scores,(28,27),mode='edge'),56),28,axis=1)[:,28]
 np.testing.assert_array_equal(m.smooth_scores(scores,chunk_frames=7),expected)

def test_invalid_bounds_and_samples():
 with pytest.raises(ValueError):m.spectrum_frames(lambda a,b:np.zeros(b-a,np.float32),513,0,147)
 with pytest.raises(ValueError):m.spectrum_frames(lambda a,b:np.full(b-a,np.nan,np.float32),513,0,1)
 with pytest.raises(ValueError):m.spectrum_frames(lambda a,b:np.full(b-a,1e7,np.float32),513,0,1)
 with pytest.raises(ValueError):m.smooth_scores(np.array([np.nan],np.float32))

def test_long_fake_model_frame_order_and_30second_boundary(tmp_path):
    count=22050*31+73
    audio=(.1*np.sin(np.arange(count,dtype=np.float64)*.17)*(1+np.arange(count)/count)).astype(np.float32)
    path=tmp_path/'long.wav';sf.write(path,audio,22050,subtype='FLOAT')
    class CenterStatistic:
        def __call__(self,x):
            return x[0,0,57:-57,:].sum(dim=-1).reshape(-1,1)
    observed=m.stream_logits(CenterStatistic(),path,output_chunk_frames=16)
    # Independent complete-array STFT is affordable for this synthetic31s test;
    # production streaming must retain its bounded reads.
    expected=torch.stft(torch.from_numpy(audio),n_fft=1024,hop_length=315,
        window=torch.hann_window(1024),center=True,pad_mode='reflect',return_complex=True).abs().T.sum(dim=-1).numpy()
    assert len(observed)==1+count//315
    np.testing.assert_allclose(observed,expected,rtol=1e-6,atol=1e-5)
    np.testing.assert_allclose(observed[2098:2104],expected[2098:2104],rtol=1e-6,atol=1e-5)

def test_invalid_canonical_and_inference_cancellation(tmp_path):
    path=tmp_path/'invalid.wav';sf.write(path,np.zeros(1000,np.float32),22050,subtype='PCM_16')
    with pytest.raises(ValueError,match='Canonical'):m.stream_logits(None,path)
    path=tmp_path/'valid.wav';sf.write(path,np.zeros(2000,np.float32),22050,subtype='FLOAT')
    stages=[]
    def cancel(info):
        stages.append(info['stage'])
        if info['stage']=='inference':raise RuntimeError('cancel inference')
    with pytest.raises(RuntimeError,match='cancel inference'):m.stream_logits(None,path,progress=cancel)
    assert stages==['finite_scan_complete','inference']
