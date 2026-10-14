"""Public supervision/context regressions; no workers, models or decoders.

The launch probe substitutes Popen, retaining controller provenance/JSON/hash
boundaries. Context guards use explicit clock/outer-guard fixtures; those do not
establish hard preemption. Missing new interfaces fail assertions inside tests
so the initial RED remains failures rather than collection/import errors.
"""
import importlib
import importlib.util
import json
import math
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest


def execution_module():
    assert importlib.util.find_spec('djai.mix_execution') is not None, 'Whole-job execution context is missing.'
    return importlib.import_module('djai.mix_execution')


def context(clock, guard=lambda: None, **options):
    module = execution_module()
    return module.ExecutionContext(started_monotonic=100., deadline_monotonic=700.,
        supervisor_guard=guard, clock=clock, **options)


def test_public_cli_uses_supervisor_and_never_calls_unmanaged_core(monkeypatch, capsys, tmp_path):
    from djai.cli import main
    core_calls, supervised_calls = [], []
    result = {'job_schema_version': '1.0', 'status': 'complete', 'manifest_path': str(tmp_path/'result.json')}
    job = ModuleType('djai.mix_job')
    def unmanaged(*args, **kwargs):
        core_calls.append((args, kwargs))
        return result
    job.create_mix = unmanaged
    supervisor = ModuleType('djai.mix_controller')
    def supervised(paths, **kwargs):
        supervised_calls.append((paths, kwargs))
        return result
    supervisor.run_supervised_mix = supervised
    monkeypatch.setitem(sys.modules, 'djai.mix_job', job)
    monkeypatch.setitem(sys.modules, 'djai.mix_controller', supervisor)
    assert main(['create-mix', 'a.wav', 'b.wav', '--duration', '1.5', '--output', str(tmp_path)]) == 0
    assert core_calls == [], 'Public CLI cannot claim whole-job supervision while calling the core directly.'
    assert supervised_calls == [([Path('a.wav'), Path('b.wav')], {
        'duration_seconds': 1.5, 'instructions': None, 'output_root': tmp_path})]
    assert json.loads(capsys.readouterr().out) == result


def captured_controller_launch(monkeypatch, tmp_path, *, delayed=False):
    from djai import mix_controller as module
    paths = [tmp_path/'a.wav', tmp_path/'b.wav']
    for path in paths: path.write_bytes(b'Identity fixture; no decoder runs.')
    runtime = tmp_path/'decoder.exe'; runtime.write_bytes(b'fixed decoder identity')
    monkeypatch.setattr(module, 'executable', lambda name: str(runtime))
    monkeypatch.setattr(module.psutil, 'virtual_memory', lambda: SimpleNamespace(available=4*1024**3))
    # Archive the genuine recursive package inventory. An invented file
    # outside src/djai cannot exercise its relative archive contract.
    package = module.ROOT/'src'/'djai'
    inventory = sorted(package.rglob('*.py'), key=lambda p: p.relative_to(package).as_posix())
    assert inventory and module._source_inventory() == inventory
    original_sources = {path: path.read_bytes() for path in inventory}
    controller = module.MixController(paths, duration_seconds=1.5, output_root=tmp_path/'jobs')
    now, launches = [100.], []
    if delayed:
        controller._clock = lambda: now[0]
    original_capture = controller._capture_provenance
    def preparation_uses_time():
        original_capture()
        now[0] = 180.
    if delayed:
        monkeypatch.setattr(controller, '_capture_provenance', preparation_uses_time)
    def probe(args, **kwargs):
        launches.append((args, kwargs))
        raise RuntimeError('Deliberate boundary stop; no process was created.')
    monkeypatch.setattr(module.subprocess, 'Popen', probe)
    controller.start(); controller.join(10)
    assert not controller._thread.is_alive() and len(launches) == 1
    recorded = controller.snapshot()['implementation']['source_inventory']
    assert [row['path'] for row in recorded] == [str(path) for path in inventory]
    for row, path in zip(recorded, inventory):
        relative = path.relative_to(package).as_posix()
        assert row['name'] == relative
        assert Path(row['archive_path']) == controller.folder/'frozen-source'/relative
        assert path.read_bytes() == Path(row['archive_path']).read_bytes() == original_sources[path]
    return module, controller, paths, launches[0]


def test_gui_launches_private_worker_with_original_deadline_and_bound_launch(monkeypatch, tmp_path):
    module, controller, paths, (args, kwargs) = captured_controller_launch(monkeypatch, tmp_path, delayed=True)
    assert args[1:3] == ['-m', 'djai.mix_job_worker'], 'GUI must not recursively launch the public supervisor route.'
    launch_path = Path(args[args.index('--launch')+1])
    identity = args[args.index('--sha256')+1]
    assert launch_path.resolve().is_relative_to(controller.folder)
    assert module.file_hash(launch_path) == identity
    payload = json.loads(launch_path.read_text(encoding='utf-8'))
    assert payload['paths'] == [str(path.resolve()) for path in paths]
    execution = payload['execution']
    assert execution['started_monotonic'] == 100.
    assert execution['deadline_monotonic'] == 700., 'Preparation time cannot reset the 600-second budget.'
    assert execution['memory_mib'] == 3072 and execution['available_floor_mib'] == 256
    assert execution['source_identities'] == controller.snapshot()['source_identities']
    assert execution['implementation'] == controller.snapshot()['implementation']
    assert kwargs.get('shell', False) is False


