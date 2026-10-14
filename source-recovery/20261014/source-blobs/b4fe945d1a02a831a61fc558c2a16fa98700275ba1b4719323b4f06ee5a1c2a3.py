"""Real caller, jobs supervisor, child worker and full decoder; generated tones.

Run under the existing 600-second/3072-MiB guarded check. This tests observed
PID/birth cleanup, not Windows kernel containment or unseen descendants. It
does not establish a native inverse clock, musical phase or DJ quality.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import time

import pytest


DECLARED_GUARDS = {
    '/workspaces/djai-engine/scripts/run_guarded_check.py':
        (5768, '065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e'),
    '/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py':
        (5784, '3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd'),
}


@pytest.fixture(scope='module')
def supervised_scope():
    import psutil
    import djai.jobs as jobs
    from djai.prepared_set import authority as a, decoded_source
    import djai.pcm_normalize_worker as worker
    from djai.mix_execution import ExecutionContext
    from djai.jobs import WorkerCleanupError
    started = time.monotonic()
    deadline = started + 600.
    parent = psutil.Process(os.getpid()).parent()
    assert parent is not None
    guarded = []
    for argument in parent.cmdline():
        candidate = Path(argument)
        if not candidate.is_absolute():
            candidate = Path(parent.cwd()) / candidate
        if str(candidate) in DECLARED_GUARDS:
            guarded.append(candidate)
    assert len(guarded) == 1, 'The actual parent must be one exact declared ROOT guard.'
    guard_path = guarded[0]
    guard_original = a.reference(guard_path)
    expected_guard_bytes, expected_guard_sha256 = DECLARED_GUARDS[str(guard_path)]
    assert (guard_original['bytes'], guard_original['sha256']) == (expected_guard_bytes, expected_guard_sha256)
    parent_identity = (parent.pid, parent.create_time())
    held = [guard_original]
    implementations = [a.reference(Path(module.__file__).absolute())
                       for module in (jobs, decoded_source, worker)]
    held.extend(implementations)
    bindings = (jobs.run_worker, decoded_source.normalize_render_source, worker.work)
    guard_calls = []
    def actual_parent_guard():
        try:
            original = psutil.Process(parent_identity[0])
            if original.create_time() != parent_identity[1] or not original.is_running():
                raise WorkerCleanupError('Original enclosing verification guard exited or changed.')
        except psutil.NoSuchProcess as error:
            raise WorkerCleanupError('Original enclosing verification guard exited.') from error
        assert bindings == (jobs.run_worker, decoded_source.normalize_render_source, worker.work)
        for name in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
            assert os.environ.get(name) == '2'
        a.verify(held)
        guard_calls.append(time.monotonic())
    context = ExecutionContext(started_monotonic=started, deadline_monotonic=deadline,
        supervisor_guard=actual_parent_guard)
    assert context.clock is time.monotonic
    state = {'context': context, 'started': started, 'deadline': deadline,
             'held': held, 'bindings': bindings, 'implementations': implementations,
             'parent_identity': parent_identity, 'guard_reference': guard_original,
             'guard_calls': guard_calls, 'completed': []}
    context.guard()
    yield state
    context.guard()
    context.verify_dependencies()
    assert context.started == started and context.deadline == deadline
    assert bindings == (jobs.run_worker, decoded_source.normalize_render_source, worker.work)
    a.verify(held)


@pytest.mark.parametrize('format,rate,channels', (
    ('mp3', 44100, 2), ('flac', 48000, 2), ('wav', 48000, 1),
), ids=('mp3_stereo_44100', 'flac_stereo_48000', 'wav_mono_48000'))
def test_full_source_normalizer_uses_real_supervised_child_and_retains_original_grant(tmp_path, supervised_scope, format, rate, channels):
    import numpy as np
    import soundfile as sf
    import psutil
    import djai.jobs as jobs
    import djai.pcm_normalize_worker as worker
    from djai.audio import executable, _hidden
    from djai.prepared_set import authority as a, decoded_source
    state = supervised_scope
    context = state['context']
    context.guard()
    seconds = np.arange(2 * rate) / rate
    left = .2 * np.sin(2 * np.pi * 440 * seconds)
    signal = np.column_stack((left, .15 * np.sin(2 * np.pi * 660 * seconds))) if channels == 2 else left
    base = tmp_path / 'constructed-source.wav'
    sf.write(base, signal, rate, subtype='FLOAT')
    state['held'].append(a.reference(base))
    if format == 'wav':
        source = base
    elif format == 'flac':
        source = tmp_path / 'constructed-source.flac'
        sf.write(source, signal, rate, subtype='PCM_24')
    else:
        source = tmp_path / 'constructed-source.mp3'
        subprocess.run([executable('ffmpeg'), '-nostdin', '-v', 'error', '-xerror', '-n',
            '-threads', '2', '-filter_threads', '2', '-i', str(base), '-threads', '2',
            '-c:a', 'libmp3lame', '-b:a', '192k', str(source)],
            check=True, timeout=15, **_hidden())
    original = a.reference(source)
    if format != 'wav':
        state['held'].append(original)
    context.guard()
    before = time.monotonic()
    normalized = decoded_source.normalize_render_source(original, tmp_path / 'normalized', context)
    after = time.monotonic()
    assert state['bindings'] == (jobs.run_worker, decoded_source.normalize_render_source, worker.work)
    result_reference = normalized['normalization_result_reference']
    result, result_owner = a.read(result_reference)
    destination = Path(result['result_path']).parent
    request, request_owner = a.read(a.reference(destination / 'job.json'))
    status, status_owner = a.read(a.reference(destination / 'job-status.json'))
    state['held'].extend(deepcopy_rows(normalized['retained_dependencies']))
    state['held'].append(request_owner)
    output, output_rate = sf.read(normalized['canonical_source_reference']['path'],
                                 dtype='float64', always_2d=True)
    frequencies = np.fft.rfftfreq(output.shape[0], 1 / 44100)
    measured_tones = [float(frequencies[np.argmax(abs(np.fft.rfft(output[:, index])))]) for index in (0, 1)]
    observed = status['observed_process_identities']
    live_originals = []
    for identity in observed:
        try:
            process = psutil.Process(identity['pid'])
            if process.create_time() == identity['creation_time'] and process.is_running():
                live_originals.append(identity)
        except psutil.NoSuchProcess:
            pass
    raw = {key: value for key, value in result.items()
           if key not in ('result_path', 'resources', 'supervision')}
    raw_hash = hashlib.sha256(json.dumps(raw, ensure_ascii=False, separators=(',', ':'),
                                       allow_nan=False).encode('utf-8')).hexdigest()
    observation = {'schema': 'supervised-normalizer-parent-control-observation-v1',
        'scope': 'Constructed tone through real caller/jobs/child/decoder; no model or musical clock acceptance.',
        'declared_format': format, 'source_rate_hz': rate, 'source_channels': channels,
        'original_context_started': state['started'], 'original_context_deadline': state['deadline'],
        'caller_before_monotonic': before, 'caller_after_monotonic': after,
        'guard_process_identity': {'pid': state['parent_identity'][0], 'creation_time': state['parent_identity'][1]},
        'guard_source_reference': state['guard_reference'], 'implementation_references': state['implementations'],
        'encoded_source_reference': original, 'normalization_result_reference': result_owner,
        'job_request_reference': request_owner, 'job_status_reference': status_owner,
        'normalization_result': result, 'job_request': request, 'job_status': status,
        'canonical': normalized['canonical_source_reference'], 'decoded_pcm_shape': list(output.shape),
        'decoded_sample_rate_hz': output_rate, 'decoded_pcm_finite': bool(np.isfinite(output).all()),
        'dominant_tones_hz': measured_tones, 'raw_result_reconstructed_sha256': raw_hash,
        'observed_process_identities': observed, 'live_original_observed_identities': live_originals,
        'actual_models': 0, 'renders': 0, 'native_frame_mapping_qualified': False,
        'musical_phase_qualified': False, 'production_activation': False,
        'limitations': ['Cleanup covers remembered PID/birth identities, not unseen descendants or Windows kernel containment.',
                       'Tone and frame-count checks do not establish resampling inverse coordinates or DJ quality.']}
    a.publish(tmp_path / 'PARENT-NORMALIZER-OBSERVATION.json', observation)
    assert normalized['encoded_source_reference'] == original
    assert output_rate == 44100 and output.shape == (88200, 2) and np.isfinite(output).all()
    for measured, expected in zip(measured_tones, (440, 660) if channels == 2 else (440, 440)):
        assert abs(measured - expected) <= .5
    if channels == 1:
        assert np.array_equal(output[:, 0], output[:, 1])
    assert context.started == state['started'] and context.deadline == state['deadline']
    assert context.deadline == context.started + 600. and context.memory_mib == 3072
    assert context.available_floor_mib == 256 and context.clock is time.monotonic
    assert request['deadline_monotonic'] == result['configuration']['deadline_monotonic'] == context.deadline - 90.
    assert request['cpu_threads'] == result['configuration']['cpu_threads'] == 2
    assert before < after < request['deadline_monotonic']
    assert request['source'] == original['path'] and request['source_sha256'] == original['sha256']
    assert request['destination'] == str(destination)
    assert result['status'] == status['status'] == 'complete'
    assert result['supervision']['cleanup_complete'] is True and status['cleanup_complete'] is True
    assert status['cleanup_state'] == 'verified_observed_identities'
    assert status['containment_mode'] == result['supervision']['containment_mode'] == 'observed_pid_birth'
    assert status['unobserved_descendants_excluded'] is True
    assert status['request_sha256'] == result['supervision']['request_sha256'] == request_owner['sha256']
    assert status['result_sha256'] == result_owner['sha256']
    assert raw_hash == status['worker_result_sha256_before_supervisor_fields']
    assert raw_hash == result['supervision']['worker_result_sha256_before_supervisor_fields']
    assert observed and len({identity['pid'] for identity in observed}) == len(observed)
    assert all(type(identity['pid']) is int and identity['pid'] > 0
               and type(identity['creation_time']) in (int, float) and math.isfinite(identity['creation_time'])
               for identity in observed)
    assert live_originals == []
    assert status['limits']['memory_mib'] == 3072 and status['limits']['available_memory_floor_mib'] == 256
    assert 1 <= status['limits']['timeout_seconds'] <= 600.
    assert status['limits']['timeout_seconds'] <= context.deadline - before - 90.
    assert 0 <= result['resources']['peak_process_tree_rss_mib'] <= 3072.
    assert result['resources'] == status['resources'] and result['resources']['elapsed_seconds'] > 0
    assert status['implementation_hashes'] == result['supervision']['implementation_hashes']
    for implementation in state['implementations']:
        assert status['implementation_hashes'][implementation['path']] == implementation['sha256']
    assert result['configuration']['full_source'] is True
    assert result['configuration']['duration_truncation'] is False and result['configuration']['padding_or_trim'] is False
    assert '-t' not in result['command']
    assert all(result['command'][index + 1] == '2' for index, item in enumerate(result['command'])
               if item in ('-threads', '-filter_threads'))
    assert result['coordinate_scope']['native_frame_mapping'] == 'not_measured'
    assert result['coordinate_scope']['musical_phase_qualified'] is False
    context.guard()
    context.verify_dependencies()
    a.verify(normalized['retained_dependencies'])
    assert a.reference(source) == original
    state['completed'].append(format)


def deepcopy_rows(rows):
    # JSON round trip retains every owner value; authority.verify accepts the
    # unchanged wire representation and never adopts a new current owner.
    return json.loads(json.dumps(rows, allow_nan=False))
