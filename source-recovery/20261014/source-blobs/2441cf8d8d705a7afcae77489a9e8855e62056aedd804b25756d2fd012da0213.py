"""One-use private prepared-entry TEST9 operator; no numerical acceptance inferred."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = 'development/two-track-prepared-entry-adapter-candidate/SOURCE-FREEZE.json'
FREEZE_BYTES = 117493
FREEZE_SHA = '7fd1956f3de99ecb0239b85e0287e62465cff718b30a42a2c39609779808b6a6'
MANIFEST = ROOT / 'development/two-track-prepared-entry-adapter-candidate/CONTROL-MANIFEST.json'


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
    (MANIFEST,4601,'2395db6b6bd45d12ee42832945395a46decb05cad9a9a4b843e6a1353057bd01')]
held = {}
for path,size,digest in inputs:
    original = physical(path)
    raw = read(path,size,digest,decode=False)
    assert physical(path) == original
    held[path] = (original,raw,size,digest)
subprocess.run([str(ROOT / '.venv/bin/python'),'-I','-B',
    '.runtime/preflight_frozen_source_owned.py',str(ROOT),FREEZE,
    str(FREEZE_BYTES),FREEZE_SHA,'549'],check=True)
manifest = json.loads(held[MANIFEST][1])
assert manifest['schema'] == 'two-track-prepared-entry-nine-controls-v1'
assert manifest['status'] == 'prospective_source_only_not_executed'
assert manifest['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,
    'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['activation'] is False and manifest['merge_clearance'] is False
assert manifest['music_accuracy'] is False and manifest['runtime_fit_within_600_qualified'] is False
names = ['test_P1_every_upload_prepared_generated_or_reused_once',
         'test_P2_complete_bar_mix_and_reuse_without_doubled_prefix',
         'test_P3_one_dry_vocal_owner_and_live_source_reports',
         'test_P4_unknown_wet_tail_refuses_without_playable_output',
         'test_P5_natural_profiles_cannot_be_minted_by_caller_flags']
file = 'development/two-track-prepared-entry-adapter-candidate/test_prepared_entries.py'
cases=[]
for name in names:
    values=(4,8) if name!=names[3] else (None,)
    for value in values:
        cases.append({'classname':'development.two-track-prepared-entry-adapter-candidate.test_prepared_entries',
            'name':name+(f'[{value}]' if value is not None else '')})
assert manifest['expected_cases'] == cases and len(cases)==manifest['expected_count']==9
assert manifest['node_ids'] == [file+'::'+n for n in names]
assert manifest['maximum_controller_invocations']==3
assert manifest['shared_positive_controller_invocations']==2 and manifest['unknown_tail_controller_invocations']==1
basetemp = '/workspaces/djai-engine/.runtime/verification-workspaces/prepared-entry-aa87f1935d564908a3e54f306808b657'
junit = '/workspaces/djai-engine/.runtime/cloud-reports/prepared-entry-aa87f1935d564908a3e54f306808b657.xml'
child = [str(ROOT / '.venv/bin/python'),'-B','-m','pytest','-q','-p','no:cacheprovider',
    '--import-mode=importlib',str(ROOT/file),'--basetemp='+basetemp,'--junitxml='+junit]
assert manifest['command'] == child and manifest['cwd'] == str(ROOT)
assert manifest['one_use'] == {'attempt_id':'aa87f1935d564908a3e54f306808b657',
    'basetemp':basetemp,'junit':junit,'created':False}
# Literal manifest contains an unexecuted prefix drafting error. Preserve it;
# source association explicitly uses the genuine original guard CLI below.
assert manifest['guard_command_prefix']==[str(ROOT/'.venv/bin/python'),'-B',str(ROOT/'scripts/run_guarded_check.py'),
    '--deadline','600','--memory-mib','3072','--available-floor-mib','256','--minimum-launch-mib','1536','--']
for target in (basetemp,junit):
    path = Path(target)
    assert path.is_absolute() and path.is_relative_to(ROOT / '.runtime')
    parents(path.parent)
    assert not os.path.lexists(path),'One-use output exists; refuse replay'
assert manifest['environment'] == {'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1',
    'OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'}
expected = [str(ROOT / '.venv/bin/python'),'-B','scripts/run_guarded_check.py',
    '--minimum-launch-mib','1536','--',*child]
environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
environment.update(manifest['environment'])
reservation = Path(junit+'.dispatch.json')
ancestry = parents(reservation.parent)
payload = (json.dumps({'freeze':FREEZE_SHA,'expected_count':9,'argv':expected,
    'meaningful_connected_controls_all_PASS_required':True,'manifest_prefix_erratum':True,'failure_is_green':False,'activation':False,
    'merge_clearance':False},sort_keys=True)+'\n').encode()
with reservation.open('xb') as stream:
    original = os.fstat(stream.fileno())
    fields = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(original.st_mode) and original.st_nlink == 1
    assert fields(reservation.lstat()) == fields(original) and parents(reservation.parent) == ancestry
    stream.write(payload);stream.flush();os.fsync(stream.fileno())
    written = os.fstat(stream.fileno())
    assert fields(written)[:4] == fields(original)[:4]
    print(json.dumps({'scope':'one private two-track prepared-entry TEST9 control run',
        'source_freeze':FREEZE_SHA,'expected_count':9,'argv':expected,
        'failure_is_green':False,'activation':False,'merge_clearance':False}),flush=True)
    assert fields(reservation.lstat()) == fields(written) and parents(reservation.parent) == ancestry
    assert read(reservation,len(payload),hashlib.sha256(payload).hexdigest(),decode=False) == payload
    for path,(identity,raw,size,digest) in held.items():
        assert physical(path) == identity
        assert read(path,size,digest,decode=False) == raw
        assert physical(path) == identity
    assert fields(os.fstat(stream.fileno())) == fields(written) and fields(reservation.lstat()) == fields(written)
    os.execvpe(expected[0],expected,environment)
