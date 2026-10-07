"""Fixed-entry/preflight RED through real physical contracts and orchestration.

All fixed source/checkpoint/notice constants are redirected to declared synthetic
physical files. These tests do not fabricate a PJS rights grant, installed graph,
model process, real singing recording or structure accuracy. Original17 cases
stay unchanged. Only guard/process observations and model supervisors are fake.
"""
from copy import deepcopy
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from djai import automatic_analysis as automatic
from djai import jobs


_spec = importlib.util.spec_from_file_location('_fixed_entry_connected_cases',
    Path(__file__).with_name('test_evaluate_connected.py'))
connected = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(connected)
subject = connected.subject


@pytest.fixture
def harness(tmp_path, monkeypatch):
    h = connected.harness.__wrapped__(tmp_path, monkeypatch)
    h.revision = '379e5fd010b3fdd0ee8381ff8cbcfa51d70b5c19'
    h.fake_section_manifest['revision'] = h.revision
    h.manifest = tmp_path/'synthetic-structure-manifest.json'
    h.manifest.write_text(json.dumps(h.fake_section_manifest))
    h.source_notice = tmp_path/'synthetic-source-notice.txt'
    h.source_notice.write_text('Synthetic physical source-notice boundary; not a license grant.')
    constants = {
        'SOURCE':h.source, 'SOURCE_IDENTITY':{key:h.authority['source_identity'][key] for key in ('bytes','sha256')},
        'EXPECTED_SOURCE_GEOMETRY':{key:value for key,value in h.authority['source_geometry'].items()
                                   if key not in ('bytes','sha256')},
        'MODEL_ROOT':h.model, 'RUNTIME_ROOT':h.runtime,
        'STRUCTURE_CHECKPOINT':Path(h.structure_assets[0]['path']),
        'STRUCTURE_CHECKPOINT_IDENTITY':{key:h.structure_assets[0][key] for key in ('bytes','sha256')},
        'STRUCTURE_MANIFEST':h.manifest, 'STRUCTURE_REVISION':h.revision,
        'PUBLISHER_NOTICES':[deepcopy(h.structure_assets[1])],
        'SOURCE_NOTICES':[{**connected.cases.identity(h.source_notice),'role':'source_notice'}],
        'OUTPUT_ROOT':h.diagnostic_root,
    }
    for name,value in constants.items():monkeypatch.setattr(subject,name,value,raising=False)
    h.constants = constants
    return h


def preflight(h):
    return subject.preflight_inputs(h.source,h.adapter)


def setup_main(h, monkeypatch, *, argv=None, platform='linux', bytecode=True, stream=None):
    h.owner = {'pid':1234,'ppid':1,'birth_ticks':5678}
    h.guard_code = connected.cases.identity(subject.ROOT/'scripts/run_guarded_check.py')
    monkeypatch.setattr(subject,'enclosing_guard',lambda:(deepcopy(h.owner),deepcopy(h.guard_code)),raising=False)
    monkeypatch.setattr(subject,'process_identity',lambda pid:deepcopy(h.owner),raising=False)
    monkeypatch.setattr(subject,'sys',SimpleNamespace(argv=['evaluate_candidate.py',*(argv if argv is not None else ['--run'])],
        platform=platform,dont_write_bytecode=bytecode,stdout=stream if stream is not None else io.StringIO()),raising=False)
    monkeypatch.setattr(subject,'time',SimpleNamespace(monotonic=h.clock),raising=False)
    monkeypatch.setattr(subject._bridge,'EvaluationSpleeterAdapters',lambda **kwargs:h.adapter)


def assert_no_complete(h):
    for path in h.diagnostic_root.glob('evaluation-*/results.json'):
        assert json.loads(path.read_text())['status'] != 'complete_technical_execution_only'


