"""Admission regression from actual 20-source Veracity startup timeout.

Reuse original pure automatic-analysis fixtures and the real orchestration.
The execute seam represents a cold worker that cannot finish within 2.239 s;
no model, decoder or subprocess runs in these checks.
"""
import importlib.util
from pathlib import Path
import sys

import pytest

FIXTURE = Path(__file__).resolve().parents[2]/'tests/test_automatic_analysis.py'
SPEC = importlib.util.spec_from_file_location('_optional_startup_fixtures', FIXTURE)
fixtures = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = fixtures
SPEC.loader.exec_module(fixtures)
module = fixtures.module
setup = fixtures.setup


def test_short_fair_share_defers_cold_voice_without_aborting_baseline(module, setup, tmp_path):
    clock, budget, adapters, source = setup
    original_execute = adapters.execute
    attempted = []
    def execute(branch, *args):
        attempted.append(branch.name)
        if branch.name == 'dedicated_voice':
            raise module.FatalAnalysisError('Controlled cold worker exceeds its short allowance')
        return original_execute(branch, *args)
    adapters.execute = execute
    report = fixtures.run(module, setup, tmp_path, remaining_tracks=19)
    states = {row['name']: row for row in report['processing']['automatic_branches']}
    voice = states['dedicated_voice']
    assert voice['status'] == 'deferred_budget'
    assert voice['required_startup_allowance_seconds'] == 5.0
    assert 1 <= voice['available_startup_allowance_seconds'] < 5
    assert 'dedicated_voice' not in attempted
    assert report['analysis']['rhythm']['beats_seconds'] == [1., 2., 3.]
    assert report['processing']['full_music_understanding'] is False
    assert budget.reserve_render == 90 and budget.reserve_baseline == 10
    assert budget.deadline == 600


def test_missing_voice_stays_unavailable_instead_of_implying_a_budget_failure(module, setup, tmp_path):
    setup[2].unavailable.add('dedicated_voice')
    report = fixtures.run(module, setup, tmp_path, remaining_tracks=19)
    voice = next(row for row in report['processing']['automatic_branches'] if row['name']=='dedicated_voice')
    assert voice['status'] == 'unavailable'
    assert 'dedicated_voice' not in [row[0] for row in setup[2].calls]


def test_admitted_voice_failure_remains_fatal_without_retry(module, setup, tmp_path):
    attempts = []
    def execute(branch, *args):
        attempts.append(branch.name)
        raise module.FatalAnalysisError('Owned worker actually aborted')
    setup[2].execute = execute
    with pytest.raises(module.FatalAnalysisError, match='actually aborted'):
        fixtures.run(module, setup, tmp_path, remaining_tracks=0)
    assert attempts == ['dedicated_voice']


def test_last_resource_observation_cannot_launch_with_stale_startup_allowance(module, setup, tmp_path):
    clock, budget, adapters, source = setup
    original_resources, original_execute = adapters.resources, adapters.execute
    observations, attempted = [], []
    def resources():
        if adapters.lookups.get('dedicated_voice') == 1:
            observations.append(clock.now)
            if len(observations) == 2:
                clock.now += 480.
        return original_resources()
    def execute(branch, *args):
        attempted.append(branch.name)
        if branch.name == 'dedicated_voice':
            raise module.FatalAnalysisError('Stale admission launched after resource observation')
        return original_execute(branch, *args)
    adapters.resources, adapters.execute = resources, execute
    report = fixtures.run(module, setup, tmp_path, remaining_tracks=0)
    voice = next(row for row in report['processing']['automatic_branches'] if row['name']=='dedicated_voice')
    assert len(observations) >= 2
    assert voice['status'] == 'deferred_budget'
    assert 0 < voice['available_startup_allowance_seconds'] < 5
    assert 'dedicated_voice' not in attempted
    assert budget.deadline == 600 and budget.reserve_render == 90


def test_short_fair_share_defers_pyin_before_an_actual_worker_timeout(module, setup, tmp_path):
    original_execute, attempted = setup[2].execute, []
    def execute(branch, *args):
        attempted.append(branch.name)
        if branch.name == 'pitch':
            raise module.FatalAnalysisError('Controlled pyin worker exceeds its short allowance')
        return original_execute(branch, *args)
    setup[2].execute = execute
    report = fixtures.run(module, setup, tmp_path, remaining_tracks=19)
    pitch = next(row for row in report['processing']['automatic_branches'] if row['name']=='pitch')
    assert pitch['status'] == 'deferred_budget'
    assert pitch['required_startup_allowance_seconds'] == 10.0
    assert 0 < pitch['available_startup_allowance_seconds'] < 10
    assert 'pitch' not in attempted
    assert 'notes' in attempted
    assert report['processing']['full_music_understanding'] is False


def test_admitted_pyin_timeout_still_aborts_without_retry(module, setup, tmp_path):
    original_execute, attempts = setup[2].execute, []
    def execute(branch, *args):
        attempts.append(branch.name)
        if branch.name == 'pitch':
            raise module.FatalAnalysisError('Owned pyin worker actually aborted')
        return original_execute(branch, *args)
    setup[2].execute = execute
    with pytest.raises(module.FatalAnalysisError, match='actually aborted'):
        fixtures.run(module, setup, tmp_path, remaining_tracks=0)
    assert attempts.count('pitch') == 1 and 'notes' not in attempts
