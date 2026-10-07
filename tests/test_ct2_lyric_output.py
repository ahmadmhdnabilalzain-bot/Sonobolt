from types import SimpleNamespace as NS
import pytest
from djai.ct2_lyric_output import collect_segments,language_metadata

def segment():return NS(start=0.,end=1.,text='hi',avg_logprob=-.2,no_speech_prob=.1,words=[NS(start=0.,end=1.,word='hi',probability=.9)],tokens=object())
def collect(rows,**kwargs):return collect_segments(rows,lambda *a,**k:None,**kwargs)
def test_projection_drops_unconsumed_fields():
 rows,counts=collect([segment()])
 assert rows==[{'start':0.,'end':1.,'text':'hi','avg_logprob':-.2,'no_speech_prob':.1,'words':[{'start':0.,'end':1.,'word':'hi','probability':.9}]}]
 assert counts=={'segments':1,'words':1,'text_characters':4}
def test_lazy_iteration_and_progress():
 consumed=[];progress=[]
 def lazy():
  for i in range(17):consumed.append(i);yield segment()
 iterator=lazy();assert not consumed
 rows,_=collect_segments(iterator,lambda *a,**k:progress.append((a,k)))
 assert len(rows)==17 and len(consumed)==17
 assert progress==[(('decoding',),{'observed_segments':16,'observed_words':16})]
def test_default_1024_segment_limit():
 def lazy():
  for _ in range(1025):yield segment()
 with pytest.raises(ValueError,match='1024-segment'):collect(lazy())
@pytest.mark.parametrize('kwargs',[{'max_segments':1},{'max_words':1},{'max_text_characters':7},{'max_segment_text_characters':1}])
def test_limits(kwargs):
 with pytest.raises(ValueError):collect([segment(),segment()],**kwargs)
@pytest.mark.parametrize('value',[True,0,-1,1.2,float('inf'),100000001])
def test_bad_budget(value):
 with pytest.raises(ValueError):collect([],max_words=value)
def test_generator_failure_propagates():
 def bad():yield segment();raise RuntimeError('decoder')
 with pytest.raises(RuntimeError,match='decoder'):collect(bad())
def test_invalid_word_contract():
 row=segment();row.words='bad'
 with pytest.raises(ValueError):collect([row])
 row=segment();row.words[0].probability=object()
 with pytest.raises(ValueError):collect([row])
def test_nonfinite_word_preserved_for_existing_policy():
 row=segment();row.words[0].probability=float('nan')
 rows,_=collect([row])
 import math
 assert math.isnan(rows[0]['words'][0]['probability'])
def test_language_valid_matches_probe_shape():
 d,h,m=language_metadata(NS(language='ja',language_probability=.9,all_language_probs=[('ja',.9),('en',.1)]))
 assert d=={'code':'ja','score':.9,'invalid_metadata_fields':[]}
 assert h[1]['code']=='en'
 assert m=={'reported_count':2,'retained_count':2,'omitted_count':0,'maximum_retained':5,'malformed_all_language_probs':False,'order':'upstream reported order; no renormalization'}
@pytest.mark.parametrize('score',[float('nan'),float('inf'),True,-.1,1.1,None,'bad'])
def test_language_invalid_nullable(score):
 import json
 d,h,m=language_metadata(NS(language='invalid!',language_probability=score,all_language_probs=None))
 assert d['code'] is None and d['score'] is None
 json.dumps([d,h,m],allow_nan=False)
def test_language_bounds_and_malformed_pairs():
 d,h,m=language_metadata({'language':'ar','language_probability':.5,'all_language_probs':[('ar',.5)]*6})
 assert len(h)==5 and m['omitted_count']==1
 with pytest.raises(ValueError):language_metadata({'all_language_probs':[('ar',.5)]*257})
 _,h,m=language_metadata({'all_language_probs':['bad']})
 assert h[0]['invalid_metadata_fields']==['hypothesis_pair']
 _,h,m=language_metadata({'all_language_probs':'bad'})
 assert m['malformed_all_language_probs']
