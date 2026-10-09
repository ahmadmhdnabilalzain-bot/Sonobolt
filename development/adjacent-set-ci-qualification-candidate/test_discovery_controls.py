"""Pure mocked discovery controls; never qualify a real GitHub run."""
import importlib.util
import hashlib
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def subject():
    spec = importlib.util.spec_from_file_location('isolated_qualification_discovery', HERE / 'discover_and_qualify.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # Actual successor code/policy bytes are fixture authority; mocked API rows
    # below never provide live qualification or relax any acceptance check.
    assert module.WRAPPER_PATH == HERE.relative_to(HERE.parents[1]).as_posix() + '/discover_and_qualify.py'
    assert module.ORIGINAL_PATH == HERE.relative_to(HERE.parents[1]).as_posix() + '/qualify.py'
    assert module.POLICY_PATH == HERE.relative_to(HERE.parents[1]).as_posix() + '/POLICY.json'
    assert module.ORIGINAL_SHA == hashlib.sha256((HERE/'qualify.py').read_bytes()).hexdigest()
    assert module.POLICY_SHA == hashlib.sha256((HERE/'POLICY.json').read_bytes()).hexdigest()
    return module


def row(module, identifier=17, *, created='2026-10-09T01:00:00Z', status='completed', conclusion='success'):
    return {'id': identifier, 'created_at': created, 'run_attempt': 1, 'head_sha': 'a' * 40,
            'path': module.VERIFY_PATH, 'event': 'workflow_dispatch',
            'repository': {'full_name': module.REPO}, 'status': status, 'conclusion': conclusion}


@pytest.mark.parametrize('damage', ['missing', 'wrong_sha', 'wrong_path', 'wrong_event'])
def test_missing_exact_selected_run_never_falls_back(damage):
    module = subject(); value = row(module)
    if damage == 'missing':
        values = []
    else:
        field, replacement = {'wrong_sha': ('head_sha', 'b' * 40),
                              'wrong_path': ('path', '.github/workflows/other.yml'),
                              'wrong_event': ('event', 'push')}[damage]
        value[field] = replacement; values = [value]
    with pytest.raises(ValueError, match='No exact-head'):
        module.select_latest({'total_count': len(values), 'workflow_runs': values}, 'a' * 40)


@pytest.mark.parametrize('status,conclusion', [('completed', 'failure'), ('in_progress', None)])
def test_latest_failed_or_running_run_blocks_older_success(status, conclusion):
    module = subject(); older = row(module)
    newest = row(module, 18, created='2026-10-09T02:00:00Z', status=status, conclusion=conclusion)
    with pytest.raises(ValueError, match='older success cannot qualify'):
        module.select_latest({'total_count': 2, 'workflow_runs': [older, newest]}, 'a' * 40)


def test_truncated_discovery_cannot_select_a_partial_page():
    module = subject()
    with pytest.raises(ValueError, match='truncated'):
        module.select_latest({'total_count': 101, 'workflow_runs': [row(module)]}, 'a' * 40)


def test_valid_latest_selection_is_only_a_mocked_discovery_control():
    module = subject(); older = row(module)
    latest = row(module, 18, created='2026-10-09T02:00:00Z')
    unrelated = row(module, 19, created='2026-10-09T03:00:00Z')
    unrelated['path'] = module.QUALIFY_PATH
    assert module.select_latest({'total_count': 3, 'workflow_runs': [latest, unrelated, older]}, 'a' * 40) == latest


def test_original_self_script_bytes_cannot_be_rebaselined(tmp_path):
    module = subject(); path = tmp_path / 'discover_and_qualify.py'
    committed = b'original reviewed wrapper\n'
    path.write_bytes(b'changed wrapper after commit\n')
    with pytest.raises(ValueError, match='differs from committed original'):
        module.admit_file(path.resolve(), committed)
