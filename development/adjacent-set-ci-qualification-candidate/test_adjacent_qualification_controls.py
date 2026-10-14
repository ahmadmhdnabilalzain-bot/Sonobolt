"""Disclosed MOCK artifact controls; never qualify a live run or musical result."""
import copy
import importlib.util
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

HERE = Path(__file__).resolve().parent
CLOUD = '/workspaces/djai-engine/'


def subject():
    spec = importlib.util.spec_from_file_location('mock_adjacent_merge_qualifier', HERE / 'qualify.py')
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def fixture(module, scope='library_twenty'):
    """Finite synthetic metadata; none of these rows is an actual CI observation."""
    count = module.ADJACENT_SCOPES[scope]
    selected = {'case_ids': ['mock.tests::test_owned_' + str(i) for i in range(count)],
                'node_ids': ['mock/test_owned.py::test_owned_' + str(i) for i in range(count)]}
    run = {'id': 17, 'run_attempt': 2, 'head_sha': 'a' * 40}
    github = {'run_id': 17, 'run_attempt': 2, 'head_sha': 'a' * 40, 'repository': module.REPO}
    manifest_ref = {'path': 'development/adjacent-set-ci-admission-candidate/PUBLICATION-MANIFEST.json',
                    'bytes': 321, 'sha256': 'b' * 64}
    original = {'path': 'src/djai/mock.py', 'bytes': 10, 'sha256': 'c' * 64}
    native = {'path': '/usr/bin/rubberband', 'bytes': 335368, 'sha256': 'd' * 64,
              'version': {'bytes': 6, 'sha256': 'e' * 64},
              'help': {'bytes': 3576, 'sha256': 'f' * 64}}
    manifest = {'code_files': [original], 'published_metadata': [], 'packet_files': [],
                'original_closure': [original], 'native_backend': native,
                'test_files': [{'path': 'tests/test_mock.py', 'bytes': 12, 'sha256': '7' * 64}]}
    policy = {'adjacent_scopes': {scope: selected}, 'adjacent_publication_manifest': manifest_ref}
    physical = [1, 2, 33188, 1, 10, 3, 4, [['MOCK ancestor', 1, 2, 16877]]]
    ledger = [{'path': CLOUD + original['path'], 'bytes': 10, 'sha256': 'c' * 64, 'physical': physical},
              {'path': native['path'], 'bytes': native['bytes'], 'sha256': native['sha256'], 'physical': copy.deepcopy(physical)}]
    ledger += [{**manifest['test_files'][0], 'path': CLOUD + manifest['test_files'][0]['path'], 'physical': copy.deepcopy(physical)},
               {**manifest_ref, 'path': CLOUD + manifest_ref['path'], 'physical': copy.deepcopy(physical)}]
    child = [CLOUD + '.venv/bin/python', '-B', '-m', 'pytest', '-q',
             '--basetemp=/tmp/djai-adjacent-ci-' + scope + '-' + '1' * 32,
             *selected['node_ids'], '--junitxml=verification/adjacent-' + scope + '-tests.xml']
    observations = [{'argv': [native['path'], flag], 'returncode': code,
                     'stdout_sha256': module.digest(b''), 'stderr_sha256': native[field]['sha256']}
                    for flag, field, code in [('--version', 'version', 0), ('--help', 'help', 2)]]
    admission = {'schema': 'adjacent-set-fresh-ci-admission-v1', 'status': 'source_admitted_not_executed',
                 'scope': scope, 'github': github, 'head_sha': run['head_sha'], 'limits': dict(module.LIMITS),
                 'manifest': manifest_ref, 'expected_cases': selected['case_ids'],
                 'native': {'platform': 'Debian12-amd64', 'os_release': 'ID=debian\nVERSION_ID="12"\n',
                            'observations': observations},
                 'original_local_proofs': ledger,
                 'command': [CLOUD + '.venv/bin/python', '-B', CLOUD + 'scripts/run_guarded_check.py',
                             '--minimum-launch-mib', '1536', '--', *child],
                 'environment': {'PYTHONPATH': 'src', 'PYTHONDONTWRITEBYTECODE': '1',
                                 'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2', 'MKL_NUM_THREADS': '2'}}
    guard_folder = CLOUD + '.runtime/verification/guarded-' + '2' * 32
    guard = {'status': 'complete', 'returncode': 0, 'source_inventory_unchanged': True,
             'command': child, 'limits': dict(module.LIMITS), 'output_directory': guard_folder,
             'source_hashes_at_launch': {CLOUD + original['path']: original['sha256']},
             'stdout_sha256': module.digest(b'original MOCK stdout\n'), 'stderr_sha256': module.digest(b''),
             'elapsed_seconds': 10.0, 'peak_process_tree_rss_mib': 200.0,
             'minimum_sampled_available_memory_mib': 2048.0}
    suite = ET.Element('testsuite')
    for case in selected['case_ids']:
        classname, _, name = case.partition('::')
        ET.SubElement(suite, 'testcase', classname=classname, name=name)
    xml = ET.tostring(suite)
    admission_raw, guard_raw = encoded(admission), encoded(guard)
    artifacts = {'verification/adjacent-' + scope + '-admission.json': admission_raw,
                 guard_folder.removeprefix(CLOUD) + '/result.json': guard_raw,
                 guard_folder.removeprefix(CLOUD) + '/stdout.txt': b'original MOCK stdout\n',
                 guard_folder.removeprefix(CLOUD) + '/stderr.txt': b'',
                 'verification/adjacent-' + scope + '-tests.xml': xml}
    def ref(path, raw):
        return {'path': path, 'bytes': len(raw), 'sha256': module.digest(raw)}
    terminal = {'schema': 'adjacent-set-fresh-ci-terminal-association-v1', 'status': 'actual_selected_controls_passed',
                'github': github, 'scope': scope, 'case_ids': selected['case_ids'], 'passed': count,
                'failures': 0, 'errors': 0, 'skips': 0, 'limits': dict(module.LIMITS),
                'manifest': manifest_ref, 'command': child,
                'admission': ref(CLOUD + 'verification/adjacent-' + scope + '-admission.json', admission_raw),
                'source_hashes_at_launch': guard['source_hashes_at_launch'], 'original_local_proofs': copy.deepcopy(ledger),
                **{field: guard[field] for field in ('elapsed_seconds', 'peak_process_tree_rss_mib', 'minimum_sampled_available_memory_mib')},
                'records': {'guard': ref(guard_folder + '/result.json', guard_raw),
                            'stdout': ref(guard_folder + '/stdout.txt', b'original MOCK stdout\n'),
                            'stderr': ref(guard_folder + '/stderr.txt', b''),
                            'junit': ref(CLOUD + 'verification/adjacent-' + scope + '-tests.xml', xml)}}
    parent_stdout = (guard_folder + '/result.json\n').encode(); parent_stderr = b''
    artifacts['verification/adjacent-' + scope + '-parent-stdout.txt'] = parent_stdout
    artifacts['verification/adjacent-' + scope + '-parent-stderr.txt'] = parent_stderr
    invocation = {'schema': 'adjacent-set-ci-original-invocation-v1', 'status': 'original_guard_returned_zero',
                  'github': github, 'scope': scope, 'parent_returncode': 0, 'parent_command': admission['command'],
                  'admission': terminal['admission'], 'guard': terminal['records']['guard'],
                  'parent_streams': {role: {'bytes': len(body), 'sha256': module.digest(body)}
                      for role, body in [('stdout', parent_stdout), ('stderr', parent_stderr)]}}
    artifacts['verification/adjacent-' + scope + '-invocation.json'] = encoded(invocation)
    artifacts['verification/adjacent-' + scope + '-terminal.json'] = encoded(terminal)
    return artifacts, {'src/djai/mock.py': original['sha256']}, policy, run, manifest, admission, terminal, guard


