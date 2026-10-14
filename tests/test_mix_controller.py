from contextlib import contextmanager
from copy import deepcopy
import importlib.util
import hashlib
import json
from pathlib import Path
import sys
import threading
import time
import traceback
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf


@pytest.fixture
def module(monkeypatch, tmp_path):
    path = Path(__file__).resolve().parents[1]/'src/djai/mix_controller.py'
    spec = importlib.util.spec_from_file_location('djai.mix_controller', path)
    instance = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, 'djai.mix_controller', instance)
    spec.loader.exec_module(instance)
    # Read the real source inventory once but use one real existing source in
    # individual lifecycle tests to avoid archiving the whole project 12 times.
    inventory = instance._source_inventory
    entries = inventory()
    assert entries
    monkeypatch.setattr(instance, '_source_inventory', lambda: entries[:1])
    monkeypatch.setattr(instance.psutil, 'virtual_memory', lambda: SimpleNamespace(available=4*1024**3))
    # These lifecycle tests never execute decoders. Small identity fixtures keep
    # repeated provenance checks from reading large installed runtime binaries.
    runtimes = {}
    for name in ('ffmpeg', 'ffprobe'):
        runtime = tmp_path/(name+'.exe')
        runtime.write_bytes(('owned test '+name).encode('ascii'))
        runtimes[name] = str(runtime)
    monkeypatch.setattr(instance, 'executable', lambda name: runtimes[name])
    return instance


@pytest.fixture
def sources(tmp_path):
    paths = [tmp_path/'أغنية أولى.wav', tmp_path/'second.wav']
    for path in paths:
        sf.write(path, np.zeros((88200, 2), dtype=np.float32), 44100, subtype='FLOAT')
    return paths


def request_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()