def test_fixed_preflight_returns_complete_original_geometry_real_selection_and_separate_rights(harness):
    value = preflight(harness)
    assert value['source_identity'] == connected.cases.identity(harness.source)
    assert value['source_geometry'] == harness.authority['source_geometry']
    assert value['structure_model'] == harness.fake_section_manifest
    subject._contract.assert_frozen(value['runtime_selection'])
    paths = {row['path'] for row in value['dependencies']}
    assert {str(harness.manifest),str(harness.source_notice),*[row['path'] for row in harness.structure_assets]} <= paths
    assert not harness.calls and not harness.section_calls


@pytest.mark.parametrize('damage',['source_sha','geometry','checkpoint_sha','checkpoint_bytes',
    'revision','publisher_notice_sha','publisher_notice_missing','source_notice_sha','runtime_missing'])
def test_fixed_preflight_rejects_damaged_original_source_model_runtime_or_notice(harness,monkeypatch,damage):
    if damage == 'source_sha':subject.SOURCE_IDENTITY['sha256']='0'*64
    elif damage == 'geometry':subject.EXPECTED_SOURCE_GEOMETRY['frames'] -= 1
    elif damage == 'checkpoint_sha':subject.STRUCTURE_CHECKPOINT_IDENTITY['sha256']='0'*64
    elif damage == 'checkpoint_bytes':subject.STRUCTURE_CHECKPOINT_IDENTITY['bytes'] += 1
    elif damage == 'revision':
        manifest=deepcopy(harness.fake_section_manifest);manifest['revision']='0'*40
        harness.manifest.write_text(json.dumps(manifest))
    elif damage == 'publisher_notice_sha':subject.PUBLISHER_NOTICES[0]['sha256']='0'*64
    elif damage == 'publisher_notice_missing':subject.PUBLISHER_NOTICES=[]
    elif damage == 'source_notice_sha':subject.SOURCE_NOTICES[0]['sha256']='0'*64
    else:(harness.runtime/'runtime-manifest.json').unlink()
    with pytest.raises((jobs.WorkerFatalError,automatic.FatalAnalysisError)):
        preflight(harness)
    assert not harness.calls and not harness.section_calls


def test_fixed_preflight_rejects_arbitrary_source_path(harness):
    other=harness.root/'other.wav';other.write_bytes(harness.source.read_bytes())
    with pytest.raises((jobs.WorkerFatalError,automatic.FatalAnalysisError)):
        subject.preflight_inputs(other,harness.adapter)
    assert not harness.calls


def test_static_notice_validation_precedes_installed_selection_or_registry_callback(harness,monkeypatch):
    subject.PUBLISHER_NOTICES=[]
    calls=[]
    def forbidden(*args,**kwargs):
        calls.append('unexpected registry/helper callback')
        raise AssertionError('Damaged original static authority must reject before selected-runtime callbacks.')
    monkeypatch.setattr(subject._contract,'installed_selection',forbidden)
    monkeypatch.setattr(harness.adapter,'discover',forbidden)
    with pytest.raises((jobs.WorkerFatalError,automatic.FatalAnalysisError)):
        preflight(harness)
    assert calls == [] and not harness.calls


def test_fixed_preflight_does_not_rebase_checkpoint_after_registry_callback(harness,monkeypatch):
    original=harness.adapter.discover
    def changed(branch):
        result=original(branch)
        if branch.name=='sections':
            subject.STRUCTURE_CHECKPOINT.write_bytes(b'Replaced during original functional registry callback.')
        return result
    monkeypatch.setattr(harness.adapter,'discover',changed)
    with pytest.raises((jobs.WorkerFatalError,automatic.FatalAnalysisError)):
        preflight(harness)
    assert not harness.calls


@pytest.mark.parametrize('argv,platform,bytecode',[
    ([], 'linux', True), (['--run','--source','other.wav'],'linux',True),
    (['--run'],'win32',True), (['--run'],'linux',False)])
def test_main_requires_exact_explicit_linux_no_bytecode_protocol(harness,monkeypatch,argv,platform,bytecode):
    setup_main(harness,monkeypatch,argv=argv,platform=platform,bytecode=bytecode)
    with pytest.raises(ValueError):subject.main()
    assert not harness.calls and not harness.section_calls


