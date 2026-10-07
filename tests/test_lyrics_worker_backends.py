import json,logging
from types import SimpleNamespace as NS
import numpy as np
import soundfile as sf
import pytest
from djai import lyrics_worker as w
from djai.cache import file_hash

@pytest.fixture
def fixture(tmp_path,monkeypatch):
 source=tmp_path/'source.wav';sf.write(source,np.ones(31*16000)*.1,16000)
 dest=tmp_path/'out';dest.mkdir()
 vocal=tmp_path/'vocal.json';vocal.write_text(json.dumps({'status':'complete','source_sha256':file_hash(source),'duration_seconds':31,'model':{},'analysis':{'model':{'assets':{}},'intervals':[{'start_seconds':0,'end_seconds':31,'vocal_score':.8}]}}))
 manifest={'assets':{'model.bin':{'sha256':'a'*64}},'semantics':{'language_codes':['ja','ar']}}
 calls=[]
 class Model:
  logger=logging.getLogger('test-lyrics-backend')
  model=NS(compute_type='int8_float32')
  def transcribe(self,y,**kw):
   calls.append(kw)
   return iter([NS(start=0,end=.5,text='ok',avg_logprob=-.1,no_speech_prob=.1,words=[NS(start=0,end=.5,word='ok',probability=.9)])]),NS(language='ja',language_probability=.9,all_language_probs=[('ja',.9)])
 monkeypatch.setattr(w,'_backend',lambda name:(lambda:manifest,lambda:(Model(),manifest)))
 monkeypatch.setattr(w,'decode_file',lambda src,dst,**kw:sf.write(dst,sf.read(src)[0],16000))
 return NS(job={'source':str(source),'source_sha256':file_hash(source),'destination':str(dest),'vocal_evidence_path':str(vocal),'backend':'turbo-int8'},manifest=manifest,calls=calls,source=source,vocal=vocal,dest=dest)

def test_turbo_offsets_runtime_and_policy(fixture):
 d=w.work(fixture.job)
 assert len(fixture.calls)==2
 assert d['windows'][1]['segments'][0]['words'][0]['start_seconds']==30
 assert d['configuration']['runtime_reported_compute_type']=='int8_float32'
 assert d['model']==fixture.manifest
 assert fixture.calls[0]['beam_size']==3 and fixture.calls[0]['vad_filter'] is False
 assert d['configuration']['vocal_gate']==.2

def test_unknown_backend():
 with pytest.raises(ValueError,match='Unknown'):w._backend('typo')
def test_invalid_language_before_decode(fixture):
 fixture.job['language']='xx'
 with pytest.raises(ValueError,match='vocabulary'):w.work(fixture.job)
 assert not fixture.calls

def test_source_changed(fixture):
 fixture.job['source_sha256']='b'*64
 with pytest.raises(ValueError,match='identity'):w.work(fixture.job)

def test_gate_prevents_loading(fixture,monkeypatch):
 d=json.loads(fixture.vocal.read_text());d['analysis']['intervals'][0]['vocal_score']=0;fixture.vocal.write_text(json.dumps(d))
 monkeypatch.setattr(w,'_backend',lambda name:(lambda:fixture.manifest,lambda:pytest.fail('loaded')))
 result=w.work(fixture.job)
 assert all(x['status']=='not_attempted_low_vocal_evidence' for x in result['windows'])

def test_model_changed_before_publish(fixture,monkeypatch):
 counter=[]
 def verify():
  counter.append(1)
  return fixture.manifest if len(counter)==1 else {}
 original=w._backend('turbo-int8')[1]
 monkeypatch.setattr(w,'_backend',lambda name:(verify,original))
 with pytest.raises(ValueError,match='model changed'):w.work(fixture.job)
 assert not (fixture.dest/'lyrics.json').exists()

@pytest.mark.parametrize('key,value',[('vocal_score',float('nan')),('vocal_score',True),('vocal_score',1.1),('start_seconds',-1),('end_seconds',32)])
def test_invalid_vocal_values(fixture,key,value):
 d=json.loads(fixture.vocal.read_text());d['analysis']['intervals'][0][key]=value;fixture.vocal.write_text(json.dumps(d))
 with pytest.raises(ValueError,match='[Vv]ocal interval'):w.work(fixture.job)
 assert not fixture.calls

@pytest.mark.parametrize('intervals',[None,{},[None],[{}]*4801])
def test_invalid_vocal_shapes(fixture,intervals):
 d=json.loads(fixture.vocal.read_text());d['analysis']['intervals']=intervals;fixture.vocal.write_text(json.dumps(d))
 with pytest.raises(ValueError):w.work(fixture.job)

def test_sparse_vocal_evidence_stays_unattempted(fixture):
 d=json.loads(fixture.vocal.read_text());d['analysis']['intervals']=[];fixture.vocal.write_text(json.dumps(d))
 result=w.work(fixture.job)
 assert not fixture.calls
 assert all(x['status']=='not_attempted_low_vocal_evidence' for x in result['windows'])

def test_canonical_zero_frames_rejected(fixture,monkeypatch):
 monkeypatch.setattr(w,'probe',lambda p:{'duration_seconds':.001})
 monkeypatch.setattr(w,'decode_file',lambda src,dst,**kw:sf.write(dst,[],16000))
 with pytest.raises(ValueError,match='canonical'):w.work(fixture.job)

def test_canonical_changed_before_publish(fixture,monkeypatch):
 original=w.file_hash;seen=[]
 def hashing(path):
  value=original(path)
  if str(path).endswith('canonical.wav'):
   seen.append(1)
   if len(seen)>1:return 'changed'
  return value
 monkeypatch.setattr(w,'file_hash',hashing)
 with pytest.raises(ValueError,match='canonical audio changed'):w.work(fixture.job)
 assert not (fixture.dest/'lyrics.json').exists()