@pytest.mark.parametrize('scope', ['library_sixteen', 'library_twenty', 'process_six', 'process_twenty'])
def test_mock_valid_scope_retains_exact_count_without_live_acceptance(scope):
    module = subject()
    members, sources, policy, run, manifest, *_ = fixture(module, scope)
    value = module.adjacent_checks(members, sources, policy, scope, run, manifest)
    assert value['tests']['passed'] == module.ADJACENT_SCOPES[scope]
    assert value['tests']['excluded_skips'] == []
    assert value['scope'] == scope


@pytest.mark.parametrize('damage', ['other_attempt', 'other_sha', 'scope_missing', 'stale_admission',
                                   'rebased_physical', 'native_binary', 'native_help', 'changed_node',
                                   'deadline', 'source', 'stream', 'skipped_case', 'permanent_test_missing', 'manifest_missing'])
def test_mock_coherent_claim_cannot_replace_original_authority(damage):
    module = subject(); scope = 'library_twenty'
    members, sources, policy, run, manifest, admission, terminal, guard = fixture(module, scope)
    admission_leaf = 'verification/adjacent-' + scope + '-admission.json'
    terminal_leaf = 'verification/adjacent-' + scope + '-terminal.json'
    guard_leaf = terminal['records']['guard']['path'].removeprefix(CLOUD)
    if damage == 'other_attempt':
        terminal['github'] = {**terminal['github'], 'run_attempt': 3}
    elif damage == 'other_sha':
        terminal['github'] = {**terminal['github'], 'head_sha': '9' * 40}
    elif damage == 'scope_missing':
        terminal['case_ids'] = []
    elif damage == 'stale_admission':
        terminal['admission']['sha256'] = '0' * 64
    elif damage == 'rebased_physical':
        terminal['original_local_proofs'][0]['physical'][1] += 1
    elif damage == 'permanent_test_missing':
        admission['original_local_proofs'] = [row for row in admission['original_local_proofs'] if '/tests/' not in row['path']]
    elif damage == 'manifest_missing':
        admission['original_local_proofs'] = [row for row in admission['original_local_proofs'] if row['path'] != CLOUD + policy['adjacent_publication_manifest']['path']]
    elif damage == 'native_binary':
        admission['original_local_proofs'][1]['sha256'] = '0' * 64
    elif damage == 'native_help':
        admission['native']['observations'][1]['stderr_sha256'] = '0' * 64
    elif damage == 'changed_node':
        admission['command'][-2] = 'mock/test_other.py::test_other'
    elif damage == 'deadline':
        guard['elapsed_seconds'] = 600.1
    elif damage == 'source':
        guard['source_hashes_at_launch'][CLOUD + 'src/djai/mock.py'] = '0' * 64
    elif damage == 'stream':
        leaf = terminal['records']['stdout']['path'].removeprefix(CLOUD)
        members[leaf] = b'coherently substituted MOCK stdout\n'
        terminal['records']['stdout'].update(bytes=len(members[leaf]), sha256=module.digest(members[leaf]))
    else:
        leaf = terminal['records']['junit']['path'].removeprefix(CLOUD)
        suite = ET.fromstring(members[leaf]); ET.SubElement(next(suite.iter('testcase')), 'skipped', message='not executed')
        members[leaf] = ET.tostring(suite)
        terminal['records']['junit'].update(bytes=len(members[leaf]), sha256=module.digest(members[leaf]))
    # Coherently rewrite outer digests where relevant; the retained original
    # guard/source/stream/physical/selection comparison must still reject.
    members[admission_leaf] = encoded(admission)
    if damage != 'stale_admission':
        terminal['admission'].update(bytes=len(members[admission_leaf]), sha256=module.digest(members[admission_leaf]))
    members[guard_leaf] = encoded(guard)
    terminal['records']['guard'].update(bytes=len(members[guard_leaf]), sha256=module.digest(members[guard_leaf]))
    members[terminal_leaf] = encoded(terminal)
    with pytest.raises(ValueError):
        module.adjacent_checks(members, sources, policy, scope, run, manifest)


def test_old_five_success_jobs_cannot_qualify_missing_four_new_scopes():
    module = subject()
    run = {'id': 17, 'head_sha': 'a' * 40, 'run_attempt': 1,
           'event': 'workflow_dispatch', 'path': '.github/workflows/verify.yml',
           'repository': {'full_name': module.REPO}, 'status': 'completed', 'conclusion': 'success'}
    class MockOldRun:
        def json(self, suffix):
            if suffix == 'actions/runs/17':
                return run
            assert suffix == 'actions/runs/17/attempts/1/jobs?per_page=100'
            return {'total_count': 7, 'jobs': [{'name': name} for name in list(module.JOBS)[:5] + list(module.EXCLUDED_JOBS)]}
        def artifact(self, identifier):
            raise AssertionError('Missing new scopes must reject before artifact lookup.')
    with pytest.raises(ValueError, match='job membership'):
        module.qualify(MockOldRun(), 17, 'a' * 40, {}, {})
