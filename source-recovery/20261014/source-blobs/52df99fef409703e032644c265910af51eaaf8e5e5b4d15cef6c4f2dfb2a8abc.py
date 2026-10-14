"""One-use private primary-error queue GREEN10 operator. No canonical installation."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = '.runtime/natural-analysis-queue-preparation/failure-journal-successor/SOURCE-FREEZE.json'
FREEZE_BYTES = 46316
FREEZE_SHA = 'cfc12466033eb3acf628db7267f617f1d93ba5142cbfb8243e6525f3d511d149'
MANIFEST = ROOT / '.runtime/natural-analysis-queue-preparation/failure-journal-green-operator-preparation/CONTROL-MANIFEST.json'
REVIEW = ROOT / '.runtime/natural-analysis-queue-independent/PRIMARY-FAILURE-SUCCESSOR-REVIEW.json'
FAILED_QUALIFICATION = ROOT / '.runtime/natural-analysis-queue-preparation/semantic-successor/FAILED-QUALIFIED.json'
RED_QUALIFICATION = ROOT / '.runtime/natural-analysis-queue-preparation/current-red/RED-QUALIFIED.json'
CONFIG = ROOT / '.runtime/natural-analysis-queue-preparation/current-red/pytest.ini'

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
    (MANIFEST, 15752, 'ec1d028c7401dad0fb419bd57bbdb2fb7994daf988285754174bc2930b7a4c95'),
    (REVIEW, 3770, '2365dbbcfaca75630d09602327ce320691c88404cfd763529b09400e3a27922a'),
    (FAILED_QUALIFICATION, 12416, '5952455a3b96b2898930108c56d3225585ab4ea3b7ef6e0c31b0b81747e66820'),
    (RED_QUALIFICATION, 12867, 'ba694dd81c940dda567aaed1f70c131fbac27c6c60b43b7937111747a6024bd1'),
    (CONFIG, 37, 'e3e9e02cbcf0b8d5307f64c607547b503facf6d2a773f8bc3c6063c474fef76f')]
held = {}
for path,size,digest in inputs:
    original = physical(path)
    raw = read(path,size,digest,decode=False)
    assert physical(path) == original
    held[path] = (original,raw,size,digest)
subprocess.run([str(ROOT / '.venv/bin/python'),'-I','-B',
    '.runtime/preflight_frozen_source_owned.py',str(ROOT),FREEZE,
    str(FREEZE_BYTES),FREEZE_SHA,'272'],check=True)
manifest = json.loads(held[MANIFEST][1])
assert manifest['schema'] == 'natural-analysis-queue-private-primary-green-ten-controls-v1'
assert manifest['status'] == 'source_only_pending_root_private_GREEN'
assert manifest['purpose'] == 'controlled_software_scheduling_private_pair_queue_primary_failure_preservation'
assert manifest['mode'] == 'proposed' and manifest['expected_count'] == 10
assert manifest['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,
    'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['CPU_threads'] == 2
assert manifest['canonical_activation'] is False and manifest['merge_clearance'] is False
assert manifest['natural_acceptance'] is False and manifest['proposed_mode_dispatch_authorized'] is True
assert manifest['canonical_installation'] is False and manifest['xfail_or_skip_added'] is False
assert manifest['three_or_twenty_track_activation'] is False
assert manifest['required_green'] is True and manifest['failure_is_green'] is False
assert json.loads(held[REVIEW][1])['status'] == 'bounded_source_setup_CLEAR_not_executed'
assert json.loads(held[REVIEW][1])['source_freeze_reference'] == manifest['source_freeze_reference']
assert json.loads(held[RED_QUALIFICATION][1])['status'] == 'qualified_actual_legacy_RED_diagnosis_eight_failures_two_passes'
assert manifest['historical_RED']['counts'] == {'passed':2,'failed':8,'errors':0,'skipped':0}
assert manifest['historical_RED']['passed_cases'] == ['Q6','Q10']
assert json.loads(held[FAILED_QUALIFICATION][1])['status'] == 'qualified_actual_private_proposed_failure_nine_passes_one_failure_not_GREEN'
assert manifest['historical_proposed_failure']['counts'] == {'passed':9,'failed':1,'errors':0,'skipped':0}
assert manifest['historical_proposed_failure']['failed_case'] == 'Q6'
names = ['test_q1_deferred_first_stems_is_revisited_without_worker_replay', 'test_q2_pool_reserves_other_startups_and_charges_only_actual_time', 'test_q3_discovery_and_final_resource_callbacks_consume_original_grant', 'test_q4_dependency_terminal_failures_and_deferred_prerequisites_are_distinct', 'test_q5_insufficient_pool_is_finite_explicit_and_launches_no_partial_obligation', 'test_q6_fatal_worker_failure_is_never_retried_or_converted_to_partial_success', 'test_q7_late_second_map_observer_cannot_change_first_original_source', 'test_q8_both_obligation_sets_settle_before_any_final_map_is_published', 'test_q9_genuine_create_mix_retains_both_closures_before_planning', 'test_q10_duplicate_uploads_remain_distinct_and_last_write_cannot_reset_deadline']
file = '.runtime/natural-analysis-queue-preparation/failure-journal-successor/tests/test_analysis_obligation_queue.py'
assert manifest['expected_cases'] == [{'classname':'tests.test_analysis_obligation_queue','name':n} for n in names]
assert manifest['node_ids'] == [file+'::'+n for n in names]
basetemp = '/workspaces/djai-engine/.runtime/verification-workspaces/natural-analysis-queue-primary-green10-3230e52567c84b66939627a3ad4d406d'
junit = '/workspaces/djai-engine/.runtime/cloud-reports/natural-analysis-queue-primary-green10-3230e52567c84b66939627a3ad4d406d.xml'
child = [str(ROOT / '.venv/bin/python'),'-B','-m','pytest','-q','-p','no:cacheprovider',
    '--import-mode=importlib','-c','/workspaces/djai-engine/.runtime/natural-analysis-queue-preparation/current-red/pytest.ini',
    '--rootdir=/workspaces/djai-engine/.runtime/natural-analysis-queue-preparation/failure-journal-successor',
    *[str(ROOT/file)+'::'+n for n in names],'--basetemp='+basetemp,'--junitxml='+junit]
assert manifest['command'] == child and manifest['cwd'] == str(ROOT)
assert manifest['one_use'] == {'attempt_id':'3230e52567c84b66939627a3ad4d406d',
    'basetemp':basetemp,'junit':junit,'created':False}
for target in (basetemp,junit):
    path = Path(target)
    assert path.is_absolute() and path.is_relative_to(ROOT / '.runtime')
    parents(path.parent)
    assert not os.path.lexists(path),'One-use output exists; refuse replay'
assert manifest['environment'] == {'PYTHONPATH':'/workspaces/djai-engine/src',
    'PYTHONDONTWRITEBYTECODE':'1','DJAI_QUEUE_TEST_MODE':'proposed'}
expected = [str(ROOT / '.venv/bin/python'),'-B','scripts/run_guarded_check.py',
    '--minimum-launch-mib','1536','--',*child]
environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
environment.update(manifest['environment'])
reservation = Path(junit+'.dispatch.json')
ancestry = parents(reservation.parent)
payload = (json.dumps({'freeze':FREEZE_SHA,'expected_count':10,'argv':expected,
    'required_green':True,'failure_is_green':False,'canonical_activation':False,
    'natural_acceptance':False,'merge_clearance':False},sort_keys=True)+'\n').encode()
with reservation.open('xb') as stream:
    original = os.fstat(stream.fileno())
    fields = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(original.st_mode) and original.st_nlink == 1
    assert fields(reservation.lstat()) == fields(original) and parents(reservation.parent) == ancestry
    stream.write(payload);stream.flush();os.fsync(stream.fileno())
    written = os.fstat(stream.fileno())
    assert fields(written)[:4] == fields(original)[:4]
    print(json.dumps({'scope':'one private primary-error pair-queue software GREEN10',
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
