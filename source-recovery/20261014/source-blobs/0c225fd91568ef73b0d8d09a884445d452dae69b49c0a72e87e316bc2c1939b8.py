"""Real files/engine/native-clock routing with one explicit neural boundary.

These controls DO NOT qualify a runtime inventory or trained model. The tiny
checkpoint and package-origin-only inventory are declared admission fixtures;
the genuine engine still selects/validates that checkpoint and calls the real
models.beat_this_rhythm implementation. Only Audio2Beats is controlled. The
parent's actual installed-model gate must use its independent full inventory.
All audio creation/decoding and project imports occur only in the guarded test.
"""
from copy import deepcopy
import hashlib
import importlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def reference(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(path, value):
    path.write_bytes(encoded(value))
    return reference(path)


@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    paths = sorted((ROOT/'src/djai').rglob('*.py'))
    originals = {p: p.read_bytes() for p in paths}
    subject = (HERE/'intro_rhythm_producer.py').read_bytes()
    yield
    assert sorted((ROOT/'src/djai').rglob('*.py')) == paths
    assert all(p.read_bytes() == raw for p, raw in originals.items())
    assert (HERE/'intro_rhythm_producer.py').read_bytes() == subject


@pytest.fixture(scope='module')
def producer(source_epoch):
    spec = importlib.util.spec_from_file_location('_intro_rhythm_producer_test', HERE/'intro_rhythm_producer.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop(spec.name, None)


@pytest.fixture
def case(tmp_path, monkeypatch, producer):
    # Only the root's guarded pytest process executes this numeric fixture.
    import numpy as np
    import psutil
    import soundfile as sf
    from djai import audio, engine, models
    from djai.mix_execution import ExecutionContext
    from djai.mix_request import prepare_mix_request
    from djai.contracts import validate_report
    inference = importlib.import_module('beat_this.inference')

    rate, frames = 16000, 132003
    paths = [tmp_path/'source-a.wav', tmp_path/'source-b.wav']
    for index, path in enumerate(paths):
        clock = np.arange(frames, dtype=np.float64)/rate
        samples = .05*np.sin(2*np.pi*(220+110*index)*clock)
        sf.write(path, samples.astype('float32'), rate, subtype='FLOAT')
    request = prepare_mix_request(paths, duration_seconds=6)
    baseline = engine.analyze(paths[0], rhythm_method='baseline', use_cache=False)
    validate_report(baseline)
    original_baseline = encoded(baseline)
    original_request = encoded(request)

    model_root = tmp_path/'controlled-model'; model_root.mkdir()
    checkpoint = model_root/'small0.ckpt'
    checkpoint.write_bytes(b'Explicit TEST-only learned-boundary checkpoint, not model weights.\n')
    checkpoint_ref = reference(checkpoint)
    model_manifest = {'name': 'TEST-only controlled neural output', 'sha256': checkpoint_ref['sha256'],
                      'bytes': checkpoint_ref['bytes'], 'device': 'cpu',
                      'coverage': 'No trained model or music accuracy is exercised.'}
    manifest_ref = write(model_root/'manifest.json', model_manifest)
    monkeypatch.setattr(models, 'MODEL_ROOT', model_root)
    calls, outputs, during_model = [], {'beats': [i/2 for i in range(17)],
        'downbeats': [0., 1.5, 3.5, 4.123, 6., 8.]}, []
    class LearnedBoundary:
        def __init__(self, *, checkpoint_path, device, dbn):
            assert Path(checkpoint_path) == checkpoint and device == 'cpu' and dbn is False
            assert reference(checkpoint) == checkpoint_ref
            calls.append(('constructor', checkpoint_path, device, dbn))
        def __call__(self, samples, sample_rate):
            assert sample_rate == audio.ANALYSIS_RATE and len(samples) > 3*sample_rate
            assert np.isfinite(samples).all()
            calls.append(('inference', sample_rate, len(samples)))
            for callback in during_model: callback()
            return np.asarray(outputs['beats']), np.asarray(outputs['downbeats'])
    monkeypatch.setattr(inference, 'Audio2Beats', LearnedBoundary)

    # Genuine from_launch and all of its source/code/native checks. The test
    # process is the explicitly observed fixture supervisor; root's outer guard
    # supplies actual test-process hard bounds, not a fabricated worker claim.
    launch_root = tmp_path/'launch'; launch_root.mkdir()
    worker = launch_root/'worker'; worker.mkdir()
    archive = launch_root/'source-archive'; archive.mkdir()
    inventory = []
    for source in sorted((ROOT/'src/djai').glob('*.py')):
        frozen = archive/source.name; frozen.write_bytes(source.read_bytes())
        inventory.append({'path': str(source.resolve()), 'sha256': reference(source)['sha256'],
                          'archive_path': str(frozen.resolve())})
    controller = ROOT/'src/djai/mix_controller.py'
    implementation = {'source_inventory': inventory, 'controller_path': str(controller),
        'controller_sha256': reference(controller)['sha256'],
        'controller_archive': str(archive/controller.name)}
    native = {'python': Path(sys.executable).resolve(), 'supervisor_python': Path(sys.executable).resolve(),
              'ffmpeg': Path(audio.executable('ffmpeg')).resolve(), 'ffprobe': Path(audio.executable('ffprobe')).resolve()}
    for role, path in native.items():
        implementation[role+'_path'] = str(path)
        implementation[role+'_sha256'] = reference(path)['sha256']
    started = time.monotonic()-1
    launch = {'launch_schema_version': '1.0', 'paths': [str(p) for p in paths],
        'output_root': str(worker), 'execution': {'policy_version': 'supervised-automatic-mix-v1',
            'started_monotonic': started, 'deadline_monotonic': started+600,
            'memory_mib': 3072, 'available_floor_mib': 256, 'worker_root': str(worker),
            'supervisor_pid': os.getpid(), 'supervisor_birth': psutil.Process().create_time(),
            'implementation': implementation,
            'source_identities': [{'path': str(p), 'size': p.stat().st_size, 'sha256': reference(p)['sha256']} for p in paths]}}
    launch_ref = write(launch_root/'launch.json', launch)
    context, parsed = ExecutionContext.from_launch(launch_ref['path'], launch_ref['sha256'])
    assert parsed == launch and context._launch[2] == launch
    now = [time.monotonic()]
    context.clock = lambda: now[0]  # Explicit original caller clock control.

    origins = {}
    files = [reference(p) for p in sorted((ROOT/'src/djai').rglob('*.py'))]
    files += [reference(HERE/'intro_rhythm_producer.py'), checkpoint_ref, manifest_ref]
    files += [reference(p) for p in native.values()]
    for name in producer.REQUIRED_ROOTS:
        spec = importlib.machinery.PathFinder.find_spec(name)
        assert spec is not None and spec.origin is not None
        path = Path(spec.origin).resolve(); origins[name] = str(path); files.append(reference(path))
    files = sorted({row['path']: row for row in files}.values(), key=lambda row: row['path'])
    admission = {'schema': 'intro-rhythm-runtime-admission-v1',
        'scope': 'TEST-only admitted package origins; learned class replaced; not actual runtime qualification',
        'files': files, 'import_roots': origins,
        'source_members': sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))}
    admission_path = launch_root/'runtime.json'; admission_ref = write(admission_path, admission)
    def run():
        return producer.produce_intro_observations(request, baseline, execution_context=context,
            owned_output_root=worker, runtime_admission_reference=admission_ref)
    return SimpleNamespace(producer=producer, request=request, baseline=baseline, original_request=original_request,
        original_baseline=original_baseline, context=context, run=run, source=paths[0], frames=frames,
        rate=rate, calls=calls, outputs=outputs, during_model=during_model, now=now,
        worker=worker, admission=admission, admission_path=admission_path, admission_ref=admission_ref,
        checkpoint=checkpoint, checkpoint_ref=checkpoint_ref, manifest_ref=manifest_ref, launch_ref=launch_ref)


