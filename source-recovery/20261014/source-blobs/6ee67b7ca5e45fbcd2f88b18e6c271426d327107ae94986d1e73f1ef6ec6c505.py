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
                              'test_current_gate_controls.py')]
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


def pyin_fixture(module, monkeypatch, tmp_path):
    expected = ['mock.production::test_case_' + str(i) for i in range(28)]
    suffix = ['-B', '-m', 'pytest', '-q', '--import-mode=importlib',
              '--junitxml=verification/pyin-production-tests.xml', 'mock/test_production.py']
    scope = {'status': 'reviewed_exact_current_source', 'mode': 'DJAI_PYIN_CANONICAL=1',
             'expected_count': 28, 'skip_exclusions': {}, 'case_ids': expected,
             'child_command_suffix': suffix}
    policy = {'pyin_production': scope}
    (tmp_path / 'POLICY.json').write_bytes(encoded(policy))
    monkeypatch.setattr(module, 'HERE', tmp_path)
    sources = {'src/djai/mock_' + str(i) + '.py': str(i % 10) * 64 for i in range(128)}
    suite = ET.Element('testsuite')
    for case in expected:
        cls, name = case.split('::')
        ET.SubElement(suite, 'testcase', classname=cls, name=name)
    folder = '.runtime/verification/guarded-' + '2' * 32
    guard = {'status': 'complete', 'returncode': 0, 'limits': dict(module.LIMITS),
             'source_inventory_unchanged': True,
             'command': [CLOUD + '.venv/bin/python', *suffix],
             'source_hashes_at_launch': {CLOUD + p: sha for p, sha in sources.items()},
             'elapsed_seconds': 1.0, 'peak_process_tree_rss_mib': 100.0,
             'minimum_sampled_available_memory_mib': 2048.0,
             'stdout_sha256': module.digest(b'MOCK control stdout\n'),
             'stderr_sha256': module.digest(b'')}
    members = {'verification/pyin-production-tests.xml': ET.tostring(suite),
               folder + '/result.json': encoded(guard),
               folder + '/stdout.txt': b'MOCK control stdout\n', folder + '/stderr.txt': b''}
    return members, sources, policy, guard, folder, suite


def test_mock_exact_canonical28_requires_original_guard_and_zero_other(subject, monkeypatch, tmp_path):
    members, sources, policy, *_ = pyin_fixture(subject, monkeypatch, tmp_path)
    observed = subject.pyin_production_checks(members, sources, policy)
    assert observed['tests']['passed'] == 28 and observed['tests']['excluded_skips'] == []
    assert observed['subject_mode'] == 'DJAI_PYIN_CANONICAL=1'


def test_successful_base_job_without_pyin_step_refused(subject):
    name = 'Base software (ubuntu-24.04)'
    required = subject.JOBS[name][1]
    job = {'steps': [{'name': step, 'status': 'completed', 'conclusion': 'success',
                      'started_at': '2026-10-10T00:00:00Z', 'completed_at': '2026-10-10T00:00:01Z'}
                     for step in ['Capture selected verification input authority', *required]
                     if step != 'Verify exact pYIN production connection']}
    with pytest.raises(ValueError, match='Verify exact pYIN production connection'):
        subject.step_checks(job, required)


def test_pyin_junit_without_its_guard_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, _, folder, _ = pyin_fixture(subject, monkeypatch, tmp_path)
    del members[folder + '/result.json']
    with pytest.raises(ValueError, match='guard'):
        subject.pyin_production_checks(members, sources, policy)


def test_pyin_guard_without_junit_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, *_ = pyin_fixture(subject, monkeypatch, tmp_path)
    del members['verification/pyin-production-tests.xml']
    with pytest.raises(ValueError):
        subject.pyin_production_checks(members, sources, policy)


def test_pyin_guard_missing_one_current_source_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, guard, folder, _ = pyin_fixture(subject, monkeypatch, tmp_path)
    del guard['source_hashes_at_launch'][CLOUD + 'src/djai/mock_115.py']
    members[folder + '/result.json'] = encoded(guard)
    with pytest.raises(ValueError, match='source authority'):
        subject.pyin_production_checks(members, sources, policy)


def test_canonical28_skip_is_not_a_pass(subject, monkeypatch, tmp_path):
    members, sources, policy, _, _, suite = pyin_fixture(subject, monkeypatch, tmp_path)
    ET.SubElement(next(suite.iter('testcase')), 'skipped', message='optional implementation')
    members['verification/pyin-production-tests.xml'] = ET.tostring(suite)
    with pytest.raises(ValueError, match='skip'):
        subject.pyin_production_checks(members, sources, policy)


def test_same_count_replacement_pyin_identity_refused(subject, monkeypatch, tmp_path):
    members, sources, policy, _, _, suite = pyin_fixture(subject, monkeypatch, tmp_path)
    next(suite.iter('testcase')).set('name', 'test_other')
    members['verification/pyin-production-tests.xml'] = ET.tostring(suite)
    with pytest.raises(ValueError, match='membership'):
        subject.pyin_production_checks(members, sources, policy)


