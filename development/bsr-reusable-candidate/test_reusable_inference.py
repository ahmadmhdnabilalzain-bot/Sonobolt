"""Software-only pipeline controls, no checkpoint/ML imports or quality claim."""
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import os

import numpy as np
import pytest

import reusable_inference as M


@pytest.fixture
def controlled_pipeline(tmp_path,monkeypatch):
    R=M.frozen(); _,T=R.helpers(); events=[]; clock=[10.]
    monkeypatch.setattr(M,'time',SimpleNamespace(monotonic=lambda:clock[0]))
    admission_path=tmp_path/'admission.json'; admission_path.write_text('{}\n',encoding='utf8')
    ap=R.hold({'path':str(admission_path),'sha256':R.sha(admission_path)})
    admitted={'record':{},'proof':ap}
    # Explicit software fixture replaces source/model discovery, never input owner validation.
    monkeypatch.setattr(M,'admit_assets',lambda r,a:{'record':{},'document':{},'original_document':{},
                          'bsr_source':{},'mdx_source':{},'proofs':[ap]})
    monkeypatch.setattr(M,'environment_unchanged',lambda r,s:None)
    class Model:
        def __del__(self): events.append('bsr_released')
    def demix(doc,model,audio,device,kind,**kwargs):
        assert audio.dtype==np.float32 and audio.shape[0]==2 and kind=='bs_roformer' and kwargs=={'pbar':False}
        events.append('bsr_forward')
        return {n:audio.copy() if n=='drums' else np.zeros_like(audio) for n in ('drums','bass','other','vocals')}
    def load_bsr(r,s):
        events.append('bsr_loaded')
        return Model(),demix,{},'cpu',nullcontext
    monkeypatch.setattr(M,'load_bsr',load_bsr)
    class Engine:
        def __del__(self): events.append('mdx_released')
    class Session:
        model_name='drumsep-6stem'; status='ready'
        def __init__(self,engine):self.engine=engine;self.fail=False
        def load(self):events.append('mdx_ready')
        def close(self):events.append('mdx_closed');self.engine=None
        def infer(self,audio,**kwargs):
            events.append('mdx_forward')
            assert kwargs=={'sample_rate':44100,'batch_size':1,'overlap':4,'progress':False}
            if settings['fail']: raise RuntimeError('controlled MDX inference failure')
            return {n:audio.copy() if n=='kick' else np.zeros_like(audio) for n in ('kick','snare','toms','hh','ride','crash')}
    settings={'fail':False}
    def load_mdx(r,s):
        assert 'bsr_released' in events
        events.append('mdx_loaded'); engine=Engine();return engine,Session(engine)
    monkeypatch.setattr(M,'load_mdx',load_mdx)
    def save(name,frames=1234,level=.3):
        value=np.zeros((frames,2),dtype=np.float32);value[1:10]=[level,-level]
        actual,row=T._save_float(tmp_path/(name+'.wav'),value)
        row['decoded_pcm_sha256']=R.pcm_sha(actual)
        proof=R.hold(row);row['physical']=list(proof[1])
        return actual,row,proof
    return SimpleNamespace(R=R,save=save,events=events,clock=clock,admitted=admitted,settings=settings)


def test_non30_second_frames_real_handoff_save_closure_and_sequential_release(tmp_path,controlled_pipeline):
    s=controlled_pipeline
    for frames in (1234,2345):
        original,row,proof=s.save('input-'+str(frames),frames=frames)
        s.events.clear()
        result=M.run_inference(original,input_record=row,input_proof=proof,admitted=s.admitted,
                               work_root=tmp_path/('case-'+str(frames)),started=0)
        assert result['provenance']['geometry']=={'sample_rate_hz':44100,'channels':2,'frames':frames,'canonical_origin_frame':0}
        assert result['provenance']['model_inference_calls']=={'bs_roformer':1,'drumsep':1,'hdemucs':0}
        assert result['provenance']['quality_acceptance_claimed'] is False
        assert s.events.index('bsr_released')<s.events.index('mdx_loaded')
        assert 'mdx_closed' in s.events and 'mdx_released' in s.events
        assert s.events.count('bsr_forward')==s.events.count('mdx_forward')==1
        np.testing.assert_array_equal(result['broad']['drums'],original)
        np.testing.assert_array_equal(result['kit']['drum_heads']['kick'],original)
        assert result['provenance']['mdx_input']['consumed_pcm_sha256']==s.R.pcm_sha(original)
        for p in result['original_proofs']: s.R.reprove(p)
        assert proof in result['original_proofs']
        assert result['provenance_path'].is_file()


