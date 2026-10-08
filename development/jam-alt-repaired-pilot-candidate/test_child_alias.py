"""Original parent grant -> real child/native context, alias admission only.

Reuse the earned grant fixture's explicit process/resource facade and inert
internal operation. No original audio, numeric/model worker or child process.
No consume_grant/from_launch/default launcher callable is replaced.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PINS = json.loads((HERE / 'PAIR-PINS.json').read_bytes())


def load(path, name):
    spec = importlib.util.spec_from_file_location(name + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def case(tmp_path, monkeypatch, *, alias=True, legacy=False, unknown=False, damage=None):
    raw = (HERE / 'supervisor_candidate.py').read_bytes()
    assert {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} == PINS['controller_epochs']['alias']
    raw = (HERE / 'frozen-original-child_candidate.py.txt').read_bytes()
    assert {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} == PINS['original_child']
    fixture = load(ROOT / 'development/jam-alt-supervisor-grant-candidate/test_supervisor_child_grant.py', '_original_grant_fixture_')
    monkeypatch.setattr(fixture, 'HERE', HERE)
    value = fixture.Fixture(tmp_path, monkeypatch, damage)
    if legacy:
        # Keep original producer/no-alias grant support. Its original fixture
        # cmdline facade is updated only to this exact producer source path.
        producer = ROOT / 'development/jam-alt-supervisor-grant-candidate/supervisor_candidate.py'
        raw = producer.read_bytes()
        assert {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} == PINS['controller_epochs']['legacy']
        if unknown:
            copied = value.root / 'unrecognized-original-controller.py'
            copied.write_bytes(producer.read_bytes() + b'\n# unknown source epoch; original helper bodies unchanged\n')
            producer = copied
        value.parent = load(producer, '_original_legacy_parent_')
        value.parent.PROJECT_ROOT = value.root
        value.parent.CHILD_ENTRY = HERE / 'child_candidate.py'
        value.parent.SOURCE_PATHS = tuple(value.sources)
        value.parent.RUNTIME_PATHS = {key: value.runtime for key in ('python', 'supervisor_python', 'ffmpeg', 'ffprobe')}
        value.parent.time = SimpleNamespace(monotonic=lambda: value.started, sleep=lambda seconds: None)
        # The parent-specific private Popen facade was built by the original
        # fixture against value dynamically, so it remains the genuine transport observer.
    if not legacy:
        value.launch_alias = value.root / 'python-original-alias'
        if alias:
            value.launch_alias.symlink_to(value.runtime)
        else:
            value.launch_alias = value.runtime
        value.parent.RUNTIME_PATHS = None
        value.parent.sys = SimpleNamespace(executable=str(value.launch_alias))
        from djai import audio
        monkeypatch.setattr(audio, 'executable', lambda name: str(value.runtime))
    process = value.child.psutil.Process
    def observed_process(pid=None):
        original = process(pid)
        if pid is not None:
            issuer_argv0 = sys.executable if legacy else value.parent.sys.executable
            original.cmdline = lambda: [issuer_argv0, str(Path(value.parent.__file__)), '--jam-alt-launcher']
        return original
    monkeypatch.setattr(value.child.psutil, 'Process', observed_process)
    return value


def rewrite_consistent_child_command(value, grant_path, launch):
    # Freshly corrupted grant/journal are coherent, so a generic digest or
    # physical-command check cannot substitute for original alias admission.
    child = str(HERE / 'child_candidate.py')
    physical = launch['execution']['implementation']['python_path']
    launch['jam_supervisor']['command'] = [physical, child]
    raw = json.dumps(launch, sort_keys=True, allow_nan=False).encode()
    grant_path.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()
    journal = grant_path.parent / 'result.json'
    saved = json.loads(journal.read_bytes())
    saved['command'] = [physical, child, '--grant', str(grant_path), '--sha256', sha]
    saved['supervisor_grant'] = {'path': str(grant_path), 'bytes': len(raw), 'sha256': sha}
    journal.write_bytes(json.dumps(saved, sort_keys=True, allow_nan=False).encode())
    return sha


def test_real_new_parent_alias_grant_reaches_original_native_child_with_remaining_allowance(tmp_path, monkeypatch):
    value = case(tmp_path, monkeypatch)
    assert value.run() == 0, (value.output, value.errors)
    assert len(value.calls) == len(value.grants) == len(value.delegated) == 1 and not value.errors
    context = value.delegated[0]
    assert context.started == value.started and context.deadline == value.started + 600.
    launch = value.grants[0][2]
    binding = launch['jam_supervisor']['interpreter_launch']
    assert binding['path'] == str(value.launch_alias)
    assert binding['resolved_path'] == str(value.runtime)
    assert value.calls[0][0] == str(value.launch_alias)
    assert context._launch[2]['jam_supervisor']['interpreter_launch'] == binding


def test_real_legacy_producer_physical_command_without_alias_field_remains_valid(tmp_path, monkeypatch):
    value = case(tmp_path, monkeypatch, legacy=True)
    assert value.run() == 0, (value.output, value.errors)
    assert len(value.delegated) == 1 and not value.errors
    assert 'interpreter_launch' not in value.grants[0][2]['jam_supervisor']
    assert value.delegated[0].deadline == value.started + 600.


def test_real_new_parent_regular_interpreter_binding_control_reaches_native_child(tmp_path, monkeypatch):
    value = case(tmp_path, monkeypatch, alias=False)
    assert value.run() == 0, (value.output, value.errors)
    assert len(value.delegated) == 1 and not value.errors
    binding = value.grants[0][2]['jam_supervisor']['interpreter_launch']
    assert binding['path'] == binding['resolved_path'] == str(value.runtime)
    assert binding['link_target'] is None


@pytest.mark.parametrize('corruption', ['missing-binding', 'wrong-target-hash', 'changed-original-alias'])
def test_coherent_physical_command_cannot_bypass_new_parent_original_alias_authority(tmp_path, monkeypatch, corruption):
    def damage(value, path, sha, launch):
        assert 'interpreter_launch' in launch['jam_supervisor']
        if corruption == 'missing-binding':
            del launch['jam_supervisor']['interpreter_launch']
        elif corruption == 'wrong-target-hash':
            launch['jam_supervisor']['interpreter_launch']['sha256'] = '0' * 64
        else:
            replacement = value.root / 'replacement-alias'
            replacement.symlink_to(value.runtime)
            replacement.replace(value.launch_alias)
        return rewrite_consistent_child_command(value, path, launch)
    value = case(tmp_path, monkeypatch, damage=damage)
    value.run()
    assert len(value.calls) == len(value.grants) == 1, 'Reach actual transport after original parent prelaunch proof.'
    assert not value.delegated, 'No admitted operation may follow a missing/forged/replaced original alias.'
    assert value.errors and isinstance(value.errors[0], ValueError)


def test_unknown_controller_epoch_cannot_issue_an_admitted_grant(tmp_path, monkeypatch):
    value = case(tmp_path, monkeypatch, legacy=True, unknown=True)
    value.run()
    assert len(value.calls) == len(value.grants) == 1
    assert not value.delegated, 'Unknown controller bytes cannot inherit legacy admission.'
    assert value.errors and isinstance(value.errors[0], ValueError)
