"""Prepare a literal one-use private28 operator without importing targets."""
from pathlib import Path
import ast
import hashlib
import json

root=Path(r'C:\Users\Opera\Projects\DJAI')
folder=root/'development/pyin-production-integration-candidate'
freeze_path=folder/'SOURCE-FREEZE.json';freeze_raw=freeze_path.read_bytes();freeze=json.loads(freeze_raw)
manifest_path=folder/'CONTROL-MANIFEST.json';manifest_raw=manifest_path.read_bytes();manifest=json.loads(manifest_raw)
freeze_relative=freeze_path.relative_to(root).as_posix()
manifest_relative=manifest_path.relative_to(root).as_posix()
prefix=(root/'.runtime/dispatch_pyin_view12_once.py').read_text().split("read(ROOT / 'scripts/run_guarded_check.py'")[0]
prefix=prefix.replace('"""One-use bounded software diagnosis; a failing run remains a failed run."""',
    '"""One-use private28 software-control operator; no canonical activation."""')
prefix=prefix.replace("FREEZE = 'development/pyin-exact-viterbi-view-controls-successor/SOURCE-FREEZE.json'",'FREEZE = '+repr(freeze_relative))
prefix=prefix.replace('FREEZE_BYTES = 4427','FREEZE_BYTES = '+str(len(freeze_raw)))
prefix=prefix.replace("FREEZE_SHA = '35742e4bebde3e062c0684bed8c4a093998f193fc49d3a98398abc58c91a7154'",'FREEZE_SHA = '+repr(hashlib.sha256(freeze_raw).hexdigest()))
prefix=prefix.replace("MANIFEST = ROOT / 'development/pyin-exact-viterbi-view-controls-successor/CONTROL-MANIFEST.json'",'MANIFEST = ROOT / '+repr(manifest_relative))
command=list(manifest['command']);command[0]=command[6]='/workspaces/djai-engine/.venv/bin/python'
tail="""
read(ROOT / 'scripts/run_guarded_check.py', 5768,
    '065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e', decode=False)
read(ROOT / '.runtime/preflight_frozen_source_owned.py', 1378,
    '1ab217f5e8be78ff562e9b23b0195e6a827f1e9b38b6e1c90cde5802ecd6505d', decode=False)
subprocess.run([str(ROOT / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py',
    str(ROOT), FREEZE, str(FREEZE_BYTES), FREEZE_SHA, __COUNT__], check=True)
manifest = read(MANIFEST, __MANIFEST_BYTES__, __MANIFEST_SHA__)
assert manifest['schema'] == 'pyin-production-private28-command-proposal-v1'
assert manifest['status'] == 'held_source_only_unexecuted'
assert manifest['expected_count'] == 28 and len(manifest['expected_cases']) == 28
assert manifest['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['activation'] is False and manifest['merge_clearance'] is False
expected = __COMMAND__
observed = list(manifest['command'])
assert observed[0] == observed[6] == '.venv/bin/python'
observed[0] = observed[6] = str(ROOT / '.venv/bin/python')
assert observed == expected
for key in ('basetemp', 'junit'):
    path = Path(manifest[key])
    assert path.is_absolute() and path.is_relative_to(ROOT / '.runtime')
    parents(path.parent)
    assert not os.path.lexists(path), 'One-use output already exists; refuse replay'
assert manifest['environment'] == {'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1'}
assert manifest['unset_environment'] == ['DJAI_PYIN_CANONICAL']
environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST')) or key == 'DJAI_PYIN_CANONICAL':
        environment.pop(key)
environment.update(manifest['environment'])
reservation=Path(manifest['junit']+'.dispatch.json')
ancestry=parents(reservation.parent)
payload=(json.dumps({'freeze':FREEZE_SHA,'expected_count':28,'argv':expected,
                    'activation':False,'merge_clearance':False},sort_keys=True)+'\\n').encode()
with reservation.open('xb') as stream:
    stream.write(payload);stream.flush();os.fsync(stream.fileno())
    first=os.fstat(stream.fileno())
    fields=lambda item:(item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns)
    assert stat.S_ISREG(first.st_mode) and first.st_nlink==1
    print(json.dumps({'scope':'one private28 software-control run','source_freeze':FREEZE_SHA,
        'expected_case_count':28,'argv':expected,'failure_is_green':False,'activation':False,
        'merge_clearance':False,'reservation':str(reservation)}),flush=True)
    assert fields(reservation.lstat())==fields(first) and parents(reservation.parent)==ancestry
    assert read(reservation,len(payload),__PAYLOAD_SHA_SENTINEL__,decode=False)==payload
    assert fields(os.fstat(stream.fileno()))==fields(first) and fields(reservation.lstat())==fields(first)
    os.execvpe(expected[0],expected,environment)
"""
tail=tail.replace('__COUNT__',repr(str(freeze['total_count']))).replace('__MANIFEST_BYTES__',str(len(manifest_raw)))
tail=tail.replace('__MANIFEST_SHA__',repr(hashlib.sha256(manifest_raw).hexdigest())).replace('__COMMAND__',repr(command))
tail=tail.replace('__PAYLOAD_SHA_SENTINEL__','hashlib.sha256(payload).hexdigest()')
body=(prefix+tail).encode();ast.parse(body);compile(body,'private28-operator','exec')
path=root/'.runtime/dispatch_pyin_private28_once.py'
with path.open('xb') as stream:stream.write(body)
print(json.dumps({'path':path.relative_to(root).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),
                  'scope':'source-written-only no target imports or numerical work'}))