def test_cross_input_record_and_same_byte_owner_replacement_refuse_before_model(tmp_path,controlled_pipeline):
    s=controlled_pipeline;a,ar,ap=s.save('A');b,br,bp=s.save('B',level=.6)
    with pytest.raises(ValueError,match='PCM differs'):
        M.run_inference(b,input_record=ar,input_proof=ap,admitted=s.admitted,work_root=tmp_path/'crossed',started=0)
    with pytest.raises(ValueError,match='association differs'):
        M.run_inference(a,input_record=ar,input_proof=bp,admitted=s.admitted,work_root=tmp_path/'swapped',started=0)
    p=Path(ar['path']);replacement=tmp_path/'replacement.wav';replacement.write_bytes(p.read_bytes());os.replace(replacement,p)
    assert s.R.sha(p)==ar['sha256']
    with pytest.raises(ValueError,match='owner/content changed'):
        M.run_inference(a,input_record=ar,input_proof=ap,admitted=s.admitted,work_root=tmp_path/'owner',started=0)
    assert s.events==[]


def test_shared_deadline_after_bsr_prevents_mdx_and_releases_first_model(tmp_path,controlled_pipeline,monkeypatch):
    s=controlled_pipeline;original,row,proof=s.save('input')
    real_broad=M.broad_forward
    def expire(*args):
        result=real_broad(*args);s.clock[0]=900.;return result
    monkeypatch.setattr(M,'broad_forward',expire)
    with pytest.raises(TimeoutError,match='total measurement deadline'):
        M.run_inference(original,input_record=row,input_proof=proof,admitted=s.admitted,
                        work_root=tmp_path/'expired',started=0)
    assert 'bsr_released' in s.events and 'mdx_loaded' not in s.events
    assert not (tmp_path/'expired/raw-inference/INFERENCE.json').exists()
    s.R.reprove(proof)


def test_mdx_failure_closes_and_releases_without_success_receipt(tmp_path,controlled_pipeline):
    s=controlled_pipeline;original,row,proof=s.save('input');s.settings['fail']=True
    with pytest.raises(RuntimeError,match='controlled MDX inference failure'):
        M.run_inference(original,input_record=row,input_proof=proof,admitted=s.admitted,
                        work_root=tmp_path/'failure',started=0)
    assert s.events.index('bsr_released')<s.events.index('mdx_loaded')
    assert 'mdx_closed' in s.events and 'mdx_released' in s.events
    assert not (tmp_path/'failure/raw-inference/INFERENCE.json').exists()
    s.R.reprove(proof)


def test_invalid_rate_dtype_or_nonfinite_refuses_before_model(tmp_path,controlled_pipeline):
    s=controlled_pipeline;original,row,proof=s.save('input')
    signedzero=original.copy();signedzero[0,0]=np.float32(-0.)
    assert np.array_equal(signedzero,original) and s.R.pcm_sha(signedzero)!=row['decoded_pcm_sha256']
    for i,(audio,record) in enumerate([(original.astype(np.float64),row),
                                      (original,{**row,'sample_rate_hz':48000}),
                                      (original+np.float32(np.nan),row),(signedzero,row)]):
        with pytest.raises(ValueError):
            M.run_inference(audio,input_record=record,input_proof=proof,admitted=s.admitted,
                            work_root=tmp_path/('invalid'+str(i)),started=0)
    assert s.events==[]
