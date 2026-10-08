"""Default child/source admission and honest non-complete diagnostic semantics.

Real default loader -> genuine driver -> genuine LocalAdapters/automatic/planner;
only byte fixtures, baseline measurement, model registry and resource observations
are controlled. Unsupported fixture never renders or reads reference contents.
Typed return controls do not fabricate scores or claim a model/process result.
"""
from copy import deepcopy
import hashlib
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import time
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONFIG = json.loads((HERE / 'EARNED-DEFAULT10.json').read_bytes())


def load(path, label):
    spec = importlib.util.spec_from_file_location(label + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def identity(path):
    path = Path(path)
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def _pipeline(tmp_path, monkeypatch):
    from djai import engine, automatic_analysis
    from djai.mix_execution import ExecutionContext
    release = ROOT / 'development/jam-alt-default-loader-candidate'
    fixture = load(ROOT / 'development/jam-alt-authentic-launcher-candidate/fixture.py', '_real_admission_fixture_')
    monkeypatch.setattr(fixture, 'HERE', release)
    private_api, root, fixed, sources, metadata, _ = fixture.case(tmp_path, monkeypatch)
    harness = load(ROOT / 'development/jam-alt-transition-diagnostic-candidate/harness.py', '_baseline_fixture_')
    wave_root = tmp_path / 'invented-wave-inputs'
    wave_root.mkdir()
    for path, invented, declared in zip(sources, harness.recordings(wave_root), fixed['source_rows']):
        path.write_bytes(invented.read_bytes())
        row = identity(path)
        declared.update(row)
        declared['license']['source_sha256'] = row['sha256']
        declared['retained_duration_seconds'] = 40.
    private_api.PROTOCOL_PATH.write_bytes(json.dumps(fixed, sort_keys=True).encode())
    protocol_pin = identity(private_api.PROTOCOL_PATH)
    upstream = ROOT / 'development/jam-alt-publisher-reference-candidate'
    prefix = 'development/jam-alt-publisher-reference-candidate/'
    for name in ('driver_candidate.py', 'publisher_reference.py', 'scorer_candidate.py', 'SOURCE-PINS.json', 'FIXED-PROTOCOL.json'):
        path = root / prefix / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(upstream / name, path)
    declared_sources = json.loads((upstream / 'SOURCE-PINS.json').read_bytes())['files']
    for relative, expected in declared_sources.items():
        assert identity(ROOT / relative) == expected
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, path)
    codes = {'publisher_reference_status': 'earned_actual_publisher20_green', 'files': {
        prefix + name: identity(root / prefix / name)
        for name in ('driver_candidate.py', 'publisher_reference.py', 'scorer_candidate.py')}}
    private_api.CODE_PINS_PATH.write_bytes(json.dumps(codes, sort_keys=True).encode())
    code_pin = identity(private_api.CODE_PINS_PATH)
    source_path = root / CONFIG['launcher_relative']
    release_manifest = json.loads((release / 'VERIFIED-RELEASE.json').read_bytes())
    for relative in [*release_manifest['files'], 'VERIFIED-RELEASE.json']:
        path = source_path.parent / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(release / relative, path)
    assert identity(source_path) == CONFIG['launcher_pin']
    assert identity(root / CONFIG['release_relative']) == CONFIG['release_pin']
    state = {'baseline': [], 'unsupported': True}
    measured = harness.NumericAdapters(state)
    observed = {'loaded': 0, 'real_adapter': [], 'registry': [], 'workers': 0}
    original_exec = importlib.machinery.SourceFileLoader.exec_module
    def execute(loader, module):
        original_exec(loader, module)
        if Path(getattr(module, '__file__', '')) == source_path:
            observed['loaded'] += 1
            # Original fixture-only byte-anchor boundary: source file identity
            # remains the exact earned94dec; no callable loader/driver is replaced.
            module.PROTOCOL_PATH = private_api.PROTOCOL_PATH
            module.PROTOCOL_PIN = (protocol_pin['bytes'], protocol_pin['sha256'])
            module.CODE_PINS_PATH = private_api.CODE_PINS_PATH
            module.CODE_PINS_PIN = (code_pin['bytes'], code_pin['sha256'])
    monkeypatch.setattr(importlib.machinery.SourceFileLoader, 'exec_module', execute)
    def baseline(path, **kwargs):
        report = measured.baseline(path, kwargs.get('cache_root'))
        report['source']['sample_rate_hz'] = 8000
        return report
    monkeypatch.setattr(engine, 'analyze', baseline)
    original_baseline = automatic_analysis.LocalAdapters.baseline
    def actual_default(self, *args, **kwargs):
        assert type(self) is automatic_analysis.LocalAdapters
        observed['real_adapter'].append(self)
        return original_baseline(self, *args, **kwargs)
    monkeypatch.setattr(automatic_analysis.LocalAdapters, 'baseline', actual_default)
    def no_models(module, name):
        observed['registry'].append((module, name))
        return None
    monkeypatch.setattr(automatic_analysis.LocalAdapters, '_registry', staticmethod(no_models))
    monkeypatch.setattr(automatic_analysis.LocalAdapters, 'resources', lambda self: {
        'available_mib': 400., 'process_tree_mib': 64.})
    def no_worker(*args, **kwargs):
        observed['workers'] += 1
        pytest.fail('Unavailable/deferred fixture must not launch a model worker.')
    monkeypatch.setattr(automatic_analysis.LocalAdapters, '_execute_worker', no_worker)
    raw = metadata[private_api.RAW_METADATA_RELATIVE]
    original_open = Path.open
    def unopened(path, *args, **kwargs):
        assert path != raw, 'Unsupported diagnostic must never open original reference bytes.'
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', unopened)
    started = time.monotonic()
    context = ExecutionContext(started_monotonic=started, deadline_monotonic=started + 600.,
        supervisor_guard=lambda: None)
    subject = load(HERE / 'child_candidate.py', '_new_default_child_')
    return subject, root, context, state, observed, source_path


