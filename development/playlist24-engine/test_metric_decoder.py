"""Decoder orchestration controls; no musical meter truth is asserted."""
import copy,importlib.util,json
from pathlib import Path
import numpy as np
import pytest
import torch
import soundfile as sf
s=importlib.util.spec_from_file_location('metric_decoder_controls',Path(__file__).with_name('metric_decoder.py'));C=importlib.util.module_from_spec(s);s.loader.exec_module(C)

def factory(monkeypatch):
    calls=[]
    class P:
        def __init__(self,*,type,fps):self.kind=type;assert fps==50
        def __call__(self,a,b):
            calls.append((self.kind,a,b))
            step=.5 if self.kind=='minimal' else 1.
            return np.arange(0,10,step),np.arange(0,10,step*4)
    monkeypatch.setattr(C,'processor',lambda:P);return calls

def test_same_raw_logits_feed_both_official_decoder_types_without_claiming_meter(monkeypatch):
    calls=factory(monkeypatch);a=torch.arange(500,dtype=torch.float32)/100;b=-a
    before=a.clone();r=C.decode(a,b,441000)
    assert [x[0] for x in calls]==['minimal','dbn'] and all(x[1] is a and x[2] is b for x in calls)
    assert torch.equal(a,before) and r['minimal']['median_bpm']==120 and r['dbn']['median_bpm']==60
    assert r['minimal']['downbeat_spacing_histogram']=={'4':4} and r['dbn']['downbeat_spacing_histogram']=={'4':2}
    assert all(x['musical_meter_verified'] is False for x in r.values())

def setup(tmp_path,monkeypatch):
    for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    source=tmp_path/'source.wav';sf.write(source,np.zeros((441000,2),np.float32),44100,subtype='FLOAT')
    checkpoint=tmp_path/'small0.ckpt';checkpoint.write_bytes(b'checkpoint fixture');monkeypatch.setattr(C,'CHECKPOINT_SHA',C.identity(checkpoint)['sha256'])
    n={'status':'seven_common_rate_files_equal_length','common_frames':441000,'sample_rate_hz':44100,'channels':2,
       'files':{'source':{'input_identity':{'bytes':999,'sha256':'b'*64},'output_identity':C.identity(source),
            'native_geometry':{'frames':480000,'sample_rate_hz':48000,'channels':2},
            'common_geometry':{'frames':441000,'sample_rate_hz':44100,'channels':2}}}}
    normal=tmp_path/'normalization.json';normal.write_text(json.dumps(n));calls=[];factory(monkeypatch)
    monkeypatch.setattr(C,'runtime_sources',lambda:({'test':Path(__file__)},{'beat_this':'1.1.0','madmom':'0.17.dev0'}))
    def logits(y,rate,path):calls.append((len(y),rate,path));return torch.zeros(500),torch.zeros(500)
    monkeypatch.setattr(C,'get_logits',logits);return source,checkpoint,normal,n,calls

def test_source_clock_model_pins_raw_publication_and_mutation_refusal(tmp_path,monkeypatch):
    source,checkpoint,normal,n,calls=setup(tmp_path,monkeypatch);sha=C.identity(source)['sha256']
    r=C.work(source,checkpoint,normal,tmp_path/'good',expected_source_sha256=sha)
    assert len(calls)==1 and r['source_sha256']==sha and r['original_source_identity']['sha256']=='b'*64
    assert r['metric_resolution']=='unresolved' and r['renderer_activation'] is False
    with np.load(tmp_path/'good/RAW-LOGITS.npz',allow_pickle=False) as raw:assert raw['beat'].shape==raw['downbeat'].shape==(500,)
    def changed(y,rate,path):source.write_bytes(b'changed while running model');return torch.zeros(500),torch.zeros(500)
    monkeypatch.setattr(C,'get_logits',changed)
    with pytest.raises(ValueError):C.work(source,checkpoint,normal,tmp_path/'changed',expected_source_sha256=sha)
    assert not (tmp_path/'changed/METRIC-ANALYSIS.json').exists()

def test_wrong_geometry_checkpoint_and_native_event_overrun_refuse(tmp_path,monkeypatch):
    source,checkpoint,normal,n,calls=setup(tmp_path,monkeypatch)
    for fault in ('sha','model','frames'):
        z=copy.deepcopy(n)
        if fault=='sha':z['files']['source']['output_identity']['sha256']='c'*64
        if fault=='model':monkeypatch.setattr(C,'CHECKPOINT_SHA','d'*64)
        else:monkeypatch.setattr(C,'CHECKPOINT_SHA',C.identity(checkpoint)['sha256'])
        if fault=='frames':z['common_frames']+=1
        normal.write_text(json.dumps(z))
        with pytest.raises(ValueError):C.work(source,checkpoint,normal,tmp_path/fault,expected_source_sha256=C.identity(source)['sha256'])
    assert calls==[]
    for bad in ([0.,10.01],[0.,float('nan')],[1.,.5],[0.,.000001]):
        with pytest.raises(ValueError):C.events(bad,[],441000)


def test_genuine_official_DBN_import_and_decode_without_pretrained_model_registry():
    import madmom
    P=C.processor()(type='dbn',fps=50)
    assert set(P.dbn.beats_per_bar.tolist())=={3,4}
    beat=torch.full((1000,),-8.,dtype=torch.float32);down=beat.clone()
    beat[::25]=8.;down[::100]=8.
    b,d=P(beat,down)
    assert len(b)>8 and len(d)>1
    for row in (b,d):assert np.isfinite(row).all() and np.all(np.diff(row)>0) and np.all((row>=0)&(row<20))
    with pytest.raises(RuntimeError,match='pretrained_madmom_models_not_installed'):
        getattr(madmom.models,'DOWNBEATS_BLSTM')