def test_context_reuses_exact_budget_and_rechecks_enclosing_guard():
    now, observations = [100.], []
    ctx = context(lambda: now[0], lambda: observations.append(now[0]))
    first = ctx.analysis_budget()
    now[0] = 140.
    assert ctx.analysis_budget() is first
    first.guard()
    assert observations and observations[-1] == 140.
    assert first.deadline == 700. and first.reserve_render == 90. and first.reserve_baseline == 10.


@pytest.mark.parametrize('options', [
    {'memory_mib': 3073}, {'memory_mib': True}, {'available_floor_mib': 255},
    {'available_floor_mib': True},
])
def test_context_cannot_widen_or_corrupt_fixed_resource_policy(options):
    module = execution_module()
    with pytest.raises(ValueError):
        module.ExecutionContext(started_monotonic=100., deadline_monotonic=700.,
            supervisor_guard=lambda: None, clock=lambda: 100., **options)


def test_context_deadline_and_observed_fatal_stop_cannot_be_reset():
    from djai.jobs import WorkerFatalError, WorkerResourceError
    now = [100.]
    ctx = context(lambda: now[0])
    now[0] = 701.
    with pytest.raises(WorkerFatalError): ctx.guard()
    stopped = [True]
    def outer_guard():
        if stopped[0]: raise WorkerResourceError('Observed enclosing stop')
    ctx = context(lambda: 100., outer_guard)
    with pytest.raises(WorkerFatalError): ctx.guard()
    stopped[0] = False
    with pytest.raises(WorkerFatalError): ctx.guard()


@pytest.mark.parametrize('damage', ['hash', 'deadline', 'source'])
def test_private_worker_rejects_damaged_launch_before_core(monkeypatch, tmp_path, damage):
    assert importlib.util.find_spec('djai.mix_job_worker') is not None, 'Private supervised worker entry is missing.'
    module = importlib.import_module('djai.mix_job_worker')
    controller_module, controller, paths, (args, kwargs) = captured_controller_launch(monkeypatch, tmp_path)
    assert args[1:3] == ['-m', 'djai.mix_job_worker']
    launch = Path(args[args.index('--launch')+1])
    payload = json.loads(launch.read_text(encoding='utf-8'))
    from djai.cache import file_hash
    expected = file_hash(launch)
    if damage == 'hash': launch.write_text('{}', encoding='utf-8')
    else:
        if damage == 'deadline':
            payload['execution']['deadline_monotonic'] = payload['execution']['started_monotonic']+601.
        else:
            payload['execution']['source_identities'][0]['sha256'] = '0'*64
        launch.write_text(json.dumps(payload), encoding='utf-8'); expected = file_hash(launch)
    calls = []
    monkeypatch.setattr(module, 'create_mix', lambda *args, **kwargs: calls.append((args, kwargs)), raising=False)
    try:
        outcome = module.main(['--launch', str(launch), '--sha256', expected])
    except (ValueError, RuntimeError, OSError) as error:
        outcome = error
    assert not calls and outcome != 0


def test_context_accepts_exact_native_launch_absolute_600_second_deadline():
    """Replay the actual launch numbers, including JSON and IEEE rounding.

    The controller's start+600 is the authoritative absolute deadline. Its
    subtraction from start is 600.0000000000002 on this native failure fixture;
    that arithmetic artifact must not reject the original fixed policy.
    """
    from djai.jobs import WorkerResourceError
    module = execution_module()
    recorded = json.loads(json.dumps({'started_monotonic': 1514.177478542,
                                    'deadline_monotonic': 2114.1774785420002}))
    start, deadline = recorded['started_monotonic'], recorded['deadline_monotonic']
    assert deadline == start+600. and deadline-start > 600.
    now = [start]
    ctx = module.ExecutionContext(**recorded, supervisor_guard=lambda: None,
                                  clock=lambda: now[0], memory_mib=3072, available_floor_mib=256)
    assert ctx.started == start and ctx.deadline == deadline
    assert ctx.analysis_budget().deadline == deadline
    now[0] = math.nextafter(deadline, -math.inf)
    ctx.check_deadline()
    now[0] = deadline
    with pytest.raises(WorkerResourceError):
        ctx.check_deadline()


def test_context_rejects_next_float_beyond_original_absolute_deadline():
    module = execution_module()
    start = 1514.177478542
    # Reject even a single representable float beyond the controller's bound;
    # the repair must not introduce a tolerance or extend the chosen deadline.
    deadline = math.nextafter(start+600., math.inf)
    with pytest.raises(ValueError):
        module.ExecutionContext(started_monotonic=start, deadline_monotonic=deadline,
            supervisor_guard=lambda: None, clock=lambda: start,
            memory_mib=3072, available_floor_mib=256)