def _assert_unsupported(result, context, state, observed):
    assert observed['loaded'] == 1 and len(state['baseline']) == len(observed['real_adapter']) == 2
    assert observed['registry'] == [] and observed['workers'] == 0
    expected = {'dedicated_voice': 'deferred_memory', 'sound_candidates': 'deferred_memory',
                'lyrics': 'dependency_unavailable', 'stems': 'deferred_memory',
                'sections': 'dependency_unavailable', 'pitch': 'deferred_memory',
                'notes': 'deferred_memory'}
    assert len(result['analysis_paths']) == 2
    for saved_path in result['analysis_paths']:
        saved = json.loads(Path(saved_path).read_bytes())
        assert {row['name']: row['status'] for row in saved['processing']['automatic_branches']} == expected
    assert context._budget is not None and context._budget.deadline == context.deadline
    assert len(context._closures) == 2
    assert result['status'] == 'unsupported' and result['evaluated_transitions'] == 0 and result['scores'] == {}
    assert result['planning_status'] == 'unsupported'
    assert result['prediction_references'] == {}
    assert json.loads(Path(result['summary_path']).read_bytes()) == result
    assert not (Path(result['summary_path']).parent / 'predictions').exists()


def test_new_child_declares_exact_earned_default10_source_and_release_admission():
    subject = load(HERE / 'child_candidate.py', '_default_admission_policy_')
    assert subject.LAUNCHER_PIN == (CONFIG['launcher_pin']['bytes'], CONFIG['launcher_pin']['sha256'])
    assert getattr(subject, 'LAUNCHER_RELATIVE', None) == CONFIG['launcher_relative']
    assert getattr(subject, 'LAUNCHER_RELEASE_PIN', None) == (CONFIG['release_pin']['bytes'], CONFIG['release_pin']['sha256'])


def test_real_default_child_route_reaches_original_adapter_and_returns_honest_unsupported(tmp_path, monkeypatch):
    subject, root, context, state, observed, _ = _pipeline(tmp_path, monkeypatch)
    started, deadline = context.started, context.deadline
    result = subject._default_operation(root, root / 'diagnostic', execution_context=context)
    assert (context.started, context.deadline) == (started, deadline) and deadline == started + 600.
    _assert_unsupported(result, context, state, observed)


