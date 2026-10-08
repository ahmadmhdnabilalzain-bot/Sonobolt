"""Actual main through the verified runner and real tiny parent/child contract.

Only physical fixture pins and process/numerical/resource boundaries differ.
Original runner707928 and its27 tests remain unchanged outside this folder.
"""
import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


fixture=load('_bootstrap_original_runner_fixture',ROOT/'development/spleeter-stem-only-evaluation-candidate/test_driver_candidate.py')
case=fixture.case
parent=fixture.parent


@pytest.fixture
def harness(parent,tmp_path,monkeypatch):
    h=fixture.harness.__wrapped__(parent,tmp_path,monkeypatch)
    h.driver_path.write_bytes((HERE/'bootstrap_candidate.py').read_bytes())
    subject=load('_bootstrap_private_actual_main',h.driver_path)
    for name,value in h.protocol.items():monkeypatch.setattr(subject,name,deepcopy(value))
    monkeypatch.setattr(subject,'ROOT',ROOT)
    h.loaded=[]
    def components():h.loaded.append(True);return h.components
    monkeypatch.setattr(subject,'load_components',components)
    h.driver=subject
    h.primary=tmp_path/'primary';h.primary.mkdir()
    h.core=tmp_path/'primary-code';h.core.mkdir()
    (h.core/'__init__.py').write_bytes(b'# Synthetic original code membership witness.\n')
    (h.core/'consumer.py').write_bytes(b'# Original complete code bytes.\n')
    monkeypatch.setattr(subject,'PRIMARY_ROOT',h.primary)
    monkeypatch.setattr(subject,'PRIMARY_CODE_ROOT',h.core)
    monkeypatch.setattr(subject,'SEALED_V3_PIN',deepcopy(h.protocol['V3_MANIFEST_PIN']))
    h.receipt_root=tmp_path/'bootstrap-receipts';h.receipt_root.mkdir()
    receipts={str(h.case.runtime/'runtime-manifest.json'):fixture.identity(h.case.runtime/'runtime-manifest.json')}
    for i in range(6):
        path=h.receipt_root/('receipt-'+str(i)+'.json')
        path.write_text(json.dumps({'fixture_receipt':i,'scope':'synthetic immutable bytes; no real v3 seal claim'}))
        receipts[str(path)]=fixture.identity(path)
    monkeypatch.setattr(subject,'BOOTSTRAP_RECEIPTS',deepcopy(receipts))
    h.receipts=receipts
    h.owner={'pid':1234,'ppid':12,'birth_ticks':9876}
    h.live_owner=deepcopy(h.owner);h.owner_calls=[]
    h.guard_code=subject._identity(ROOT/'scripts/run_guarded_check.py')
    def owner():h.owner_calls.append(True);return deepcopy(h.owner),deepcopy(h.guard_code)
    monkeypatch.setattr(subject,'guard_owner',owner)
    monkeypatch.setattr(subject,'process_identity',lambda pid:deepcopy(h.live_owner))
    monkeypatch.setattr(subject,'resource_observation',h.guard)
    monkeypatch.setattr(subject,'time',NS(monotonic=lambda:h.clock))
    monkeypatch.setattr(subject,'sys',NS(argv=['bootstrap_candidate.py','--run'],platform='linux',
        dont_write_bytecode=True,prefix=str(h.primary),stdout=h.stream))
    return h


def test_original_runner_and_existing_functions_are_exactly_preserved():
    raw=(ROOT/'development/spleeter-stem-only-evaluation-candidate/driver_candidate.py').read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='707928a07fb3a576738a5c43db9f8e676a6e03bddb841ca5ecc1396d61830f7c'
    assert raw==(HERE/'frozen-original-driver_candidate.py').read_bytes()
    old={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body
         if isinstance(n,ast.FunctionDef) and n.name!='main'}
    new={n.name:ast.dump(n,include_attributes=False) for n in ast.parse((HERE/'bootstrap_candidate.py').read_bytes()).body
         if isinstance(n,ast.FunctionDef)}
    assert all(new[name]==value for name,value in old.items())


def test_actual_seal_pin_is_explicit_and_the_original_runner_remains_unsealed():
    subject=load('_bootstrap_actual_pins',HERE/'bootstrap_candidate.py')
    assert subject.SEALED_V3_PIN=={'bytes':3626674,'sha256':'8bfb4c58780a44352b81942b652be026849911f5662964ab1a58cb8d050e80be'}
    rows=subject.BOOTSTRAP_RECEIPTS
    assert rows[str(ROOT/'.runtime/spleeter-setup-v3/clone-receipt.json')]=={
        'bytes':3410685,'sha256':'9dd1e7e889a8c04b82e81532cf6931582920367f271938b028f555a1f56d4088'}
    original=load('_bootstrap_original_unsealed_runner',ROOT/'development/spleeter-stem-only-evaluation-candidate/driver_candidate.py')
    assert original.V3_MANIFEST_PIN is None


def test_valid_fixed_main_reaches_genuine_supervisor_child_and_full_output(harness):
    h=harness
    assert h.driver.main()==0
    result=json.loads(h.stream.getvalue())
    assert result['status']=='complete_technical_execution_only'
    assert result['source_geometry']==h.geometry
    assert json.loads(Path(result['summary_path']).read_bytes())==result
    assert result['separation']['canonical_frames']==32
    assert len(h.commands)==1 and h.loaded and h.owner_calls and h.guard_calls
    assert not h.child.is_running() and h.unrelated.kill_calls==0