def assert_genuine_route(value, result):
    from djai.contracts import validate_report
    assert [row[0] for row in value.calls] == ['constructor', 'inference']
    row = result['observation']; saved = json.loads(Path(row['rhythm_report_reference']['path']).read_text())
    validate_report(saved)
    assert saved['processing']['configuration']['rhythm_method'] == 'beat-this'
    assert saved['processing']['cache_hit'] is False and saved['processing']['network_used'] is False
    assert saved['analysis']['rhythm_baseline'] == value.baseline['analysis']['rhythm']
    assert saved['analysis']['rhythm']['checkpoint_sha256'] == value.checkpoint_ref['sha256']
    assert row['native_source_clock']['source_timeline']['frames'] == value.frames
    assert row['native_source_clock']['source_timeline']['sample_rate_hz'] == value.rate
    assert row['source_reference'] == reference(value.source)
    assert reference(Path(row['rhythm_report_reference']['path'])) == row['rhythm_report_reference']
    assert reference(Path(result['artifact_reference']['path'])) == result['artifact_reference']
    assert encoded(value.request) == value.original_request and encoded(value.baseline) == value.original_baseline
    return row


def test_real_engine_preserves_originals_and_conditional_three_four_hypotheses(case):
    budget = case.context.analysis_budget(); deadline = case.context.deadline
    result = case.run(); row = assert_genuine_route(case, result)
    assert row['status'] == 'observed_estimates'
    assert [item['numerator'] for item in row['meter_hypotheses']] == [3, 4]
    assert row['meter_hypotheses'][0]['supporting_original_cycle_indices'] == [0]
    assert row['meter_hypotheses'][1]['supporting_original_cycle_indices'] == [1, 2]
    assert len(row['pulse_cycles']['skipped_cycles']) == 2
    assert all(item['physical_beat_unit'] == 'unknown' and item['eligible_for_generated_intro'] is False
               for item in row['meter_hypotheses'])
    assert row['qualified_bar_profile_reference'] is None and row['eligibility'] == 'unsupported_missing_qualification'
    assert row['no_intro_status'].startswith('unknown') and row['phrase_status'].startswith('unknown')
    assert case.context.analysis_budget() is budget and budget.deadline == deadline
    assert case.producer.verify_intro_observations(result['artifact_reference'], original_request=case.request,
        original_report=case.baseline, original_runtime_admission_reference=case.admission_ref) == row


