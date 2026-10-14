"""Unexecuted stdlib-qualifier controls; mocks never qualify a real CI run."""
import importlib.util
import io
import json
from pathlib import Path
import zipfile

import pytest

HERE = Path(__file__).resolve().parent


def subject():
    spec = importlib.util.spec_from_file_location('isolated_merge_qualifier', HERE / 'qualify.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def input_fixture(module):
    run = {'id': 17, 'run_attempt': 1, 'head_sha': 'a' * 40}
    value = {'schema': 'selected-verification-input-authority-v1', 'repository': module.REPO,
             'event': 'workflow_dispatch', 'run_id': 17, 'run_attempt': 1,
             'head_sha': run['head_sha'], 'inputs': dict(module.FLAGS)}
    return run, value


@pytest.mark.parametrize('damage', ['omitted_flag', 'false_effects', 'integer_boolean', 'other_sha', 'other_attempt'])
def test_original_selected_input_receipt_fails_closed(damage):
    module = subject(); run, value = input_fixture(module)
    if damage == 'omitted_flag':
        value['inputs'].pop('check_native')
    elif damage == 'false_effects':
        value['inputs']['check_effects'] = False
    elif damage == 'integer_boolean':
        value['inputs']['check_effects'] = 1
    elif damage == 'other_sha':
        value['head_sha'] = 'b' * 40
    else:
        value['run_attempt'] = 2
    with pytest.raises(ValueError):
        module.input_checks({'verification/selected-inputs.json': json.dumps(value).encode()}, run)


def test_exact_input_receipt_control_retains_original_digest():
    module = subject(); run, value = input_fixture(module)
    raw = json.dumps(value).encode()
    assert module.input_checks({'verification/selected-inputs.json': raw}, run) == module.digest(raw)


def test_actual_failed_244_run_cannot_be_reclassified_as_verified():
    module = subject()
    # Literal gh CLI output: headSha/databaseId, not raw REST head_sha/id.
    cli = json.loads((HERE / 'fixtures/original-244-manual-terminal.json').read_bytes())
    assert cli['headSha'] == '244e6a230a08e81bb8258d24f2c6fea733f8d1cc'
    assert cli['databaseId'] == 37862526332
    assert cli['status'] == 'completed' and cli['conclusion'] == 'failure'
    assert cli['event'] == 'workflow_dispatch'
    # Explicit REST-like MOCK projection, never relabeled as an actual REST buffer.
    # The path/repository/attempt are controlled mock fields; the original failed
    # conclusion is retained and must reject before any jobs or artifact access.
    run = {'id': cli['databaseId'], 'head_sha': cli['headSha'],
           'status': cli['status'], 'conclusion': cli['conclusion'], 'event': cli['event'],
           'path': '.github/workflows/verify.yml', 'repository': {'full_name': module.REPO},
           'run_attempt': 1}
    class FailedCliProjection:
        def json(self, suffix):
            assert suffix == 'actions/runs/' + str(run['id'])
            return run
        def artifact(self, identifier):
            raise AssertionError('Failed run must reject before artifact download.')
    with pytest.raises(ValueError, match='exact completed selected'):
        module.qualify(FailedCliProjection(), run['id'], run['head_sha'], {}, {})


def test_skipped_required_step_is_not_success():
    module = subject()
    steps = [{'name': 'Capture selected verification input authority', 'status': 'completed',
              'conclusion': 'success', 'started_at': '2026-10-09T00:00:00Z', 'completed_at': '2026-10-09T00:00:01Z'},
             {'name': 'Hidden native customer flow (Linux)', 'status': 'completed', 'conclusion': 'skipped'}]
    with pytest.raises(ValueError):
        module.step_checks({'steps': steps}, ['Hidden native customer flow (Linux)'])


def test_missing_required_jobs_reject_before_artifact_download():
    module = subject()
    # This explicitly mocked success reaches the membership check only.
    run = {'id': 17, 'run_attempt': 1, 'head_sha': 'a' * 40,
           'event': 'workflow_dispatch', 'path': '.github/workflows/verify.yml',
           'repository': {'full_name': module.REPO}, 'status': 'completed', 'conclusion': 'success'}
    class MissingJobs:
        def json(self, suffix):
            if suffix == 'actions/runs/17':
                return run
            assert suffix == 'actions/runs/17/attempts/1/jobs?per_page=100'
            return {'total_count': 0, 'jobs': []}
        def artifact(self, identifier):
            raise AssertionError('Missing jobs must reject before artifact download.')
    with pytest.raises(ValueError, match='job membership'):
        module.qualify(MissingJobs(), 17, 'a' * 40, {}, {})


def test_source_parity_skip_is_rejected_even_when_job_success_is_possible():
    module = subject()
    raw = (HERE / 'fixtures/original-244-torch-tests.xml').read_bytes()
    with pytest.raises(ValueError, match='undeclared skip'):
        module.junit(raw, required=module.CPU_REQUIRED,
                     exclusions={'test_installed_original_checkpoint_loads_restricted_cpu':
                                 ['Explicitly installed original checkpoint unavailable']})


def test_original_connected_failures_are_not_success():
    module = subject()
    raw = (HERE / 'fixtures/original-244-connected-tests.xml').read_bytes()
    with pytest.raises(ValueError, match='actual failures'):
        module.junit(raw, expected_count=128)


@pytest.mark.parametrize('damage', ['zip_digest', 'duplicate_leaf', 'missing_guard_stream'])
def test_artifact_and_guard_authorities_fail_closed(damage):
    module = subject()
    if damage == 'zip_digest':
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr('verification/check.xml', '<testsuite/>')
        with pytest.raises(ValueError, match='artifact digest'):
            module.unpack(buffer.getvalue(), {'digest': 'sha256:' + '0' * 64})
    elif damage == 'duplicate_leaf':
        with pytest.raises(ValueError, match='ambiguous'):
            module.unique({'verification/a.xml': b'a', 'old/a.xml': b'b'}, 'a.xml')
    else:
        source = {'src/djai/control.py': 'a' * 64}
        guard = {'command': ['python', 'scripts/verify_native_mix.py', '--run'],
                 'status': 'complete', 'returncode': 0, 'source_inventory_unchanged': True,
                 'limits': module.LIMITS,
                 'source_hashes_at_launch': {'/owned/src/djai/control.py': 'a' * 64},
                 'stdout_sha256': 'b' * 64, 'stderr_sha256': 'c' * 64}
        members = {'.runtime/verification/guarded-test/result.json': json.dumps(guard).encode()}
        with pytest.raises(ValueError, match='guarded stream'):
            module.guard_checks(members, source, 'scripts/verify_native_mix.py')


def test_named_checkpoint_exclusion_is_reported_as_excluded_not_pass():
    module = subject()
    raw = b'<testsuite><testcase name="test_installed_original_checkpoint_loads_restricted_cpu"><skipped message="Explicitly installed original checkpoint unavailable"/></testcase><testcase name="required_control"/></testsuite>'
    result = module.junit(raw, required={'required_control'}, exclusions={
        'test_installed_original_checkpoint_loads_restricted_cpu': ['Explicitly installed original checkpoint unavailable']})
    assert result['passed'] == 1 and result['collected'] == 2
    assert result['excluded_skips'][0]['qualification'] == 'excluded_not_pass'