def test_direct_earned_default_route_control_proves_fixture_before_child_activation(tmp_path, monkeypatch):
    _, root, context, state, observed, source = _pipeline(tmp_path, monkeypatch)
    genuine_launcher = load(source, '_direct_earned_default_')
    result = genuine_launcher.launch(root, root / 'diagnostic', execution_context=context)
    _assert_unsupported(result, context, state, observed)


def _typed(tmp_path, monkeypatch):
    from djai.mix_execution import ExecutionContext
    subject = load(HERE / 'child_candidate.py', '_typed_original_context_child_')
    root = tmp_path / 'typed-project'
    source = root / 'src/djai/__init__.py'
    source.parent.mkdir(parents=True)
    source.write_bytes(b'# declared original typed fixture source\n')
    folder = root / '.runtime/verification/guarded-typed'
    folder.mkdir(parents=True)
    path = folder / 'launcher-grant.json'
    (folder / 'result.json').write_bytes(b'{"status":"running"}')
    started = time.monotonic()
    context = ExecutionContext(started_monotonic=started, deadline_monotonic=started + 600., supervisor_guard=lambda: None)
    row = subject._identity(source)
    launch = {'output_root': str(folder / 'worker'),
        'execution': {'started_monotonic': started, 'deadline_monotonic': started + 600.,
                      'memory_mib': 3072, 'available_floor_mib': 256},
        'jam_supervisor': {'project_root': str(root), 'authority_rows': [row],
                           'source_hashes': {str(source): row['sha256']}}}
    path.write_bytes(json.dumps(launch, sort_keys=True).encode())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    context._launch = (path, digest, deepcopy(launch))
    # Explicit grant reconstruction boundary only for direct typed semantics;
    # real constructor, shared context, physical grant/journal and final verifier
    # remain genuine. Original81 already tests actual consume_grant separately.
    monkeypatch.setattr(subject, 'consume_grant', lambda p, sha: (context, deepcopy(launch)))
    return subject, context, launch, path, digest


@pytest.mark.parametrize('status', ['unsupported', 'incomplete', 'failed'])
def test_typed_noncomplete_diagnostic_is_retained_with_zero_scores_not_fake_completion(tmp_path, monkeypatch, status):
    subject, context, launch, path, digest = _typed(tmp_path, monkeypatch)
    called = []
    def operation(root, output, *, execution_context):
        assert execution_context is context and str(output) == launch['output_root']
        called.append(execution_context)
        output.mkdir()
        value = {'status': status, 'evaluated_transitions': 0, 'scores': {},
                 'summary_path': str(output / 'summary.json'), 'scope': 'typed metadata only; no numerical/model outcome'}
        Path(value['summary_path']).write_bytes(json.dumps(value).encode())
        return value
    result = subject.run_child(path, digest, operation=operation)
    assert called == [context]
    assert result['status'] == status and result['evaluated_transitions'] == 0 and result['scores'] == {}
    assert json.loads(Path(result['summary_path']).read_bytes()) == result
    assert context.deadline == context.started + 600.


def test_original_typed_resource_failure_propagates_without_fake_unsupported_success(tmp_path, monkeypatch):
    from djai.jobs import WorkerResourceError
    subject, context, _, path, digest = _typed(tmp_path, monkeypatch)
    error = WorkerResourceError('original deadline/resource control')
    def operation(*args, **kwargs):
        assert kwargs['execution_context'] is context
        raise error
    with pytest.raises(WorkerResourceError) as raised:
        subject.run_child(path, digest, operation=operation)
    assert raised.value is error


@pytest.mark.parametrize('value', [
    {'status': 'unknown', 'evaluated_transitions': 0, 'scores': {}},
    {'status': 'unsupported', 'evaluated_transitions': 1, 'scores': {}},
    {'status': 'incomplete', 'evaluated_transitions': 0, 'scores': {'invalid': True}},
])
def test_invalid_or_nonzero_noncomplete_metadata_still_fails_closed(tmp_path, monkeypatch, value):
    subject, _, _, path, digest = _typed(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        subject.run_child(path, digest, operation=lambda *args, **kwargs: deepcopy(value))
