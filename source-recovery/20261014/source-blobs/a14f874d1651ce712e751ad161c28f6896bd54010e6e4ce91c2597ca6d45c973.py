"""Structural controls, not actual HDEMUCS inference or vocal qualification.

The genuine automatic orchestrator, worker FFmpeg/chunk/WAV body, report/closure
validators, original from_launch context and private consumer execute. A tiny
TEST checkpoint and explicit linear learned callable replace trained inference.
Worker supervision metadata is an IN-PROCESS schema fixture, not an observed
child/process-cleanup certificate. No source/model download occurs.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from types import ModuleType, SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SUBJECTS = ROOT/'development/real-separation-intro-adapter-candidate'
SOURCE_FREEZE = (19238, '11353e71406ae2f50c1712df0f70b632366b655d0e7aeadfea94520a775ef82e')
POLICY = ROOT/'development/generated-intro-audio-tests/qualification-policy.json'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode()


def reference(path, **extra):
    path = Path(path).resolve(); raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest(), **extra}


def save(path, value):
    Path(path).write_bytes(encoded(value)); return reference(path)


@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    raw = (SUBJECTS/'SOURCE-FREEZE.json').read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == SOURCE_FREEZE
    freeze = json.loads(raw); originals = {}
    for key, base in [('files', SUBJECTS), ('external_files', ROOT)]:
        for name, row in freeze[key].items():
            path = base/name; data = path.read_bytes()
            assert (len(data), hashlib.sha256(data).hexdigest()) == (row['bytes'], row['sha256'])
            originals[path] = data
    sources = sorted((ROOT/'src/djai').glob('*.py'))
    assert len(sources) == 114
    try:
        yield
    finally:
        assert sorted((ROOT/'src/djai').glob('*.py')) == sources
        assert all(path.read_bytes() == data for path, data in originals.items())


@pytest.fixture(scope='module')
def modules(source_epoch):
    name = '_real_separation_structural_test'; assert name not in sys.modules
    package = ModuleType(name); package.__path__ = [str(SUBJECTS)]
    sys.modules[name] = package; loaded = {}
    try:
        for leaf in ('intro_contract', 'separation_adapter', 'generated_intro'):
            spec = importlib.util.spec_from_file_location(name+'.'+leaf, SUBJECTS/(leaf+'.py'))
            module = importlib.util.module_from_spec(spec); sys.modules[spec.name] = module
            spec.loader.exec_module(module); loaded[leaf] = module
        yield loaded
    finally:
        for leaf, module in loaded.items():
            assert sys.modules[name+'.'+leaf] is module
            del sys.modules[name+'.'+leaf]
        assert sys.modules[name] is package; del sys.modules[name]


@pytest.fixture
def build_case(tmp_path, monkeypatch, modules):
    """Only the parent's guarded pytest process imports or executes this body."""
    import numpy as np
    import psutil
    import soundfile as sf
    import torch
    from djai import audio, stems_worker
    from djai.automatic_analysis import LocalAdapters, analyze_automatic
    from djai.contracts import validate_report
    from djai.mix_execution import ExecutionContext
    from djai.mix_request import prepare_mix_request

    def make(*, wrong_canonical=False):
        rate, bpm, beats = 44100, 92, 48
        frames = round(beats*60/bpm*rate)
        clock = np.arange(frames, dtype=np.float64)/rate
        paths = [tmp_path/'outgoing.wav', tmp_path/'incoming.wav']
        for index, path in enumerate(paths):
            tone = (.04*np.sin(2*np.pi*(220+110*index)*clock)).astype('float32')
            sf.write(path, np.stack((tone, .8*tone), axis=1), rate, subtype='FLOAT')
        source = reference(paths[1], frames=frames, sample_rate_hz=rate, channels=2)
        request = prepare_mix_request(paths, duration_seconds=40)
        model_root = tmp_path/'controlled-model'; model_root.mkdir()
        checkpoint = model_root/'checkpoint.pt'
        checkpoint.write_bytes(b'TEST-only linear learned boundary; no installed model weights.\n')
        model = {'name': 'HDEMUCS_HIGH_MUSDB', 'sha256': reference(checkpoint)['sha256'],
                 'bytes': checkpoint.stat().st_size, 'sources': ['drums','bass','other','vocals'],
                 'sample_rate_hz': rate, 'channels': 2,
                 'test_fixture': 'Trained inference substituted; structural schema only.'}
        model_ref = save(model_root/'manifest.json', model)
        calls = []
        class LearnedBoundary:
            def __call__(self, samples):
                assert samples.ndim == 3 and samples.shape[:2] == (1, 2)
                assert torch.isfinite(samples).all()
                calls.append(samples.shape[-1])
                return torch.stack([samples*.1, samples*.2, samples*.3, samples*.4], dim=1)
        monkeypatch.setattr(stems_worker, 'load_stem_model', lambda: (LearnedBoundary(), deepcopy(model)))

        launch_root = tmp_path/'launch'; launch_root.mkdir()
        output = launch_root/'worker'; output.mkdir()
        archive = launch_root/'original-source-archive'; archive.mkdir()
        inventory = []
        for path in sorted((ROOT/'src/djai').glob('*.py')):
            frozen = archive/path.name; frozen.write_bytes(path.read_bytes())
            inventory.append({'path': str(path.resolve()), 'sha256': reference(path)['sha256'],
                              'archive_path': str(frozen.resolve())})
        controller = ROOT/'src/djai/mix_controller.py'
        implementation = {'source_inventory': inventory, 'controller_path': str(controller),
                          'controller_sha256': reference(controller)['sha256'],
                          'controller_archive': str(archive/controller.name)}
        for role, path in {'python': Path(sys.executable).resolve(),
                           'supervisor_python': Path(sys.executable).resolve(),
                           'ffmpeg': Path(audio.executable('ffmpeg')).resolve(),
                           'ffprobe': Path(audio.executable('ffprobe')).resolve()}.items():
            implementation[role+'_path'] = str(path)
            implementation[role+'_sha256'] = reference(path)['sha256']
        started = time.monotonic()-1
        launch = {'launch_schema_version': '1.0', 'paths': [str(p) for p in paths],
            'output_root': str(output), 'execution': {'policy_version': 'supervised-automatic-mix-v1',
                'started_monotonic': started, 'deadline_monotonic': started+600,
                'memory_mib': 3072, 'available_floor_mib': 256, 'worker_root': str(output),
                'supervisor_pid': os.getpid(), 'supervisor_birth': psutil.Process().create_time(),
                'implementation': implementation,
                'source_identities': [{'path': str(p), 'size': p.stat().st_size,
                                      'sha256': reference(p)['sha256']} for p in paths]}}
        launch_ref = save(launch_root/'launch.json', launch)
        context, parsed = ExecutionContext.from_launch(launch_ref['path'], launch_ref['sha256'])
        assert parsed == launch and context._launch[2] == launch
        worker_state = {}

        class Adapters(LocalAdapters):
            def discover(self, branch):
                if branch.name != 'stems': return None
                return {'selection': 'stems', 'model': deepcopy(model),
                        'local_assets': [reference(checkpoint), model_ref]}

            def execute(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
                assert branch.name == 'stems' and timeout >= 10 and memory_mib == 3072
                destination = folder/'in-process-worker'; destination.mkdir()
                job = {'source': str(path), 'source_sha256': reference(path)['sha256'],
                       'destination': str(destination), 'segment_seconds': 2., 'overlap': .25}
                job_ref = save(destination/'job.json', job)
                result = stems_worker.work(job)
                assert calls and result['model'] == model
                if wrong_canonical:
                    pcm, observed_rate = sf.read(result['canonical_path'], dtype='float32', always_2d=True)
                    pcm[0,0] += .005
                    sf.write(result['canonical_path'], pcm, observed_rate, subtype='FLOAT')
                    result['canonical_sha256'] = reference(result['canonical_path'])['sha256']
                hashes = {str(ROOT/'src/djai/stems_worker.py'): reference(ROOT/'src/djai/stems_worker.py')['sha256']}
                result['result_path'] = str(destination/'separation.json')
                result['supervision'] = {'cleanup_complete': True, 'request_sha256': job_ref['sha256'],
                    'implementation_hashes': hashes,
                    'test_boundary': 'Direct in-process worker; no observed child/process cleanup is claimed.'}
                result_ref = save(destination/'separation.json', result)
                status_ref = save(destination/'job-status.json', {'status': 'complete',
                    'cleanup_complete': True, 'source_sha256': result['source_sha256'],
                    'request_sha256': job_ref['sha256'], 'result_sha256': result_ref['sha256'],
                    'implementation_hashes': hashes, 'test_boundary': 'In-process metadata schema fixture.'})
                worker_state.update(result=result, destination=destination, status=status_ref)
                return result

        report = analyze_automatic(paths[1], output_root=output,
            budget=context.analysis_budget(), remaining_tracks=0, adapters=Adapters())
        validate_report(report)
        assert report['analysis']['sources'] == worker_state['result']
        closure = context.retain_analysis(report, source_path=paths[1], owned_root=output)
        assert closure in context._closures
        profile = {'schema':'owned-bar-phrase-control-v1','purpose':'control_fixture_only',
            'policy_id':'owned-generated-intro-control-v1', 'source_sha256':source['sha256'],
            'report_semantic_sha256':hashlib.sha256(encoded(report)).hexdigest(),
            'sample_rate_hz':rate,'source_frames':frames,'beat_unit':'quarter_note','native_bpm':bpm,
            'meter':{'numerator':4,'denominator':4},
            'source_beat_frames':[round(i*60/bpm*rate) for i in range(beats+1)],
            'bar_beat_indices':list(range(0,beats+1,4)),
            'phrase_bar_spans':[{'start_bar_index':0,'bar_count':8}],
            'intro_status':'starts_with_known_vocal',
            'coverage':[{'start_frame':0,'end_frame':frames,'status':'independently_composed'}]}
        profile_ref = save(output/'test-profile.json', profile)
        window = modules['intro_contract'].resolve_intro_window(request, report,
            source_reference=source, bar_profile_reference=profile_ref,
            qualification_policy_reference=reference(POLICY))
        assert window['status'] == 'test_only_eligible'
        target = output/'real-structural-descriptor.json'
        def bind():
            return modules['separation_adapter'].bind_real_separation(report, source_reference=source,
                automatic_closure=closure, execution_context=context, destination=target)
        def verify(descriptor):
            return modules['separation_adapter'].verify_real_separation_descriptor(descriptor,
                source_reference=source, execution_context=context)
        return SimpleNamespace(modules=modules, context=context, source=source, request=request,
            report=report, closure=closure, window=window, target=target, output=output,
            worker=worker_state, checkpoint=checkpoint, model_manifest=model_root/'manifest.json',
            bind=bind, verify=verify, calls=calls)
    return make


def test_safe_genuine_worker_closure_consumer_preserves_unknown_quality(build_case):
    import numpy as np
    import soundfile as sf
    value = build_case(); deadline = value.context.deadline
    ref = value.bind(); descriptor = json.loads(Path(ref['path']).read_bytes())
    original, stems, proofs = value.verify(descriptor)
    assert original == value.worker['result'] and len(stems) == 4 and proofs
    assert descriptor['quality_status'] == 'unknown_not_qualified'
    assert descriptor['model_discriminator'] == 'HDEMUCS_HIGH_MUSDB'
    assert 'producer' not in original and value.calls
    destination = value.output/'instrumental.wav'
    result = value.modules['generated_intro'].prepare_generated_intro(value.window,
        separation_reference=ref, destination=destination, execution_context=value.context)
    actual, rate = sf.read(destination, dtype='float32', always_2d=True)
    first,last = value.window['source_start_frame'],value.window['source_end_frame']
    expected = np.zeros((last-first,2), dtype=np.float64)
    for row in stems:
        if row['name'] != 'vocals':
            with sf.SoundFile(row['path']) as reader:
                reader.seek(first); expected += reader.read(last-first,dtype='float64',always_2d=True)
    assert rate == 44100 and np.array_equal(actual, expected.astype('float32'))
    assert np.isfinite(actual).all() and result['frames'] == last-first
    assert result['status'] == 'complete_structural_observation'
    assert result['vocal_quality_status'] == 'unknown_not_qualified'
    assert result['excluded_stems'] == ['vocals'] and result['normalization_applied'] is False
    assert value.context.deadline == deadline and value.closure in value.context._closures


def test_excluded_vocal_full_byte_mutation_rejects_consumer(build_case):
    value = build_case(); ref = value.bind()
    vocal = next(row for row in value.worker['result']['stems'] if row['name']=='vocals')
    with Path(vocal['path']).open('ab') as stream: stream.write(b'late excluded leaf')
    destination = value.output/'refused.wav'
    with pytest.raises(Exception):
        value.modules['generated_intro'].prepare_generated_intro(value.window,
            separation_reference=ref,destination=destination,execution_context=value.context)
    assert not destination.exists()


def test_canonical_full_byte_mutation_rejects_bound_descriptor(build_case):
    value = build_case(); ref = value.bind()
    with Path(value.worker['result']['canonical_path']).open('ab') as stream: stream.write(b'changed')
    with pytest.raises(Exception): value.verify(json.loads(Path(ref['path']).read_bytes()))


def test_original_worker_status_mutation_rejects_bound_descriptor(build_case):
    value = build_case(); ref = value.bind()
    with Path(value.worker['status']['path']).open('ab') as stream: stream.write(b'changed')
    with pytest.raises(Exception): value.verify(json.loads(Path(ref['path']).read_bytes()))


def test_original_model_checkpoint_mutation_rejects_bound_descriptor(build_case):
    value = build_case(); ref = value.bind()
    with value.checkpoint.open('ab') as stream: stream.write(b'changed')
    with pytest.raises(Exception): value.verify(json.loads(Path(ref['path']).read_bytes()))


def test_wrong_native_source_clock_is_not_relabelled(build_case):
    value = build_case(); value.source['frames'] -= 1
    with pytest.raises(Exception): value.bind()
    assert not value.target.exists()


def test_equal_header_different_canonical_samples_rejected_by_real_scan(build_case):
    value = build_case(wrong_canonical=True)
    with pytest.raises(ValueError, match='Canonical samples'):
        value.bind()
    assert not value.target.exists()


def test_unretained_automatic_closure_fails_before_descriptor_publication(build_case):
    value = build_case(); value.context._closures.clear()
    with pytest.raises(ValueError, match='not retained'):
        value.bind()
    assert not value.target.exists()


def test_resealed_quality_spoof_cannot_mint_vocal_qualification(build_case):
    value = build_case(); ref = value.bind(); descriptor = json.loads(Path(ref['path']).read_bytes())
    descriptor['quality_status'] = 'qualified_vocal_absence'
    descriptor['descriptor_sha256'] = hashlib.sha256(encoded(
        {k:v for k,v in descriptor.items() if k!='descriptor_sha256'})).hexdigest()
    with pytest.raises(ValueError, match='cannot mint'):
        value.verify(descriptor)


def test_final_caller_clock_mutation_retracts_owned_descriptor(build_case):
    value = build_case(); changed = []
    vocal = next(row for row in value.worker['result']['stems'] if row['name']=='vocals')
    def late_clock():
        # Only the direct terminal caller-clock observation, after the owned
        # descriptor exists; genuine guard/dependency methods stay unpatched.
        if (sys._getframe(1).f_code.co_name == 'bind_real_separation'
                and value.target.exists() and not changed):
            with Path(vocal['path']).open('ab') as stream: stream.write(b'late clock')
            changed.append(True)
        return time.monotonic()
    value.context.clock = late_clock
    with pytest.raises(Exception): value.bind()
    assert changed == [True] and not value.target.exists()