def finished_worker(module, monkeypatch, *, bad_hash=False, status='complete', bad_stdout=False,
                    request_error=None, plan_error=None):
    calls = []

    def spawn(args, **kwargs):
        calls.append((args, kwargs))
        assert args[1:3] == ['-m', 'djai.mix_job_worker']
        launch_path = Path(args[args.index('--launch')+1])
        assert module.file_hash(launch_path) == args[args.index('--sha256')+1]
        launch = json.loads(launch_path.read_text(encoding='utf-8'))
        output_root = Path(launch['output_root'])
        folder = output_root/'mix-job-fixture'
        folder.mkdir(parents=True)
        duration = float(launch['duration_seconds'])
        paths = launch['paths']
        text = launch['instructions'] or ''
        request = {'request_schema_version': '1.0', 'status': 'prepared_requires_planning',
                   'sample_rate_hz': 44100, 'target_frames': round(duration*44100),
                   'requested_duration_seconds': duration,
                   'render_duration_seconds': round(duration*44100)/44100,
                   'all_uploaded_tracks_required': True,
                   'tracks': [{'track_id': f'track-{i+1:03d}', 'upload_index': i, 'source_path': path,
                               'source_sha256': module.file_hash(Path(path)), 'source_bytes': Path(path).stat().st_size}
                              for i, path in enumerate(paths)],
                   'instructions': {'text': text, 'status': 'pending_interpretation' if text.strip() else 'none_requested'}}
        if request_error == 'instructions':
            request['instructions']['text'] = 'keep upload order'
        elif request_error == 'source':
            request['tracks'][0]['source_sha256'] = '0'*64
        elif request_error == 'target':
            request['target_frames'] += 1
        request['request_sha256'] = request_digest(request)
        request_path = folder/'request.json' if request_error != 'outside' else output_root.parent/'outside-request.json'
        request_path.write_text(json.dumps(request, ensure_ascii=False), encoding='utf-8')
        from djai.mix_instructions import parse_mix_instructions
        parsed = parse_mix_instructions(request['instructions']['text'])
        result = {'status': status, 'manifest_path': str(folder/'result.json'), 'request_path': str(request_path),
                  'instructions': parsed, 'planning': {'status': 'planned' if status == 'complete' else status,
                                                       'instructions': parsed, 'request_sha256': request['request_sha256']}}
        if status == 'complete':
            path = folder/'render'/'mix.wav'
            path.parent.mkdir()
            frames = round(duration*44100)
            sf.write(path, np.zeros((frames, 2), dtype=np.float32), 44100, subtype='FLOAT')
            result['render'] = {'path': str(path), 'output_sha256': '0'*64 if bad_hash else module.file_hash(path),
                                'frames': frames, 'sample_rate_hz': 44100}
            split, overlap = frames//2, min(4410, frames//4)
            plan = {'plan_schema_version': 'scheduled-performance-plan-v1', 'sample_rate_hz': 44100,
                    'target_frames': frames, 'request_sha256': request['request_sha256'],
                    'tracks': [{'track_id': row['track_id'], 'source_path': row['source_path'],
                                'source_sha256': row['source_sha256'], 'source_start_seconds': 0.0,
                                'tempo_multiplier': 1.0, 'start_frame': 0 if i == 0 else split,
                                'frames': split+overlap if i == 0 else frames-split}
                               for i, row in enumerate(request['tracks'])],
                    'transitions': [{'outgoing_track_id': 'track-001', 'incoming_track_id': 'track-002',
                                     'start_frame': split, 'frames': overlap, 'technique': 'bass_exchange'}]}
            result['planning']['plan'] = plan
            result['planning']['plan_sha256'] = request_digest(plan)
            result['render']['plan_sha256'] = result['planning']['plan_sha256']
            if plan_error == 'planning_request':
                result['planning']['request_sha256'] = '0'*64
            elif plan_error == 'plan_request':
                plan['request_sha256'] = '0'*64
                result['planning']['plan_sha256'] = request_digest(plan)
                result['render']['plan_sha256'] = result['planning']['plan_sha256']
            elif plan_error == 'render_plan':
                result['render']['plan_sha256'] = '0'*64
        else:
            result['error'] = {'message': 'Cannot use this recording'}
        # This fixture represents a private supervised worker. Publish valid
        # policy/copy/closure authorities rather than relying on legacy receipt
        # acceptance. Detector/model work remains outside this lifecycle seam.
        from djai.automatic_analysis import capture_dependency_closure
        result['execution'] = {'policy_version': module.EXECUTION_POLICY, 'canonical_maps': [], 'planning': None}
        result['map_paths'] = []
        result['automatic_analysis'] = []
        if status == 'complete':
            for index, source_path in enumerate(paths):
                track_id = f'track-{index+1:03d}'
                analysis_root = folder/'analysis'/track_id
                analysis_root.mkdir(parents=True)
                original_map = analysis_root/'analysis.json'
                automatic_manifest = analysis_root/'result.json'
                source_hash = module.file_hash(Path(source_path))
                report = {'source': {'sha256': source_hash, 'duration_seconds': 2.},
                    'analysis': {},
                    'processing': {'status': 'partial', 'full_music_understanding': False,
                        'automatic_policy': 'automatic-evidence-bridge-v1', 'automatic_branches': [],
                        'automatic_manifest_path': str(automatic_manifest)}}
                module.atomic_json(original_map, report)
                module.atomic_json(automatic_manifest, {'status': 'partial',
                    'policy_version': 'automatic-evidence-bridge-v1', 'full_music_understanding': False,
                    'source_path': source_path, 'source_sha256': source_hash,
                    'manifest_path': str(automatic_manifest), 'branches': [],
                    'map_path': str(original_map), 'map_sha256': module.file_hash(original_map),
                    'map_semantic_sha256': request_digest(report)})
                closure = capture_dependency_closure(report, source_path=Path(source_path), owned_root=folder)
                copied_map = folder/'maps'/(track_id+'.json')
                module.atomic_json(copied_map, report)
                result['map_paths'].append(str(copied_map))
                result['automatic_analysis'].append({'track_id': track_id, 'closure': closure})
                result['execution']['canonical_maps'].append({'track_id': track_id,
                    'path': str(copied_map), 'sha256': module.file_hash(copied_map),
                    'semantic_sha256': request_digest(report), 'automatic_map_path': str(original_map),
                    'automatic_map_sha256': module.file_hash(original_map)})
        planning_path = folder/'planning.json'
        module.atomic_json(planning_path, result['planning'])
        result['planning_path'] = str(planning_path)
        result['execution']['planning'] = {'path': str(planning_path),
            'sha256': module.file_hash(planning_path), 'semantic_sha256': request_digest(result['planning'])}
        (folder/'result.json').write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
        kwargs['stdout'].write(b'broken stdout' if bad_stdout else json.dumps(result, ensure_ascii=False).encode('utf-8'))
        kwargs['stderr'].write(b'fixture diagnostic')
        return SimpleNamespace(pid=999999999, returncode=0 if status == 'complete' else 2,
                               poll=lambda: 0 if status == 'complete' else 2,
                               wait=lambda timeout=None: 0)

    monkeypatch.setattr(module.subprocess, 'Popen', spawn)
    return calls