def current_packet_fixture(module, monkeypatch, tmp_path):
    """Mock git-show backend only; actual parser/closure checks consume all full rows."""
    blobs = {}
    def row(path, raw):
        blobs[path] = raw
        local = tmp_path / path; local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(raw)
        return {'path': path, 'bytes': len(raw), 'sha256': module.digest(raw)}
    code = [row('src/djai/mock_' + str(i) + '.py', ('current source ' + str(i)).encode()) for i in range(128)]
    tests = [row('tests/test_mock_' + str(i) + '.py', ('permanent test ' + str(i)).encode()) for i in range(127)]
    code.sort(key=lambda x: x['path']); tests.sort(key=lambda x: x['path'])
    old_rows = [{'path': 'historical/file_' + str(i), 'bytes': 1, 'sha256': '1' * 64} for i in range(341)]
    literal = [{'path': 'literal/file_' + str(i), 'bytes': 1, 'sha256': '2' * 64} for i in range(22)]
    old = {'schema': 'adjacent-set-portable-ci-publication-v1', 'original_closure_count': 341,
           'original_closure': old_rows, 'literal_metadata': literal, 'replay_targets': [],
           'native_backend': {'scope': 'MOCK unchanged native statement'}}
    historical = row('development/adjacent-set-ci-admission-candidate/PUBLICATION-MANIFEST.json', encoded(old))
    scopes = {scope: {'case_ids': ['mock.tests::test_' + str(i) for i in range(count)],
                      'node_ids': ['mock/test.py::test_' + str(i) for i in range(count)]}
              for scope, count in module.ADJACENT_SCOPES.items()}
    manifest = {'schema': 'pyin-current-source-adjacent-ci-publication-v1',
                'status': 'reviewed_current_source_only_not_executed',
                'current_closure_count': 255, 'current_closure': copy.deepcopy(code + tests),
                'code_files': code, 'test_files': tests, 'published_metadata': [], 'packet_files': [],
                'production_members': [r['path'] for r in code], 'permanent_test_members': [r['path'] for r in tests],
                'historical_manifest_reference': historical, 'historical_original_closure_count': 341,
                'historical_original_closure': old_rows, 'literal_metadata': literal,
                'replay_targets': [], 'native_backend': old['native_backend'], 'scopes': scopes}
    ref = row('development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json', encoded(manifest))
    policy = {'adjacent_publication_manifest': ref, 'historical_adjacent_publication_manifest': historical,
              'adjacent_current_shape': {'schema': manifest['schema'], 'current_closure_count': 255,
                                         'code_files_count': 128}, 'adjacent_scopes': scopes}
    def mock_git(argv, **kwargs):
        assert argv[:2] == ['git', 'show'] and kwargs['cwd'] == tmp_path
        sha, path = argv[2].split(':', 1); assert sha == 'a' * 40
        return SimpleNamespace(returncode=0 if path in blobs else 1, stdout=blobs.get(path, b''), stderr=b'')
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    monkeypatch.setattr(module.subprocess, 'run', mock_git)
    return manifest, policy, {r['path']: r['sha256'] for r in code}, row


def reseal_packet(manifest, policy, save):
    policy['adjacent_publication_manifest'] = save(policy['adjacent_publication_manifest']['path'], encoded(manifest))


def test_mock_current_full116_packet_preserves_historical341_separately(subject, monkeypatch, tmp_path):
    manifest, policy, sources, _ = current_packet_fixture(subject, monkeypatch, tmp_path)
    observed = subject.committed_adjacent_packet('a' * 40, policy, sources)
    assert observed == manifest and len(observed['current_closure']) == 255
    assert len(observed['historical_original_closure']) == 341


def test_current116_closure_omission_with_fixed_count_refused(subject, monkeypatch, tmp_path):
    manifest, policy, sources, save = current_packet_fixture(subject, monkeypatch, tmp_path)
    manifest['current_closure'][0] = copy.deepcopy(manifest['historical_original_closure'][0])
    reseal_packet(manifest, policy, save)
    with pytest.raises(ValueError, match='omitted'):
        subject.committed_adjacent_packet('a' * 40, policy, sources)


def test_stale_historical_canonical_bytes_cannot_be_current(subject, monkeypatch, tmp_path):
    manifest, policy, sources, save = current_packet_fixture(subject, monkeypatch, tmp_path)
    stale = manifest['current_closure'][0]
    stale.update(bytes=1, sha256='1' * 64)
    manifest['code_files'][0] = copy.deepcopy(stale)
    reseal_packet(manifest, policy, save)
    with pytest.raises(ValueError, match='blob identity'):
        subject.committed_adjacent_packet('a' * 40, policy, sources)