def test_start_precedes_guard_discovery_and_child_keeps_only_remaining_time(harness,monkeypatch):
    h=harness;original=h.driver.guard_owner
    def delayed():h.clock+=120;return original()
    monkeypatch.setattr(h.driver,'guard_owner',delayed)
    invoke=h.components.jobs.run_isolated_worker;grants=[]
    def observed(*args,**kwargs):grants.append(kwargs['timeout_seconds']);return invoke(*args,**kwargs)
    monkeypatch.setattr(h.components.jobs,'run_isolated_worker',observed)
    assert h.driver.main()==0
    assert grants and 1<=grants[0]<=480
    assert json.loads(h.stream.getvalue())['original_deadline_monotonic']==h.started+600


@pytest.mark.parametrize('kind',['missing-arg','extra-arg','platform','bytecode','prefix'])
def test_invalid_fixed_entry_is_refused_before_guard_or_model(harness,kind):
    h=harness
    if kind=='missing-arg':h.driver.sys.argv=['bootstrap_candidate.py']
    elif kind=='extra-arg':h.driver.sys.argv+=['--other']
    elif kind=='platform':h.driver.sys.platform='win32'
    elif kind=='bytecode':h.driver.sys.dont_write_bytecode=False
    else:h.driver.sys.prefix=str(h.primary/'other')
    with pytest.raises(ValueError,match='protocol|Linux|bytecode|prefix'):h.driver.main()
    assert not h.owner_calls and not h.loaded and not h.commands


def test_missing_actual_guard_stops_before_runtime_preflight(harness,monkeypatch):
    h=harness
    def missing():h.hook=True;raise RuntimeError('actual guard missing')
    monkeypatch.setattr(h.driver,'guard_owner',missing)
    with pytest.raises(RuntimeError,match='actual guard missing'):h.driver.main()
    assert h.hook and not h.loaded and not h.commands


def test_reused_guard_pid_is_rejected_before_launch(harness):
    h=harness;h.live_owner['birth_ticks']+=1
    with pytest.raises((ValueError,RuntimeError)):h.driver.main()
    assert h.owner_calls and not h.commands


@pytest.mark.parametrize('kind',['runtime-manifest','setup-receipt','entry-source'])
def test_earlier_authority_cannot_be_changed_by_guard_discovery(harness,monkeypatch,kind):
    h=harness;original=h.driver.guard_owner
    def changed():
        result=original();h.hook=True
        path={'runtime-manifest':h.case.runtime/'runtime-manifest.json',
            'setup-receipt':h.receipt_root/'receipt-0.json','entry-source':h.driver_path}[kind]
        raw=path.read_bytes();path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        return result
    monkeypatch.setattr(h.driver,'guard_owner',changed)
    with pytest.raises((ValueError,RuntimeError,OSError)):h.driver.main()
    assert h.hook and not h.loaded and not h.commands


@pytest.mark.parametrize('kind',['setup-receipt','code-member','code-tree','guard-birth','model-tree','rebased-receipts'])
def test_reached_final_stdout_resource_callback_cannot_publish_changed_bootstrap_authority(harness,monkeypatch,kind):
    h=harness;original=h.driver.resource_observation
    def changed():
        result=original()
        if h.stream.getvalue() and not h.hook:
            h.hook=True
            if kind=='setup-receipt':(h.receipt_root/'receipt-0.json').write_bytes(b'late original receipt changed')
            elif kind=='code-member':(h.core/'consumer.py').write_bytes(b'late original code changed')
            elif kind=='code-tree':(h.core/'unexpected.py').write_bytes(b'new member after stdout')
            elif kind=='guard-birth':h.live_owner['birth_ticks']+=1
            elif kind=='model-tree':fixture.connected.changed(h.case,'model-tree')
            else:h.driver.BOOTSTRAP_RECEIPTS.clear()
        return result
    monkeypatch.setattr(h.driver,'resource_observation',changed)
    with pytest.raises((ValueError,RuntimeError,OSError)):h.driver.main()
    assert h.hook and len(h.commands)==1
    fixture.no_complete(h)
    assert not h.child.is_running() and h.unrelated.kill_calls==0


def test_final_stdout_observation_cost_is_inside_original600_seconds(harness,monkeypatch):
    h=harness;original=h.driver.resource_observation
    def expired():
        result=original()
        if h.stream.getvalue():h.hook=True;h.clock=h.started+600
        return result
    monkeypatch.setattr(h.driver,'resource_observation',expired)
    with pytest.raises((ValueError,RuntimeError,TimeoutError)):h.driver.main()
    assert h.hook;fixture.no_complete(h)


def test_valid_runner_return_adds_no_new_resource_or_writer_callback(harness,monkeypatch):
    h=harness;original_run=h.driver.run_diagnostic;original_resource=h.driver.resource_observation
    original_writer=h.driver.publish_summary
    returned=[]
    def run(**kwargs):value=original_run(**kwargs);returned.append(True);return value
    def observe():
        assert not returned,'Bootstrap observers must finish before the runner final full asset proof.'
        return original_resource()
    def writer(*args,**kwargs):
        assert not returned,'No extra summary writer may run after the final runner proof.'
        return original_writer(*args,**kwargs)
    monkeypatch.setattr(h.driver,'run_diagnostic',run)
    monkeypatch.setattr(h.driver,'resource_observation',observe)
    monkeypatch.setattr(h.driver,'publish_summary',writer)
    assert h.driver.main()==0 and returned and len(h.commands)==1
