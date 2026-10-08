"""Production admission regression; learned/OS boundaries are explicit fixtures."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import uuid

import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/'src/djai'
ORIGINALS = HERE
SOUND_MINIMUM_POLICY_SECONDS = 10.


def identity(path):
    payload = Path(path).read_bytes()
    return {'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}


def load(path, monkeypatch):
    name = 'djai._twenty_admission_'+uuid.uuid4().hex
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def case(tmp_path, monkeypatch):
    # Snapshot the CURRENT production source epoch before imports, not historical
    # fixture pins. Reject mutation or file membership changes after each case.
    before = {p.name: identity(p) for p in sorted(HERE.glob('*.py'))}
    assert before and 'automatic_analysis.py' in before and 'jobs.py' in before
    fixture = load(ROOT/'tests/test_automatic_analysis.py', monkeypatch)
    subject = load(ORIGINALS/'automatic_analysis.py', monkeypatch)
    clock = fixture.Clock()
    budget = subject.SharedJobBudget(deadline_monotonic=600.,
        supervisor_guard=lambda: None, clock=clock)
    adapters = fixture.Adapters(subject, clock)
    adapters.baseline_seconds = 0.
    # Only sound is installed in this deliberately controlled admission case.
    # Branch ordering, weights and minima remain the genuine subject's values.
    adapters.unavailable = {branch.name for branch in subject.BRANCHES
                            if branch.name != 'sound_candidates'}
    source = tmp_path/'source.dat'
    source.write_bytes(b'owned source identity; learned decoder boundaries substituted')
    try:
        yield SimpleNamespace(subject=subject, clock=clock, budget=budget,
            adapters=adapters, source=source, output=tmp_path/'automatic')
    finally:
        after = {p.name: identity(p) for p in sorted(HERE.glob('*.py'))}
        assert after == before, 'Production source bytes or membership changed during admission case.'


def analyze(case, remaining_tracks):
    return case.subject.analyze_automatic(case.source, output_root=case.output,
        budget=case.budget, remaining_tracks=remaining_tracks, adapters=case.adapters)


def rows(report):
    return {row['name']: row for row in report['processing']['automatic_branches']}


def assert_original_budget(case):
    assert case.budget.deadline == 600. and case.budget.memory_mib == 3072
    assert case.budget.reserve_render == 90. and case.budget.reserve_baseline == 10.


def test_sound_declares_conservative_ten_second_admission_policy(case):
    sound = next(branch for branch in case.subject.BRANCHES if branch.name == 'sound_candidates')
    assert sound.minimum_startup_seconds == SOUND_MINIMUM_POLICY_SECONDS
    assert sound.allocation_weight == 1. and sound.minimum_available_mib == 768
    assert_original_budget(case)


@pytest.mark.parametrize('start,expected_grant', [(0., 2.), (40., 1.75), (100., 1.375)])
def test_twenty_track_short_sound_grant_defers_before_worker(case, start, expected_grant):
    case.clock.now = start
    report = analyze(case, 19)
    sound = rows(report)['sound_candidates']
    assert sound['status'] == 'deferred_budget'
    assert sound['required_startup_allowance_seconds'] == SOUND_MINIMUM_POLICY_SECONDS
    assert sound['available_startup_allowance_seconds'] == pytest.approx(expected_grant)
    assert case.adapters.lookups['sound_candidates'] == 1
    assert not case.adapters.calls
    assert rows(report)['lyrics']['status'] == 'dependency_unavailable'
    assert sound['uncertainty'] == 'unavailable'
    assert report['processing']['full_music_understanding'] is False
    assert_original_budget(case)


def test_last_resource_observation_cost_cannot_reauthorize_short_sound_grant(case):
    resources, discover = case.adapters.resources, case.adapters.discover
    pending = [0]
    observed = []
    def selected(branch):
        value = discover(branch)
        if branch.name == 'sound_candidates' and case.adapters.lookups[branch.name] == 1:
            pending[0] = 2
        return value
    def costly_resources():
        if pending[0]:
            pending[0] -= 1
            if not pending[0]:
                case.clock.now += 1.
                observed.append('last-resource')
        return resources()
    case.adapters.discover, case.adapters.resources = selected, costly_resources
    report = analyze(case, 19)
    sound = rows(report)['sound_candidates']
    assert observed == ['last-resource']
    assert sound['status'] == 'deferred_budget'
    assert sound['available_startup_allowance_seconds'] == pytest.approx(15./8.)
    assert not case.adapters.calls and case.clock.now == 1.
    assert_original_budget(case)


def test_unfunded_twenty_track_control_keeps_unknown_without_discovery(case):
    case.clock.now = 308.
    report = analyze(case, 19)
    assert not case.adapters.calls and not case.adapters.lookups
    assert rows(report)['sound_candidates']['status'] == 'deferred_budget'
    assert rows(report)['lyrics']['status'] == 'dependency_unavailable'
    assert all(row['uncertainty'] == 'unavailable' for row in rows(report).values())
    assert report['processing']['full_music_understanding'] is False
    assert_original_budget(case)


@pytest.mark.parametrize('remaining_tracks,expected_grant', [(1, 31.25), (0, 63.75)])
def test_fitting_two_or_final_track_control_reuses_genuine_weighted_grant(case, remaining_tracks, expected_grant):
    report = analyze(case, remaining_tracks)
    assert len(case.adapters.calls) == 1
    name, timeout, memory, dependencies = case.adapters.calls[0]
    assert name == 'sound_candidates' and timeout == pytest.approx(expected_grant)
    assert memory == 3072 and dependencies == {}
    sound = rows(report)['sound_candidates']
    assert sound['status'] == 'complete' and sound['timeout_seconds'] == timeout
    assert report['processing']['status'] == 'partial'
    assert report['processing']['full_music_understanding'] is False
    assert_original_budget(case)


@pytest.mark.parametrize('fault', ['deadline', 'tree_memory'])
def test_admitted_sound_real_adapter_propagates_owned_worker_fatal_and_cleanup(case, tmp_path, monkeypatch, fault):
    fixture = load(ROOT/'tests/test_optional_budget_allocation.py', monkeypatch)
    fixture.HERE = ORIGINALS
    owned = fixture.jobs.__wrapped__(tmp_path, monkeypatch)
    owned.root_exit_on_sleep = False
    if fault == 'deadline':
        owned.elapsed_step = 40.
    else:
        owned.child.rss = 3500*1024**2
    original_sleep = owned.sleep
    def shared_sleep(seconds):
        original_sleep(seconds)
        case.clock.now = owned.clock
    owned.module.time.sleep = shared_sleep
    owned.module.time.monotonic = lambda: case.clock.now
    monkeypatch.setitem(sys.modules, 'djai.jobs', owned.module)
    # The genuine adapter's dispatch imports this owned jobs module and selects
    # the real sound worker parameters. Only Popen/process/probe are substituted.
    adapter = case.subject.LocalAdapters()
    case.adapters.execute = adapter.execute
    with pytest.raises(case.subject.FatalAnalysisError, match='WorkerResourceError') as caught:
        analyze(case, 1)
    assert isinstance(caught.value.__cause__, owned.module.WorkerResourceError)
    assert owned.events.count('launch') == 1
    request = json.loads((owned.destination/'job.json').read_text(encoding='utf-8'))
    assert request['model'] == 'cnn6' and request['window_seconds'] == 2
    assert request['source'] == str(case.source.resolve())
    status = owned.status()
    assert status['limits']['timeout_seconds'] == pytest.approx(31.25)
    assert status['limits']['memory_mib'] == 3072
    assert status['status'] == 'failed' and status['cleanup_complete'] is True
    assert not owned.child.is_running() and owned.handle.poll() is not None
    assert owned.unrelated.kill_calls == 0
    manifest = json.loads(next(case.output.glob('automatic-map-*/result.json')).read_text(encoding='utf-8'))
    assert manifest['status'] == 'failed' and 'map_path' not in manifest
    assert case.adapters.calls == []  # No synthetic success artifact fabricated.
    assert_original_budget(case)
