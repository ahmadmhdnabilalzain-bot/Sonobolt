"""One-use private discovery proof-reuse ten-control operator; source only until root invocation."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = 'development/automatic-discovery-proof-reuse-retention-successor/SOURCE-FREEZE.json'
FREEZE_BYTES = 52421
FREEZE_SHA = '10312bd4ae8818616d6b448d8b5a0716f13c16a63991671bdd1526112a517587'
MANIFEST = ROOT / 'development/automatic-discovery-proof-reuse-retention-successor/CONTROL-MANIFEST.json'
SELF = ROOT / '.runtime/discovery-retention262-operator-preparation/dispatch_once.py'
assert Path(__file__) == SELF
assert len(sys.argv) == 5 and sys.argv[1] == '--self-bytes' and sys.argv[3] == '--self-sha256'
self_size, self_sha = int(sys.argv[2]), sys.argv[4]
assert self_size > 0 and len(self_sha) == 64 and all(c in '0123456789abcdef' for c in self_sha)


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
    (ROOT/'scripts/run_guarded_check.py',5768,
     '065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e'),
    (ROOT/'.runtime/preflight_frozen_source_owned.py',1378,
     '1ab217f5e8be78ff562e9b23b0195e6a827f1e9b38b6e1c90cde5802ecd6505d'),
    (ROOT/FREEZE,FREEZE_BYTES,FREEZE_SHA),
    (MANIFEST,4567,'00a337d26814c1b99ce2b1595ab528bd03b15192980ed12dd1c246f9e7ee936f'),
    (SELF,self_size,self_sha)]
held = {}
for path,size,digest in inputs:
    original = physical(path)
    raw = read(path,size,digest,decode=False)
    assert physical(path) == original
    held[path] = (original,raw,size,digest)
freeze = json.loads(held[ROOT/FREEZE][1])
rows = freeze['owned_files']+freeze['external_files']
assert len(rows) == freeze['row_count'] == 262 and len({r['path'] for r in rows}) == 262
assert len(freeze['owned_files']) == 9 and len(freeze['external_files']) == 253
assert freeze['activation'] is False and freeze['tests_executed'] is False and freeze['performance_claim'] is False
for row in rows:
    spelling = Path(row['path'])
    assert not spelling.is_absolute() and '..' not in spelling.parts and '\\' not in row['path']
    path = ROOT/spelling
    if path in held:
        assert held[path][2:] == (row['bytes'],row['sha256'])
        continue
    original = physical(path)
    raw = read(path,row['bytes'],row['sha256'],decode=False)
    assert physical(path) == original
    held[path] = (original,raw,row['bytes'],row['sha256'])
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')) == freeze['production_source_members']
assert len(freeze['production_source_members']) == 116
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')) == freeze['permanent_test_members']
assert len(freeze['permanent_test_members']) == 126
subprocess.run([str(ROOT/'.venv/bin/python'),'-I','-B',
    '.runtime/preflight_frozen_source_owned.py',str(ROOT),FREEZE,
    str(FREEZE_BYTES),FREEZE_SHA,'262'],check=True)
manifest = json.loads(held[MANIFEST][1])
assert manifest['schema'] == 'automatic-discovery-proof-reuse-retention-ten-controls-v1'
assert manifest['status'] == 'held_source_only_unexecuted' and manifest['activation'] is False
assert manifest['limits'] == {'seconds':600,'memory_mib':3072,'available_floor_mib':256,
    'minimum_launch_mib':1536,'cpu_threads':2}
names = ['test_d1_builtin_reuses_original_read_and_keeps_exact_selection', 'test_d2_same_byte_foreign_inode_before_adoption_is_refused', 'test_d3_changed_asset_bytes_before_adoption_are_refused', 'test_d4_resource_callback_after_adoption_cannot_replace_original_model', 'test_d5_original_source_mutation_during_discovery_remains_fatal', 'test_d6_subclass_and_instance_fake_proofs_never_bypass_original_read', 'test_d7_custom_adapter_clock_and_grant_match_preserved_original', 'test_d8_builtin_stage_costs_use_original_clock_and_reduce_actual_allowance', 'test_d9_postworker_registry_and_final_full_byte_proofs_are_retained', 'test_d10_primary_fatal_identity_and_discovery_context_cleanup_are_preserved']
assert manifest['expected_cases'] == [{'classname':'development.automatic-discovery-proof-reuse-retention-successor.test_discovery_proof_reuse','name':n} for n in names]
assert manifest['expected_count'] == len(names) == 10
attempt = 'da6089b645e640469c162c51bb76a101'
basetemp = '/workspaces/djai-engine/.runtime/temp/discovery-retention10-'+attempt
junit = '/workspaces/djai-engine/.runtime/cloud-reports/discovery-retention10-'+attempt+'.xml'
expected = [str(ROOT/'.venv/bin/python'),'-B',str(ROOT/'scripts/run_guarded_check.py'),
    '--minimum-launch-mib','1536','--',str(ROOT/'.venv/bin/python'),'-B','-m','pytest','-q',
    str(ROOT/'development/automatic-discovery-proof-reuse-retention-successor/test_discovery_proof_reuse.py'),
    '--rootdir='+str(ROOT),'--basetemp='+basetemp,'--junitxml='+junit]
assert manifest['command'] == expected and manifest['attempt'] == attempt
assert manifest['fresh_paths_must_be_absent'] == [basetemp,junit]
assert manifest['environment'] == {'PYTHONPATH':str(ROOT/'src'),'PYTHONDONTWRITEBYTECODE':'1'}
for target in (basetemp,junit):
    path = Path(target)
    assert path.is_absolute() and path.is_relative_to(ROOT/'.runtime')
    parents(path.parent)
    assert not os.path.lexists(path),'One-use output exists; refuse replay'
environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
environment.update(manifest['environment'])
# The pinned original guard sets all three numeric thread environment values to2.
reservation = Path(junit+'.dispatch.json')
ancestry = parents(reservation.parent)
payload = (json.dumps({'freeze':FREEZE_SHA,'expected_count':10,'argv':expected,
    'controlled_software_all_PASS_required':True,'failure_is_green':False,'activation':False,
    'performance_claim':False},sort_keys=True)+'\n').encode()
with reservation.open('xb') as stream:
    original = os.fstat(stream.fileno())
    fields = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(original.st_mode) and original.st_nlink == 1
    assert fields(reservation.lstat()) == fields(original) and parents(reservation.parent) == ancestry
    stream.write(payload);stream.flush();os.fsync(stream.fileno())
    written = os.fstat(stream.fileno())
    assert fields(written)[:4] == fields(original)[:4]
    print(json.dumps({'scope':'one private discovery original-proof reuse TEST10 control run',
        'source_freeze':FREEZE_SHA,'expected_count':10,'argv':expected,
        'failure_is_green':False,'activation':False,'performance_claim':False}),flush=True)
    assert fields(reservation.lstat()) == fields(written) and parents(reservation.parent) == ancestry
    assert read(reservation,len(payload),hashlib.sha256(payload).hexdigest(),decode=False) == payload
    for path,(identity,raw,size,digest) in held.items():
        assert physical(path) == identity
        assert read(path,size,digest,decode=False) == raw
        assert physical(path) == identity
    assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')) == freeze['production_source_members']
    assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')) == freeze['permanent_test_members']
    assert not os.path.lexists(basetemp) and not os.path.lexists(junit)
    assert fields(os.fstat(stream.fileno())) == fields(written) and fields(reservation.lstat()) == fields(written)
    os.execvpe(expected[0],expected,environment)
