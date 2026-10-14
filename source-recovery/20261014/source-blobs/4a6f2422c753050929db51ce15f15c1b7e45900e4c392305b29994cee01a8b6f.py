"""One-use instrumental-entry compact-launch GREEN3 operator; no failed-result acceptance."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = 'development/instrumental-entry-policy-compact-launch-successor/SOURCE-FREEZE.json'
FREEZE_BYTES = 121087
FREEZE_SHA = '73db1e85833e5de1509bfd72db8b0a619fb380c5c1783e8bf62cdd16d60201ea'
MANIFEST = ROOT / 'development/instrumental-entry-policy-compact-launch-successor/CONTROL-MANIFEST.json'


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
    (ROOT / 'scripts/run_guarded_check.py',5768,
     '065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e'),
    (ROOT / '.runtime/preflight_frozen_source_owned.py',1378,
     '1ab217f5e8be78ff562e9b23b0195e6a827f1e9b38b6e1c90cde5802ecd6505d'),
    (ROOT / FREEZE,FREEZE_BYTES,FREEZE_SHA),
    (MANIFEST,3831,'8925899cc574b540df69df6d7641e18c09a9795f1ebe9128ae23ee7dccfe0fce')]
held = {}
for path,size,digest in inputs:
    original = physical(path)
    raw = read(path,size,digest,decode=False)
    assert physical(path) == original
    held[path] = (original,raw,size,digest)
subprocess.run([str(ROOT / '.venv/bin/python'),'-I','-B',
    '.runtime/preflight_frozen_source_owned.py',str(ROOT),FREEZE,
    str(FREEZE_BYTES),FREEZE_SHA,'570'],check=True)
manifest = json.loads(held[MANIFEST][1])
assert manifest['schema'] == 'instrumental-entry-required-red-controls-v1'
assert manifest['status'] == 'source_only_pending_root_GREEN_execution'
assert manifest['purpose'] == 'TEST_only_connected_three_track_policy'
assert manifest['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,
    'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['activation'] is False and manifest['merge_clearance'] is False
assert manifest['natural_voice_absence_qualified'] is False
assert manifest['implementation_changes_before_RED'] is False and manifest['old_sources_modified'] is False
names = ['test_E1_every_upload_has_prepared_instrumental_entry',
         'test_E2_incoming_instrumentals_are_audible_for_whole_bars',
         'test_E3_distinct_vocal_owners_and_unknown_tails_refuse']
file = 'development/instrumental-entry-policy-compact-launch-successor/test_instrumental_entry_policy.py'
assert manifest['expected_cases'] == [{'classname':'development.instrumental-entry-policy-compact-launch-successor.test_instrumental_entry_policy','name':n} for n in names]
assert manifest['node_ids'] == [file+'::'+n for n in names]
assert manifest['invocations'] == {'source_generation':1,'positive_controller_render':1,
    'separate_unknown_tail_request':1,'maximum_controller_invocations':2,'same_outer_budget':True}
basetemp = '/workspaces/djai-engine/.runtime/verification-workspaces/instrumental-entry-green-1ccf6627cc2b489b91acd1a2c9040232'
junit = '/workspaces/djai-engine/.runtime/cloud-reports/instrumental-entry-green-1ccf6627cc2b489b91acd1a2c9040232.xml'
child = [str(ROOT / '.venv/bin/python'),'-B','-m','pytest','-q','-p','no:cacheprovider',
    *[str(ROOT/file)+'::'+n for n in names],'--basetemp='+basetemp,'--junitxml='+junit]
assert manifest['command'] == child and manifest['cwd'] == str(ROOT)
assert manifest['one_use'] == {'attempt_id':'1ccf6627cc2b489b91acd1a2c9040232',
    'basetemp':basetemp,'junit':junit,'created':False}
for target in (basetemp,junit):
    path = Path(target)
    assert path.is_absolute() and path.is_relative_to(ROOT / '.runtime')
    parents(path.parent)
    assert not os.path.lexists(path),'One-use output exists; refuse replay'
assert manifest['environment'] == {'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1'}
expected = [str(ROOT / '.venv/bin/python'),'-B','scripts/run_guarded_check.py',
    '--minimum-launch-mib','1536','--',*child]
environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
environment.update(manifest['environment'])
reservation = Path(junit+'.dispatch.json')
ancestry = parents(reservation.parent)
payload = (json.dumps({'freeze':FREEZE_SHA,'expected_count':3,'argv':expected,
    'meaningful_policy_GREEN_required':True,'failure_is_green':False,'activation':False,
    'merge_clearance':False},sort_keys=True)+'\n').encode()
with reservation.open('xb') as stream:
    original = os.fstat(stream.fileno())
    fields = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(original.st_mode) and original.st_nlink == 1
    assert fields(reservation.lstat()) == fields(original) and parents(reservation.parent) == ancestry
    stream.write(payload);stream.flush();os.fsync(stream.fileno())
    written = os.fstat(stream.fileno())
    assert fields(written)[:4] == fields(original)[:4]
    print(json.dumps({'scope':'one instrumental-entry required policy GREEN3 run',
        'source_freeze':FREEZE_SHA,'expected_count':3,'argv':expected,
        'failure_is_green':False,'activation':False,'merge_clearance':False}),flush=True)
    assert fields(reservation.lstat()) == fields(written) and parents(reservation.parent) == ancestry
    assert read(reservation,len(payload),hashlib.sha256(payload).hexdigest(),decode=False) == payload
    for path,(identity,raw,size,digest) in held.items():
        assert physical(path) == identity
        assert read(path,size,digest,decode=False) == raw
        assert physical(path) == identity
    assert fields(os.fstat(stream.fileno())) == fields(written) and fields(reservation.lstat()) == fields(written)
    os.execvpe(expected[0],expected,environment)
