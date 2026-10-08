"""Connected genuine tiny source/selection/supervisor/child; numerics fake.

Fixture pin substitutions describe synthetic originals, never the real PJS or
v3 seal. No stage validator is replaced. Assertions require callback reach.
"""
from copy import deepcopy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
from types import SimpleNamespace as NS

import pytest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


connected=load('_stem_only_connected_fixture',ROOT/'development/spleeter-optimized-connected-candidate/test_connected_verifier.py')
case=connected.case
parent=connected.parent


def identity(path):
    raw=Path(path).read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


@pytest.fixture
def harness(parent,tmp_path,monkeypatch):
    h=parent
    private=tmp_path/'private-driver';private.mkdir()
    implementation=private/'driver_candidate.py'
    shutil.copyfile(HERE/'driver_candidate.py',implementation)
    subject=load('_stem_only_private_driver',implementation)
    notice=tmp_path/'synthetic-source-notice.txt'
    notice.write_bytes(b'Synthetic rights boundary fixture; no license assertion.\n')
    geometry=h.case.entry._WORKER.inspect_original_wav(h.source);geometry.pop('samples')
    protocol={'SOURCE':h.source,'SOURCE_PIN':identity(h.source),
        'SOURCE_NOTICE':notice,'SOURCE_NOTICE_PIN':identity(notice),
        'SOURCE_GEOMETRY':{k:v for k,v in geometry.items() if k not in ('sha256','bytes')},
        'MODEL_ROOT':h.case.model,'RUNTIME_ROOT':h.case.runtime,
        'V3_MANIFEST_PIN':identity(h.case.runtime/'runtime-manifest.json'),
        'OUTPUT_ROOT':tmp_path/'diagnostic'}
    for name,value in protocol.items():monkeypatch.setattr(subject,name,value)
    components=NS(contract=h.case.contract,backend=h.case.entry._BACKEND,
                  worker=h.case.entry._WORKER,jobs=h.module)
    monkeypatch.setattr(subject,'load_components',lambda:components)
    h.driver,h.protocol,h.components=subject,deepcopy(protocol),components
    h.driver_path=implementation;h.notice=notice;h.geometry=geometry
    h.stream=io.StringIO();h.started=h.clock;h.guard_calls=[];h.hook=False
    def guard():
        h.guard_calls.append(h.clock)
        return {'available_mib':h.available_mib,'process_tree_mib':64.}
    h.guard=guard
    return h


def run(h):
    return h.driver.run_diagnostic(started=h.started,clock=lambda:h.clock,
                                  guard=h.guard,stdout=h.stream)


def no_complete(h):
    for path in h.driver.OUTPUT_ROOT.rglob('results.json'):
        assert json.loads(path.read_bytes()).get('status')!='complete_technical_execution_only'


def test_fixed_real_protocol_has_no_seal_or_expanded_limits():
    subject=load('_stem_only_unsealed_protocol',HERE/'driver_candidate.py')
    assert subject.V3_MANIFEST_PIN is None
    assert subject.SOURCE_PIN=={'bytes':1599172,'sha256':'55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa'}
    assert subject.SOURCE_GEOMETRY=={'frames':531692,'sample_rate_hz':48000,'channels':1,
        'format_tag':1,'bits_per_sample':24,'expected_canonical_frames':488493}
    assert subject.LIMITS=={'deadline_seconds':600,'process_tree_rss_mib':3072,'available_floor_mib':256}
    with pytest.raises(ValueError,match='seal'):subject.main()


def test_preserved_original_connected_route_is_a_real_control(parent):
    result=connected.run_parent(parent)
    assert result['canonical_frames']==32 and result['status']=='complete'
    assert len(parent.commands)==1 and not parent.child.is_running()


def test_complete_stem_diagnostic_keeps_original_geometry_gain_and_owned_publication(harness):
    h=harness;result=run(h)
    assert result['status']=='complete_technical_execution_only'
    assert result['source_identity']=={'path':str(h.source),**identity(h.source)}
    assert result['source_geometry']==h.geometry
    assert result['separation_accuracy_verified'] is False
    assert result['outside_model_band']=='unknown'
    assert json.loads(h.stream.getvalue())==result
    assert json.loads(Path(result['summary_path']).read_bytes())==result
    separation=result['separation']
    assert separation['canonical_frames']==32
    assert connected.audio.read_float(Path(separation['canonical_path']))==[(.25,-.125)]*32
    for row in separation['stems']:
        assert connected.audio.read_float(Path(row['path']))==[(.0625,-.03125)]*32
        assert row['normalization_applied'] is False
    assert len(h.commands)==1 and not h.child.is_running() and h.unrelated.kill_calls==0


def test_one_discovery_parent_baseline_and_independent_child_context(harness):
    h=harness
    with connected.Trace() as seen:result=run(h)
    assert result['status']=='complete_technical_execution_only'
    assert len(seen.schemas)==3,'One discovery, parent baseline, child baseline only.'
    assert len(seen.constructors)==2 and seen.constructors[0] is not seen.constructors[1]
    parent_context,child_context=seen.constructors
    assert any(row['object'] is parent_context and 'verify_authorities' in row['ancestors'] for row in seen.repeats)
    assert any(row['object'] is child_context and 'run_bound_request' in row['ancestors'] for row in seen.repeats)
    required={row['path']:row['bytes'] for row in h.selection['local_assets']}
    assert seen.repeats
    for row in seen.repeats:
        assert required.keys()<=row['files']
        assert all(row['bytes'][path]==size for path,size in required.items())
    request=json.loads((h.destination/'job.json').read_bytes())
    assert set(request)=={'selection','configuration','source','source_sha256','destination'}


