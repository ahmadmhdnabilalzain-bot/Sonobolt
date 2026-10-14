"""Prepare a source-only successor of the original fixed-pair operator."""
from pathlib import Path
import ast
import hashlib
import json

root = Path(r'C:\Users\Opera\Projects\DJAI')
old = (root / '.runtime/dispatch_word_fixed_pair_once.py').read_text()
prefix = old.split('original_interpreter = interpreter_alias()')[0]
prefix = prefix.replace('development/jamalt-current-word-fixed-pair-admission-candidate/SOURCE-FREEZE.json',
                        'development/jamalt-pyin-current116-pair-successor/SOURCE-FREEZE.json')
prefix = prefix.replace('FREEZE_BYTES = 69523', 'FREEZE_BYTES = 80122')
prefix = prefix.replace('3e334037994bea7aa393745218127f631ee09a9900ccb13a371f2f7960dcfeb6',
                        '0958a05163e878dd24a03400ca60279c316bb45e80b6536fda64ecbac8e4de32')
prefix = prefix.replace('development/jamalt-current-word-fixed-pair-admission-candidate/ADMISSION.json',
                        'development/jamalt-pyin-current116-pair-successor/COMMAND-MANIFEST.json')
prefix = prefix.replace('ADMISSION_BYTES = 30754', 'ADMISSION_BYTES = 24047')
prefix = prefix.replace('d6dedd4105849912e18be159ea72a0390e9c2471cb4f992cdef3479f75742298',
                        'a4cce31f30875d6c975c95447a9bdaa102889da971a7b32198248e815cca4f28')
prefix = prefix.replace('18686711e4ff4d76aa467748029ec22e', '4e64395a9a814a5189ecb678183a8326')
tail = '''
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
     'qualified_actual_canonical_twenty_eight_software_controls'),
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
    'merge_clearance':False},sort_keys=True,indent=2)+'\\n').encode()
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
'''
body = (prefix+tail).encode()
ast.parse(body)
compile(body,'current116 pair operator','exec')
target = root/'.runtime/dispatch_current116_pair_once.py'
with target.open('xb') as stream:stream.write(body)
print(json.dumps({'path':str(target),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),
                  'scope':'standard-library source preparation; no invocation'}))
