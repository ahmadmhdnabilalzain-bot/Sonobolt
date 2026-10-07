"""Real copied job supervisor source; subprocess/decoder/scanner boundaries fake.

Existing process ownership and fatal exceptions are exercised with the actual
production lifecycle harness. Actual original/derivative WAV/JSON hashes are
real; no process, model, numerical runtime or decoder executes here.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


lifecycle = load('_direct_supervisor_production_fixture',ROOT/'tests/test_worker_lifecycle.py')
lifecycle.STAGE = Path(__file__).parent
audio = load('_direct_supervisor_full_wav_fixture',
    ROOT/'development/spleeter-runtime-candidate/test_isolated_worker.py')


@pytest.fixture
def harness(tmp_path,monkeypatch):
    h = lifecycle.Harness(tmp_path,monkeypatch)
    installation = tmp_path/'installation'; installation.mkdir()
    job,_ = audio.setup(installation)
    h.source = Path(job['source'])
    h.selection = job['selection']
    h.original_source = h.source.read_bytes()
    h.commands = []; h.environments = []; h.record = None
    monkeypatch.setattr(h.module,'probe',lambda path:{'duration_seconds':32/44100,
        'sample_rate_hz':44100,'channels':2,'frames':32})
    def launch(command,**kwargs):
        h.commands.append(list(command)); h.environments.append(kwargs['env'])
        request_path = Path(command[-1]); h.destination = request_path.parent
        request = json.loads(request_path.read_text())
        frames = 32
        canonical = h.destination/'canonical.wav'
        audio.wav(canonical,[(.25,-.125)]*frames,bits=32,floating=True)
        rows = []
        for name in audio.worker.NAMES:
            path = h.destination/(name+'.wav')
            audio.wav(path,[(.0625,-.03125)]*frames,bits=32,floating=True)
            rows.append({'name':name,'path':str(path),'sha256':audio.digest(path),'frames':frames,
                'sample_rate_hz':44100,'channels':2,'time_origin_seconds':0,
                'sample_peak':.0625,'normalization_applied':False})
        geometry = audio.worker.inspect_original_wav(h.source)
        geometry.pop('samples')
        h.record = {'status':'complete','source':str(h.source),'source_sha256':request['source_sha256'],
            'source_geometry':geometry,'canonical_frames':frames,'duration_seconds':frames/44100,
            'canonical_path':str(canonical),'canonical_sha256':audio.digest(canonical),
            'model':deepcopy(h.selection['model']),'runtime':deepcopy(h.selection['runtime']),
            'configuration':deepcopy(audio.runtime.CONFIGURATION),'outside_model_band':'unknown',
            'stems':rows,'reconstruction_relative_rms':0.,'implementation_fingerprint':'a'*64,
            'result_path':str(h.destination/'separation.json')}
        h.original_write(h.destination/'separation.json',h.record)
        h.events.append('launch')
        return h.handle
    monkeypatch.setattr(h.module.subprocess,'Popen',launch)
    def scan(path):
        # Explicit synthetic observer of known actual tiny FLOAT fixture bytes.
        values = audio.read_float(Path(path))
        return {'frames':len(values),'sample_rate_hz':44100,'channels':2,'subtype':'FLOAT',
                'finite':True,'sample_peak':max(abs(v) for row in values for v in row)}
    h.scan_audio = scan
    return h


def run(h,**options):
    controls = {'timeout_seconds':7,'memory_mib':3072,'scan_audio':h.scan_audio}
    controls.update(options)
    return h.module.run_isolated_worker(h.source,h.tmp_path/'outputs',selection=h.selection,**controls)


def assert_failed_clean(h,exception,kind):
    h.assert_fault_identity(exception,kind)
    assert not h.child.is_running()
    assert h.unrelated.kill_calls == 0
    assert h.source.read_bytes() == h.original_source
    assert not (h.destination/'separation.json').exists()


def test_direct_selected_interpreter_has_one_supervised_launch_and_bound_final_closure(harness):
    h = harness; result = run(h)
    assert len(h.commands) == 1
    command = h.commands[0]; prefix = Path(h.selection['runtime_root'])
    assert command[0] == str(prefix/h.selection['runtime']['interpreter'])
    assert '-m' not in command and '-B' in command
    assert str(prefix/h.selection['runtime']['worker']) in command
    request = Path(command[-1]); expected = hashlib.sha256(request.read_bytes()).hexdigest()
    assert command[command.index('--request-sha256')+1] == expected
    job = json.loads(request.read_text())
    assert job['selection'] == h.selection and job['configuration'] == audio.runtime.CONFIGURATION
    env = h.environments[0]
    assert env['CUDA_VISIBLE_DEVICES'] == '-1' and env['PYTHONDONTWRITEBYTECODE'] == '1'
    for name in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS',
                 'TF_NUM_INTRAOP_THREADS','TF_NUM_INTEROP_THREADS']: assert env[name] == '2'
    assert result['status'] == 'complete' and result['supervision']['cleanup_complete'] is True
    assert result['source_geometry']['expected_canonical_frames'] == 32
    closure = result['isolated_execution']
    assert closure['selection_sha256'] == hashlib.sha256(audio.runtime._json(h.selection)).hexdigest()
    dependencies = {row['path']:row['sha256'] for row in closure['dependencies']}
    for row in h.selection['local_assets']: assert dependencies[row['path']] == row['sha256']
    for row in result['stems']: assert dependencies[row['path']] == row['sha256']
    assert h.status()['cleanup_complete'] is True and not h.child.is_running()
    assert h.source.read_bytes() == h.original_source and h.unrelated.kill_calls == 0


@pytest.mark.parametrize('timeout,memory',[(601,3072),(7,3073),(True,3072),(float('nan'),3072)])
def test_isolated_policy_rejects_resource_widening_before_launch(harness,timeout,memory):
    with pytest.raises(ValueError): run(harness,timeout_seconds=timeout,memory_mib=memory)
    assert harness.commands == []


def test_stale_installed_dependency_cannot_launch(harness):
    path = Path(harness.selection['runtime_root'])/'package-code.py'
    path.write_bytes(b'changed before supervised isolated launch')
    with pytest.raises(Exception) as caught: run(harness)
    harness.assert_fault_identity(caught.value,'WorkerIntegrityError')
    assert harness.commands == []


@pytest.mark.parametrize('fault',['descendant-rss','floor','timeout','nonzero','cleanup'])
def test_same_supervisor_fatal_failures_cannot_publish_isolated_success(harness,fault):
    h = harness
    kind = 'WorkerResourceError'
    if fault == 'descendant-rss': h.on_sleep = lambda:setattr(h.child,'rss',4096*1024**2)
    elif fault == 'floor': h.available_mib = 100
    elif fault == 'timeout': h.elapsed_step = 8
    elif fault == 'nonzero': h.exit_code = 1; kind = 'WorkerFatalError'
    else: h.refuse_child_exit = True; kind = 'WorkerCleanupError'
    with pytest.raises(Exception) as caught: run(h)
    h.assert_fault_identity(caught.value,kind)
    assert not (h.destination/'separation.json').exists()
    assert h.unrelated.kill_calls == 0 and h.source.read_bytes() == h.original_source
    if fault != 'cleanup':
        assert not h.child.is_running() and h.status()['cleanup_complete'] is True
    else: assert h.status()['cleanup_complete'] is False


def test_failed_journal_does_not_bypass_isolated_owned_process_cleanup(harness):
    h = harness; h.available_mib = 100
    def rejected(path,value):
        if path.name == 'job-status.json' and value['status'] == 'failed': raise OSError('failed journal')
    h.before_write = rejected
    with pytest.raises(Exception) as caught: run(h)
    assert_failed_clean(h,caught.value,'WorkerResourceError')
    assert caught.value.cleanup_complete is True


def test_isolated_root_pid_reuse_keeps_known_child_and_never_kills_unrelated(harness):
    h = harness
    def replacement():
        foreign = lifecycle.ProcessIdentity(h,10,999.)
        foreign.child_pids = [12]
        h.registry[10] = foreign
    h.on_sleep = replacement
    result = run(h)
    assert result['supervision']['cleanup_complete'] is True
    assert not h.child.is_running()
    assert h.registry[10].kill_calls == 0 and h.unrelated.kill_calls == 0
    assert len(h.commands) == 1


@pytest.mark.parametrize('target',['source','model','runtime','implementation','request','result','stem','status'])
def test_terminal_writer_cannot_hide_changed_isolated_dependencies_or_outputs(harness,target):
    h = harness
    def mutate(path,value):
        if path.name != 'job-status.json' or value['status'] != 'complete': return
        if target == 'source': changed = h.source
        elif target == 'model': changed = Path(h.selection['model_root'])/'model.index'
        elif target == 'runtime': changed = Path(h.selection['runtime_root'])/'package-code.py'
        elif target == 'implementation': changed = h.implementation
        elif target == 'request': changed = h.destination/'job.json'
        elif target == 'result': changed = h.destination/'separation.json'
        elif target == 'stem': changed = h.destination/'vocals.wav'
        else: changed = path
        changed.write_bytes(b'late terminal publication mutation')
    h.on_write = mutate
    with pytest.raises(Exception) as caught: run(h)
    if target == 'source':
        h.assert_fault_identity(caught.value,'WorkerIntegrityError')
        assert not h.child.is_running() and h.unrelated.kill_calls == 0
        assert not (h.destination/'separation.json').exists()
        assert h.source.read_bytes() != h.original_source
    else: assert_failed_clean(h,caught.value,'WorkerIntegrityError')


def test_last_audio_observer_cannot_hide_rebased_model_receipt(harness):
    h = harness; scan = h.scan_audio; seen = []
    def mutating(path):
        seen.append(path); answer = scan(path)
        if len(seen) == 5:
            model = Path(h.selection['model_root']); changed = model/'model.index'
            changed.write_bytes(b'rebased model after output scans')
            receipt = json.loads((model/'install-manifest.json').read_text())
            receipt['files']['model.index'] = audio.runtime_tests.identity(changed)
            audio.runtime_tests.write(model/'install-manifest.json',receipt)
        return answer
    with pytest.raises(Exception) as caught: run(h,scan_audio=mutating)
    assert_failed_clean(h,caught.value,'WorkerIntegrityError')


def test_consistently_short_all_derivatives_cannot_match_original_full_source(harness):
    h = harness; launch = h.module.subprocess.Popen
    def truncated(command,**kwargs):
        process = launch(command,**kwargs)
        for name in ['canonical',*audio.worker.NAMES]:
            path = h.destination/(name+'.wav')
            values = audio.read_float(path)[:-1]
            audio.wav(path,values,bits=32,floating=True,mode='r+b')
        h.record['canonical_frames'] = 31; h.record['duration_seconds'] = 31/44100
        h.record['canonical_sha256'] = audio.digest(h.destination/'canonical.wav')
        for row in h.record['stems']:
            row['frames'] = 31; row['sha256'] = audio.digest(Path(row['path']))
        h.original_write(h.destination/'separation.json',h.record)
        return process
    h.module.subprocess.Popen = truncated
    with pytest.raises(Exception) as caught: run(h)
    assert_failed_clean(h,caught.value,'WorkerIntegrityError')
