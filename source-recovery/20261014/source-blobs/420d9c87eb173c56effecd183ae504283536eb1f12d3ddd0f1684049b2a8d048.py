"""Inactive, root-only exact core/test integration. No imports or test execution.

Requires a separately pinned ADMISSION.json populated only after actual63.
Never rerun after the exclusive original archive directory has been reserved.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ADMISSION_SHA256 = 'c24bbb0f65e350868ecabbf9cb6515ce14f7f49594af67dc5bacd05c3194f16f'  # Deliberately inactive until the earned gate is bound.
CORE = 'src/djai/mix_job.py'
TEST = 'tests/test_selector_word_authority.py'
BASE = (18808, 'd1c80bce4c5bed2e19b60179deabff2bb14a22e2f34025cc71ca9f2461fffa4d')
NEW = (20646, 'ccb7fa8c060bcca3d75eb64ec2ad40b420926196d611732aa8218913d72380e9')
RESERVATION = ROOT / '.runtime/ci-selector-core-integration-originals'


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def stamp(value):
    return tuple(getattr(value, key) for key in
                 ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def physical(path, *, directory=False):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Unresolved or aliased absolute path: ' + str(path))
    for parent in (path.parent, *path.parent.parents):
        value = parent.lstat()
        if not stat.S_ISDIR(value.st_mode) or getattr(value, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Aliased ancestor: ' + str(parent))
    value = path.lstat()
    valid = stat.S_ISDIR(value.st_mode) if directory else stat.S_ISREG(value.st_mode) and value.st_nlink == 1
    if not valid or getattr(value, 'st_file_attributes', 0) & 0x400:
        raise ValueError('Physical identity is not original: ' + str(path))
    return stamp(value)


def read(path, expected=None, original=None):
    before = physical(path)
    if original is not None and before != original:
        raise ValueError('Original physical authority changed: ' + str(path))
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != before:
            raise ValueError('Opened file differs from its original path.')
        raw = stream.read()
        if stamp(os.fstat(stream.fileno())) != before:
            raise ValueError('Opened authority changed while reading.')
    if physical(path) != before or (expected is not None and identity(raw) != expected):
        raise ValueError('Original bytes changed: ' + str(path))
    return raw, before


def exclusive(path, raw):
    physical(path.parent, directory=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return read(path, identity(raw))[1]


def encoded(value):
    return (json.dumps(value, indent=2, allow_nan=False) + '\n').encode()


def test_functions(raw):
    return {node.name: ast.dump(node, include_attributes=False)
            for node in ast.parse(raw).body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def main():
    if ADMISSION_SHA256 is None:
        raise ValueError('Inactive preparation: actual63 and permanent adaptation not admitted.')
    admission_raw, _ = read(HERE / 'ADMISSION.json')
    if hashlib.sha256(admission_raw).hexdigest() != ADMISSION_SHA256:
        raise ValueError('Integration admission changed.')
    admission = json.loads(admission_raw)
    if admission['status'] != 'actual63_passed_integration_pending' or admission['selected_cases'] != 63:
        raise ValueError('The staged gate has not been earned.')
    for name, expected in admission['authorities'].items():
        read(ROOT / name, expected)
    gate = admission['actual_gate']
    if any(gate[key] not in admission['authorities'] for key in ('guard_path', 'xml_path')):
        raise ValueError('Literal gate buffers are not pinned integration authorities.')
    guarded = json.loads(read(ROOT / gate['guard_path'], admission['authorities'][gate['guard_path']])[0])
    suites = list(ET.fromstring(read(ROOT / gate['xml_path'], admission['authorities'][gate['xml_path']])[0]).iter('testsuite'))
    if (guarded.get('status') != 'complete' or guarded.get('returncode') != 0
            or guarded.get('source_inventory_unchanged') is not True
            or guarded.get('command') != gate['command']
            or guarded.get('limits') != {'process_tree_mib': 3072, 'available_floor_mib': 256,
                                          'deadline_seconds': 600, 'minimum_launch_mib': 1536}
            or sum(int(s.attrib['tests']) for s in suites) != 63
            or any(int(s.attrib[key]) != 0 for s in suites for key in ('failures', 'errors', 'skipped'))):
        raise ValueError('Actual source-unchanged complete63 gate is required.')
    original = admission['original_source']
    original_tests = admission['original_tests']
    members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    if len(original) != 114 or members != sorted(original):
        raise ValueError('Original114 source membership changed.')
    prefix = gate['source_root'].rstrip('/') + '/'
    launch = guarded.get('source_hashes_at_launch', {})
    if (any(not name.startswith(prefix) for name in launch)
            or {name[len(prefix):]: value for name, value in launch.items()}
                != {name: row['sha256'] for name, row in original.items()}):
        raise ValueError('Actual gate is not associated with the original114 integration source.')
    test_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    if len(original_tests) != 124 or test_members != sorted(original_tests):
        raise ValueError('Original124 permanent test membership changed.')
    buffers, originals = {}, {}
    for name, expected in original.items():
        buffers[name], originals[name] = read(ROOT / name, expected)
    test_originals = {name: read(ROOT / name, expected)[1]
                      for name, expected in original_tests.items()}
    if (len(buffers[CORE]), hashlib.sha256(buffers[CORE]).hexdigest()) != BASE:
        raise ValueError('Expected original current core is absent.')
    candidate, candidate_stamp = read(ROOT / admission['candidate_path'], dict(zip(('bytes', 'sha256'), NEW)))
    test, test_stamp = read(HERE / 'test_selector_word_authority.py', admission['permanent_test'])
    initial_test, _ = read(ROOT / admission['initial_test_path'], admission['initial_test'])
    if test_functions(test) != test_functions(initial_test):
        raise ValueError('Permanent test function/assertion AST changed.')
    ast.parse(candidate)
    ast.parse(test)
    destination = ROOT / TEST
    physical(destination.parent, directory=True)
    if destination.exists() or destination.is_symlink():
        raise ValueError('Permanent test destination is already occupied.')
    physical(RESERVATION.parent, directory=True)
    RESERVATION.mkdir(exist_ok=False)
    exclusive(RESERVATION / 'EXECUTION.json', encoded({
        'status': 'reserved_before_any_production_mutation', 'admission': identity(admission_raw),
        'allowlist': [CORE, TEST], 'original_source': original, 'original_physical': originals,
        'original_tests': original_tests, 'original_test_physical': test_originals}))
    archive_stamp = exclusive(RESERVATION / 'mix_job.py.txt', buffers[CORE])
    exclusive(RESERVATION / 'ORIGINAL-SOURCE.json', encoded({'files': original, 'physical': originals}))
    read(RESERVATION / 'mix_job.py.txt', original[CORE], archive_stamp)
    # Recheck all original buffers and staged input authorities immediately before writing.
    for name, expected in original.items():
        read(ROOT / name, expected, originals[name])
    for name, expected in original_tests.items():
        read(ROOT / name, expected, test_originals[name])
    read(ROOT / admission['candidate_path'], identity(candidate), candidate_stamp)
    read(HERE / 'test_selector_word_authority.py', identity(test), test_stamp)
    physical(ROOT / CORE)
    with (ROOT / CORE).open('r+b') as stream:
        if stamp(os.fstat(stream.fileno())) != originals[CORE] or physical(ROOT / CORE) != originals[CORE]:
            raise ValueError('Original core changed before replacement.')
        stream.write(candidate)
        stream.truncate()
        stream.flush()
        os.fsync(stream.fileno())
    read(ROOT / CORE, identity(candidate))
    exclusive(destination, test)
    for name, expected in original.items():
        if name != CORE:
            read(ROOT / name, expected, originals[name])
    if sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py')) != members:
        raise ValueError('Integrated source membership changed.')
    if sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py')) != sorted([*test_members, TEST]):
        raise ValueError('Integrated125 permanent test membership changed.')
    for name, expected in original_tests.items():
        read(ROOT / name, expected, test_originals[name])
    read(RESERVATION / 'mix_job.py.txt', original[CORE], archive_stamp)
    read(ROOT / CORE, identity(candidate))
    read(destination, identity(test))
    receipt = {'schema': 'ci-selector-core-integration-v1', 'status': 'integrated_pending_runtime_checks',
               'files': {CORE: identity(candidate), TEST: identity(test)}, 'unchanged_originals': 113,
               'unchanged_permanent_tests': 124, 'new_test_python_count': 125,
               'original_archive': str(RESERVATION), 'admitted_staged_gate': admission['actual_gate'],
               'scope': 'Exact two-file source integration; fresh full/effects/public/CI gates required.'}
    exclusive(RESERVATION / 'INTEGRATION.json', encoded(receipt))
    print(json.dumps(receipt, allow_nan=False))


if __name__ == '__main__':
    main()
