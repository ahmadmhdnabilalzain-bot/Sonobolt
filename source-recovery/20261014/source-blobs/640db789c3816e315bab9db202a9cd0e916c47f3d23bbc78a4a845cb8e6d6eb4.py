"""One fixed authentic pair via the original supervisor; metadata preflight only."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import xml.etree.ElementTree as ET

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
assert sys.version_info[:3] == (3, 11, 13)
FREEZE = 'development/jamalt-pyin-current116-pair-successor/SOURCE-FREEZE.json'
FREEZE_BYTES = 80122
FREEZE_SHA = '0958a05163e878dd24a03400ca60279c316bb45e80b6536fda64ecbac8e4de32'
ADMISSION = 'development/jamalt-pyin-current116-pair-successor/COMMAND-MANIFEST.json'
ADMISSION_BYTES = 24047
ADMISSION_SHA = 'a4cce31f30875d6c975c95447a9bdaa102889da971a7b32198248e815cca4f28'
ATTEMPT = '4e64395a9a814a5189ecb678183a8326'
ledger = {}


def parents(path):
    rows = []
    for node in [path, *path.parents]:
        item = node.lstat()
        assert stat.S_ISDIR(item.st_mode) and node.resolve(strict=True) == node
        rows.append((str(node), item.st_dev, item.st_ino, item.st_mode))
    return rows


def fields(item):
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns)


def read(path, size, digest):
    assert path.is_absolute() and path == Path(os.path.normpath(path))
    ancestry = parents(path.parent)
    first = fields(path.lstat())
    assert stat.S_ISREG(first[2]) and first[3] == 1 and path.resolve(strict=True) == path
    assert type(size) is int and 0 <= size <= 16 * 1024 * 1024
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == first
        body = stream.read(size + 1)
        assert fields(os.fstat(stream.fileno())) == first
    assert fields(path.lstat()) == first and parents(path.parent) == ancestry
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    retained = (first, ancestry, size, digest)
    if path in ledger:
        assert ledger[path] == retained, 'Original physical authority changed'
    else:
        ledger[path] = retained
    return body


def reference(row, *, absolute=False):
    path = Path(row['path'])
    assert '..' not in path.parts and '.' not in path.parts
    assert path.is_absolute() == absolute
    path = path if absolute else ROOT / path
    assert path.is_relative_to(ROOT)
    return read(path, row['bytes'], row['sha256'])


def interpreter_alias():
    node = ROOT / '.venv/bin/python'
    chain = []
    for _ in range(8):
        ancestry = parents(node.parent)
        item = node.lstat()
        if stat.S_ISLNK(item.st_mode):
            target = os.readlink(node)
            assert fields(node.lstat()) == fields(item) and parents(node.parent) == ancestry
            chain.append((str(node), fields(item), ancestry, target))
            node = Path(os.path.normpath(target if os.path.isabs(target) else node.parent / target))
        else:
            assert node == Path('/usr/local/bin/python3.11')
            read(node, item.st_size, 'fd0e37ccce12b5e71ea6e90b0197f6c0e260d985a1c5b3d5e8e15f499ea17aae')
            chain.append((str(node), fields(item), ancestry, None))
            assert Path(sys.executable).resolve(strict=True) == node
            return chain
    raise AssertionError('Interpreter alias chain exceeds declared bound')



original_interpreter = interpreter_alias()
freeze = json.loads(read(ROOT / FREEZE, FREEZE_BYTES, FREEZE_SHA))
admission = json.loads(read(ROOT / ADMISSION, ADMISSION_BYTES, ADMISSION_SHA))
assert admission['schema'] == 'jamalt-pyin-current116-pair-command-manifest-v1'
assert admission['status'] == 'held_source_only_one_new_attempt_not_executed'
assert admission['attempt_id'] == ATTEMPT and admission['maximum_invocations'] == 1
assert admission['activation'] is False and admission['merge_clearance'] is False
rows = freeze['owned_files'] + freeze['external_files']
assert len(rows) == 381 and len({r['path'] for r in rows}) == 381
by_path = {r['path']:r for r in rows}
for row in rows:
    raw = reference(row)
    if row['path'].endswith('.py'): ast.parse(raw, filename=row['path'])
def members():
    return (sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py')),
            sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')))
original_members = members()
assert len(original_members[0]) == 116 and len(original_members[1]) == 125
for key, actual in zip(('production_members','permanent_test_members'),original_members):
    assert actual == sorted(freeze[key]) == sorted(admission[key])
    assert all(p in by_path for p in actual)
current = json.loads(reference(admission['current_admission_reference']))
assert current['schema'] == 'jamalt-pyin-current116-pair-source-admission-v1'
assert current['status'] == 'admitted_current116_source_for_one_pair'
assert current['activation'] is False and current['merge_clearance'] is False
assert current['current_source_epoch'] == {'production_python_members':116,
    'permanent_python_members':125,'historical_source114_continuity_claimed':False}
for name, row in current['files'].items():
    assert by_path['development/jamalt-pyin-current116-pair-successor/'+name] == dict(row,path='development/jamalt-pyin-current116-pair-successor/'+name)
canonical = {str(ROOT/p):by_path[p]['sha256'] for p in original_members[0]}
limits = {'deadline_seconds':600,'process_tree_mib':3072,
          'available_floor_mib':256,'minimum_launch_mib':1536}
assert admission['limits'] == dict(limits,headroom_wait_seconds=0)
assert current['pair_scope']['original_limits'] == limits
expected = [
    ('pyin-production-canonical-twenty-eight-qualified-v1',
     'qualified_actual_canonical_linux_twenty_eight_software_controls'),
    ('pyin-canonical-full-worker310-actual-performance-qualified-v1',
     'qualified_actual_canonical_complete_fullinput_worker_performance_only')]
for row, (schema, status) in zip(admission['canonical_prerequisites'],expected):
    q = json.loads(reference(row))
    assert (q['schema'],q['status']) == (schema,status)
    records = q['original_cloud_records']
    guard = json.loads(reference(records['guard'],absolute=True))
    assert guard['status'] == 'complete' and guard['returncode'] == 0
    assert guard['source_inventory_unchanged'] is True and guard['limits'] == limits
    assert guard['source_hashes_at_launch'] == canonical
    for key in ('stdout','stderr'):
        reference(records[key],absolute=True)
        assert guard[key+'_sha256'] == records[key]['sha256']
for join in admission['original_metadata_transport']:
    original = join['original_cloud_reference']; copied = join['local_transport_copy']
    assert (original['bytes'],original['sha256']) == (copied['bytes'],copied['sha256'])
    assert reference(original,absolute=True) == reference(copied)
argv = [str(ROOT/'.venv/bin/python'),
        str(ROOT/'development/jamalt-pyin-current116-pair-successor/supervisor_candidate.py'),
        '--jam-alt-launcher']
assert admission['command']['argv'] == argv and admission['command']['cwd'] == str(ROOT)
assert admission['command']['environment'] == {'PYTHONPATH':str(ROOT/'src'),'PYTHONDONTWRITEBYTECODE':'1'}
assert admission['fixed_protocol']['duration_seconds'] == 60
assert admission['fixed_protocol']['maximum_renders'] == 2
reservation = ROOT/('.runtime/jamalt-pyin-current116-pair-'+ATTEMPT+'-ATTEMPT.json')
assert str(reservation) == admission['one_use_and_output']['root_reservation_suggested_path']
assert admission['one_use_and_output']['reservation_created'] is False
ancestry = parents(reservation.parent)
assert not os.path.lexists(reservation), 'Attempt already reserved; refuse replay'
body = (json.dumps({'schema':'root-current116-fixed-pair-attempt-reservation-v1',
    'attempt_id':ATTEMPT,'maximum_invocations':1,'source_freeze_sha256':FREEZE_SHA,
    'admission_sha256':ADMISSION_SHA,'argv':argv,'activation':False,
    'merge_clearance':False},sort_keys=True,indent=2)+'\n').encode()
with reservation.open('xb') as stream:
    original_fd = fields(os.fstat(stream.fileno()))
    assert fields(reservation.lstat()) == original_fd and parents(reservation.parent) == ancestry
    stream.write(body);stream.flush();os.fsync(stream.fileno())
    written_fd = fields(os.fstat(stream.fileno()))
    assert written_fd[:4] == original_fd[:4] and fields(reservation.lstat()) == written_fd
    assert parents(reservation.parent) == ancestry
    assert read(reservation,len(body),hashlib.sha256(body).hexdigest()) == body
    assert fields(os.fstat(stream.fileno())) == written_fd
    environment = dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST')) or key == 'DJAI_PYIN_CANONICAL':environment.pop(key)
    environment.update(admission['command']['environment'])
    for path, (_,_,size,digest) in list(ledger.items()):read(path,size,digest)
    assert members() == original_members and interpreter_alias() == original_interpreter
    print(json.dumps({'scope':'one current116 fixed natural-pair diagnostic',
        'attempt':ATTEMPT,'source_rows':381,'source_freeze':FREEZE_SHA,
        'argv':argv,'limits':admission['limits'],'activation':False,
        'merge_clearance':False,'failure_is_green':False}),flush=True)
    assert members() == original_members and interpreter_alias() == original_interpreter
    for path, (_,_,size,digest) in list(ledger.items()):read(path,size,digest)
    assert fields(os.fstat(stream.fileno())) == written_fd
    os.execvpe(argv[0],argv,environment)
