"""Scheduling/lifecycle contract only; no model, decoder or real process.

The real candidate orchestrator, source/result hashes, publication validators,
worker ownership and cleanup run. Existing pure fixtures substitute numerical
adapters and OS process observations. Their global patches are confined to a
temporary context; the tested jobs module retains private process/clock facades.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import uuid

import psutil
import pytest


ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/'src/djai'


def load(path, monkeypatch):
    name = 'djai._optional_allocation_' + uuid.uuid4().hex
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, value)
    spec.loader.exec_module(value)
    return value


@pytest.fixture
def automatic(tmp_path, monkeypatch):
    fixture = load(ROOT/'tests/test_automatic_analysis.py', monkeypatch)
    subject = load(HERE/'automatic_analysis.py', monkeypatch)
    clock = fixture.Clock()
    budget = subject.SharedJobBudget(deadline_monotonic=600.,
        supervisor_guard=lambda: None, clock=clock)
    adapters = fixture.Adapters(subject, clock)
    adapters.baseline_seconds = 0.
    source = tmp_path/'original.dat'
    source.write_bytes(b'owned deterministic source identity; numerical boundary substituted')
    return SimpleNamespace(subject=subject, clock=clock, budget=budget,
        adapters=adapters, source=source, output=tmp_path/'automatic')


def analyze(case, remaining_tracks=1):
    return case.subject.analyze_automatic(case.source, output_root=case.output,
        budget=case.budget, remaining_tracks=remaining_tracks, adapters=case.adapters)


def branch_rows(report):
    return {row['name']: row for row in report['processing']['automatic_branches']}


def test_full_recording_lyrics_gets_three_units_of_the_existing_window(automatic):
    case = automatic
    report = analyze(case)
    calls = {row[0]: row for row in case.adapters.calls}
    assert list(calls) == ['dedicated_voice', 'sound_candidates', 'lyrics',
                          'stems', 'sections', 'pitch', 'notes']
    # Original 600 - 90 render - 10 later baseline, divided across two sources.
    # Two completed half-second workers leave 249 of the original 250 seconds.
    assert calls['lyrics'][1] == pytest.approx(249. * 3. / 7.)
    assert calls['lyrics'][2] == 3072
    assert calls['lyrics'][3]['sound_candidates']['result_path']
    assert branch_rows(report)['lyrics']['timeout_seconds'] == calls['lyrics'][1]
    assert report['processing']['status'] == 'partial'
    assert report['processing']['full_music_understanding'] is False
    assert case.budget.deadline == 600. and case.budget.reserve_render == 90.
    assert case.budget.reserve_baseline == 10.


def test_spending_every_grant_conserves_one_track_window_and_later_reserves(automatic):
    case = automatic
    execute = case.adapters.execute
    def spend_grant(branch, path, folder, selected, dependencies, timeout, memory):
        start = case.clock.now
        artifact = execute(branch, path, folder, selected, dependencies, timeout, memory)
        case.clock.now = start + timeout
        return artifact
    case.adapters.execute = spend_grant
    report = analyze(case)
    grants = [call[1] for call in case.adapters.calls]
    assert len(grants) == 7 and all(row['status'] == 'complete' for row in branch_rows(report).values())
    assert grants == pytest.approx([250/9, 250/9, 250/3, 250/9, 250/9, 250/9, 250/9])
    assert sum(grants) == pytest.approx(250.)
    assert case.clock.now == pytest.approx(250.)
    # The SAME budget remains available to the final source; rendering stays reserved.
    assert case.budget.optional_deadline(0) == pytest.approx(510.)
    assert case.budget.deadline == 600. and case.budget.memory_mib == 3072


def test_registry_and_last_resource_callbacks_are_charged_before_weighted_grant(automatic):
    case = automatic
    discover, resources = case.adapters.discover, case.adapters.resources
    observed = []
    pending = [0]
    def costly_discover(branch):
        result = discover(branch)
        if branch.name == 'lyrics' and case.adapters.lookups['lyrics'] == 1:
            case.clock.now += 7.
            pending[0] = 2
            observed.append('registry')
        return result
    def costly_resources():
        if pending[0]:
            pending[0] -= 1
            case.clock.now += 2.
            observed.append('resource')
        return resources()
    case.adapters.discover, case.adapters.resources = costly_discover, costly_resources
    report = analyze(case)
    assert observed == ['registry', 'resource', 'resource']
    lyrics = next(row for row in case.adapters.calls if row[0] == 'lyrics')
    assert lyrics[1] == pytest.approx((250. - 1. - 7. - 4.) * 3. / 7.)
    assert branch_rows(report)['lyrics']['timeout_seconds'] == lyrics[1]
    assert case.budget.deadline == 600.


def test_unfunded_branches_remain_explicit_unknown_without_discovery(automatic):
    case = automatic
    case.clock.now = 308.
    report = analyze(case, remaining_tracks=19)
    rows = branch_rows(report)
    assert not case.adapters.calls and not case.adapters.lookups
    assert {name: row['status'] for name, row in rows.items()} == {
        'dedicated_voice': 'deferred_budget', 'sound_candidates': 'deferred_budget',
        'lyrics': 'dependency_unavailable', 'stems': 'deferred_budget',
        'sections': 'dependency_unavailable', 'pitch': 'deferred_budget', 'notes': 'deferred_budget'}
    assert all(row['uncertainty'] == 'unavailable' for row in rows.values())
    assert 'instrumental_only' not in json.dumps(report)
    assert report['processing']['full_music_understanding'] is False


@pytest.mark.parametrize('weight', [True, 0., -1., float('nan'), float('inf')])
def test_branch_weight_must_be_finite_positive_and_not_boolean(automatic, weight):
    with pytest.raises(ValueError, match='weight'):
        automatic.subject.Branch('fixture', 'fixture', allocation_weight=weight)
    assert automatic.adapters.baseline_calls == 0


def test_equal_unit_callers_and_twenty_track_reserves_keep_existing_semantics(automatic):
    budget = automatic.budget
    assert budget.allowance(250., 5) == pytest.approx(50.)
    assert budget.optional_deadline(19) == pytest.approx(16.)
    automatic.clock.now = 100.
    assert budget.optional_deadline(19) == pytest.approx(111.)
    assert budget.optional_deadline(0) == pytest.approx(510.)


@pytest.fixture
def jobs(tmp_path, monkeypatch):
    fixture = load(ROOT/'tests/test_worker_lifecycle.py', monkeypatch)
    # Reuse its known PID/birth facades and genuine private job-file setup.
    # Do not retain its shared subprocess/time/psutil monkeypatches globally.
    timeout_error = subprocess.TimeoutExpired
    process_errors = {name: getattr(psutil, name) for name in
                      ('NoSuchProcess', 'AccessDenied', 'TimeoutExpired')}
    with monkeypatch.context() as temporary:
        temporary.setattr(fixture, 'STAGE', HERE)
        case = fixture.Harness(tmp_path, temporary)
        case.module.subprocess = SimpleNamespace(Popen=case.launch, TimeoutExpired=timeout_error)
        case.module.psutil = SimpleNamespace(Process=case.process,
            virtual_memory=lambda: SimpleNamespace(available=case.available_mib*1024**2),
            **process_errors)
        case.module.time = SimpleNamespace(monotonic=lambda: case.clock, sleep=case.sleep)
    # The original fixture patch of atomic_json is intentionally private too.
    case.module.atomic_json = case.write
    return case


def status_without_launch(case):
    paths = list((case.tmp_path/'outputs').glob('job-*/job-status.json'))
    assert len(paths) == 1, 'An exhausted valid preflight needs a durable failed/no-worker record.'
    return json.loads(paths[0].read_text(encoding='utf-8'))


@pytest.mark.parametrize('boundary', ['probe', 'implementation_hash', 'request_write'])
def test_expired_preflight_never_launches_and_keeps_typed_failure(jobs, boundary):
    case = jobs
    reached = []
    if boundary == 'probe':
        original = case.module.probe
        def costly_probe(path):
            result = original(path)
            case.clock += 4.
            reached.append(boundary)
            return result
        case.module.probe = costly_probe
    elif boundary == 'implementation_hash':
        original = case.module.file_hash
        def costly_hash(path):
            result = original(path)
            if Path(path) == case.implementation and not reached:
                case.clock += 4.
                reached.append(boundary)
            return result
        case.module.file_hash = costly_hash
    else:
        def costly_write(path, value):
            if path.name == 'job.json' and not reached:
                case.clock += 4.
                reached.append(boundary)
        case.on_write = costly_write
    with pytest.raises(case.module.WorkerResourceError, match='allowance|budget|preflight'):
        case.run()
    assert reached == [boundary]
    assert 'launch' not in case.events
    status = status_without_launch(case)
    assert status['status'] == 'failed' and status['error_type'] == 'WorkerResourceError'
    assert status['cleanup_complete'] is True and status['cleanup_state'] == 'no_worker'
    assert status['observed_process_identities'] == []
    assert status['resources']['elapsed_seconds'] >= 4.
    assert case.unrelated.kill_calls == 0


def test_successful_short_preflight_is_included_in_published_elapsed_time(jobs):
    case = jobs
    original = case.module.probe
    def probe(path):
        value = original(path)
        case.clock += 1.
        return value
    case.module.probe = probe
    result = case.run()
    assert result['status'] == 'complete' and case.events.count('launch') == 1
    assert result['resources']['elapsed_seconds'] == pytest.approx(1.2)
    assert case.status()['resources']['elapsed_seconds'] == pytest.approx(1.2)
    assert case.status()['cleanup_complete'] is True
    assert not case.child.is_running() and case.unrelated.kill_calls == 0


def test_worker_cannot_spend_preflight_time_again_after_launch(jobs):
    case = jobs
    original = case.module.probe
    def probe(path):
        value = original(path)
        case.clock += 2.9
        return value
    case.module.probe = probe
    with pytest.raises(case.module.WorkerResourceError, match='budget'):
        case.run()
    assert case.events.count('launch') == 1
    assert case.status()['cleanup_complete'] is True and case.status()['status'] == 'failed'
    assert case.status()['resources']['elapsed_seconds'] == pytest.approx(3.1)
    assert not (case.destination/'voice-activity.json').exists()
    assert not case.child.is_running() and case.unrelated.kill_calls == 0


@pytest.mark.parametrize('boundary', ['isolated_helpers', 'delegated_probe'])
def test_isolated_handoff_retains_its_original_start_and_real_selected_proof(jobs, monkeypatch, boundary):
    case = jobs
    fixture = load(ROOT/'development/spleeter-runtime-candidate/test_isolated_worker.py', monkeypatch)
    installation = case.tmp_path/'installation'
    installation.mkdir()
    request, _ = fixture.setup(installation)
    case.source = Path(request['source'])
    original_bytes = case.source.read_bytes()
    reached = []
    original_hash = case.module.file_hash
    def costly_hash(path):
        value = original_hash(path)
        if Path(path).name == 'runtime_candidate.py' and not reached:
            reached.append('isolated_helpers')
            case.clock += 4. if boundary == 'isolated_helpers' else 2.
        return value
    case.module.file_hash = costly_hash
    original_probe = case.module.probe
    def probe(path):
        value = original_probe(path)
        reached.append('delegated_probe')
        case.clock += 2.
        return value
    case.module.probe = probe
    with pytest.raises(case.module.WorkerResourceError, match='allowance|preflight'):
        case.module.run_isolated_worker(case.source, case.tmp_path/'outputs',
            selection=request['selection'], timeout_seconds=3., memory_mib=3072)
    assert reached == (['isolated_helpers'] if boundary == 'isolated_helpers'
                       else ['isolated_helpers', 'delegated_probe'])
    assert 'launch' not in case.events and case.source.read_bytes() == original_bytes
    if boundary == 'delegated_probe':
        status = status_without_launch(case)
        assert status['resources']['elapsed_seconds'] == pytest.approx(4.)
        assert status['cleanup_state'] == 'no_worker' and status['cleanup_complete'] is True


def test_preflight_source_corruption_remains_fatal_integrity_without_launch(jobs):
    case = jobs
    def changed_source(path):
        path.write_bytes(path.read_bytes() + b'changed inside probe')
        return {'duration_seconds': 1.}
    case.module.probe = changed_source
    with pytest.raises(case.module.WorkerIntegrityError, match='header validation'):
        case.run()
    assert 'launch' not in case.events and case.unrelated.kill_calls == 0


def test_cleanup_time_stays_inside_the_original_allowance(jobs):
    case = jobs
    original = case.child.kill
    def delayed_cleanup():
        original()
        case.clock += 4.
    case.child.kill = delayed_cleanup
    with pytest.raises(case.module.WorkerResourceError, match='budget'):
        case.run()
    assert case.events.count('launch') == 1 and not case.child.is_running()
    assert case.status()['cleanup_complete'] is True and case.status()['status'] == 'failed'
    assert case.status()['resources']['elapsed_seconds'] >= 4.
    assert not (case.destination/'voice-activity.json').exists()
    assert case.unrelated.kill_calls == 0


def test_late_authority_reads_stay_inside_the_original_allowance(jobs):
    case = jobs
    armed, reached = [], []
    original_hash = case.module.file_hash
    def arm(path, value):
        if path.name == 'job-status.json' and value['status'] == 'complete':
            armed.append(True)
    def costly_hash(path):
        identity = original_hash(path)
        if armed and Path(path) == case.source and not reached:
            reached.append(True)
            case.clock += 4.
        return identity
    case.on_write = arm
    case.module.file_hash = costly_hash
    with pytest.raises(case.module.WorkerResourceError, match='final authority'):
        case.run()
    assert armed and reached
    assert case.status()['cleanup_complete'] is True and case.status()['status'] == 'failed'
    assert not (case.destination/'voice-activity.json').exists()


def test_exact_candidate_worker_fatal_is_propagated_through_real_adapter_and_analyzer(
        automatic, jobs, monkeypatch):
    case = automatic
    original_execute = case.adapters.execute
    adapter = case.subject.LocalAdapters()
    failure = jobs.module.WorkerResourceError('controlled unchanged fatal timeout')
    reached = []
    def fatal_worker(*args):
        reached.append(True)
        raise failure
    monkeypatch.setitem(sys.modules, 'djai.jobs', jobs.module)
    monkeypatch.setattr(adapter, '_execute_worker', fatal_worker)
    def execute(branch, path, folder, selected, dependencies, timeout, memory):
        if branch.name == 'lyrics':
            return adapter.execute(branch, path, folder, selected, dependencies, timeout, memory)
        return original_execute(branch, path, folder, selected, dependencies, timeout, memory)
    case.adapters.execute = execute
    with pytest.raises(case.subject.FatalAnalysisError, match='WorkerResourceError') as caught:
        analyze(case)
    assert reached == [True] and caught.value.__cause__ is failure
    assert len(case.adapters.calls) == 2
    manifest = json.loads(next(case.output.glob('automatic-map-*/result.json')).read_text())
    assert manifest['status'] == 'failed' and 'map_path' not in manifest
