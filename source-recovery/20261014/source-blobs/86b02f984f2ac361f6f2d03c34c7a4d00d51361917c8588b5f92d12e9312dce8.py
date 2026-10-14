"""Root-only one-use verification of the exactly installed canonical queue epoch."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys

ROOT = Path('/workspaces/djai-engine')
EPOCH = {'path': '.runtime/natural-analysis-queue-preparation/canonical-verification-preparation/EXPECTED-AFTER-EPOCH.json', 'bytes': 61111, 'sha256': 'ea96e9893c7660ec34b762be022ee3ce9e44eae39220e260a3acb57384702e19'}
MANIFEST = {'path': '.runtime/natural-analysis-queue-preparation/canonical-verification-preparation/canonical_ten/CONTROL-MANIFEST.json', 'bytes': 5527, 'sha256': 'cc0cee2d3a71c84f5a2fce0cb84cc11d134b640f2ab2e8de4b2673ce34e8a537'}
PLAN = {'path': '.runtime/natural-analysis-queue-preparation/canonical-installation-preparation/INSTALLATION-MANIFEST.json', 'bytes': 18663, 'sha256': 'f3274d91df95bdbc566c5f166c86483c09dcccd7973f1ab2f63bdc2e9e360253'}
INSTALLER = {'path': '.runtime/natural-analysis-queue-preparation/canonical-installation-preparation/install_queue_once.py', 'bytes': 20021, 'sha256': '7d7da914e16795eb0e7463d67e9e0ee5323860c6f934aff07d0b5298a435d41c'}
PROPOSAL = {'path': '.runtime/natural-analysis-queue-preparation/canonical-integration-proposal/SOURCE-PROPOSAL.json', 'bytes': 4837, 'sha256': '1bf243ef1e82ca0a237a0e1ba0ad4bedec38917b7f276579c859d4c005ff77af'}
REVIEW = {'path': '.runtime/natural-analysis-queue-independent/CANONICAL-INTEGRATION-SOURCE-REVIEW.json', 'bytes': 5178, 'sha256': 'ac226b2f7b535639aa17432fb5a60105540adb0b41b2159b05bfba8680cf6786'}
PRIVATE_Q = {'bytes': 13401, 'path': '.runtime/natural-analysis-queue-preparation/failure-journal-successor/QUALIFIED.json', 'sha256': 'd671101e0de63a98c2d4684657cac70ab78909dc3c9efbd896b267726f7b3ac2'}
SELF = '.runtime/natural-analysis-queue-preparation/canonical-verification-preparation/canonical_ten/dispatch_once.py'
SCOPE = 'canonical_ten'
ATTEMPT = '2c9751e3394048aa81f8ed7b433222dc'
EXPECTED = ['/workspaces/djai-engine/.venv/bin/python', '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', '/workspaces/djai-engine/.venv/bin/python', '-B', '-m', 'pytest', '-q', 'tests/test_analysis_obligation_queue.py::test_q1_deferred_first_stems_is_revisited_without_worker_replay', 'tests/test_analysis_obligation_queue.py::test_q2_pool_reserves_other_startups_and_charges_only_actual_time', 'tests/test_analysis_obligation_queue.py::test_q3_discovery_and_final_resource_callbacks_consume_original_grant', 'tests/test_analysis_obligation_queue.py::test_q4_dependency_terminal_failures_and_deferred_prerequisites_are_distinct', 'tests/test_analysis_obligation_queue.py::test_q5_insufficient_pool_is_finite_explicit_and_launches_no_partial_obligation', 'tests/test_analysis_obligation_queue.py::test_q6_fatal_worker_failure_is_never_retried_or_converted_to_partial_success', 'tests/test_analysis_obligation_queue.py::test_q7_late_second_map_observer_cannot_change_first_original_source', 'tests/test_analysis_obligation_queue.py::test_q8_both_obligation_sets_settle_before_any_final_map_is_published', 'tests/test_analysis_obligation_queue.py::test_q9_genuine_create_mix_retains_both_closures_before_planning', 'tests/test_analysis_obligation_queue.py::test_q10_duplicate_uploads_remain_distinct_and_last_write_cannot_reset_deadline', '--basetemp=/workspaces/djai-engine/.runtime/verification-workspaces/queue-canonical_ten-2c9751e3394048aa81f8ed7b433222dc', '--junitxml=/workspaces/djai-engine/.runtime/cloud-reports/queue-canonical_ten-2c9751e3394048aa81f8ed7b433222dc.xml']
ENVIRONMENT = {'DJAI_QUEUE_TEST_MODE': 'canonical', 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONPATH': '/workspaces/djai-engine/src'}
PATHS = {'basetemp': '/workspaces/djai-engine/.runtime/verification-workspaces/queue-canonical_ten-2c9751e3394048aa81f8ed7b433222dc', 'junit': '/workspaces/djai-engine/.runtime/cloud-reports/queue-canonical_ten-2c9751e3394048aa81f8ed7b433222dc.xml', 'reservation': '/workspaces/djai-engine/.runtime/cloud-reports/queue-canonical_ten-2c9751e3394048aa81f8ed7b433222dc.xml.dispatch.json'}
RECEIPT = '.runtime/natural-analysis-queue-preparation/canonical-installation-preparation/attempt-87efdbb30e7e48cc83b86b74de558902/INSTALLED.json'
LIMITS = {'deadline_seconds': 600, 'process_tree_mib': 3072, 'available_floor_mib': 256, 'minimum_launch_mib': 1536}
EXPECTED_CASES = ['test_q1_deferred_first_stems_is_revisited_without_worker_replay', 'test_q2_pool_reserves_other_startups_and_charges_only_actual_time', 'test_q3_discovery_and_final_resource_callbacks_consume_original_grant', 'test_q4_dependency_terminal_failures_and_deferred_prerequisites_are_distinct', 'test_q5_insufficient_pool_is_finite_explicit_and_launches_no_partial_obligation', 'test_q6_fatal_worker_failure_is_never_retried_or_converted_to_partial_success', 'test_q7_late_second_map_observer_cannot_change_first_original_source', 'test_q8_both_obligation_sets_settle_before_any_final_map_is_published', 'test_q9_genuine_create_mix_retains_both_closures_before_planning', 'test_q10_duplicate_uploads_remain_distinct_and_last_write_cannot_reset_deadline']


def parents(path):
    rows = []
    for node in [path, *path.parents]:
        s = node.lstat()
        assert stat.S_ISDIR(s.st_mode) and node.resolve(strict=True) == node
        rows.append((str(node),s.st_dev,s.st_ino,s.st_mode))
    return tuple(rows)


def fields(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,
            s.st_mtime_ns,s.st_ctime_ns)


def physical(path):
    return fields(path.lstat()),parents(path.parent)


def read(path, size, digest):
    assert type(size) is int and 0 <= size <= 16*1024*1024
    assert type(digest) is str and len(digest) == 64 and all(c in '0123456789abcdef' for c in digest)
    identity = physical(path)
    assert stat.S_ISREG(identity[0][2]) and identity[0][3] == 1
    assert path.resolve(strict=True) == path
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == identity[0]
        raw = stream.read(size+1)
        assert fields(os.fstat(stream.fileno())) == identity[0]
    assert physical(path) == identity
    assert (len(raw),hashlib.sha256(raw).hexdigest()) == (size,digest)
    return identity,raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-bytes',type=int,required=True)
    parser.add_argument('--self-sha256',required=True)
    parser.add_argument('--installation-bytes',type=int,required=True)
    parser.add_argument('--installation-sha256',required=True)
    args = parser.parse_args()
    assert sys.platform == 'linux' and sys.version_info[:2] == (3,11) and Path.cwd() == ROOT
    held = {}
    def hold(row):
        assert set(row) == {'path','bytes','sha256'}
        rel = PurePosixPath(row['path'])
        assert not rel.is_absolute() and '..' not in rel.parts and '\\' not in row['path']
        assert rel.as_posix() == row['path']
        path = ROOT/row['path']
        identity,raw = read(path,row['bytes'],row['sha256'])
        if path in held:
            assert held[path] == (identity,raw,row)
        else:
            held[path] = (identity,raw,row)
        return raw
    own = Path(__file__).absolute()
    assert own == ROOT/SELF
    self_row = {'path':SELF,'bytes':args.self_bytes,'sha256':args.self_sha256}
    hold(self_row)
    epoch = json.loads(hold(EPOCH)); manifest = json.loads(hold(MANIFEST))
    plan = json.loads(hold(PLAN)); hold(INSTALLER); hold(PROPOSAL); hold(REVIEW); hold(PRIVATE_Q)
    assert epoch['schema'] == 'queue-canonical-expected-after-epoch-v1'
    assert epoch['status'] == 'prospective_exact_after_bytes_requires_actual_installation'
    assert epoch['counts'] == {'source':116,'permanent_tests':126,'scripts':53,'pyproject':1}
    assert len(epoch['rows']) == epoch['row_count'] == len({r['path'] for r in epoch['rows']}) == 296
    assert epoch['installation_manifest_reference'] == PLAN and epoch['source_proposal_reference'] == PROPOSAL
    for row in epoch['rows']:hold(row)
    assert manifest['schema'] == 'queue-canonical-postinstall-verification-command-v1'
    assert manifest['status'] == 'prospective_source_only_requires_root_pinned_actual_installation'
    assert manifest['scope'] == SCOPE and manifest['attempt'] == ATTEMPT
    assert manifest['parent_argv'] == EXPECTED and manifest['environment'] == ENVIRONMENT
    assert manifest['limits'] == LIMITS and manifest['CPU_threads'] == 2 and manifest['cwd'] == str(ROOT)
    assert manifest['expected_after_epoch_reference'] == EPOCH
    assert manifest['installation_manifest_reference'] == PLAN and manifest['installer_reference'] == INSTALLER
    assert manifest['proposal_reference'] == PROPOSAL and manifest['proposal_review_reference'] == REVIEW
    assert manifest['private_qualification_reference'] == PRIVATE_Q
    assert manifest['installation_receipt_path'] == RECEIPT and manifest['one_use_paths'] == PATHS
    assert manifest['expected_case_names'] == EXPECTED_CASES
    assert manifest['failure_is_green'] is manifest['natural_acceptance'] is manifest['merge_clearance'] is False
    assert EXPECTED[:7] == [str(ROOT/'.venv/bin/python'),'-B','scripts/run_guarded_check.py','--minimum-launch-mib','1536','--',str(ROOT/'.venv/bin/python')]
    assert EXPECTED[7:11] == ['-B','-m','pytest','-q']
    if SCOPE == 'canonical_ten':
        assert len(EXPECTED_CASES) == len(set(EXPECTED_CASES)) == manifest['expected_count'] == 10
        assert EXPECTED[11:-2] == ['tests/test_analysis_obligation_queue.py::'+n for n in EXPECTED_CASES]
        assert manifest['expected_classname'] == 'tests.test_analysis_obligation_queue'
    else:
        assert SCOPE == 'full_permanent_suite' and EXPECTED[11:-2] == ['tests']
        assert EXPECTED_CASES is manifest['expected_count'] is None and manifest['full_suite_no_filters'] is True
    assert EXPECTED[-2:] == ['--basetemp='+PATHS['basetemp'],'--junitxml='+PATHS['junit']]
    receipt_row = {'path':RECEIPT,'bytes':args.installation_bytes,'sha256':args.installation_sha256}
    receipt = json.loads(hold(receipt_row))
    assert receipt['schema'] == 'queue-canonical-four-target-installation-receipt-v1'
    assert receipt['status'] == 'canonical_sources_installed_fresh_controls_and_natural_pilot_pending'
    assert receipt['attempt'] == plan['attempt'] and receipt['installation_manifest'] == PLAN
    assert receipt['source_proposal'] == PROPOSAL and receipt['installed'] == [e['after'] for e in plan['entries']]
    assert receipt['installed'] == epoch['changed_canonical_rows']
    assert (receipt['source_members'],receipt['permanent_python_files_before'],receipt['permanent_python_files']) == (116,125,126)
    assert receipt['tests_executed'] is receipt['ci_execution'] is receipt['workflow_installed'] is receipt['merge_clearance'] is False
    owners = receipt['published_original_owners']
    assert len(owners) == 4 and {v['path'] for v in owners} == {str(ROOT/e['target']) for e in plan['entries']}
    for row in owners:
        original = held[Path(row['path'])][0]
        assert row['physical'] == list(original[0]) and row['parents'] == [list(x) for x in original[1]]
    backups = receipt['original_backups']; assert len(backups) == 3
    backup_root = (ROOT/RECEIPT).parent
    for index,row in enumerate(backups):
        path = Path(row['path']); assert path == backup_root/(str(index).zfill(2)+'-original.txt')
        old = plan['entries'][index]['before']; assert old is not None
        assert (row['bytes'],row['sha256']) == (old['bytes'],old['sha256'])
        hold({'path':path.relative_to(ROOT).as_posix(),'bytes':row['bytes'],'sha256':row['sha256']})
        original = held[path][0]
        assert row['physical'] == list(original[0]) and row['parents'] == [list(x) for x in original[1]]
    def members():
        return (sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')),
                sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')),
                sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'scripts').rglob('*.py')))
    expected_members = (epoch['production_members'],epoch['permanent_test_members'],epoch['script_members'])
    assert tuple(map(len,expected_members)) == (116,126,53) and members() == expected_members
    basetemp,junit,reservation = (Path(PATHS[k]) for k in ('basetemp','junit','reservation'))
    assert reservation == Path(str(junit)+'.dispatch.json')
    assert all(p.is_absolute() and p.is_relative_to(ROOT/'.runtime') for p in (basetemp,junit,reservation))
    temp_parents = parents(basetemp.parent); junit_parents = parents(junit.parent)
    assert not any(os.path.lexists(p) for p in (basetemp,junit,reservation)), 'One-use path exists; no replay or deletion'
    environment = dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_','NUMBA_')):environment.pop(key)
    for key in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT'):environment.pop(key,None)
    environment.update(ENVIRONMENT)
    payload = (json.dumps({'status':'reserved_before_guard_dispatch','scope':SCOPE,'argv':EXPECTED,
        'source_epoch':EPOCH,'manifest':MANIFEST,'operator':self_row,'installation_receipt':receipt_row,
        'expected_count':manifest['expected_count'],'failure_is_green':False,'natural_acceptance':False},sort_keys=True)+'\n').encode()
    with reservation.open('xb') as stream:
        original = fields(os.fstat(stream.fileno()))
        assert stat.S_ISREG(original[2]) and original[3] == 1
        assert fields(reservation.lstat()) == original and parents(reservation.parent) == junit_parents
        stream.write(payload);stream.flush();os.fsync(stream.fileno())
        written = fields(os.fstat(stream.fileno()));assert written[:4] == original[:4]
        print(json.dumps({'scope':SCOPE,'argv':EXPECTED,'source_epoch':EPOCH,'expected_count':manifest['expected_count'],
            'actual_collected_count':None,'failure_is_green':False,'natural_acceptance':False}),flush=True)
        for path,(identity,raw,row) in held.items():
            assert physical(path) == identity
            current,current_raw = read(path,row['bytes'],row['sha256'])
            assert current == identity and current_raw == raw
        assert fields(os.fstat(stream.fileno())) == written and fields(reservation.lstat()) == written
        reservation_identity,actual = read(reservation,len(payload),hashlib.sha256(payload).hexdigest())
        assert reservation_identity[0] == written and actual == payload
        assert parents(basetemp.parent) == temp_parents and parents(junit.parent) == junit_parents
        assert not os.path.lexists(basetemp) and not os.path.lexists(junit)
        assert members() == expected_members
        assert fields(os.fstat(stream.fileno())) == written and fields(reservation.lstat()) == written
        os.execvpe(EXPECTED[0],EXPECTED,environment)


if __name__ == '__main__':
    main()
