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
FREEZE = 'development/jamalt-current-word-fixed-pair-admission-candidate/SOURCE-FREEZE.json'
FREEZE_BYTES = 69523
FREEZE_SHA = '3e334037994bea7aa393745218127f631ee09a9900ccb13a371f2f7960dcfeb6'
ADMISSION = 'development/jamalt-current-word-fixed-pair-admission-candidate/ADMISSION.json'
ADMISSION_BYTES = 30754
ADMISSION_SHA = 'd6dedd4105849912e18be159ea72a0390e9c2471cb4f992cdef3479f75742298'
ATTEMPT = '18686711e4ff4d76aa467748029ec22e'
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
assert admission['schema'] == 'jamalt-current-word-fixed-natural-pair-admission-v1'
assert admission['status'] == 'prospective_awaiting_independent_source_and_root_operator_review'
assert admission['attempt_id'] == ATTEMPT and admission['maximum_invocations'] == 1
rows = freeze['owned_files'] + freeze['external_files']
assert len(rows) == 343 and len({row['path'] for row in rows}) == 343
by_path = {row['path']: row for row in rows}
for row in rows:
    body = reference(row)
    if row['path'].endswith('.py'):
        ast.parse(body, filename=row['path'])
for declared, current, count in (
    ('production_members', sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').glob('*.py')), 114),
    ('permanent_test_members', sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').glob('test_*.py')), 125),
):
    assert len(current) == count and current == sorted(freeze[declared])
    assert current == sorted(admission['production_source_members' if count == 114 else 'permanent_test_members'])
    assert all(path in by_path for path in current)
child_freeze = json.loads(reference(admission['qualified_source_freeze']))
assert len(child_freeze['owned_files'] + child_freeze['external_files']) == 331
for row in child_freeze['owned_files'] + child_freeze['external_files']:
    assert by_path[row['path']] == row
pins = json.loads(reference(admission['route_references']['CODE-PINS.json']))
assert sorted(pins['production_source_members']) == sorted(freeze['production_members'])
for role in admission['route_references'].values():
    assert by_path[role['path']] == role
for role in ('current_driver_reference', 'parser_reference', 'scorer_reference', 'immutable_loader_only_release'):
    assert by_path[admission[role]['path']] == admission[role]
limits = {'deadline_seconds': 600, 'process_tree_mib': 3072,
          'available_floor_mib': 256, 'minimum_launch_mib': 1536}
assert admission['limits'] == dict(limits, headroom_wait_seconds=0)
canonical = {str(ROOT / p): by_path[p]['sha256'] for p in freeze['production_members']}
qualified = {}
for name, declared in admission['qualifications'].items():
    q = json.loads(reference(declared['qualification_reference']))
    assert (q['schema'], q['status'], q['counts']) == (declared['schema'], declared['status'], declared['counts'])
    records = q['records'] if name == 'word17' else q['original_cloud_records']
    assert records == declared['original_cloud_records']
    bodies = {}
    for key, row in records.items():
        alias = declared['local_lossless_metadata_aliases'][key]
        assert (alias['bytes'], alias['sha256']) == (row['bytes'], row['sha256'])
        bodies[key] = reference(row, absolute=True)
        assert reference(alias) == bodies[key]
    guard = json.loads(bodies['guard'])
    assert guard['status'] == 'complete' and guard['returncode'] == 0
    assert guard['limits'] == limits and guard['source_inventory_unchanged'] is True
    assert guard['source_hashes_at_launch'] == canonical
    for key in ('stdout', 'stderr'):
        assert guard[key + '_sha256'] == records[key]['sha256']
    cases = list(ET.fromstring(bodies['junit']).iter('testcase'))
    assert len(cases) == declared['counts']['passed']
    assert all(not list(case) for case in cases)
    assert [{'classname': c.attrib['classname'], 'name': c.attrib['name']} for c in cases] == q['exact_cases']
    command = q['command'] if name == 'word17' else q['original_command']
    assert guard['command'] == command
    qualified[name] = q
assert qualified['child12']['source_freeze_reference'] == admission['qualified_source_freeze']
for role, field in [('supervisor_candidate.py', 'supervisor_reference'), ('launcher_candidate.py', 'launcher_reference'), ('child_candidate.py', 'child_reference')]:
    assert qualified['child12'][field] == admission['route_references'][role]
assert qualified['child12']['loader_only_release_reference'] == admission['immutable_loader_only_release']
assert qualified['child12']['loader14_qualification_reference'] == admission['qualifications']['loader14']['qualification_reference']
assert qualified['child12']['word17_qualification_reference'] == admission['qualifications']['word17']['qualification_reference']
assert qualified['word17']['driver_reference'] == qualified['loader14']['driver_reference'] == admission['current_driver_reference']
assert qualified['loader14']['launcher_reference']['sha256'] == admission['route_references']['launcher_candidate.py']['sha256']
assert qualified['loader14']['launcher_reference']['bytes'] == admission['route_references']['launcher_candidate.py']['bytes']
argv = [str(ROOT / '.venv/bin/python'), str(ROOT / 'development/jamalt-current-word-child-delegation-candidate/supervisor_candidate.py'), '--jam-alt-launcher']
assert admission['command']['argv'] == argv and admission['command']['cwd'] == str(ROOT)
assert admission['command']['environment'] == {'PYTHONPATH': str(ROOT / 'src'), 'PYTHONDONTWRITEBYTECODE': '1'}
assert admission['fixed_protocol']['duration_seconds'] == 60 and admission['fixed_protocol']['maximum_renders'] == 2
assert admission['fixed_protocol']['allow_pair_substitution'] is False
reservation = ROOT / ('.runtime/jamalt-current-word-fixed-pair-' + ATTEMPT + '-ATTEMPT.json')
assert str(reservation) == admission['one_use_and_output']['root_reservation_suggested_path']
ancestry = parents(reservation.parent)
assert not os.path.lexists(reservation), 'Attempt already reserved; refuse replay'
body = (json.dumps({'schema': 'root-fixed-pair-attempt-reservation-v1', 'attempt_id': ATTEMPT,
    'maximum_invocations': 1, 'source_freeze_sha256': FREEZE_SHA, 'admission_sha256': ADMISSION_SHA,
    'argv': argv, 'scope': 'single technical diagnostic; failure remains failure',
    'activation': False, 'merge_clearance': False}, sort_keys=True, indent=2) + '\n').encode()
with reservation.open('xb') as stream:
    original_fd = fields(os.fstat(stream.fileno()))
    assert fields(reservation.lstat()) == original_fd and parents(reservation.parent) == ancestry
    stream.write(body)
    stream.flush()
    os.fsync(stream.fileno())
    written_fd = fields(os.fstat(stream.fileno()))
    assert written_fd[:4] == original_fd[:4]
    assert fields(reservation.lstat()) == written_fd and parents(reservation.parent) == ancestry
    assert read(reservation, len(body), hashlib.sha256(body).hexdigest()) == body
    assert ledger[reservation][:2] == (written_fd, ancestry)
    assert fields(os.fstat(stream.fileno())) == written_fd
environment = dict(os.environ)
for name in list(environment):
    if name.startswith(('PYTHON', 'PYTEST')):
        environment.pop(name)
environment.update(admission['command']['environment'])
for path, (_, _, size, digest) in list(ledger.items()):
    read(path, size, digest)
assert interpreter_alias() == original_interpreter
print(json.dumps({'scope': 'one genuine fixed natural-pair technical diagnostic',
    'attempt': ATTEMPT, 'source_rows': 343, 'source_freeze': FREEZE_SHA,
    'argv': argv, 'limits': admission['limits'], 'failure_is_green': False,
    'activation': False, 'merge_clearance': False}), flush=True)
os.execvpe(argv[0], argv, environment)