def test_complete_cli_job_checks_output_and_records_provenance(module, sources, tmp_path, monkeypatch):
    calls = finished_worker(module, monkeypatch)
    text = '  keep upload order  '
    controller = module.MixController(sources, duration_seconds=1.25, instructions=text, output_root=tmp_path/'out')
    controller.start()
    controller.join(10)
    result = controller.snapshot()
    assert result['status'] == 'complete'
    assert result['frames'] == 55125
    assert Path(result['output_path']).is_file()
    assert result['output_sha256'] == module.file_hash(Path(result['output_path']))
    assert len(result['source_identities']) == 2
    assert result['implementation']['source_inventory']
    assert result['implementation']['controller_sha256']
    assert Path(result['manifest_path']).is_file()
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result
    argv, kwargs = calls[0]
    assert argv[1:3] == ['-m', 'djai.mix_job_worker']
    launch = json.loads(Path(argv[argv.index('--launch')+1]).read_text(encoding='utf-8'))
    assert launch['instructions'] == text
    assert kwargs.get('shell', False) is False
    assert kwargs['env']['PYTHONUTF8'] == '1'
    assert launch['paths'] == [str(path.resolve()) for path in sources]


@pytest.mark.parametrize('request_error', ['instructions', 'source', 'target', 'outside'])
def test_wrong_child_request_cannot_publish_same_length_success(module, sources, tmp_path, monkeypatch, request_error):
    finished_worker(module, monkeypatch, request_error=request_error)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    result = controller.snapshot()
    assert result['status'] == 'failed'
    assert 'output_path' not in result
    assert result['error']['message']


