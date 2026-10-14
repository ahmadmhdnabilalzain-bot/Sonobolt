"""Synthetic CI metadata controls; no live GitHub run or music is qualified."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CLOUD = '/workspaces/djai-engine/'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def stamp(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    parents = []
    for parent in path.parents:
        p = parent.lstat()
        assert stat.S_ISDIR(p.st_mode) and not parent.is_symlink()
        parents.append((str(parent), p.st_dev, p.st_ino, p.st_mode))
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns, tuple(parents))


@pytest.fixture
def subject():
    """Original full source epoch precedes private qualifier import and survives it."""
    origin_path = HERE / 'CONTROL-SOURCE-ORIGIN.json'
    origin_stamp = stamp(origin_path); origin_raw = origin_path.read_bytes()
    assert stamp(origin_path) == origin_stamp
    origin = json.loads(origin_raw)
    assert origin['schema'] == 'pyin-production-ci-control-source-origin-v1'
    assert len(origin['production_source_members']) == 128
    assert len(origin['permanent_test_members']) == 127
    assert len(set(origin['production_source_members'])) == 128
    assert len(set(origin['permanent_test_members'])) == 127
    rows = origin['files']
    assert isinstance(rows, list) and len({row['path'] for row in rows}) == len(rows)
    indexed = {row['path']: row for row in rows}
    required = origin['production_source_members'] + origin['permanent_test_members']
    required += [(HERE / name).relative_to(ROOT).as_posix()
                 for name in ('qualify.py', 'prepare_current_ci.py',
                              'test_current_gate_controls.py', 'test_discovery_gate_controls.py')]
    assert set(required) <= set(indexed)
    held = []
    for row in rows:
        assert set(row) == {'path', 'bytes', 'sha256'}
        path = ROOT / row['path']
        assert not Path(row['path']).is_absolute() and '..' not in Path(row['path']).parts
        before = stamp(path); raw = path.read_bytes()
        assert stamp(path) == before and len(raw) == row['bytes']
        assert hashlib.sha256(raw).hexdigest() == row['sha256']
        held.append((path, before, raw))
    def prove():
        assert origin_path.read_bytes() == origin_raw and stamp(origin_path) == origin_stamp
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py')) == origin['production_source_members']
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py')) == origin['permanent_test_members']
        for path, physical, raw in held:
            assert stamp(path) == physical and path.read_bytes() == raw and stamp(path) == physical
    prove()
    spec = importlib.util.spec_from_file_location('mock_current_ci_qualifier', HERE / 'qualify.py')
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        prove()


def discovery_fixture(module, monkeypatch, tmp_path):
    expected = ['mock.discovery::test_case_' + str(i) for i in range(10)]
    suffix = ['-B', '-m', 'pytest', '-q', '--import-mode=importlib', '--rootdir=.',
              '--junitxml=verification/discovery-retention-tests.xml', 'mock/test_discovery.py']
    sources = {'src/djai/mock_' + str(i) + '.py': str(i % 10) * 64 for i in range(128)}
    rows = [{'path': path, 'bytes': 0, 'sha256': sha} for path, sha in sorted(sources.items())]
    tests = ['tests/mock_' + str(i) + '.py' for i in range(127)]
    rows += [{'path': path, 'bytes': 0, 'sha256': 'a' * 64} for path in tests]
    epoch = {'schema': 'discovery-retention-current-canonical-epoch-v1',
             'status': 'retained_current_canonical_epoch', 'row_count': 255,
             'rows': rows, 'production_source_members': sorted(sources), 'permanent_test_members': tests}
    body = encoded(epoch)
    (tmp_path/'template.json').write_bytes(body)
    scope = {'status': 'reviewed_exact_current_source', 'expected_count': 10,
             'skip_exclusions': {}, 'case_ids': expected, 'child_command_suffix': suffix,
             'template_reference': {'path': 'template.json', 'bytes': len(body),
                                    'sha256': module.digest(body)}}
    policy = {'automatic_discovery_production': scope}
    (tmp_path/'POLICY.json').write_bytes(encoded(policy))
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    monkeypatch.setattr(module, 'HERE', tmp_path)
    suite = ET.Element('testsuite')
    for case in expected:
        cls, name = case.split('::')
        ET.SubElement(suite, 'testcase', classname=cls, name=name)
    folder = '.runtime/verification/guarded-' + '3' * 32
    guard = {'status': 'complete', 'returncode': 0, 'limits': dict(module.LIMITS),
             'source_inventory_unchanged': True, 'command': [CLOUD + '.venv/bin/python', *suffix],
             'source_hashes_at_launch': {CLOUD + path: sha for path, sha in sources.items()},
             'elapsed_seconds': 1., 'peak_process_tree_rss_mib': 100.,
             'minimum_sampled_available_memory_mib': 2048.,
             'stdout_sha256': module.digest(b'MOCK discovery stdout'),
             'stderr_sha256': module.digest(b'')}
    members = {'verification/discovery-retention-tests.xml': ET.tostring(suite),
               '.runtime/discovery-current-ci/CURRENT-EPOCH.json': body,
               folder + '/result.json': encoded(guard), folder + '/stdout.txt': b'MOCK discovery stdout',
               folder + '/stderr.txt': b''}
    return members, sources, policy, guard, folder, suite


def test_discovery_exact_current_guard_epoch_and_ten_pass(subject, monkeypatch, tmp_path):
    members, sources, policy, *_ = discovery_fixture(subject, monkeypatch, tmp_path)
    result = subject.automatic_discovery_checks(members, sources, policy)
    assert result['tests']['passed'] == 10 and result['tests']['excluded_skips'] == []
    assert result['epoch_sha256'] == subject.digest(members['.runtime/discovery-current-ci/CURRENT-EPOCH.json'])


def test_discovery_base_missing_required_step_refused(subject):
    for name in ('Base software (ubuntu-24.04)', 'Base software (windows-2022)'):
        required = subject.JOBS[name][1]
        assert 'Verify exact automatic discovery retention' in required
        job = {'steps': [{'name': step, 'status': 'completed', 'conclusion': 'success',
                         'started_at': '2026-10-10T00:00:00Z', 'completed_at': '2026-10-10T00:00:01Z'}
                        for step in ['Capture selected verification input authority', *required]
                        if step != 'Verify exact automatic discovery retention']}
        with pytest.raises(ValueError, match='Verify exact automatic discovery retention'):
            subject.step_checks(job, required)


def test_discovery_xml_without_guard_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, _, folder, _ = discovery_fixture(subject, monkeypatch, tmp_path)
    del members[folder + '/result.json']
    with pytest.raises(ValueError, match='guard'):
        subject.automatic_discovery_checks(members, sources, policy)


def test_discovery_guard_without_xml_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, *_ = discovery_fixture(subject, monkeypatch, tmp_path)
    del members['verification/discovery-retention-tests.xml']
    with pytest.raises(ValueError):
        subject.automatic_discovery_checks(members, sources, policy)


def test_discovery_changed_current_source_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, guard, folder, _ = discovery_fixture(subject, monkeypatch, tmp_path)
    guard['source_hashes_at_launch'][CLOUD + 'src/djai/mock_115.py'] = 'f' * 64
    members[folder + '/result.json'] = encoded(guard)
    with pytest.raises(ValueError, match='source authority'):
        subject.automatic_discovery_checks(members, sources, policy)


def test_discovery_changed_epoch_or_omitted_epoch_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, *_ = discovery_fixture(subject, monkeypatch, tmp_path)
    key = '.runtime/discovery-current-ci/CURRENT-EPOCH.json'
    genuine = members[key]
    epoch = json.loads(genuine)
    epoch['rows'].pop()
    members[key] = encoded(epoch)
    with pytest.raises(ValueError, match='epoch'):
        subject.automatic_discovery_checks(members, sources, policy)
    del members[key]
    with pytest.raises(ValueError, match='epoch'):
        subject.automatic_discovery_checks(members, sources, policy)


def test_discovery_same_count_replacement_identity_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, _, _, suite = discovery_fixture(subject, monkeypatch, tmp_path)
    next(suite.iter('testcase')).set('name', 'replacement_case')
    members['verification/discovery-retention-tests.xml'] = ET.tostring(suite)
    with pytest.raises(ValueError, match='membership'):
        subject.automatic_discovery_checks(members, sources, policy)


def test_discovery_skip_error_and_failure_each_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, *_ = discovery_fixture(subject, monkeypatch, tmp_path)
    original = members['verification/discovery-retention-tests.xml']
    for tag in ('skipped', 'failure', 'error'):
        suite = ET.fromstring(original)
        ET.SubElement(next(suite.iter('testcase')), tag, message='controlled disallowed outcome')
        members['verification/discovery-retention-tests.xml'] = ET.tostring(suite)
        with pytest.raises(ValueError):
            subject.automatic_discovery_checks(members, sources, policy)


def test_discovery_original_stream_and_command_tampering_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, guard, folder, _ = discovery_fixture(subject, monkeypatch, tmp_path)
    original = members[folder + '/stdout.txt']
    members[folder + '/stdout.txt'] = b'foreign bytes'
    with pytest.raises(ValueError, match='stream'):
        subject.automatic_discovery_checks(members, sources, policy)
    members[folder + '/stdout.txt'] = original
    guard['command'] += ['-k', 'one_case']
    members[folder + '/result.json'] = encoded(guard)
    with pytest.raises(ValueError, match='command'):
        subject.automatic_discovery_checks(members, sources, policy)


def test_discovery_historical_q_is_not_current_guard(subject, monkeypatch, tmp_path):
    members, sources, policy, _, folder, _ = discovery_fixture(subject, monkeypatch, tmp_path)
    del members[folder + '/result.json']
    members['historical/QUALIFIED.json'] = encoded({'status': 'qualified_actual_ten_controls', 'passed': 10})
    with pytest.raises(ValueError, match='guard'):
        subject.automatic_discovery_checks(members, sources, policy)