def test_preflight_cost_reduces_the_original_child_allowance(harness,monkeypatch):
    h=harness;original=h.components.contract.installed_selection
    def delayed(*args,**kwargs):
        value=original(*args,**kwargs);h.clock+=120;return value
    monkeypatch.setattr(h.components.contract,'installed_selection',delayed)
    invoke=h.components.jobs.run_isolated_worker;observed=[]
    def record(*args,**kwargs):observed.append(kwargs);return invoke(*args,**kwargs)
    monkeypatch.setattr(h.components.jobs,'run_isolated_worker',record)
    run(h)
    assert observed and 1<=observed[0]['timeout_seconds']<=480
    assert observed[0]['memory_mib']==3072 and observed[0]['_verifier'] is not h.verifier


def test_expired_preflight_cannot_start_a_new_600_second_job(harness,monkeypatch):
    h=harness;original=h.components.contract.installed_selection
    def delayed(*args,**kwargs):
        value=original(*args,**kwargs);h.hook=True;h.clock+=600;return value
    monkeypatch.setattr(h.components.contract,'installed_selection',delayed)
    with pytest.raises((ValueError,RuntimeError,TimeoutError)):run(h)
    assert h.hook and not h.commands;no_complete(h)


@pytest.mark.parametrize('damage',['source','notice','manifest','geometry'])
def test_fixed_input_failure_precedes_any_model(harness,damage):
    h=harness
    if damage=='source':h.driver.SOURCE_PIN['sha256']='0'*64
    elif damage=='notice':h.driver.SOURCE_NOTICE_PIN['sha256']='0'*64
    elif damage=='manifest':h.driver.V3_MANIFEST_PIN['sha256']='0'*64
    else:h.driver.SOURCE_GEOMETRY['frames']-=1
    with pytest.raises((ValueError,RuntimeError)):run(h)
    assert h.guard_calls and not h.commands;no_complete(h)


@pytest.mark.parametrize('damage',['source','model','runtime','external','runtime-tree','verifier','request','status','stem','notice','driver'])
def test_summary_observer_cannot_publish_changed_original_authority(harness,monkeypatch,damage):
    h=harness;original=h.driver.publish_summary
    def observed(path,value,owned):
        answer=original(path,value,owned)
        if value.get('status')=='complete_technical_execution_only':
            h.hook=True
            if damage in {'model','runtime','external','runtime-tree','verifier'}:
                connected.changed(h.case,damage)
            else:
                target={'source':h.source,'request':h.destination/'job.json',
                    'status':h.destination/'job-status.json','stem':h.destination/'vocals.wav',
                    'notice':h.notice,'driver':h.driver_path}[damage]
                target.write_bytes(b'changed after complete summary writer')
        return answer
    monkeypatch.setattr(h.driver,'publish_summary',observed)
    with pytest.raises((ValueError,RuntimeError,OSError)):run(h)
    assert h.hook and len(h.commands)==1;no_complete(h)
    assert not h.child.is_running() and h.unrelated.kill_calls==0


@pytest.mark.parametrize('phase',['write','flush'])
def test_stdout_observer_is_followed_by_original_full_closure(harness,phase):
    h=harness
    class ChangedStream(io.StringIO):
        def write(self,text):
            answer=super().write(text)
            if phase=='write':h.hook=True;connected.changed(h.case,'model-tree')
            return answer
        def flush(self):
            if phase=='flush':h.hook=True;connected.changed(h.case,'external')
            return super().flush()
    h.stream=ChangedStream()
    with pytest.raises((ValueError,RuntimeError,OSError)):run(h)
    assert h.hook;no_complete(h)


def test_final_callback_cost_cannot_leave_a_complete_summary(harness,monkeypatch):
    h=harness;original=h.driver.publish_summary
    def expired(path,value,owned):
        answer=original(path,value,owned)
        if value.get('status')=='complete_technical_execution_only':h.hook=True;h.clock=h.started+600
        return answer
    monkeypatch.setattr(h.driver,'publish_summary',expired)
    with pytest.raises((ValueError,RuntimeError,TimeoutError)):run(h)
    assert h.hook;no_complete(h)


def test_summary_io_failure_preserves_primary_and_unrelated_files(harness,monkeypatch):
    h=harness;h.driver.OUTPUT_ROOT.mkdir()
    unrelated=h.driver.OUTPUT_ROOT/'unrelated.txt';unrelated.write_bytes(b'keep original')
    original=h.driver.publish_summary;failure=OSError('injected complete-summary failure')
    def fail(path,value,owned):
        original(path,value,owned)
        if value.get('status')=='complete_technical_execution_only':h.hook=True;raise failure
        raise OSError('secondary failure journal')
    monkeypatch.setattr(h.driver,'publish_summary',fail)
    with pytest.raises(OSError) as caught:run(h)
    assert caught.value is failure and h.hook
    assert unrelated.read_bytes()==b'keep original';no_complete(h)


@pytest.mark.parametrize('resources',[{'available_mib':255.,'process_tree_mib':64.},
                                      {'available_mib':4096.,'process_tree_mib':3073.}])
def test_original_resource_floor_and_ceiling_precede_launch(harness,resources):
    h=harness
    def denied():h.hook=True;return resources
    h.guard=denied
    with pytest.raises((ValueError,RuntimeError)):run(h)
    assert h.hook and not h.commands;no_complete(h)
