"""Ubicloud-only prospective controls; no checkpoint/model loading."""
import copy
from contextlib import nullcontext
from pathlib import Path
import time

import numpy as np
import pytest

import scnet_runner as S


def test_paired_scnet_cpu_overrides_keep_stems_fft_normalization_and_overlap():
    document={'audio':{'sample_rate':44100,'num_channels':2,'chunk_size':485100},
      'model':{'sources':['drums','bass','other','vocals'],'audio_channels':2,'normalized':True,
               'dims':[4,64,128,256],'nfft':4096,'hop_size':1024,'num_dplayer':8},
      'training':{'instruments':['drums','bass','other','vocals'],'target_instrument':None,'normalize':False,'use_amp':True},
      'inference':{'batch_size':4,'num_overlap':4,'normalize':False}}
    before=copy.deepcopy(document);actual=S.cpu_document(document)
    assert document==before and actual['model']==before['model'] and actual['audio']==before['audio']
    assert actual['inference']=={'batch_size':1,'num_overlap':4,'normalize':False}
    assert actual['training']=={**before['training'],'use_amp':False}
    bad=copy.deepcopy(document);bad['training']['normalize']=True
    with pytest.raises(ValueError,match='SCNet recipe'):S.cpu_document(bad)


def test_real_neutral_handoff_binds_scnet_pcm_and_releases_models_on_success_and_failure(tmp_path,monkeypatch):
    E,R,C,T=S.helpers();events=[]
    original=np.zeros((80,2),dtype=np.float32);original[2:8]=[1.5,-.25]
    class Model:
        def __del__(self):events.append('scnet_released')
    def demix(doc,model,audio,device,kind,**kwargs):
        assert kind=='scnet' and kwargs=={'pbar':False}
        np.testing.assert_array_equal(audio,original.T)
        return {name:audio.copy() if name=='drums' else np.zeros_like(audio) for name in S.STEMS}
    monkeypatch.setattr(S,'load_scnet',lambda state:(Model(),demix,{},'cpu',nullcontext))
    broad=S.scnet_forward(original,{})
    assert 'scnet_released' in events
    np.testing.assert_array_equal(broad['drums'],original)
    path=tmp_path/'scnet-drums.pcm';path.write_bytes(original.astype('<f4').tobytes())
    row={'path':str(path),'sha256':R.sha(path),'decoded_pcm_sha256':R.pcm_sha(original)};proof=R.hold(row)
    setting={'fail':False}
    class Engine:
        def __del__(self):events.append('mdx_released')
    class Session:
        status='ready';model_name='drumsep-6stem'
        def __init__(self,engine):self.engine=engine
        def load(self):events.append('mdx_ready')
        def close(self):events.append('mdx_closed');self.engine=None
        def infer(self,audio,**kwargs):
            events.append('mdx_forward')
            np.testing.assert_array_equal(audio,original)
            assert kwargs=={'sample_rate':44100,'batch_size':1,'overlap':4,'progress':False}
            if setting['fail']:raise RuntimeError('controlled MDX boundary failure')
            return {name:audio.copy() if name=='kick' else np.zeros_like(audio) for name in ('kick','snare','toms','hh','ride','crash')}
    def load_mdx(r,state):
        assert 'scnet_released' in events
        events.append('mdx_loaded');engine=Engine();return engine,Session(engine)
    monkeypatch.setattr(E,'load_mdx',load_mdx)
    result=S.mdx_forward(original,broad,{'record':{}},row,proof,time.monotonic())
    np.testing.assert_array_equal(result['drum_heads']['kick'],original)
    assert result['metadata']['input_drum_pcm_sha256']==row['decoded_pcm_sha256']
    assert events.index('scnet_released')<events.index('mdx_loaded')
    assert events.count('mdx_forward')==1 and 'mdx_closed' in events and 'mdx_released' in events
    changed={n:a.copy() for n,a in broad.items()};changed['drums'][3,0]+=.25
    with pytest.raises(ValueError,match='MDX input differs'):
        S.mdx_forward(original,changed,{'record':{}},row,proof,time.monotonic())
    assert events.count('mdx_forward')==1
    setting['fail']=True
    with pytest.raises(RuntimeError,match='controlled MDX boundary failure'):
        S.mdx_forward(original,broad,{'record':{}},row,proof,time.monotonic())
    assert events.count('mdx_forward')==2 and events.count('mdx_closed')==3
    R.reprove(proof)


def test_named_scnet_and_final_kick_metrics_keep_current_proxy_and_no_fake_bsr():
    E,R,C,T=S.helpers()
    kick=np.zeros((80,2),dtype=np.float32);kick[4:8]=1
    snare=np.zeros_like(kick);snare[30:35]=.5
    bass=np.zeros_like(kick);bass[50:60]=.2
    refs={'kick':kick,'snare':snare,'bass':bass};support={'kick':[[4,8]],'snare':[[30,35]],'bass':[[50,60]]}
    broad={'drums':kick+snare,'bass':bass,'vocals':np.zeros_like(kick),'other':np.zeros_like(kick)}
    result=S.score(refs,kick+snare,support,broad,{'kick':kick,'snare':snare},measure=T.measure_named)
    assert set(result)=={'scnet_drums','scnet_bass','scnet_drums_as_kick_proxy','cascade_mdx_kick','cascade_mdx_snare','empty_target_vocals','empty_target_other'}
    assert result['scnet_drums']['error_energy']==result['scnet_bass']['error_energy']==0
    assert result['cascade_mdx_kick']['error_energy']==0
    assert result['scnet_drums_as_kick_proxy']['error_energy']>0
    assert result['scnet_drums_as_kick_proxy']['estimate_is_isolated_kick'] is False
    assert all(r['latency_or_gain_fitted'] is False for r in result.values())
