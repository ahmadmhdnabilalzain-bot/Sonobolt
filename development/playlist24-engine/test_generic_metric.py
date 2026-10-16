"""Composition seams; real official metric inference is covered by its own tests."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import pytest
import test_generic_lyrics as T
s=importlib.util.spec_from_file_location('generic_metric_controls',Path(__file__).with_name('generic_metric.py'));C=importlib.util.module_from_spec(s);s.loader.exec_module(C)
def setup(tmp_path,monkeypatch):
    x=T.setup(tmp_path,monkeypatch);monkeypatch.setattr(C,'G',T.C);calls=[];flags={};checkpoint=tmp_path/'small0.ckpt';checkpoint.write_bytes(b'explicit fake checkpoint')
    model=T.C.identity(checkpoint);code=tmp_path/'metric-code.txt';code.write_bytes(b'metric software seam')
    def work(source,ckpt,normalization,root,*,expected_source_sha256):
        calls.append((Path(source),Path(ckpt),Path(normalization),expected_source_sha256));root=Path(root);root.mkdir()
        n=T.C.read(normalization);raw=root/'RAW-LOGITS.npz';raw.write_bytes(b'explicit fake numeric logits')
        q={'schema':'official_beatthis_metric_comparison_v1','status':'comparison_complete','source_sha256':expected_source_sha256,
            'source_identity':T.C.identity(source),'source_frames':n['common_frames'],'sample_rate_hz':44100,'channels':2,
            'original_source_identity':n['files']['source']['input_identity'],'normalization_identity':T.C.identity(normalization),
            'checkpoint':dict(model,profile='small0'),'raw_logits_identity':T.C.identity(raw),'all_observed_inputs_unchanged':True,'source_hash_relabelled':False,
            'renderer_activation':False,'musical_acceptance':False,'metric_resolution':'unresolved'}
        if flags.get('wrong_source'):q['source_identity']['sha256']='0'*64
        T.put(root/'METRIC-ANALYSIS.json',q)
        if flags.get('raw_mutation'):raw.write_bytes(b'changed')
        if flags.get('input_mutation'):x.native['source'].write_bytes(b'changed original')
        if flags.get('deadline'):monkeypatch.setattr(C.time,'monotonic',lambda:601.)
        return q
    module=SimpleNamespace(__file__=str(code),CHECKPOINT_SHA=model['sha256'],work=work)
    monkeypatch.setattr(C,'metric',lambda:module);monkeypatch.setattr(C,'installed',lambda:(checkpoint,{'sha256':model['sha256']}))
    return x,calls,flags,lambda:C.analyze_saved_metric(x.artifact,x.expected,tmp_path/'metric-out',order=5)

def test_one_metric_call_binds_actual_common_source_and_retains_raw_logits(tmp_path,monkeypatch):
    x,calls,flags,run=setup(tmp_path,monkeypatch);q=run()
    assert q['status']=='generic_metric_complete' and q['order']==5 and len(calls)==1 and x.calls==[]
    assert calls[0][0]==x.common['source'] and calls[0][3]==q['normalized_source_identity']['sha256']
    assert q['original_source']['sha256']!=q['normalized_source_identity']['sha256']
    assert Path(q['raw_logits_path']).exists() and Path(q['metric_analysis_path']).exists()
    assert x.cleanups==[True] and not any(p.exists() for p in x.common.values()) and all(p.exists() for p in x.native.values())
    assert q['analysis_complete'] is q['render_authorized'] is False

def test_missing_model_and_wrong_normalized_original_never_reach_metric(tmp_path,monkeypatch):
    root=tmp_path/'model';root.mkdir();x,calls,flags,run=setup(root,monkeypatch);monkeypatch.setattr(C,'installed',lambda:None)
    with pytest.raises(ValueError):run()
    assert calls==[]
    root=tmp_path/'source';root.mkdir();x,calls,flags,run=setup(root,monkeypatch);x.flags['source_mismatch']=True;q=run()
    assert q['status']=='generic_metric_refused' and calls==[] and x.cleanups==[True]

def test_misbound_metric_or_changed_raw_logits_cannot_publish_success(tmp_path,monkeypatch):
    for fault in ('wrong_source','raw_mutation'):
        root=tmp_path/fault;root.mkdir();x,calls,flags,run=setup(root,monkeypatch);flags[fault]=True;q=run()
        assert q['status']=='generic_metric_refused' and len(calls)==1 and x.cleanups==[True]

def test_original_mutation_and_shared_deadline_refuse_and_cleanup(tmp_path,monkeypatch):
    for fault,phase in (('input_mutation','input_readback'),('deadline','shared_deadline')):
        root=tmp_path/fault;root.mkdir();x,calls,flags,run=setup(root,monkeypatch);flags[fault]=True;q=run()
        assert q['status']=='generic_metric_refused' and q['phase']==phase and x.cleanups==[True]
