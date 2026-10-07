"""Deterministic production worker regressions. No subprocess or decoder executes.

Run only when the parent grants a guarded slot. Each test loads a private copy
of production jobs.py; mutation tests cannot change production.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import uuid

import psutil
import pytest


STAGE = Path(__file__).resolve().parents[1]/'src/djai'
ROOT = STAGE.parents[1]


def forbidden_decoder_lookup(name):
    raise AssertionError('Unexpected decoder/fingerprint executable lookup in the synthetic lifecycle gate: '+str(name))


class ProcessIdentity:
    def __init__(self, harness, pid, birth, rss=1024**2):
        self.harness = harness
        self.pid = pid
        self.birth = birth
        self.rss = rss
        self.alive = True
        self.child_pids = []
        self.kill_calls = 0

    def create_time(self):
        if not self.is_running():
            raise psutil.NoSuchProcess(self.pid)
        return self.birth

    def is_running(self):
        return self.alive and self.harness.registry.get(self.pid) is self

    def children(self, recursive=False):
        if not self.is_running():
            raise psutil.NoSuchProcess(self.pid)
        return [self.harness.registry[pid] for pid in self.child_pids
                if self.harness.registry[pid].is_running()]

    def memory_info(self):
        if not self.is_running():
            raise psutil.NoSuchProcess(self.pid)
        return SimpleNamespace(rss=self.rss)

    def kill(self):
        if not self.is_running():
            raise psutil.NoSuchProcess(self.pid)
        self.kill_calls += 1
        if not self.harness.refuse_child_exit or self.pid != 11:
            self.alive = False

    def wait(self, timeout=None):
        if self.is_running():
            raise psutil.TimeoutExpired(timeout or 0, pid=self.pid)
        return 0


class WorkerHandle:
    pid = 10

    def __init__(self, harness):
        self.harness = harness
        self.returncode = None
        self.kill_calls = 0

    def poll(self):
        if not self.harness.root.alive:
            self.returncode = self.harness.exit_code
        return self.returncode

    def kill(self):
        # Targets the original launched handle, never the registry's reused PID.
        self.kill_calls += 1
        self.harness.root.alive = False
        self.returncode = -9

    def wait(self, timeout=None):
        if self.poll() is None:
            raise self.harness.module.subprocess.TimeoutExpired('fake worker', timeout)
        return self.returncode


class Harness:
    def __init__(self, tmp_path, monkeypatch):
        self.tmp_path = tmp_path
        self.source = tmp_path/'source.wav'
        self.source.write_bytes(b'private synthetic source identity; probe is substituted')
        implementation = tmp_path/'private-implementation'/'jobs.py'
        implementation.parent.mkdir()
        implementation.write_bytes((STAGE/'jobs.py').read_bytes())
        # Replace only the explicit audio/decoder import boundary before either
        # cache.py or jobs.py loads. This gate exercises lifecycle, not audio.
        audio = ModuleType('djai.audio')
        audio.ROOT = ROOT
        audio.probe = lambda path: {'duration_seconds': 1.}
        audio._hidden = lambda: {}
        audio.executable = forbidden_decoder_lookup
        monkeypatch.setitem(sys.modules, 'djai.audio', audio)
        # Load the actual cache source unchanged, temporarily under its normal
        # import name. Restore a pre-existing cache module after each test so
        # the synthetic executable binding cannot leak into subsequent gates.
        cache_spec = importlib.util.spec_from_file_location('djai.cache', ROOT/'src/djai/cache.py')
        cache = importlib.util.module_from_spec(cache_spec)
        monkeypatch.setitem(sys.modules, 'djai.cache', cache)
        cache_spec.loader.exec_module(cache)
        name = 'djai.jobs_lifecycle_trial_'+uuid.uuid4().hex
        spec = importlib.util.spec_from_file_location(name, implementation)
        self.module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, self.module)
        spec.loader.exec_module(self.module)
        self.implementation = implementation
        self.clock = 0.
        self.elapsed_step = .2
        self.available_mib = 2048
        self.root_exit_on_sleep = True
        self.exit_code = 0
        self.refuse_child_exit = False
        self.on_sleep = None
        self.before_write = None
        self.on_write = None
        self.destination = None
        self.events = []
        self.registry = {}
        self.root = ProcessIdentity(self, 10, 100.)
        self.child = ProcessIdentity(self, 11, 101.)
        self.unrelated = ProcessIdentity(self, 12, 500.)
        self.registry.update({p.pid: p for p in (self.root, self.child, self.unrelated)})
        self.root.child_pids = [11]
        self.handle = WorkerHandle(self)
        monkeypatch.setattr(self.module.subprocess, 'Popen', self.launch)
        monkeypatch.setattr(self.module.psutil, 'Process', self.process)
        monkeypatch.setattr(self.module.psutil, 'virtual_memory',
                            lambda: SimpleNamespace(available=self.available_mib*1024**2))
        monkeypatch.setattr(self.module.time, 'monotonic', lambda: self.clock)
        monkeypatch.setattr(self.module.time, 'sleep', self.sleep)
        self.original_write = self.module.atomic_json
        monkeypatch.setattr(self.module, 'atomic_json', self.write)

    def process(self, pid):
        process = self.registry.get(pid)
        if process is None or not process.is_running():
            raise psutil.NoSuchProcess(pid)
        return process

    def launch(self, command, **kwargs):
        self.destination = Path(command[-1]).parent
        job = json.loads(Path(command[-1]).read_text(encoding='utf-8'))
        self.original_write(self.destination/'voice-activity.json',
                            {'status': 'complete', 'source_sha256': job['source_sha256'], 'sentinel': 7})
        self.events.append('launch')
        return self.handle

    def sleep(self, seconds):
        self.clock += max(seconds, self.elapsed_step)
        if self.on_sleep is not None:
            callback, self.on_sleep = self.on_sleep, None
            callback()
        if self.root_exit_on_sleep:
            self.root.alive = False

    def write(self, path, value):
        path = Path(path)
        self.events.append(('journal', path.name, value.get('status')))
        if self.before_write is not None:
            self.before_write(path, deepcopy(value))
        self.original_write(path, value)
        if self.on_write is not None:
            self.on_write(path, deepcopy(value))

    def run(self, **options):
        return self.module.run_worker(self.source, self.tmp_path/'outputs',
                    module='djai.veracity_activity_worker', result_name='voice-activity.json',
                    parameters={}, timeout_seconds=3, memory_mib=512, **options)

    def status(self):
        return json.loads((self.destination/'job-status.json').read_text(encoding='utf-8'))

    def assert_fault_identity(self, error, subclass):
        fatal = getattr(self.module, 'WorkerFatalError', None)
        expected = getattr(self.module, subclass, None)
        assert isinstance(fatal, type), 'The shared fatal supervisor exception contract is missing.'
        assert isinstance(expected, type) and issubclass(expected, fatal)
        assert isinstance(error, expected), (type(error), expected)


@pytest.fixture
def harness(tmp_path, monkeypatch):
    return Harness(tmp_path, monkeypatch)


def test_root_exit_cannot_publish_with_remembered_descendant_alive(harness):
    result = harness.run()
    assert result['status'] == 'complete'
    assert not harness.child.is_running(), 'Successful root exit is not descendant cleanup.'
    assert harness.status()['cleanup_complete'] is True
    assert harness.unrelated.kill_calls == 0


def test_pid_reuse_never_adopts_unrelated_process_or_loses_known_child(harness):
    def replace_root():
        replacement = ProcessIdentity(harness, 10, 999.)
        replacement.child_pids = [12]
        harness.registry[10] = replacement
    harness.on_sleep = replace_root
    result = harness.run()
    assert result['status'] == 'complete'
    assert not harness.child.is_running()
    assert harness.registry[10].kill_calls == 0
    assert harness.unrelated.kill_calls == 0
    assert harness.status()['cleanup_complete'] is True


def test_descendant_memory_is_checked_after_root_exit(harness):
    harness.on_sleep = lambda: setattr(harness.child, 'rss', 600*1024**2)
    with pytest.raises(Exception) as caught:
        harness.run()
    harness.assert_fault_identity(caught.value, 'WorkerResourceError')
    assert not harness.child.is_running()
    assert harness.status()['status'] == 'failed'
    assert harness.status()['cleanup_complete'] is True
    assert harness.status()['resources']['peak_process_tree_rss_mib'] >= 600


@pytest.mark.parametrize('fault', ['tree_memory', 'available_floor', 'deadline'])
def test_resource_faults_keep_exact_fatal_type_and_cleanup(harness, fault):
    harness.root_exit_on_sleep = False
    if fault == 'tree_memory':
        harness.child.rss = 600*1024**2
    elif fault == 'available_floor':
        harness.available_mib = 128
    else:
        harness.elapsed_step = 4
    with pytest.raises(Exception) as caught:
        harness.run()
    harness.assert_fault_identity(caught.value, 'WorkerResourceError')
    assert not harness.child.is_running()
    assert harness.handle.poll() is not None
    assert harness.status()['cleanup_complete'] is True


def test_journal_failure_does_not_mask_primary_resource_fault_or_skip_cleanup(harness):
    harness.root_exit_on_sleep = False
    harness.child.rss = 600*1024**2
    def fail_terminal_status(path, value):
        if path.name == 'job-status.json' and value['status'] != 'running':
            raise OSError('deterministic journal publication failure')
    harness.before_write = fail_terminal_status
    with pytest.raises(Exception) as caught:
        harness.run()
    harness.assert_fault_identity(caught.value, 'WorkerResourceError')
    assert not harness.child.is_running()
    assert harness.handle.poll() is not None


def test_result_publication_failure_after_root_exit_still_cleans_descendants(harness):
    def fail_result(path, value):
        if path.name == 'voice-activity.json' and 'resources' in value:
            raise OSError('deterministic result publication failure')
    harness.before_write = fail_result
    with pytest.raises(Exception) as caught:
        harness.run()
    harness.assert_fault_identity(caught.value, 'WorkerIntegrityError')
    assert not harness.child.is_running()
    assert harness.status()['status'] == 'failed'
    assert harness.status()['cleanup_complete'] is True


@pytest.mark.parametrize('target', ['source', 'implementation', 'request', 'result'])
@pytest.mark.parametrize('boundary', ['result_publication', 'terminal_journal'])
def test_late_mutation_cannot_publish_success(harness, target, boundary):
    fired = False
    def mutate(path, value):
        nonlocal fired
        selected = ((boundary == 'result_publication' and path.name == 'voice-activity.json' and 'resources' in value)
                    or (boundary == 'terminal_journal' and path.name == 'job-status.json' and value['status'] == 'complete'))
        if fired or not selected:
            return
        fired = True
        if target == 'source':
            harness.source.write_bytes(harness.source.read_bytes()+b'late source mutation')
        elif target == 'implementation':
            harness.implementation.write_bytes(harness.implementation.read_bytes()+b'\n# late private implementation mutation\n')
        elif target == 'request':
            request = harness.destination/'job.json'
            changed = json.loads(request.read_text(encoding='utf-8'))
            changed['source_sha256'] = '0'*64
            harness.original_write(request, changed)
        else:
            artifact = harness.destination/'voice-activity.json'
            changed = json.loads(artifact.read_text(encoding='utf-8'))
            changed['source_sha256'] = '0'*64
            harness.original_write(artifact, changed)
    harness.on_write = mutate
    with pytest.raises(Exception) as caught:
        harness.run()
    assert fired, 'The intended publication boundary was not reached.'
    harness.assert_fault_identity(caught.value, 'WorkerIntegrityError')
    assert not harness.child.is_running()
    assert harness.status()['status'] != 'complete'


def test_source_mutation_during_worker_is_typed_fatal(harness):
    harness.on_sleep = lambda: harness.source.write_bytes(b'changed during inference')
    with pytest.raises(Exception) as caught:
        harness.run()
    harness.assert_fault_identity(caught.value, 'WorkerIntegrityError')
    assert not harness.child.is_running()


def test_nonexiting_descendant_is_cleanup_failure_not_success(harness):
    harness.refuse_child_exit = True
    with pytest.raises(Exception) as caught:
        harness.run()
    harness.assert_fault_identity(caught.value, 'WorkerCleanupError')
    assert harness.status()['status'] == 'failed'
    assert harness.status()['cleanup_complete'] is False
    assert harness.unrelated.kill_calls == 0


def test_unclassified_legacy_child_exit_is_fatal_not_assumed_model_local(harness):
    harness.exit_code = 1
    with pytest.raises(Exception) as caught:
        harness.run()
    fatal = getattr(harness.module, 'WorkerFatalError', None)
    assert isinstance(fatal, type)
    assert isinstance(caught.value, fatal)
    assert not harness.child.is_running()


@pytest.mark.parametrize('target', ['source', 'implementation', 'request'])
def test_integrity_is_checked_even_when_child_exits_unsuccessfully(harness, target):
    harness.exit_code = 1
    def mutate():
        path = {'source': harness.source, 'implementation': harness.implementation,
                'request': harness.destination/'job.json'}[target]
        path.write_bytes(path.read_bytes()+b'\n ')
    harness.on_sleep = mutate
    with pytest.raises(Exception) as caught:
        harness.run()
    harness.assert_fault_identity(caught.value, 'WorkerIntegrityError')
    assert not harness.child.is_running()


def test_root_replacement_during_child_enumeration_does_not_adopt_unrelated(harness, monkeypatch):
    original_children = harness.root.children
    enumerations = 0
    def replace_during_enumeration(recursive=False):
        nonlocal enumerations
        enumerations += 1
        if enumerations == 2:
            # Initial discovery already remembered the genuine child. The
            # later enumeration races with replacement of the root PID.
            replacement = ProcessIdentity(harness, 10, 999.)
            replacement.child_pids = [12]
            harness.registry[10] = replacement
            harness.root.alive = False
            return [harness.unrelated]
        return original_children(recursive=recursive)
    monkeypatch.setattr(harness.root, 'children', replace_during_enumeration)
    result = harness.run()
    assert enumerations >= 2, 'The intended discovery race was not reached.'
    assert result['status'] == 'complete'
    assert not harness.child.is_running()
    assert harness.registry[10].kill_calls == 0
    assert harness.unrelated.kill_calls == 0, 'Replacement children must never become owned.'
    assert 12 not in {row['pid'] for row in harness.status()['observed_process_identities']}


@pytest.mark.parametrize('target', ['source', 'implementation', 'request', 'result', 'status'])
def test_final_resource_observation_cannot_escape_authority_checks(harness, monkeypatch, target):
    terminal_written = False
    fired = False
    original_observer = harness.module.psutil.virtual_memory
    def arm_after_terminal_write(path, value):
        nonlocal terminal_written
        if path.name == 'job-status.json' and value['status'] == 'complete':
            terminal_written = True
    def observe_and_mutate():
        nonlocal fired
        if terminal_written and not fired:
            fired = True
            if target == 'source':
                harness.source.write_bytes(harness.source.read_bytes()+b'final observation mutation')
            elif target == 'implementation':
                harness.implementation.write_bytes(harness.implementation.read_bytes()+b'\n# final observation mutation\n')
            else:
                name = {'request': 'job.json', 'result': 'voice-activity.json', 'status': 'job-status.json'}[target]
                artifact = harness.destination/name
                changed = json.loads(artifact.read_text(encoding='utf-8'))
                changed['final_observation_fabricated'] = True
                harness.original_write(artifact, changed)
        return original_observer()
    harness.on_write = arm_after_terminal_write
    monkeypatch.setattr(harness.module.psutil, 'virtual_memory', observe_and_mutate)
    with pytest.raises(Exception) as caught:
        harness.run()
    assert fired, 'The final post-publication resource observation was not reached.'
    harness.assert_fault_identity(caught.value, 'WorkerIntegrityError')
    assert not harness.child.is_running()
    assert harness.status()['status'] == 'failed'


@pytest.mark.parametrize('class_name', [
    'WorkerFatalError', 'WorkerIntegrityError', 'WorkerResourceError', 'WorkerCleanupError',
])
def test_production_optional_branches_propagates_exact_worker_fatal_identity(harness, monkeypatch, class_name):
    # Load the actual production wrapper, while replacing its attachment
    # boundary and binding djai.jobs to this test's exact candidate module.
    # A lookalike locally declared exception would not prove propagation.
    fusion = ModuleType('djai.fusion')
    fusion.attach_derived = lambda report, **artifacts: deepcopy(report)
    monkeypatch.setitem(sys.modules, 'djai.fusion', fusion)
    monkeypatch.setitem(sys.modules, 'djai.jobs', harness.module)
    name = 'djai.optional_branches_worker_trial_'+uuid.uuid4().hex
    spec = importlib.util.spec_from_file_location(name, ROOT/'src/djai/optional_branches.py')
    optional = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, optional)
    spec.loader.exec_module(optional)
    report = {'processing': {'status': 'complete'}, 'warnings': [], 'capabilities': []}
    branches = optional.OptionalBranches(report)
    fatal_class = getattr(harness.module, class_name)
    fatal = fatal_class('Observed fatal stop must not become an optional warning.')
    def stopped():
        raise fatal
    with pytest.raises(fatal_class) as caught:
        branches.run('Dedicated voice activity', 'dedicated_voice_activity', stopped)
    assert caught.value is fatal
    assert type(caught.value) is fatal_class
    assert branches.report == report, 'A fatal stop must not be published as partial evidence.'
    assert branches.outputs == {}
    assert branches.statuses == []


def test_final_authority_hash_time_cannot_escape_worker_deadline(harness, monkeypatch):
    terminal_written = False
    final_source_hash_reached = False
    original_hash = harness.module.file_hash
    original_source_identity = original_hash(harness.source)
    def arm_after_terminal_write(path, value):
        nonlocal terminal_written
        if path.name == 'job-status.json' and value['status'] == 'complete':
            terminal_written = True
    def hashing_with_elapsed_time(path):
        nonlocal final_source_hash_reached
        identity = original_hash(path)
        if terminal_written and Path(path) == harness.source and not final_source_hash_reached:
            final_source_hash_reached = True
            # Bytes stay unchanged. Only the final post-terminal authority
            # read consumes time beyond this harness's three-second limit.
            harness.clock += 4.
        return identity
    harness.on_write = arm_after_terminal_write
    monkeypatch.setattr(harness.module, 'file_hash', hashing_with_elapsed_time)
    with pytest.raises(Exception) as caught:
        harness.run()
    assert terminal_written and final_source_hash_reached, 'The intended final authority read was not reached.'
    harness.assert_fault_identity(caught.value, 'WorkerResourceError')
    assert original_hash(harness.source) == original_source_identity
    assert not (harness.destination/'voice-activity.json').exists(), 'A timed-out result must be retracted.'
    assert not harness.child.is_running()
    assert harness.status()['status'] == 'failed'
    assert harness.status()['cleanup_complete'] is True