def test_unavailable_model_rhythm_never_claims_intro_absence(case):
    case.outputs.update(beats=[], downbeats=[])
    row = assert_genuine_route(case, case.run())
    assert row['status'] == 'unavailable_rhythm' and row['meter_hypotheses'] == []
    assert row['rhythm_observations']['beats_seconds'] == []
    assert row['no_intro_status'] == 'unknown_no_qualified_opening_function_policy'
    assert row['qualified_bar_profile_reference'] is None


def test_unadmitted_model_is_rejected_before_neural_execution(case):
    case.admission['files'] = [row for row in case.admission['files'] if row != case.manifest_ref]
    case.admission_ref.update(write(case.admission_path, case.admission))
    with pytest.raises(ValueError, match='model authority'):
        case.run()
    assert case.calls == [] and list(case.worker.iterdir()) == []


def test_wrong_original_runtime_hash_fails_before_neural_execution(case):
    next(row for row in case.admission['files'] if row['path'] == str(case.checkpoint))['sha256'] = '0'*64
    case.admission_ref.update(write(case.admission_path, case.admission))
    with pytest.raises(ValueError, match='original file identity'):
        case.run()
    assert case.calls == [] and list(case.worker.iterdir()) == []


def test_exhausted_original_analysis_allowance_prevents_model_call(case):
    from djai.automatic_analysis import BudgetExceeded
    case.now[0] = case.context.deadline-90
    with pytest.raises(BudgetExceeded, match='reserved for rendering'):
        case.run()
    assert case.calls == [] and list(case.worker.iterdir()) == []


def test_model_time_is_charged_to_original_allowance(case):
    from djai.automatic_analysis import BudgetExceeded
    original_deadline = case.context.deadline
    case.during_model.append(lambda: case.now.__setitem__(0, original_deadline-90))
    with pytest.raises(BudgetExceeded, match='reserved for rendering'):
        case.run()
    assert [row[0] for row in case.calls] == ['constructor', 'inference']
    assert case.context.deadline == original_deadline and list(case.worker.iterdir()) == []


def test_wrong_full_report_source_is_not_rebased(case):
    case.baseline['source']['sha256'] = 'f'*64
    with pytest.raises(ValueError):
        case.run()
    assert case.calls == [] and list(case.worker.iterdir()) == []


@pytest.mark.parametrize('damage', ['baseline', 'launch_buffer', 'saved_model_report'])
def test_terminal_caller_clock_cannot_mutate_original_authority_after_proof(case, damage):
    reached = []
    def original_clock():
        frame = sys._getframe(1)
        if frame.f_code.co_name == 'produce_intro_observations' and 'artifact_identity' in frame.f_locals and not reached:
            assert [row[0] for row in case.calls] == ['constructor', 'inference']
            artifact = frame.f_locals['artifact_identity'][0]
            assert reference(Path(artifact['path'])) == artifact
            reached.append(damage)
            if damage == 'baseline':
                case.baseline['warnings'].append('Injected after real saved model report.')
            elif damage == 'launch_buffer':
                case.context._launch[2]['paths'].reverse()
            else:
                Path(frame.f_locals['report_identity'][0]['path']).write_bytes(b'{}')
        return case.now[0]
    case.context.clock = original_clock
    with pytest.raises(ValueError):
        case.run()
    assert reached == [damage]


def test_later_pipeline_verifier_rejects_changed_original_model_leaf(case):
    result = case.run(); assert_genuine_route(case, result)
    case.checkpoint.write_bytes(case.checkpoint.read_bytes()+b'changed after producer completion')
    with pytest.raises(ValueError, match='original file identity'):
        case.producer.verify_intro_observations(result['artifact_reference'], original_request=case.request,
            original_report=case.baseline, original_runtime_admission_reference=case.admission_ref)
