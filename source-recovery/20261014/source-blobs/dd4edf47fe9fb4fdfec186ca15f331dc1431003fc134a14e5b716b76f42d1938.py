"""One observed-grant admission regression; learned/OS boundaries controlled.

The current subject is initially byte-exact. Floor selection is pending an actual
completed calibration; this test does not prescribe a replacement threshold.
"""
import hashlib
import importlib.util
from pathlib import Path
import sys
import uuid

import pytest

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
FAILED_GRANT_SECONDS = 11.030841905750094
REMAINING_TRACKS = 6


def identity(path):
    raw = Path(path).read_bytes()
    return (len(raw), hashlib.sha256(raw).hexdigest())


def load(path, monkeypatch):
    name = 'djai._earned_admission_' + uuid.uuid4().hex
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


def test_observed_insufficient_first_stem_grant_defers_without_worker(tmp_path, monkeypatch):
    source_root = ROOT/'src/djai'
    before = {p.relative_to(source_root).as_posix(): identity(p)
              for p in sorted(source_root.rglob('*.py'))}
    assert before and 'automatic_analysis.py' in before and 'jobs.py' in before
    try:
        fixture = load(ROOT/'tests/test_automatic_analysis.py', monkeypatch)
        subject = load(HERE/'automatic_analysis.py', monkeypatch)
        clock = fixture.Clock()
        budget = subject.SharedJobBudget(deadline_monotonic=600.,
            supervisor_guard=lambda: None, clock=clock)
        adapters = fixture.Adapters(subject, clock)
        adapters.baseline_seconds = 0.
        adapters.unavailable = {branch.name for branch in subject.BRANCHES
                                if branch.name != 'stems'}
        stems_index = next(i for i, b in enumerate(subject.BRANCHES) if b.name == 'stems')
        suffix_mass = sum(b.allocation_weight for b in subject.BRANCHES[stems_index:])
        stems = subject.BRANCHES[stems_index]
        assert suffix_mass == 4. and stems.allocation_weight == 1.
        # Real fair-share calculation: reserve six future baselines, divide the
        # remaining pool among seven tracks, then the unchanged four-unit suffix.
        # This controlled start reproduces the failed post-observer grant; it
        # does not claim to reproduce original wall-clock or model execution.
        clock.now = (budget.deadline-budget.reserve_render-
                     budget.reserve_baseline*REMAINING_TRACKS-
                     (REMAINING_TRACKS+1)*suffix_mass*FAILED_GRANT_SECONDS)
        original_now = clock.now
        deadline = budget.optional_deadline(REMAINING_TRACKS)
        grant = budget.allowance(deadline, suffix_mass, weight=stems.allocation_weight)
        assert grant == pytest.approx(FAILED_GRANT_SECONDS, rel=0, abs=1e-12)
        source = tmp_path/'owned-controlled-source.dat'
        source.write_bytes(b'owned source; learned decoder and model boundary controlled')
        report = subject.analyze_automatic(source, output_root=tmp_path/'automatic',
            budget=budget, remaining_tracks=REMAINING_TRACKS, adapters=adapters)
        rows = {row['name']: row for row in report['processing']['automatic_branches']}
        assert adapters.baseline_calls == 1
        assert adapters.lookups['stems'] == 1
        assert adapters.calls == [], 'Known insufficient first stems grant reached worker execution.'
        assert clock.now == original_now
        assert rows['stems']['status'] == 'deferred_budget'
        assert rows['stems']['available_startup_allowance_seconds'] == pytest.approx(
            FAILED_GRANT_SECONDS, rel=0, abs=1e-12)
        assert rows['stems']['required_startup_allowance_seconds'] > FAILED_GRANT_SECONDS
        assert rows['stems']['uncertainty'] == 'unavailable'
        assert rows['sections']['status'] == 'dependency_unavailable'
        assert 'separation' not in report['analysis']
        assert 'semantic_structure' not in report['analysis']
        assert report['processing']['status'] == 'partial'
        assert report['processing']['full_music_understanding'] is False
        assert budget.deadline == 600. and budget.memory_mib == 3072
        assert budget.reserve_render == 90. and budget.reserve_baseline == 10.
    finally:
        after = {p.relative_to(source_root).as_posix(): identity(p)
                 for p in sorted(source_root.rglob('*.py'))}
        assert after == before, 'Production source bytes/membership changed during pure admission control.'


@pytest.mark.parametrize('extra_seconds', [0., 1.], ids=['declared-floor-equality', 'ample-above-declared-floor'])
def test_current_declared_floor_equality_and_ample_grants_execute(tmp_path, monkeypatch, extra_seconds):
    source_root = ROOT/'src/djai'
    before = {p.relative_to(source_root).as_posix(): identity(p)
              for p in sorted(source_root.rglob('*.py'))}
    try:
        fixture = load(ROOT/'tests/test_automatic_analysis.py', monkeypatch)
        subject = load(HERE/'automatic_analysis.py', monkeypatch)
        clock = fixture.Clock()
        budget = subject.SharedJobBudget(deadline_monotonic=600.,
            supervisor_guard=lambda: None, clock=clock)
        adapters = fixture.Adapters(subject, clock)
        adapters.baseline_seconds = 0.
        adapters.unavailable = {branch.name for branch in subject.BRANCHES
                                if branch.name != 'stems'}
        index = next(i for i, b in enumerate(subject.BRANCHES) if b.name == 'stems')
        stems = subject.BRANCHES[index]
        suffix_mass = sum(b.allocation_weight for b in subject.BRANCHES[index:])
        assert suffix_mass == 4. and stems.allocation_weight == 1.
        expected_grant = stems.minimum_startup_seconds + extra_seconds
        assert 0 < expected_grant <= 62.5
        control_remaining = 1
        clock.now = (budget.deadline-budget.reserve_render-
                     budget.reserve_baseline*control_remaining-
                     (control_remaining+1)*suffix_mass*expected_grant)
        assert clock.now >= 0
        source = tmp_path/'owned-controlled-source.dat'
        source.write_bytes(b'owned source; learned decoder and model boundary controlled')
        report = subject.analyze_automatic(source, output_root=tmp_path/'automatic',
            budget=budget, remaining_tracks=control_remaining, adapters=adapters)
        rows = {row['name']: row for row in report['processing']['automatic_branches']}
        assert len(adapters.calls) == 1
        name, grant, memory, dependencies = adapters.calls[0]
        assert name == 'stems' and grant == pytest.approx(expected_grant, rel=0, abs=1e-12)
        assert memory == 3072 and dependencies == {}
        assert rows['stems']['status'] == 'complete'
        assert rows['stems']['timeout_seconds'] == grant
        assert 'separation' in report['analysis']
        assert report['processing']['status'] == 'partial'
        assert report['processing']['full_music_understanding'] is False
        assert budget.deadline == 600. and budget.memory_mib == 3072
        assert budget.reserve_render == 90. and budget.reserve_baseline == 10.
    finally:
        after = {p.relative_to(source_root).as_posix(): identity(p)
                 for p in sorted(source_root.rglob('*.py'))}
        assert after == before, 'Production source bytes/membership changed during pure admission control.'
