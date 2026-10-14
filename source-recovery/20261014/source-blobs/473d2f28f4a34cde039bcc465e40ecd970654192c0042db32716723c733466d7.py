"""Genuine default reports reach the empty application catalogue, no fallback.

Optional model discovery is explicitly unavailable in this software control.
Baseline automatic analysis and create_mix/from_reports are genuine. This test
does not label source music or establish positive calibration.
"""
import importlib.util
import json
from pathlib import Path
import time


def test_genuine_default_refuses_without_optional_workers_or_master(tmp_path,monkeypatch):
    import djai.mix_job as job
    import djai.jobs as jobs
    from djai.automatic_analysis import LocalAdapters
    from djai.mix_execution import ExecutionContext
    spec=importlib.util.spec_from_file_location('_default_natural_carriers',Path(__file__).with_name('controlled_sources.py'))
    f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
    folder=tmp_path/'originals';folder.mkdir();rows=f.make_sources(folder)
    original=job.analyze_automatic;calls=[];optional=[]
    class Unavailable(LocalAdapters):
        def discover(self,branch):return None
    def analyze(path,**kw):
        calls.append(str(Path(path).resolve()))
        return original(path,**kw,adapters=Unavailable())
    def forbidden(*args,**kw):
        optional.append(kw.get('module'));raise AssertionError('No optional worker is admitted by the empty catalogue.')
    def fallback(*args,**kw):raise AssertionError('Explicit natural refusal must not enter the ordinary stereo planner.')
    monkeypatch.setattr(job,'analyze_automatic',analyze)
    monkeypatch.setattr(jobs,'run_worker',forbidden)
    monkeypatch.setattr(job,'plan_set',fallback)
    began=time.monotonic();context=ExecutionContext(started_monotonic=began,deadline_monotonic=began+600,supervisor_guard=lambda:None)
    result=job.create_mix([r['source']['path'] for r in rows],duration_seconds=75,output_root=tmp_path/'job',execution_context=context)
    assert result['status']=='unsupported',result.get('error')
    policy=result['prepared_entry_policy']
    assert policy['refuse_playable_output'] is True and policy['status']=='unsupported'
    observed=policy['policy_observation']
    assert observed['new_worker_calls']==0 and observed['render_count']==0 and observed['prepared_entry_count']==0
    assert len(observed['original_source_references'])==3 and result['completed_analyses']==3
    assert calls==[r['source']['path'] for r in rows] and optional==[]
    assert not list((tmp_path/'job').rglob('mix.wav'))
    assert context.deadline==context.started+600
    for path in result['map_paths']:
        report=json.loads(Path(path).read_bytes())
        assert report['processing']['full_music_understanding'] is False
    context.guard();context.verify_dependencies()
