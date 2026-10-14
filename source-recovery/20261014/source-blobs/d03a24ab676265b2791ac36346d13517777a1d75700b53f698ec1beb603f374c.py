"""One-use canonical full-input worker operator; no merge acceptance."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = 'development/pyin-canonical-full-worker-candidate/SOURCE-FREEZE.json'
FREEZE_BYTES = 61731
FREEZE_SHA = '34135507a43efafa76fea7440f4b021f94229e1886a8484eed678ea3ee926d9a'
MANIFEST = ROOT / 'development/pyin-canonical-full-worker-candidate/COMMAND-MANIFEST.json'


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




read(ROOT/'scripts/run_guarded_check.py',5768,'065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e',decode=False)
read(ROOT/'.runtime/preflight_frozen_source_owned.py',1378,'1ab217f5e8be78ff562e9b23b0195e6a827f1e9b38b6e1c90cde5802ecd6505d',decode=False)
subprocess.run([str(ROOT/'.venv/bin/python'),'-I','-B','.runtime/preflight_frozen_source_owned.py',str(ROOT),FREEZE,
    str(FREEZE_BYTES),FREEZE_SHA,'310'],check=True)
manifest=read(MANIFEST,1102,'7368ffeaf3940bb86239560305c620d1da2ce63ba99618ec86ec985869489ef5')
assert manifest['schema']=='pyin-canonical-full-command-proposal-v1' and manifest['status']=='held_source_only_unexecuted'
assert manifest['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['worker_absolute_allowance_seconds']==44.908077999250054
assert manifest['driver']=='development/pyin-canonical-full-worker-candidate/run_worker_once.py'
assert manifest['activation'] is False and manifest['merge_clearance'] is False
assert manifest['environment']=={'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1'}
output=Path(manifest['output_root'])
assert output==Path('/workspaces/djai-engine/.runtime/cloud-reports/pyin-canonical-full-58d60d1f6ec143b1bbaa9d04a281601b')
parents(output.parent);assert not os.path.lexists(output),'One-use output exists; refuse replay'
expected=['/workspaces/djai-engine/.venv/bin/python', '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', '/workspaces/djai-engine/.venv/bin/python', '-B', 'development/pyin-canonical-full-worker-candidate/run_worker_once.py', '--freeze-bytes', '61731', '--freeze-sha256', '34135507a43efafa76fea7440f4b021f94229e1886a8484eed678ea3ee926d9a']
environment=dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST')) or key=='DJAI_PYIN_CANONICAL':environment.pop(key)
environment.update(manifest['environment'])
reservation=Path(str(output)+'.dispatch.json');ancestry=parents(reservation.parent)
payload=(json.dumps({'freeze':FREEZE_SHA,'argv':expected,'original_allowance':44.908077999250054,
    'activation':False,'merge_clearance':False},sort_keys=True)+'\n').encode()
with reservation.open('xb') as stream:
    stream.write(payload);stream.flush();os.fsync(stream.fileno());first=os.fstat(stream.fileno())
    fields=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(first.st_mode) and first.st_nlink==1
    print(json.dumps({'scope':'one genuine canonical complete-input worker performance run','argv':expected,
        'original_allowance':44.908077999250054,'source_freeze':FREEZE_SHA,'activation':False,'merge_clearance':False}),flush=True)
    assert fields(reservation.lstat())==fields(first) and parents(reservation.parent)==ancestry
    assert read(reservation,len(payload),hashlib.sha256(payload).hexdigest(),decode=False)==payload
    assert fields(os.fstat(stream.fileno()))==fields(first) and fields(reservation.lstat())==fields(first)
    os.execvpe(expected[0],expected,environment)