def test_unicode_instruction_is_preserved_when_worker_reports_unsupported(module, sources, tmp_path, monkeypatch):
    calls = finished_worker(module, monkeypatch, status='unsupported')
    text = '  بعد الكورس الثاني\nKeep this phrase.  '
    controller = module.MixController(sources, duration_seconds=1, instructions=text, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    assert controller.snapshot()['status'] == 'unsupported'
    launch = json.loads(Path(calls[0][0][calls[0][0].index('--launch')+1]).read_text(encoding='utf-8'))
    assert launch['instructions'] == text
    request = json.loads((Path(controller.snapshot()['worker_manifest_path']).parent/'request.json').read_text(encoding='utf-8'))
    assert request['instructions']['text'] == text


@pytest.mark.parametrize('status', ['unsupported', 'infeasible', 'failed'])
def test_worker_noncomplete_is_preserved_with_logs(module, sources, tmp_path, monkeypatch, status):
    finished_worker(module, monkeypatch, status=status)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start(); controller.join(10)
    result = controller.snapshot()
    assert result['status'] == status
    assert result['returncode'] == 2
    assert Path(result['stdout_path']).is_file()
    assert Path(result['stderr_path']).read_text(encoding='utf-8') == 'fixture diagnostic'
    assert 'output_path' not in result


@pytest.mark.parametrize('bad_hash,bad_stdout', [(True, False), (False, True)])
def test_successful_exit_does_not_hide_invalid_output(module, sources, tmp_path, monkeypatch, bad_hash, bad_stdout):
    finished_worker(module, monkeypatch, bad_hash=bad_hash, bad_stdout=bad_stdout)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    result = controller.snapshot()
    assert result['status'] == 'failed'
    assert result['error']['message']
    assert 'output_path' not in result
    assert Path(result['stderr_path']).is_file()


def test_missing_source_is_durable_failure_before_subprocess(module, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(module.subprocess, 'Popen', lambda *a, **k: calls.append(a))
    controller = module.MixController([tmp_path/'missing-a.wav', tmp_path/'missing-b.wav'],
                                     duration_seconds=1, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    result = controller.snapshot()
    assert result['status'] == 'failed'
    assert Path(result['manifest_path']).is_file()
    assert calls == []


def test_cancel_before_start_retains_cancelled_record(module, sources, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(module.subprocess, 'Popen', lambda *a, **k: calls.append(a))
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.cancel()
    controller.start();controller.join(10)
    assert controller.snapshot()['status'] == 'cancelled'
    assert Path(controller.snapshot()['manifest_path']).is_file()
    assert calls == []


def monitored_worker(module, monkeypatch, *, rss=100*1024**2):
    original_process = module.psutil.Process
    state = {'returncode': None, 'kills': [], 'birth': {700001: 1.0, 700002: 2.0, 700003: 3.0},
             'alive': {700001: True, 700002: True, 700003: True}}

    class Process:
        def __init__(self, pid):
            self.pid = pid
            self.actual = original_process(pid) if pid == module.os.getpid() else None
        def create_time(self):
            if self.actual is not None: return self.actual.create_time()
            return state['birth'][self.pid]
        def children(self, recursive=True):
            return [Process(700002)] if self.pid == 700001 else []
        def is_running(self):
            return state['alive'][self.pid]
        def memory_info(self):
            return SimpleNamespace(rss=rss if self.pid == 700001 else 0)
        def kill(self):
            state['kills'].append(self.pid)
            state['alive'][self.pid] = False
            if self.pid == 700001:
                state['returncode'] = -9

    monkeypatch.setattr(module.psutil, 'Process', Process)
    monkeypatch.setattr(module.subprocess, 'Popen',
                        lambda *a, **k: SimpleNamespace(pid=700001, poll=lambda: state['returncode'],
                            wait=lambda timeout=None: state['returncode'],
                            kill=lambda: state.update(returncode=-9)))
    return state


def wait_for_sample(controller):
    deadline = time.monotonic()+5
    while time.monotonic()<deadline and controller.snapshot()['resources']['peak_process_tree_rss_mib'] == 0:
        time.sleep(.01)
    assert controller.snapshot()['resources']['peak_process_tree_rss_mib'] > 0


def test_cancel_kills_only_created_processes_and_skips_reused_pid(module, sources, tmp_path, monkeypatch):
    state = monitored_worker(module, monkeypatch)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start()
    wait_for_sample(controller)
    state['birth'][700002] = 8.0  # Old child PID now belongs to another process.
    controller.cancel();controller.join(10)
    result = controller.snapshot()
    assert result['status'] == 'cancelled'
    assert 700001 in state['kills']
    assert 700002 not in state['kills']
    assert 700003 not in state['kills']
    assert Path(result['manifest_path']).is_file()


def test_process_memory_budget_ends_failed_with_owned_cleanup(module, sources, tmp_path, monkeypatch):
    state = monitored_worker(module, monkeypatch, rss=3072*1024**2+1)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    result = controller.snapshot()
    assert result['status'] == 'failed'
    assert 'memory budget' in result['error']['message']
    assert 700001 in state['kills']
    assert 700003 not in state['kills']
    assert result['resources']['peak_process_tree_rss_mib'] > 3072


def test_system_floor_prevents_launch_without_killing_apps(module, sources, tmp_path, monkeypatch):
    monkeypatch.setattr(module.psutil, 'virtual_memory',
                        lambda: SimpleNamespace(available=256*1024**2-1))
    calls = []
    monkeypatch.setattr(module.subprocess, 'Popen', lambda *a, **k: calls.append(a))
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    assert controller.snapshot()['status'] == 'failed'
    assert 'available-memory floor' in controller.snapshot()['error']['message']
    assert calls == []


def test_deadline_is_fixed_and_checked_before_launch(module, sources, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(module.subprocess, 'Popen', lambda *a, **k: calls.append(a))
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    clock_values = iter([0.0, 0.0, 601.0])
    controller._clock = lambda: next(clock_values, 601.0)
    controller.start();controller.join(10)
    result = controller.snapshot()
    assert result['status'] == 'failed'
    assert result['limits']['timeout_seconds'] == 600
    assert 'time budget' in result['error']['message']
    assert calls == []


def test_changed_source_blocks_complete_publish(module, sources, tmp_path, monkeypatch):
    finished_worker(module, monkeypatch)
    original_spawn = module.subprocess.Popen
    def changed_source(*args, **kwargs):
        process = original_spawn(*args, **kwargs)
        sources[0].write_bytes(b'changed original')
        return process
    monkeypatch.setattr(module.subprocess, 'Popen', changed_source)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    result = controller.snapshot()
    assert result['status'] == 'failed'
    assert 'source changed' in result['error']['message']
    assert 'output_path' not in result


def test_changed_inventory_blocks_complete_without_editing_source(module, sources, tmp_path, monkeypatch):
    finished_worker(module, monkeypatch)
    original_spawn = module.subprocess.Popen
    entries = module._source_inventory()
    def changed_inventory(*args, **kwargs):
        process = original_spawn(*args, **kwargs)
        monkeypatch.setattr(module, '_source_inventory', lambda: [])
        return process
    monkeypatch.setattr(module.subprocess, 'Popen', changed_inventory)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    assert controller.snapshot()['status'] == 'failed'
    assert 'inventory changed' in controller.snapshot()['error']['message']


def test_thread_start_failure_is_durable_terminal_and_join_safe(module, sources, tmp_path, monkeypatch):
    class Thread:
        def __init__(self, **kwargs): pass
        def start(self): raise RuntimeError('No thread resources')
        def join(self, timeout): raise AssertionError('Unstarted thread must not be joined')
    monkeypatch.setattr(module.threading, 'Thread', Thread)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    with pytest.raises(RuntimeError, match='No thread resources'):
        controller.start()
    assert controller.snapshot()['status'] == 'failed'
    assert 'No thread resources' in controller.snapshot()['error']['message']
    controller.join(1)
    assert json.loads(Path(controller.snapshot()['manifest_path']).read_text(encoding='utf-8'))['status'] == 'failed'


def test_changed_controller_archive_is_not_accepted(module, sources, tmp_path, monkeypatch):
    finished_worker(module, monkeypatch)
    original = module.subprocess.Popen
    def tampered(*args, **kwargs):
        process = original(*args, **kwargs)
        folder = Path(args[0][args[0].index('--launch')+1]).parent
        (folder/'frozen-source'/'controller-implementation.py').write_bytes(b'changed archive')
        return process
    monkeypatch.setattr(module.subprocess, 'Popen', tampered)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    assert controller.snapshot()['status'] == 'failed'
    assert 'archive' in controller.snapshot()['error']['message']


def test_changed_ffprobe_identity_is_not_accepted(module, sources, tmp_path, monkeypatch):
    finished_worker(module, monkeypatch)
    original_spawn = module.subprocess.Popen
    original_hash = module.file_hash
    changed = [False]
    ffprobe = Path(module.executable('ffprobe')).resolve()
    def hash_value(path):
        return '0'*64 if changed[0] and Path(path).resolve() == ffprobe else original_hash(path)
    def spawn(*args, **kwargs):
        process = original_spawn(*args, **kwargs)
        changed[0] = True
        return process
    monkeypatch.setattr(module, 'file_hash', hash_value)
    monkeypatch.setattr(module.subprocess, 'Popen', spawn)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    assert controller.snapshot()['status'] == 'failed'
    assert 'runtime changed' in controller.snapshot()['error']['message']


@pytest.mark.parametrize('plan_error', ['planning_request', 'plan_request', 'render_plan'])
def test_request_plan_render_identity_chain_is_required(module, sources, tmp_path, monkeypatch, plan_error):
    finished_worker(module, monkeypatch, plan_error=plan_error)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start();controller.join(10)
    assert controller.snapshot()['status'] == 'failed'
    assert 'output_path' not in controller.snapshot()


@pytest.mark.parametrize('changed', ['output', 'manifest'])
def test_mutation_during_final_provenance_check_blocks_complete(module, sources, tmp_path, monkeypatch, changed):
    finished_worker(module, monkeypatch)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    original_verify = controller._verify_provenance
    calls = [0]
    def verify():
        original_verify()
        calls[0] += 1
        if calls[0] == 3:
            manifest = next(controller.worker_root.glob('mix-job-*/result.json'))
            result = json.loads(manifest.read_text(encoding='utf-8'))
            if changed == 'output':
                with Path(result['render']['path']).open('ab') as audio:
                    audio.write(b'changed after audit')
            else:
                result['changed'] = True
                manifest.write_text(json.dumps(result), encoding='utf-8')
    monkeypatch.setattr(controller, '_verify_provenance', verify)
    controller.start();controller.join(10)
    assert controller.snapshot()['status'] == 'failed'
    assert 'output_path' not in controller.snapshot()


def test_cancel_is_nonterminal_until_owned_cleanup_finishes(module, sources, tmp_path, monkeypatch):
    monitored_worker(module, monkeypatch)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    entered, release = threading.Event(), threading.Event()
    original = controller._stop_owned
    def cleanup():
        entered.set()
        if not release.wait(5):
            raise RuntimeError('Test cleanup was not released')
        original()
    monkeypatch.setattr(controller, '_stop_owned', cleanup)
    controller.start()
    try:
        wait_for_sample(controller)
        controller.cancel()
        assert entered.wait(2)
        assert controller.snapshot()['status'] not in module.TERMINAL
        assert controller.snapshot()['stage'] == 'stopping'
    finally:
        release.set()
        controller.join(10)
    assert controller.snapshot()['status'] == 'cancelled'


def successful_root_with_child(module, monkeypatch, *, block_cleanup=False, child_survives=False):
    finished_worker(module, monkeypatch)
    original_spawn = module.subprocess.Popen
    original_process = module.psutil.Process
    state = {'root_done': threading.Event(), 'kill_entered': threading.Event(),
             'release_kill': threading.Event(), 'child_alive': True, 'child_birth': 2.,
             'child_rss': 20*1024**2, 'kills': [], 'child_survives': child_survives}
    class Process:
        def __init__(self, pid):
            self.pid = pid
            self.actual = original_process(pid) if pid == module.os.getpid() else None
        def create_time(self):
            if self.actual is not None: return self.actual.create_time()
            if self.pid == 700001 and state['root_done'].is_set():
                raise module.psutil.NoSuchProcess(self.pid)
            return 1. if self.pid == 700001 else state['child_birth']
        def children(self, recursive=True): return [Process(700002)]
        def is_running(self):
            return not state['root_done'].is_set() if self.pid == 700001 else state['child_alive']
        def memory_info(self):
            return SimpleNamespace(rss=10*1024**2 if self.pid == 700001 else state['child_rss'])
        def kill(self):
            state['kills'].append(self.pid)
            if self.pid == 700001: state['root_done'].set()
            else:
                state['kill_entered'].set()
                if block_cleanup and not state['release_kill'].wait(5):
                    raise RuntimeError('Test child cleanup was not released')
                if not state['child_survives']: state['child_alive'] = False
    def spawn(*args, **kwargs):
        original_spawn(*args, **kwargs)
        return SimpleNamespace(pid=700001, poll=lambda: 0 if state['root_done'].is_set() else None,
                               wait=lambda timeout=None: 0,
                               kill=lambda: state['root_done'].set())
    monkeypatch.setattr(module.psutil, 'Process', Process)
    monkeypatch.setattr(module.subprocess, 'Popen', spawn)
    return state


def test_success_waits_for_observed_descendant_cleanup_before_complete(module, sources, tmp_path, monkeypatch):
    state = successful_root_with_child(module, monkeypatch, block_cleanup=True)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start()
    try:
        wait_for_sample(controller)
        state['root_done'].set()
        assert state['kill_entered'].wait(2)
        assert controller.snapshot()['status'] not in module.TERMINAL
        assert controller.snapshot()['stage'] == 'stopping'
        assert 'output_path' not in controller.snapshot()
    finally:
        state['release_kill'].set()
        controller.join(10)
    assert controller.snapshot()['status'] == 'complete'
    assert not state['child_alive']
    assert state['kills'] == [700002]


def test_successful_root_with_surviving_child_fails_durably(module, sources, tmp_path, monkeypatch):
    state = successful_root_with_child(module, monkeypatch, child_survives=True)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    cleanup_times = iter([0., 0., 6.])
    controller._cleanup_clock = lambda: next(cleanup_times, 6.)
    controller.start()
    try:
        wait_for_sample(controller)
    finally:
        state['root_done'].set()
        controller.join(10)
    result = controller.snapshot()
    assert result['status'] == 'failed'
    assert result['cleanup_complete'] is False
    assert 'cleanup_error' in result
    assert 'output_path' not in result
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8'))['status'] == 'failed'
    state['child_alive'] = False
    assert controller.refresh_cleanup()
    assert controller.snapshot()['cleanup_complete'] is True
    assert controller.snapshot()['status'] == 'failed'


def test_owned_child_memory_remains_monitored_after_successful_root_exit(module, sources, tmp_path, monkeypatch):
    state = successful_root_with_child(module, monkeypatch)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller._process = SimpleNamespace(pid=700001, poll=lambda: 0)
    controller._root_birth = 1.
    controller._owned = {700001: 1., 700002: 2.}
    state['root_done'].set()
    state['child_rss'] = 3072*1024**2+1
    with pytest.raises(ValueError, match='memory budget'):
        controller._sample()


def test_success_ignores_reused_child_pid_without_kill_or_wait(module, sources, tmp_path, monkeypatch):
    state = successful_root_with_child(module, monkeypatch)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    controller.start()
    try:
        wait_for_sample(controller)
        state['child_birth'] = 8.
    finally:
        state['root_done'].set()
        controller.join(10)
    assert controller.snapshot()['status'] == 'complete'
    assert 700002 not in state['kills']
    assert state['child_alive']  # Reused PID belongs to unrelated work.


def test_failed_cleanup_can_retry_only_owned_processes_and_keeps_failed_outcome(module, sources, tmp_path, monkeypatch):
    state = successful_root_with_child(module, monkeypatch, child_survives=True)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    cleanup_times = iter([0., 0., 6.])
    controller._cleanup_clock = lambda: next(cleanup_times, 6.)
    controller.start()
    try:
        wait_for_sample(controller)
    finally:
        state['root_done'].set()
        controller.join(10)
    assert controller.snapshot()['cleanup_complete'] is False
    state['child_survives'] = False
    controller.cancel()
    controller.join(10)
    assert controller.snapshot()['cleanup_complete'] is True
    assert controller.snapshot()['status'] == 'failed'
    assert 'output_path' not in controller.snapshot()
    assert set(state['kills']) == {700002}


def test_manifest_write_failure_after_launch_cannot_skip_owned_cleanup(module, sources, tmp_path, monkeypatch):
    state = monitored_worker(module, monkeypatch)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    original = module.atomic_json
    def cannot_write(path, value):
        if controller._process is not None:
            raise PermissionError('Supervisor manifest is unwritable')
        return original(path, value)
    monkeypatch.setattr(module, 'atomic_json', cannot_write)
    controller.start();controller.join(10)
    result = controller.snapshot()
    assert result['status'] == 'failed'
    assert result['cleanup_complete'] is True
    assert 'persistence_error' in result
    assert set(state['kills']) == {700001, 700002}
    assert 'output_path' not in result


def test_cleanup_retry_runs_even_when_manifest_remains_unwritable(module, sources, tmp_path, monkeypatch):
    state = successful_root_with_child(module, monkeypatch, child_survives=True)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    cleanup_times = iter([0., 0., 6.])
    controller._cleanup_clock = lambda: next(cleanup_times, 6.)
    controller.start()
    try:
        wait_for_sample(controller)
    finally:
        state['root_done'].set()
        controller.join(10)
    state['child_survives'] = False
    def cannot_write(*args): raise PermissionError('Supervisor manifest is unwritable')
    monkeypatch.setattr(module, 'atomic_json', cannot_write)
    controller.cancel();controller.join(10)
    assert not state['child_alive']
    assert controller.snapshot()['cleanup_complete'] is True
    assert controller.snapshot()['status'] == 'failed'
    assert 'persistence_error' in controller.snapshot()


def test_root_replaced_during_child_enumeration_cannot_adopt_or_kill_unrelated_child(module, sources, tmp_path, monkeypatch):
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    state = {'birth': {700001: 1., 700002: 2., 700003: 3.},
             'alive': {700001: False, 700002: True, 700003: True}, 'kills': [], 'enumerations': 0}

    class Process:
        def __init__(self, pid): self.pid = pid
        def create_time(self): return state['birth'][self.pid]
        def is_running(self): return state['alive'][self.pid]
        def children(self, recursive=True):
            assert self.pid == 700001 and recursive
            state['enumerations'] += 1
            if state['enumerations'] == 1:
                return [Process(700002)]
            state['birth'][700001] = 99.
            return [Process(700003)]
        def kill(self):
            state['kills'].append(self.pid)
            state['alive'][self.pid] = False

    monkeypatch.setattr(module.psutil, 'Process', Process)
    controller._process = SimpleNamespace(pid=700001, poll=lambda: 0, wait=lambda timeout=None: 0)
    controller._root_birth = 1.
    controller._owned = {700001: 1.}
    # First observation establishes the genuine child's identity. The next
    # enumeration races root replacement and returns the replacement's child.
    state['alive'][700001] = True
    controller._discover_owned()
    controller._discover_owned()
    controller._stop_owned()
    assert state['kills'] == [700002], 'Cleanup must retain genuine ownership and exclude replacement children.'
    assert controller._owned.get(700002) == 2.
    assert 700003 not in controller._owned
    assert state['alive'][700003]


@pytest.mark.parametrize('changed', ['source', 'request', 'core_result', 'output', 'controller_status'])
def test_terminal_controller_write_observer_mutation_retracts_success(module, sources, tmp_path, monkeypatch, changed):
    finished_worker(module, monkeypatch)
    controller = module.MixController(sources, duration_seconds=1, output_root=tmp_path/'out')
    original_write = module.atomic_json
    mutated = []

    def write_then_mutate(path, value):
        original_write(path, value)
        if Path(path) != Path(controller.snapshot()['manifest_path']) or value.get('status') != 'complete' or mutated:
            return
        mutated.append(changed)
        core_path = next(controller.worker_root.glob('mix-job-*/result.json'))
        core = json.loads(core_path.read_text(encoding='utf-8'))
        if changed in {'source', 'output'}:
            target = sources[0] if changed == 'source' else Path(core['render']['path'])
            with target.open('ab') as stream:
                stream.write(b'late terminal observer mutation')
        else:
            target = (Path(core['request_path']) if changed == 'request' else
                      core_path if changed == 'core_result' else Path(path))
            payload = json.loads(target.read_text(encoding='utf-8'))
            if changed == 'controller_status':
                payload['status'] = 'forged_terminal_status'
            else:
                payload['late_observer_control'] = changed
            target.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')

    monkeypatch.setattr(module, 'atomic_json', write_then_mutate)
    controller.start()
    controller.join(10)
    assert not controller._thread.is_alive()
    assert mutated == [changed], 'The observer must run after the actual durable terminal write.'
    result = controller.snapshot()
    assert result['status'] == 'failed', 'Late authority changes cannot leave a successful controller snapshot.'
    assert 'output_path' not in result and 'output_sha256' not in result
    assert result['cleanup_complete'] is True
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result


@contextmanager
def context_core_worker(module, sources, tmp_path, monkeypatch):
    """Publish through the actual context core, then substitute process launch.

    This retains genuine canonical maps, automatic closures and persisted
    planning. No hand-invented marker can make the parent success test pass.
    Header reads finish before substituting Popen, so its fake only represents
    the controller's private worker launch, not an audio probe subprocess.
    """
    from test_mix_automatic_job import automatic_boundary, execution_context
    core, calls, automatic_calls, publications, now = automatic_boundary(monkeypatch)
    controller = module.MixController(sources, duration_seconds=1.5, output_root=tmp_path/'out')
    value = core.create_mix(sources, duration_seconds=1.5, output_root=controller.worker_root,
                            execution_context=execution_context(now))
    assert value['status'] == 'complete', value.get('error')
    assert len(automatic_calls) == 2 and len(value['automatic_analysis']) == 2
    assert all(Path(path).is_file() for path in value['map_paths'])
    assert json.loads(Path(value['planning_path']).read_text(encoding='utf-8')) == value['planning']
    launches = []
    def spawn(args, **kwargs):
        launches.append(args)
        assert args[1:3] == ['-m', 'djai.mix_job_worker']
        assert module.file_hash(Path(args[args.index('--launch')+1])) == args[args.index('--sha256')+1]
        kwargs['stdout'].write(json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8'))
        return SimpleNamespace(pid=999999999, poll=lambda: 0, wait=lambda timeout=None: 0)
    monkeypatch.setattr(module.subprocess, 'Popen', spawn)
    failed = False
    try:
        yield controller, value, launches
    except BaseException:
        failed = True
        # Observe the failure before cancellation or monkeypatch restoration.
        # The lock acquisition must not become another unbounded wait.
        try:
            thread = controller._thread
            frame = sys._current_frames().get(thread.ident) if thread is not None else None
            observed = {'thread_alive': bool(thread is not None and thread.is_alive()),
                        'thread_ident': thread.ident if thread is not None else None}
            if controller._lock.acquire(blocking=False):
                try:
                    observed['snapshot'] = deepcopy(controller._state)
                finally:
                    controller._lock.release()
            else:
                observed['snapshot_unavailable'] = 'controller lock held'
            print('Actual context controller failure: '+json.dumps(observed, ensure_ascii=False), file=sys.stderr)
            if frame is not None:
                traceback.print_stack(frame, file=sys.stderr)
        except BaseException as observer_error:
            try:
                print('Failure observer error: '+repr(observer_error), file=sys.stderr)
            except BaseException:
                pass
        raise
    finally:
        try:
            thread = controller._thread
            if thread is not None and thread.is_alive():
                # cancel() also acquires the controller lock. Set its existing
                # event directly so teardown cannot block on that lock.
                controller._cancel.set()
                controller.join(5)
                if controller._thread.is_alive():
                    print('Controller survived bounded fixture cleanup; no thread termination claimed.', file=sys.stderr)
                    if not failed:
                        raise AssertionError('Controller survived bounded fixture cleanup')
        except BaseException as cleanup_error:
            if not failed:
                raise
            try:
                print('Secondary cleanup error: '+repr(cleanup_error), file=sys.stderr)
            except BaseException:
                pass


def test_actual_context_core_parent_retains_bound_maps_and_planning(module, sources, tmp_path, monkeypatch):
    with context_core_worker(module, sources, tmp_path, monkeypatch) as (controller, value, launches):
        controller.start(); controller.join(10)
        assert not controller._thread.is_alive() and len(launches) == 1
        assert controller.snapshot()['status'] == 'complete', controller.snapshot().get('error')
        assert controller.public_result() == value


@pytest.mark.parametrize('changed', ['copied_map', 'saved_planning'])
@pytest.mark.parametrize('when', ['before_parent_acceptance', 'terminal_write'])
def test_actual_context_parent_binds_canonical_copies_through_terminal_publication(
        module, sources, tmp_path, monkeypatch, changed, when):
    with context_core_worker(module, sources, tmp_path, monkeypatch) as (controller, core, launches):
        mutated = []
        def damage():
            target = Path(core['map_paths'][0] if changed == 'copied_map' else core['planning_path'])
            payload = json.loads(target.read_text(encoding='utf-8'))
            payload['late_parent_mutation'] = changed
            target.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
            mutated.append(changed)
        if when == 'before_parent_acceptance':
            damage()
        else:
            original_write = module.atomic_json
            def write_then_damage(path, value):
                original_write(path, value)
                if (Path(path) == Path(controller.snapshot()['manifest_path'])
                        and value.get('status') == 'complete' and not mutated):
                    damage()
            monkeypatch.setattr(module, 'atomic_json', write_then_damage)
        controller.start(); controller.join(10)
        assert not controller._thread.is_alive() and len(launches) == 1
        assert mutated == [changed], 'Damage must run at the specified real parent publication seam.'
        result = controller.snapshot()
        assert result['status'] == 'failed', 'Canonical map/planning changes must retract parent success.'
        assert result['cleanup_complete'] is True
        assert 'output_path' not in result and 'output_sha256' not in result
        assert controller.public_result()['status'] == 'failed'
        assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == controller.snapshot()
