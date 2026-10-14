"""One-use legacy queue RED10 operator. No queue implementation activation."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = '.runtime/natural-analysis-queue-preparation/current-red/SOURCE-FREEZE.json'
FREEZE_BYTES = 44232
FREEZE_SHA = '4001f2c8786375941c3b91515b7bbaf4c0df0c252e2716aa19d9116dbb584e56'
MANIFEST = ROOT / '.runtime/natural-analysis-queue-preparation/current-red/CONTROL-MANIFEST.json'

def parents(path):
    result = []
    for node in [path, *path.parents]:
        item = node.lstat()
        assert stat.S_ISDIR(item.st_mode) and node.resolve(strict=True) == node
        result.append((str(node), item.st_dev, item.st_ino, item.st_mode))
    return result

def read(path, size, digest, *, decode=True):
    ancestry = parents(path.parent)
    first = path.lstat()
    assert stat.S_ISREG(first.st_mode) and first.st_nlink == 1
    assert path.resolve(strict=True) == path
    fields = lambda item: (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                           item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == fields(first)
        body = stream.read(size + 1)
        assert fields(os.fstat(stream.fileno())) == fields(first)
    assert fields(path.lstat()) == fields(first) and parents(path.parent) == ancestry
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    return json.loads(body) if decode else body

def physical(path):
    item = path.lstat()
    return (item.st_dev,item.st_ino,item.st_mode,item.st_nlink,
            item.st_size,item.st_mtime_ns,item.st_ctime_ns,parents(path.parent))

inputs = [
    (ROOT / 'scripts/run_guarded_check.py', 5768, '065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e'),
    (ROOT / '.runtime/preflight_frozen_source_owned.py', 1378, '1ab217f5e8be78ff562e9b23b0195e6a827f1e9b38b6e1c90cde5802ecd6505d'),
    (ROOT / FREEZE, FREEZE_BYTES, FREEZE_SHA),
    (MANIFEST, 8882, '0035ec08a614273f7241dbf5918f3ae4a992f39218e3ac44aa2c76937d32d3e3')]
held = {}
for path,size,digest in inputs:
    original = physical(path)
    raw = read(path,size,digest,decode=False)
    assert physical(path) == original
    held[path] = (original,raw,size,digest)
subprocess.run([str(ROOT / '.venv/bin/python'),'-I','-B',
    '.runtime/preflight_frozen_source_owned.py',str(ROOT),FREEZE,
    str(FREEZE_BYTES),FREEZE_SHA,'263'],check=True)
manifest = json.loads(held[MANIFEST][1])
assert manifest['schema'] == 'natural-analysis-queue-current-legacy-red-ten-controls-v1'
assert manifest['status'] == 'source_only_pending_root_legacy_RED'
assert manifest['purpose'] == 'controlled_software_scheduling_diagnosis_original_sequential_pair'
assert manifest['mode'] == 'legacy' and manifest['expected_count'] == 10
assert manifest['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,
    'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['CPU_threads'] == 2
assert manifest['canonical_activation'] is False and manifest['merge_clearance'] is False
assert manifest['natural_acceptance'] is False and manifest['proposed_mode_dispatch_authorized'] is False
assert manifest['implementation_changes_before_RED'] is False and manifest['xfail_or_skip_added'] is False
assert manifest['source_predicted_RED'] is True and manifest['failure_is_green'] is False
names = ['test_q1_deferred_first_stems_is_revisited_without_worker_replay', 'test_q2_pool_reserves_other_startups_and_charges_only_actual_time', 'test_q3_discovery_and_final_resource_callbacks_consume_original_grant', 'test_q4_dependency_terminal_failures_and_deferred_prerequisites_are_distinct', 'test_q5_insufficient_pool_is_finite_explicit_and_launches_no_partial_obligation', 'test_q6_fatal_worker_failure_is_never_retried_or_converted_to_partial_success', 'test_q7_late_second_map_observer_cannot_change_first_original_source', 'test_q8_both_obligation_sets_settle_before_any_final_map_is_published', 'test_q9_genuine_create_mix_retains_both_closures_before_planning', 'test_q10_duplicate_uploads_remain_distinct_and_last_write_cannot_reset_deadline']
file = '.runtime/natural-analysis-queue-preparation/current-red/tests/test_analysis_obligation_queue.py'
assert manifest['expected_cases'] == [{'classname':'tests.test_analysis_obligation_queue','name':n} for n in names]
assert manifest['node_ids'] == [file+'::'+n for n in names]
basetemp = '/workspaces/djai-engine/.runtime/verification-workspaces/natural-analysis-queue-red10-cf33c7caee9a405297a6612a6b672ebc'
junit = '/workspaces/djai-engine/.runtime/cloud-reports/natural-analysis-queue-red10-cf33c7caee9a405297a6612a6b672ebc.xml'
child = [str(ROOT / '.venv/bin/python'),'-B','-m','pytest','-q','-p','no:cacheprovider',
    '--import-mode=importlib','-c','/workspaces/djai-engine/.runtime/natural-analysis-queue-preparation/current-red/pytest.ini',
    *[str(ROOT/file)+'::'+n for n in names],'--basetemp='+basetemp,'--junitxml='+junit]
assert manifest['command'] == child and manifest['cwd'] == str(ROOT)
assert manifest['one_use'] == {'attempt_id':'cf33c7caee9a405297a6612a6b672ebc',
    'basetemp':basetemp,'junit':junit,'created':False}
for target in (basetemp,junit):
    path = Path(target)
    assert path.is_absolute() and path.is_relative_to(ROOT / '.runtime')
    parents(path.parent)
    assert not os.path.lexists(path),'One-use output exists; refuse replay'
assert manifest['environment'] == {'PYTHONPATH':'/workspaces/djai-engine/src',
    'PYTHONDONTWRITEBYTECODE':'1','DJAI_QUEUE_TEST_MODE':'legacy'}
expected = [str(ROOT / '.venv/bin/python'),'-B','scripts/run_guarded_check.py',
    '--minimum-launch-mib','1536','--',*child]
environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
environment.update(manifest['environment'])
reservation = Path(junit+'.dispatch.json')
ancestry = parents(reservation.parent)
payload = (json.dumps({'freeze':FREEZE_SHA,'expected_count':10,'argv':expected,
    'source_predicted_RED':True,'failure_is_green':False,'canonical_activation':False,
    'natural_acceptance':False,'merge_clearance':False},sort_keys=True)+'\n').encode()
with reservation.open('xb') as stream:
    original = os.fstat(stream.fileno())
    fields = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(original.st_mode) and original.st_nlink == 1
    assert fields(reservation.lstat()) == fields(original) and parents(reservation.parent) == ancestry
    stream.write(payload);stream.flush();os.fsync(stream.fileno())
    written = os.fstat(stream.fileno())
    assert fields(written)[:4] == fields(original)[:4]
    print(json.dumps({'scope':'one legacy sequential-pair software RED10',
        'source_freeze':FREEZE_SHA,'expected_count':10,'argv':expected,
        'failure_is_green':False,'canonical_activation':False,'natural_acceptance':False,
        'merge_clearance':False}),flush=True)
    assert fields(reservation.lstat()) == fields(written) and parents(reservation.parent) == ancestry
    assert read(reservation,len(payload),hashlib.sha256(payload).hexdigest(),decode=False) == payload
    for path,(identity,raw,size,digest) in held.items():
        assert physical(path) == identity
        assert read(path,size,digest,decode=False) == raw
        assert physical(path) == identity
    assert fields(os.fstat(stream.fileno())) == fields(written) and fields(reservation.lstat()) == fields(written)
    os.execvpe(expected[0],expected,environment)
