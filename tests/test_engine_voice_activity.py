from pathlib import Path
import pytest
from test_dedicated_voice_activity import base
from test_voice_activity_query import artifact
import djai.engine as engine

def test_explicit_once_base_cache_path(monkeypatch):
 original=engine.analyze;calls=[]
 def cached(*args,**kwargs):
  assert 'voice_activity' not in kwargs
  r=base();r['processing']['cache_hit']=True;return r
 monkeypatch.setattr(engine,'analyze',cached)
 monkeypatch.setattr('djai.fusion.validate_report',lambda r:None)
 def worker(*a,**kw):calls.append(kw);return artifact()
 monkeypatch.setattr('djai.jobs.run_worker',worker)
 r=original(Path('x'),voice_activity=True)
 assert len(calls)==1 and calls[0]['module']=='djai.veracity_activity_worker'
 assert r['processing']['cache_hit'] and r['processing']['status']=='complete'
 assert 'dedicated_voice_activity' in r['analysis']

def test_failure_isolated(monkeypatch):
 original=engine.analyze
 monkeypatch.setattr(engine,'analyze',lambda *a,**kw:base())
 def fail(*a,**kw):raise RuntimeError('ordinary optional-model failure')
 monkeypatch.setattr('djai.jobs.run_worker',fail)
 r=original(Path('x'),voice_activity=True)
 assert r['processing']['status']=='partial'
 assert r['analysis']=={} and r['warnings']

@pytest.mark.parametrize('class_name', [
 'WorkerFatalError', 'WorkerIntegrityError', 'WorkerResourceError', 'WorkerCleanupError',
])
def test_fatal_worker_stop_aborts_analysis(monkeypatch,class_name):
 import djai.jobs as jobs
 original=engine.analyze
 monkeypatch.setattr(engine,'analyze',lambda *a,**kw:base())
 fatal=getattr(jobs,class_name)('fatal worker supervision failure')
 def fail(*a,**kw):raise fatal
 monkeypatch.setattr(jobs,'run_worker',fail)
 with pytest.raises(type(fatal)) as caught:
  original(Path('x'),voice_activity=True)
 assert caught.value is fatal

def test_flag_type():
 with pytest.raises(ValueError):engine.analyze(Path('x'),voice_activity='yes')


@pytest.mark.parametrize('failed',[False,True])
def test_total_elapsed_includes_optional_success_and_failure(monkeypatch,failed):
 original=engine.analyze
 def cached(*a,**kw):
  r=base();r['processing']['elapsed_seconds']=2.5;return r
 monkeypatch.setattr(engine,'analyze',cached)
 monkeypatch.setattr('djai.fusion.validate_report',lambda r:None)
 clock=iter([100.,109.75])
 monkeypatch.setattr(engine.time,'perf_counter',lambda:next(clock))
 def worker(*a,**kw):
  if failed:raise RuntimeError('failure')
  return artifact()
 monkeypatch.setattr('djai.jobs.run_worker',worker)
 r=original(Path('x'),voice_activity=True)
 assert r['processing']['base_analysis_elapsed_seconds']==2.5
 assert r['processing']['elapsed_seconds']==9.75
 assert r['processing']['status']==('partial' if failed else 'complete')
