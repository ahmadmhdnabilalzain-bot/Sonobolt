"""Causal postflight invocation association; original 23 tests stay frozen.

Only the outer guard/process boundary is synthetic. Records have genuine API
results from the unchanged original fixture and all real file/hash identities.
"""
import importlib.util
import json
import os
from pathlib import Path
import sys

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_historical_original_fixture', HERE / 'test_historical_comparison.py')
fixture = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = fixture
spec.loader.exec_module(fixture)
case = fixture.case


def invocation(case):
    return {'working_directory': str(Path.cwd()), 'path_flavor': 'windows' if os.name == 'nt' else 'posix',
            'scorer_path': str((HERE / 'cloud_scorer.py').absolute()),
            'packet_path': str(case['packet_path'].absolute()),
            'witness_path': str(case['witness_path'].absolute()),
            'output_path': str(case['output'].absolute()),
            'packet_sha256': fixture.sha(case['packet_path'].read_bytes()),
            'witness_sha256': fixture.sha(case['witness_path'].read_bytes())}


def authentic_cli(case):
    guard, pins = fixture.post_case(case)
    original = invocation(case)
    result = json.loads(case['output'].read_bytes())
    result['scoring_invocation'] = original
    pins['expected_result_sha256'] = fixture.save(case['output'], result)
    data = json.loads(guard.read_bytes())
    data['command'] = ['.venv/bin/python', '-B', original['scorer_path'], original['packet_path'],
                       original['witness_path'], original['output_path'], '--packet-sha256',
                       original['packet_sha256'], '--witness-sha256', original['witness_sha256']]
    pins['expected_guard_sha256'] = fixture.save(guard, data)
    return guard, pins


def test_full_genuine_shaped_scorer_invocation_control(case):
    guard, pins = authentic_cli(case)
    result = fixture.post(case, guard, pins)
    assert result['status'] == 'historical_metadata_comparison_witnessed'
    assert result['result_sha256'] == pins['expected_result_sha256']
    assert result['guard_sha256'] == pins['expected_guard_sha256']


@pytest.mark.parametrize('argument', ['packet_path', 'witness_path', 'output_path', 'packet_hash', 'witness_hash'])
def test_unrelated_complete_scorer_guard_cannot_witness_this_saved_result(case, argument):
    guard, pins = authentic_cli(case)
    data = json.loads(guard.read_bytes())
    position = {'packet_path': 3, 'witness_path': 4, 'output_path': 5, 'packet_hash': 7, 'witness_hash': 9}[argument]
    data['command'][position] = str(case['root'] / ('other-' + argument + '.json')) if position < 6 else '0' * 64
    # This is a coherent different guard, not a checksum mismatch. Result,
    # witness, source bytes, API inventory and other command fields stay valid.
    pins['expected_guard_sha256'] = fixture.save(guard, data)
    with pytest.raises(ValueError):
        fixture.post(case, guard, pins)
    assert not (case['root'] / 'postflight.json').exists()


def test_actual_scorer_publishes_original_invocation_identity(case):
    result = fixture.run(case)
    assert result['scoring_invocation'] == invocation(case)
    saved = json.loads(case['output'].read_bytes())
    assert saved['scoring_invocation'] == invocation(case)
