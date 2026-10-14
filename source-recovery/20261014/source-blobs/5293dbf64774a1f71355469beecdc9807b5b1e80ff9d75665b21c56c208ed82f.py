"""One-use canonical28 connection-control operator; no merge acceptance."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = 'development/pyin-canonical28-connection-selection/SOURCE-FREEZE.json'
FREEZE_BYTES = 50807
FREEZE_SHA = 'ab932983a54c8eb10da91df97c5ab8b1b97e87cbbd2012a7e802e262cb5cd341'
MANIFEST = ROOT / 'development/pyin-canonical28-connection-selection/CONTROL-MANIFEST.json'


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



read(ROOT / 'scripts/run_guarded_check.py', 5768,
    '065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e', decode=False)
read(ROOT / '.runtime/preflight_frozen_source_owned.py', 1378,
    '1ab217f5e8be78ff562e9b23b0195e6a827f1e9b38b6e1c90cde5802ecd6505d', decode=False)
subprocess.run([str(ROOT / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py',
    str(ROOT), FREEZE, str(FREEZE_BYTES), FREEZE_SHA, '298'], check=True)
manifest = read(MANIFEST, 8427, '5b4378fc8d920a8b034e94108530880064f607e31e9496a990875f78cb9ed44a')
assert manifest['schema'] == 'pyin-production-canonical28-command-proposal-v1'
assert manifest['status'] == 'held_source_only_unexecuted'
assert manifest['expected_count'] == 28 and len(manifest['expected_cases']) == 28
assert manifest['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['activation'] is False and manifest['merge_clearance'] is False
expected = ['/workspaces/djai-engine/.venv/bin/python', '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', '/workspaces/djai-engine/.venv/bin/python', '-B', '-m', 'pytest', '-q', 'development/pyin-production-integration-candidate/tests/test_exact_viterbi.py', 'development/pyin-production-integration-candidate/tests/test_pitch_connection.py', 'development/pyin-production-integration-candidate/tests/test_pyin_implementation_closure.py', '--import-mode=importlib', '--basetemp=/workspaces/djai-engine/.runtime/temp/pyin-canonical28-b5d91071da8c49de97f5d845b8474e61', '--junitxml=/workspaces/djai-engine/.runtime/cloud-reports/pyin-canonical28-b5d91071da8c49de97f5d845b8474e61.xml']
observed = list(manifest['command'])
assert observed[0] == observed[6] == '.venv/bin/python'
observed[0] = observed[6] = str(ROOT / '.venv/bin/python')
assert observed == expected
for key in ('basetemp', 'junit'):
    path = Path(manifest[key])
    assert path.is_absolute() and path.is_relative_to(ROOT / '.runtime')
    parents(path.parent)
    assert not os.path.lexists(path), 'One-use output already exists; refuse replay'
assert manifest['environment'] == {'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1','DJAI_PYIN_CANONICAL':'1'}
assert manifest['unset_environment'] == []
environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST')) or key == 'DJAI_PYIN_CANONICAL':
        environment.pop(key)
environment.update(manifest['environment'])
reservation=Path(manifest['junit']+'.dispatch.json')
ancestry=parents(reservation.parent)
payload=(json.dumps({'freeze':FREEZE_SHA,'expected_count':28,'argv':expected,
                    'activation':False,'merge_clearance':False},sort_keys=True)+'\n').encode()
with reservation.open('xb') as stream:
    stream.write(payload);stream.flush();os.fsync(stream.fileno())
    first=os.fstat(stream.fileno())
    fields=lambda item:(item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns)
    assert stat.S_ISREG(first.st_mode) and first.st_nlink==1
    print(json.dumps({'scope':'one canonical28 software-control run','source_freeze':FREEZE_SHA,
        'expected_case_count':28,'argv':expected,'failure_is_green':False,'activation':False,
        'merge_clearance':False,'reservation':str(reservation)}),flush=True)
    assert fields(reservation.lstat())==fields(first) and parents(reservation.parent)==ancestry
    assert read(reservation,len(payload),hashlib.sha256(payload).hexdigest(),decode=False)==payload
    assert fields(os.fstat(stream.fileno()))==fields(first) and fields(reservation.lstat())==fields(first)
    os.execvpe(expected[0],expected,environment)