def test_main_requires_actual_enclosing_guard_before_model_preflight(harness,monkeypatch):
    setup_main(harness,monkeypatch)
    def missing():raise RuntimeError('No actual enclosing project resource guard.')
    monkeypatch.setattr(subject,'enclosing_guard',missing)
    with pytest.raises(RuntimeError,match='actual enclosing'):subject.main()
    assert not harness.calls


def test_main_rejects_changed_original_enclosing_guard_process_identity(harness,monkeypatch):
    setup_main(harness,monkeypatch)
    monkeypatch.setattr(subject,'process_identity',lambda pid:{**harness.owner,'birth_ticks':5679})
    with pytest.raises((jobs.WorkerFatalError,automatic.FatalAnalysisError)):
        subject.main()
    assert not harness.calls and not harness.section_calls


@pytest.mark.parametrize('resources',[
    {'available_mib':255.,'process_tree_mib':64.},
    {'available_mib':4096.,'process_tree_mib':3073.}])
def test_main_preserves_original_available_floor_and_process_tree_ceiling(harness,monkeypatch,resources):
    setup_main(harness,monkeypatch)
    monkeypatch.setattr(harness.adapter,'resources',lambda:deepcopy(resources))
    with pytest.raises((jobs.WorkerFatalError,automatic.FatalAnalysisError)):
        subject.main()
    assert not harness.calls and not harness.section_calls


def test_main_starts_one_original_budget_before_preflight_and_publishes_genuine_map(harness,monkeypatch):
    setup_main(harness,monkeypatch)
    original=subject.preflight_inputs
    observed=[]
    def timed(source,adapters):
        observed.append(harness.clock.now)
        harness.clock.now += 12.
        return original(source,adapters)
    monkeypatch.setattr(subject,'preflight_inputs',timed)
    returned=subject.main()
    assert observed == [20.]
    _,saved=connected.summary(harness)
    assert saved['original_deadline_monotonic']==620.
    assert saved['limits']==subject.LIMITS
    assert len(harness.calls)==len(harness.section_calls)==1
    assert saved['music_structure_accuracy_verified'] is False
    assert saved['second_chorus_instruction_verified'] is False
    protocol=json.loads(subject.sys.stdout.getvalue())
    assert protocol == saved == returned
    automatic.verify_dependency_closure(saved['dependency_closure'])


def test_main_cannot_reset_allowance_after_expensive_preflight(harness,monkeypatch):
    setup_main(harness,monkeypatch)
    original=subject.preflight_inputs
    def timed(source,adapters):
        value=original(source,adapters);harness.clock.now=615.;return value
    monkeypatch.setattr(subject,'preflight_inputs',timed)
    with pytest.raises(automatic.BudgetExceeded):subject.main()
    assert not harness.calls and not harness.section_calls


@pytest.mark.parametrize('damage',['source','runtime_member','saved_summary'])
def test_main_protocol_callback_cannot_corrupt_original_publication_or_sealed_membership(harness,monkeypatch,damage):
    calls=[]
    class Changed(io.StringIO):
        def write(self,text):
            result=super().write(text)
            if text.strip() and not calls:
                calls.append(damage)
                if damage=='source':harness.source.write_bytes(b'Changed during protocol callback.')
                elif damage=='runtime_member':(harness.runtime/'unexpected-protocol-member.dat').write_bytes(b'Added after summary proof.')
                else:
                    path,_=connected.summary(harness);path.write_text('{"status":"complete_technical_execution_only","changed":true}')
            return result
    setup_main(harness,monkeypatch,stream=Changed())
    with pytest.raises((jobs.WorkerFatalError,automatic.FatalAnalysisError)):
        subject.main()
    assert calls == [damage]
    assert_no_complete(harness)


def test_main_protocol_failure_retracts_owned_complete_summary_and_preserves_primary(harness,monkeypatch):
    primary=RuntimeError('Original fixed protocol publication failure')
    class Failed(io.StringIO):
        def write(self,text):raise primary
    setup_main(harness,monkeypatch,stream=Failed())
    with pytest.raises(RuntimeError) as captured:subject.main()
    assert captured.value is primary
    assert_no_complete(harness)
