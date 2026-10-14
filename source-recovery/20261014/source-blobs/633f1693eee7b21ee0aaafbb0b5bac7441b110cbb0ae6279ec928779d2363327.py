"""Root-only one-use discovery fixed pair at one exact TMP family; no second job grant."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT=Path('/workspaces/djai-engine')
FAMILY='/tmp/djai-jamalt-discovery-family-768024a08a574d5297ea3adfdc80a6ae'
FREEZE=FAMILY+'/SOURCE-FREEZE.json'
FREEZE_BYTES = 130196
FREEZE_SHA = 'eb8b2d0bdfa2e7508a7e56d181dfa6da70b586f88e899968204b1d86f2f70b88'
ATTEMPT = 'ed519618f8f648c79dba39b06dfc69d3'
ledger={}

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


def reference(row):
    assert isinstance(row,dict) and set(row)=={'path','bytes','sha256'}
    spelling=Path(row['path'])
    assert '..' not in spelling.parts and '.' not in spelling.parts
    assert by_path.get(row['path'])==row, 'Leaf is not an exact frozen source record'
    path=spelling if spelling.is_absolute() else ROOT/spelling
    if not path.is_relative_to(ROOT):
        assert spelling.is_absolute() and row['path'] in exact_external_paths
    return read(path,row['bytes'],row['sha256'])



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




parser=argparse.ArgumentParser()
parser.add_argument('--operator-bytes',type=int,required=True)
parser.add_argument('--operator-sha256',required=True)
args=parser.parse_args()
assert sys.platform=='linux' and Path.cwd()==ROOT and sys.version_info[:3]==(3,11,13)
assert FREEZE_BYTES>0 and len(FREEZE_SHA)==64, 'Source packet has not been sealed'
self_path=Path(FAMILY)/'dispatch_once.py'
assert Path(__file__).absolute()==self_path
read(self_path,args.operator_bytes,args.operator_sha256)
original_interpreter=interpreter_alias()
freeze=json.loads(read(ROOT/FREEZE,FREEZE_BYTES,FREEZE_SHA))
assert freeze['schema']=='jamalt-discovery-fixed-tmp-source-freeze-v1'
assert freeze['status']=='held_source_only_actual_prerequisites_pinned_natural_unexecuted'
assert freeze['canonical_workspace_root']==str(ROOT) and freeze['fixed_family_root']==FAMILY
rows=freeze['owned_files']+freeze['external_files']
assert len(rows)==freeze['row_count'] and len({r['path'] for r in rows})==len(rows)
by_path={r['path']:r for r in rows}
exact_external_paths={r['path'] for r in rows if Path(r['path']).is_absolute() and not Path(r['path']).is_relative_to(ROOT)}
assert all(name.startswith('/tmp/') for name in exact_external_paths)
for row in rows:
    raw=reference(row)
    if row['path'].endswith('.py'):ast.parse(raw,filename=row['path'])
def members():
    return (sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py')),
            sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')))
original_members=members()
assert [len(m) for m in original_members]==[116,126]
assert original_members==(freeze['production_members'],freeze['permanent_test_members'])
assert all(name in by_path for group in original_members for name in group)
admission_ref=by_path[FAMILY+'/CURRENT-ADMISSION.json']
admission=json.loads(reference(admission_ref))
assert admission['schema']=='jamalt-discovery-current116126-source-admission-v1'
assert admission['status']=='source_proposed_runtime_actual_qualifications_required'
assert admission['activation'] is False and admission['natural_acceptance'] is False
qinput=freeze['runtime_qualification_input_reference']
assert qinput==admission['runtime_qualification_input_reference']
selected=json.loads(reference(qinput))
assert selected['schema']=='jamalt-discovery-pair-root-qualification-input-v1'
assert selected['status']=='root_selected_actual_prerequisites'
assert selected['source_admission_subject']==admission_ref['path']
assert selected['activation'] is False
assert set(selected['qualifications'])=={'canonical_queue_ten_history','canonical_discovery_ten','canonical_full_suite','canonical_pyin_twenty_eight'}
for role,row in selected['qualifications'].items():
    qualified=json.loads(reference(row))
    contract=admission['actual_qualification_contract'][role]
    assert row==contract['qualification_reference']
    assert qualified['schema']==contract['schema'] and qualified['status']==contract['status']
    for requirement in contract['required_equalities']:
        value=qualified
        for key in requirement['keys']:value=value[key]
        assert value==requirement['value']
    assert qualified['original_cloud_records']==contract['original_cloud_records']
    for original in qualified['original_cloud_records'].values():reference(original)
    for original in contract['supplementary_json_references']:reference(original)
    for original in contract.get('mirror_source_rows',[]):reference(original)
argv=[str(ROOT/'.venv/bin/python'),str(ROOT/FAMILY/'supervisor_candidate.py'),'--jam-alt-launcher']
reservation=Path(FAMILY)/'ATTEMPT.json'
assert not os.path.lexists(reservation),'One-use attempt already reserved'
ancestry=parents(reservation.parent)
body=(json.dumps({'schema':'root-discovery-fixed-tmp-pair-attempt-reservation-v1','attempt_id':ATTEMPT,
    'maximum_invocations':1,'source_freeze_sha256':FREEZE_SHA,'qualification_input_reference':qinput,
    'argv':argv,'activation':False,'merge_clearance':False},sort_keys=True,indent=2)+'\n').encode()
with reservation.open('xb') as stream:
    original_fd=fields(os.fstat(stream.fileno()))
    assert fields(reservation.lstat())==original_fd and parents(reservation.parent)==ancestry
    stream.write(body);stream.flush();os.fsync(stream.fileno())
    written_fd=fields(os.fstat(stream.fileno()))
    assert written_fd[:4]==original_fd[:4] and fields(reservation.lstat())==written_fd
    assert parents(reservation.parent)==ancestry
    assert read(reservation,len(body),hashlib.sha256(body).hexdigest())==body
    assert fields(os.fstat(stream.fileno()))==written_fd
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_QUEUE_PAIR_QUALIFICATIONS')) or key in ('DJAI_PYIN_CANONICAL','DJAI_QUEUE_TEST_MODE','TMPDIR','TMP','TEMP'):
            environment.pop(key)
    environment.update({'PYTHONPATH':str(ROOT/'src'),'PYTHONDONTWRITEBYTECODE':'1','TMPDIR':'/tmp/djai-jamalt-discovery-temp',
        'DJAI_QUEUE_PAIR_QUALIFICATIONS_PATH':qinput['path'],
        'DJAI_QUEUE_PAIR_QUALIFICATIONS_BYTES':str(qinput['bytes']),
        'DJAI_QUEUE_PAIR_QUALIFICATIONS_SHA256':qinput['sha256']})
    for path,(_,_,size,digest) in list(ledger.items()):read(path,size,digest)
    assert members()==original_members and interpreter_alias()==original_interpreter
    print(json.dumps({'scope':'one discovery fixed natural-pair diagnostic; fullsuite prerequisite executed at byte-exact mirror','attempt':ATTEMPT,
        'source_rows':len(rows),'argv':argv,'qualification_input_reference':qinput,
        'activation':False,'failure_is_green':False}),flush=True)
    assert members()==original_members and interpreter_alias()==original_interpreter
    for path,(_,_,size,digest) in list(ledger.items()):read(path,size,digest)
    assert fields(os.fstat(stream.fileno()))==written_fd
    os.execvpe(argv[0],argv,environment)
