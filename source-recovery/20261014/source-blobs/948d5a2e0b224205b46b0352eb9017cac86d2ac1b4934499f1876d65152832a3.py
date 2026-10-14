"""One-use fixed HDEMUCS batch2 diagnostic operator; no performance admission."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = 'development/hdemucs-batch2-parity-diagnostic/SOURCE-FREEZE.json'
FREEZE_BYTES = 24444
FREEZE_SHA = '2e62e46a1a0baf6c6e43d88ffa02eb1ba7946e3db199229e748688f5e2bd8ffd'
MANIFEST = ROOT / 'development/hdemucs-batch2-parity-diagnostic/COMMAND.json'
SPEC = ROOT / 'development/hdemucs-batch2-parity-diagnostic/SPECIFICATION.json'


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
    (MANIFEST,1233,'5ac14591799fa2758afcf67c23f269dd5068faa2e46987105e4fe2ddc0eb48fb'),
    (SPEC,5737,'05625a2d27209ab03590e8c1e9e90ee746474e2f848f03fd4ccef58a31d1904a')]
held = {}
for path,size,digest in inputs:
    original = physical(path)
    raw = read(path,size,digest,decode=False)
    assert physical(path) == original
    held[path] = (original,raw,size,digest)
subprocess.run([str(ROOT / '.venv/bin/python'),'-I','-B',
    '.runtime/preflight_frozen_source_owned.py',str(ROOT),FREEZE,
    str(FREEZE_BYTES),FREEZE_SHA,'124'],check=True)
manifest = json.loads(held[MANIFEST][1])
specification = json.loads(held[SPEC][1])
assert manifest['schema'] == 'hdemucs-batch-two-parity-command-v1'
assert manifest['status'] == 'source_only_pending_root_literal_freeze_binding'
assert specification['schema'] == 'hdemucs-batch-two-fixed-parity-specification-v1'
assert specification['status'] == 'prospective_before_control_generation'
assert specification['activation'] is False
limits = {'deadline_seconds':600,'process_tree_mib':3072,
          'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['limits'] == specification['limits'] == limits
names = ['B1_opposite_channels','B2_silence_interleaving','B3_partial_singleton_tail']
assert manifest['cases'] == [row['id'] for row in specification['cases']] == names
assert (manifest['expected_windows'],manifest['expected_silence_bypasses'],
        manifest['expected_model_forwards']) == (13,4,15)
assert [row['expected_windows'] for row in specification['cases']] == [3,7,3]
assert [row['expected_silent_windows'] for row in specification['cases']] == [[],[0,3,5,6],[]]
assert [row['expected_candidate_batches'] for row in specification['cases']] == [[[0,1],[2]],[[1,2],[4]],[[0,1],[2]]]
assert specification['input_geometry'] == {'sample_rate_hz':44100,'channels':2,
    'dtype':'float32','window_frames':88200,'hop_frames':66150,'overlap':0.25}
assert specification['model']['device'] == 'cpu' and specification['model']['threads'] == 2
assert specification['model']['eval'] is True and specification['model']['inference_mode'] is True
assert specification['model']['dtype'] == 'float32'
assert manifest['actual_result'] is None and manifest['root_must_prove_output_absent'] is True
assert manifest['cwd'] == str(ROOT)
assert manifest['environment'] == {'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1'}
output = ROOT / '.runtime/temp/hdemucs-batch2-850574bb7b3848679480c23c1b924991'
assert manifest['output_root'] == specification['output_root'] == str(output)
output_ancestry = parents(output.parent)
assert not os.path.lexists(output),'One-use output exists; refuse replay'
child = [str(ROOT / '.venv/bin/python'),'-B',
    str(ROOT / 'development/hdemucs-batch2-parity-diagnostic/run_diagnostic.py'),
    '--freeze-bytes',str(FREEZE_BYTES),'--freeze-sha256',FREEZE_SHA]
expected = [str(ROOT / '.venv/bin/python'),'-B',str(ROOT / 'scripts/run_guarded_check.py'),
    '--minimum-launch-mib','1536','--',*child]
template = list(expected)
template[-3] = 'ROOT_RESOLVED_FREEZE_BYTES'
template[-1] = 'ROOT_RESOLVED_FREEZE_SHA256'
assert manifest['parent_argv'] == template

environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
for key in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT'):environment.pop(key,None)
environment.update(manifest['environment'])
reservation = Path(str(output)+'.dispatch.json')
ancestry = parents(reservation.parent)
payload = (json.dumps({'freeze':FREEZE_SHA,'expected_count':3,'argv':expected,
    'windows':13,'model_forwards':15,'parity_only':True,'failure_is_green':False,
    'activation':False,'merge_clearance':False},sort_keys=True)+'\n').encode()
with reservation.open('xb') as stream:
    original = os.fstat(stream.fileno())
    fields = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(original.st_mode) and original.st_nlink == 1
    assert fields(reservation.lstat()) == fields(original) and parents(reservation.parent) == ancestry
    stream.write(payload);stream.flush();os.fsync(stream.fileno())
    written = os.fstat(stream.fileno())
    assert fields(written)[:4] == fields(original)[:4]
    print(json.dumps({'scope':'one fixed HDEMUCS batch2 parity diagnostic',
        'source_freeze':FREEZE_SHA,'expected_count':3,'argv':expected,
        'failure_is_green':False,'activation':False,'merge_clearance':False}),flush=True)
    assert fields(reservation.lstat()) == fields(written) and parents(reservation.parent) == ancestry
    assert read(reservation,len(payload),hashlib.sha256(payload).hexdigest(),decode=False) == payload
    for path,(identity,raw,size,digest) in held.items():
        assert physical(path) == identity
        assert read(path,size,digest,decode=False) == raw
        assert physical(path) == identity
    assert parents(output.parent) == output_ancestry and not os.path.lexists(output)
    assert fields(os.fstat(stream.fileno())) == fields(written) and fields(reservation.lstat()) == fields(written)
    os.execvpe(expected[0],expected,environment)
