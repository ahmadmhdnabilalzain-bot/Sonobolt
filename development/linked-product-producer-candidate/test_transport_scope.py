"""Causal transport-scope and all-linked graph conformance regressions.

Serialization cases substitute only launch/core boundaries. The core and graph
cases run the actual admitted private customer path with its numerical/process
facade; no recordings, model or measured performance claim follows.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys

import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('_producer_transport_scope_fixture',HERE/'harness.py')
f=importlib.util.module_from_spec(spec);sys.modules[spec.name]=f;spec.loader.exec_module(f)
case,parent=f.connected.case,f.connected.parent


def serializer():
    spec=importlib.util.spec_from_file_location('djai._producer_scope_serializer',HERE/'mix_job_worker.py')
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    return module


def serialize(value,tmp_path,monkeypatch,capsys):
    worker=serializer()
    from djai.mix_execution import ExecutionContext
    monkeypatch.setattr(ExecutionContext,'from_launch',classmethod(lambda cls,path,sha:(None,
        {'paths':[],'duration_seconds':0.,'instructions':None,'output_root':str(tmp_path)})))
    reached=[]
    def core(*args,**kwargs):reached.append('original-worker-core-boundary');return value
    monkeypatch.setattr(worker,'create_mix',core)
    code=worker.main(['--launch',str(tmp_path/'controlled-launch.json'),'--sha256','a'*64])
    assert reached==['original-worker-core-boundary']
    return code,capsys.readouterr().out.encode('utf-8')


def test_original_unlinked_two_to_sixteen_mib_worker_result_keeps_parent_protocol(tmp_path,monkeypatch,capsys):
    value={'status':'complete','verification_scope':'controlled-serialization-boundary-only',
           'execution':{'policy_version':'supervised-automatic-mix-v1'},'original_evidence':'a'*(3*1024**2)}
    original=json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False).encode()
    assert 2*1024**2<len(original)<16*1024**2
    code,raw=serialize(value,tmp_path,monkeypatch,capsys)
    assert code==0 and 2*1024**2<len(raw)<16*1024**2
    path=tmp_path/'unchanged-unlinked-stdout.json';path.write_bytes(raw)
    from djai.mix_controller import _read_json
    assert _read_json(path)==value


def test_linked_oversize_transport_remains_fail_closed(tmp_path,monkeypatch,capsys):
    value={'status':'complete','verification_scope':'controlled-serialization-boundary-only',
        'execution':{'policy_version':'supervised-automatic-mix-v1','linked_evidence_policy':'linked-product-evidence-v1'},
        'original_evidence':'b'*(3*1024**2)}
    with pytest.raises(ValueError,match='2 MiB|compact|Compact'):
        serialize(value,tmp_path,monkeypatch,capsys)
    assert capsys.readouterr().out==''


def test_unchanged_compact_worker_protocol_control(tmp_path,monkeypatch,capsys):
    value={'status':'complete','verification_scope':'controlled-serialization-boundary-only',
        'execution':{'policy_version':'supervised-automatic-mix-v1','linked_evidence_policy':'linked-product-evidence-v1'}}
    code,raw=serialize(value,tmp_path,monkeypatch,capsys)
    assert code==0 and len(raw)<2*1024**2 and json.loads(raw)==value


def test_genuine_unlinked_core_combined_result_keeps_original_envelope(parent,tmp_path,monkeypatch):
    product=f.ProductCase(parent,tmp_path,monkeypatch)
    product.adapter.STEM_READINESS={'readiness_schema':'stem-startup-readiness-v1','status':'unqualified',
        'minimum_startup_seconds':None,'runtime_manifest_sha256':product.adapter.RUNTIME_MANIFEST_PIN[1],
        'scope':'Current cold return not qualified.'}
    real_plan=product.job.plan_mix;real_render=product.render;reached=[]
    def plan(*args,**kwargs):
        value=real_plan(*args,**kwargs);assert value['status']=='planned'
        value['original_unlinked_planning_evidence']='p'*1100000;reached.append('actual-planner')
        assert len(json.dumps(value,ensure_ascii=False).encode())<2*1024**2
        return value
    def render(*args,**kwargs):
        value=real_render(*args,**kwargs)
        value['original_unlinked_render_evidence']='r'*1100000;reached.append('actual-render')
        assert len(json.dumps(value,ensure_ascii=False).encode())<2*1024**2
        return value
    monkeypatch.setattr(product.job,'plan_mix',plan)
    monkeypatch.setattr(product.job,'render_scheduled_plan',render)
    value=product.run()
    assert reached==['actual-planner','actual-render']
    assert not product.calls and not product.sections
    assert 'linked_evidence_policy' not in value['execution']
    assert 2*1024**2<len(json.dumps(value,ensure_ascii=False,indent=2).encode())<16*1024**2
    assert value['status']=='complete',value.get('error')
    assert f.read(value['manifest_path'])==value
    assert Path(value['render']['path']).is_file()
    assert f.identity(value['render']['path'])['sha256']==value['render']['output_sha256']


def test_all_linked_complete_parent_requires_original_compact_graph(parent,tmp_path,monkeypatch):
    product=f.ProductCase(parent,tmp_path,monkeypatch)
    value=product.run()
    assert value['status']=='complete',value.get('error')
    assert len(product.calls)==2 and product.renders
    assert value['execution']['linked_evidence_policy']=='linked-product-evidence-v1'
    assert all(row['closure']['linked_evidence_policy']=='linked-product-evidence-v1' for row in value['automatic_analysis'])
    assert value.get('job_evidence_reference')
    stdout=tmp_path/'original-worker-stdout.json';stdout.write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')
    owner=f.parent_controller(product,stdout)
    assert owner._result(0)=='complete','Unchanged actual parent admission must precede conformance damage.'
    assert owner._pending_linked_closures
    # All physical closures remain intact. Remove only the graph from a newly
    # coherent manifest/stdout pair; this is transport-policy conformance.
    changed=deepcopy(value);changed.pop('job_evidence_reference')
    Path(value['manifest_path']).write_text(json.dumps(changed,ensure_ascii=False),encoding='utf-8')
    stdout.write_text(json.dumps(changed,ensure_ascii=False),encoding='utf-8')
    for row in value['automatic_analysis']:product.automatic.verify_dependency_closure(row['closure'])
    with pytest.raises(ValueError,match='graph|Graph|transport|Transport'):
        owner._result(0)
