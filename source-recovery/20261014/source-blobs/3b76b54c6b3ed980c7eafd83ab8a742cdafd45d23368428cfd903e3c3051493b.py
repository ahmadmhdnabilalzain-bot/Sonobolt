"""Read-only stdlib audit of retained failed full-suite metadata; no target imports."""
from pathlib import Path
import ast
from collections import Counter
import hashlib
import json
import os
import stat
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
HELD = {}


def stamp(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and not path.is_symlink()
    parents = []
    for p in path.parents:
        t = p.lstat()
        assert stat.S_ISDIR(t.st_mode) and not p.is_symlink()
        parents.append((str(p), t.st_dev, t.st_ino, t.st_mode))
    return ((s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
             s.st_mtime_ns, s.st_ctime_ns), tuple(parents))


def hold(relative):
    path = ROOT / relative
    before = stamp(path)
    with path.open('rb') as stream:
        f = os.fstat(stream.fileno())
        fd = (f.st_dev, f.st_ino, f.st_mode, f.st_nlink, f.st_size,
              f.st_mtime_ns, f.st_ctime_ns)
        assert fd[:6] == before[0][:6]
        raw = stream.read()
        f = os.fstat(stream.fileno())
        assert fd == (f.st_dev, f.st_ino, f.st_mode, f.st_nlink, f.st_size,
                      f.st_mtime_ns, f.st_ctime_ns)
    assert stamp(path) == before and len(raw) == before[0][4]
    prior = HELD.setdefault(relative, (before, raw))
    assert prior == (before, raw)
    return raw


def ref(relative):
    raw = hold(relative)
    return {'path': relative, 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def save(name, value):
    raw = json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False,
                     allow_nan=False).encode('utf-8') + b'\n'
    path = OUT / name
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert path.read_bytes() == raw
    print(json.dumps({'path': str(path), 'bytes': len(raw),
                      'sha256': hashlib.sha256(raw).hexdigest()}))


def main():
    prefix = '.runtime/DISCOVERY-FULLSUITE-PREPEND-'
    paths = {k: prefix + v for k, v in {
        'result': 'result.json', 'stdout': 'stdout.txt',
        'stderr': 'stderr.txt', 'junit': 'tests.xml'}.items()}
    records = {k: ref(v) for k, v in paths.items()}
    guard = json.loads(hold(paths['result']))
    assert guard['status'] == 'failed' and guard['returncode'] == 1
    expected_limits = {'process_tree_mib': 3072, 'available_floor_mib': 256,
                       'deadline_seconds': 600, 'minimum_launch_mib': 1536}
    assert guard['limits'] == expected_limits
    assert guard['output_directory'] == '/tmp/djai-guarded-verification/guarded-40a5d22d6ec4420da5d6c6a0d42f4cee'
    command = ['/workspaces/djai-engine/.venv/bin/python', '-B', '-m', 'pytest',
               '-q', '-vv', '-p', 'no:cacheprovider',
               '--basetemp=/tmp/djai-guarded-temp/discovery-fullsuite-ff8307d6aa804a7ab15ced1c43cc8394',
               '--junitxml=/tmp/djai-guarded-temp/discovery-fullsuite-ff8307d6aa804a7ab15ced1c43cc8394.xml', 'tests']
    assert guard['command'] == command
    tree = ET.fromstring(hold(paths['junit']))
    suites = list(tree.iter('testsuite'))
    assert len(suites) == 1
    cases = list(tree.iter('testcase'))
    ids = [(c.get('classname'), c.get('name')) for c in cases]
    assert len(ids) == len(set(ids)) == 1634
    counts = Counter()
    failures, skips = [], []
    for case in cases:
        outcome = [x for x in case if x.tag in ('failure', 'error', 'skipped')]
        assert len(outcome) <= 1
        row = {'classname': case.get('classname'), 'name': case.get('name')}
        kind = outcome[0].tag if outcome else 'passed'
        counts[kind] += 1
        if kind == 'skipped':
            skips.append(dict(row, message=outcome[0].get('message')))
        elif kind in ('failure', 'error'):
            node = outcome[0]
            text = node.text or ''
            assert '[Errno 28] No space left on device' in text
            if row['classname'] == 'tests.test_engine':
                assert row['name'] == 'test_silent_file_end_to_end_and_no_overwrite'
                assert 'cache.py:116' in text and 'cache.py:74' in text
                location = 'default_analysis_cache_parent_mkdir'
                reached = 'analyze reached cache.put; later test assertions/export were not reached'
            else:
                assert row['classname'] in ('tests.test_loop_regions', 'tests.test_loop_integration')
                assert 'loop_regions.py:159' in text and 'mkdtemp' in text
                location = 'explicit_loop_scratch_temporary_directory_mkdir'
                reached = 'scratch directory creation failed before decode; integration setup errors precede test bodies'
            failures.append(dict(row, outcome=kind, cause='ENOSPC',
                failing_operation=location, reached_scope=reached,
                message=node.get('message'), traceback_utf8_bytes=len(text.encode('utf-8')),
                traceback_sha256=hashlib.sha256(text.encode('utf-8')).hexdigest()))
    assert dict(counts) == {'passed': 1602, 'failure': 22, 'error': 5, 'skipped': 5}
    assert {k: int(suites[0].get(k)) for k in ('tests', 'failures', 'errors', 'skipped')} == {
        'tests': 1634, 'failures': 22, 'errors': 5, 'skipped': 5}
    assert b'22 failed, 1602 passed, 5 skipped, 5 errors in 229.56s' in hold(paths['stdout'])
    assert hold(paths['stderr']) == b''
    prior_path = '.runtime/natural-analysis-queue-preparation/integrity-fixture-verification-preparation/QUALIFIED.json'
    prior_ref = ref(prior_path)
    assert prior_ref['sha256'] == 'c761f557c97d6af513ea732013d6f3a5debee642651d1a00bf79d3dab3a4f34b'
    assert skips == json.loads(hold(prior_path))['skips']
    source_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    test_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    assert len(source_members) == 116 and len(test_members) == 126
    source_refs = [ref(p) for p in source_members]
    launch = guard['source_hashes_at_launch']
    assert launch == {'/workspaces/djai-engine/' + r['path']: r['sha256'] for r in source_refs}
    automatic = next(r for r in source_refs if r['path'] == 'src/djai/automatic_analysis.py')
    assert automatic['bytes'] == 85159 and automatic['sha256'] == '2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'
    test_refs = [ref(p) for p in test_members]
    test_functions = {Path(r['path']).stem: {n.name for n in ast.walk(ast.parse(hold(r['path'])))
                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))} for r in test_refs}
    for classname, name in ids:
        module = classname.split('.')[1]
        assert name.split('[', 1)[0] in test_functions[module], (classname, name)
    missing = [name for name in ('stdout_sha256', 'stderr_sha256', 'source_inventory_after',
               'source_inventory_unchanged', 'cleanup') if name not in guard]
    assert len(missing) == 5
    report = {
        'schema': 'discovery-fullsuite-prepend-failed-qualified-v1',
        'status': 'qualified_actual_failed_full_permanent_suite_enospc_only',
        'scope': 'Independent stdlib audit of root-retained original metadata. No project imports, tests, DSP, cloud or source changes.',
        'raw_records': records, 'original_guard': guard,
        'outcome': {'tests': 1634, 'passed': 1602, 'failed': 22, 'errors': 5, 'skipped': 5},
        'unique_case_identity_count': len(ids), 'case_identity_sequence_sha256': hashlib.sha256(canonical(ids)).hexdigest(),
        'junit_suite_attributes': suites[0].attrib, 'failed_cases': failures,
        'failure_group_counts': dict(Counter(r['failing_operation'] for r in failures)),
        'all_27_failure_or_error_nodes_contain_original_errno28': True,
        'other_terminal_failure_causes_observed': [],
        'skips': skips, 'skip_identity_and_reason_sequence_matches_prior': True,
        'prior_skip_comparison_only_reference': prior_ref,
        'source_audit': {'launch_production_count': 116, 'launch_hashes_equal_current_local_sources': True,
            'automatic_analysis_reference': automatic, 'local_source_rows': source_refs,
            'current_local_permanent_test_count': 126, 'current_local_test_rows': test_refs,
            'all_actual_case_function_names_present_in_current_test_ast': True,
            'local_test_bytes_are_not_an_invented_original_cloud_test_inventory': True},
        'producer_fields_absent_and_not_backfilled': missing,
        'independent_local_stream_hashes_only': {k: records[k] for k in ('stdout', 'stderr')},
        'proof_limits': ['No original producer stream hashes or post-inventory exist in this failed guard.',
            'Local held-byte reproof is not a fresh cloud physical proof or cloud postflight.',
            'All failing/error traces report storage exhaustion; this does not establish that their later assertions would pass.',
            'No full-suite success, musical/natural accuracy, new CI result, activation or merge credit.'],
        'review_script_reference': ref('.runtime/discovery-fullsuite-prepend-actual-independent/review_metadata.py')}
    for path in list(HELD):
        hold(path)
    assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')) == source_members
    assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')) == test_members
    save('FAILED-QUALIFIED.json', report)


if __name__ == '__main__':
    main()
