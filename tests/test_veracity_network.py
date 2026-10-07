from pathlib import Path
import ast
import numpy as np
import pytest
import torch
from djai.veracity_network import build_network,prepare_spectrum,predict_scores,predict_logits,magnitude_spectrum

torch.set_num_threads(2)

def upstream():
 p=Path(__file__).resolve().parents[1]/'models/veracity-svd-audit/svd/core/model.py'
 if not p.exists():pytest.skip('Audited source required for source-operation comparison')
 tree=ast.parse(p.read_text(encoding='utf-8'))
 tree.body=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))]
 env={'torch':torch,'np':np,'nn':torch.nn,'fu':torch.nn.functional}
 exec(compile(tree,str(p),'exec'),env)
 cls=env['SingingVoiceDetector'];cls.init=lambda self:None
 cfg={'n_mels':80,'arch':'ismir2015','arch.firstconv_zeromean':'0mean','arch.batch_norm':1,'arch.convdrop':'none','filterbank':'mel_orig','sample_rate':22050,'frame_len':1024,'f_min':27.5,'f_max':8000,'spec_len':10000,'magscale':'log'}
 return cls(cfg).eval()

def test_synthetic_source_operation_parity_and_unused_bias():
 torch.manual_seed(14);ours=build_network();ref=upstream();ref.load_state_dict(ours.state_dict(),strict=True)
 x=torch.rand(1,1,118,513)
 with torch.inference_mode():
  expected=ref.probabilities(x);actual=ours.probabilities(x)
  torch.testing.assert_close(actual,expected,rtol=0,atol=0)
  ours.conv1.bias.fill_(99)
  torch.testing.assert_close(ours.probabilities(x),actual,rtol=0,atol=0)

def test_frontend_and_chunk_context():
 import torchaudio
 audio=np.sin(np.arange(2205,dtype=np.float32)*.2).astype(np.float32)
 spec=magnitude_spectrum(audio)
 expected=torchaudio.transforms.Spectrogram(n_fft=1024,hop_length=315,power=1.)(torch.from_numpy(audio)).T
 torch.testing.assert_close(spec,expected,rtol=0,atol=0)
 padded=prepare_spectrum(audio);assert torch.count_nonzero(padded[:,:,:57])==0 and torch.count_nonzero(padded[:,:,-57:])==0
 model=build_network()
 with torch.inference_mode():full=model.probabilities(padded).numpy()
 np.testing.assert_allclose(predict_scores(model,audio,batch_size=3),full,rtol=1e-6,atol=1e-7)
 logits=predict_logits(model,audio,batch_size=3)
 np.testing.assert_allclose(torch.sigmoid(torch.from_numpy(logits)).numpy(),predict_scores(model,audio,batch_size=3),rtol=0,atol=0)
 assert len(full)==8

def test_state_validation_and_bad_input():
 model=build_network();state=model.state_dict();model.load_tensor_state(state)
 bad=dict(state);bad.pop('conv1.bias')
 with pytest.raises(ValueError):model.load_tensor_state(bad)
 bad=dict(state);bad['freq_norm.running_var']=torch.full((80,),-1.)
 with pytest.raises(ValueError):model.load_tensor_state(bad)
 for audio in [np.zeros(10,np.float32),np.zeros(1000,np.float64),np.full(1000,np.nan,np.float32)]:
  with pytest.raises(ValueError):prepare_spectrum(audio)
 model.train()
 with pytest.raises(ValueError):model(torch.zeros(1,1,115,513))
