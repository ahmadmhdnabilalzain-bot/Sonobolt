"""Parent-owned one-use source integration. Never launches tests or inference."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p/'src/djai/__init__.py').is_file() and (p/'pyproject.toml').is_file())
FAMILY = ROOT/'development/staged-hdemucs-admission-candidate'
FREEZE = FAMILY/'ARCHIVE-FREEZE.json'
FREEZE_PIN = (23839, '5c4e139ae81dc684e5cc9f13d854e0b4f36cd832b6af9ec09fc2a8a264c4edac')
OLD = (43549, 'b8dc5d03a875ab8b06031d40e7f4abd7f1e937685d90a1176b17a79a8349e7f7')
NEW = (43578, '32ab0aac8317959c412b7cafb253c7ff411c951f1230b31bfd5d8c1a4e82eeb9')
TEST = (8600, 'bec71c526c7238b096ff16cd0216d1fb969fb8cdbcba79b6ee21678ef82c73fc')
DESTINATION = ROOT/'.runtime/HDEMUCS-ADMISSION-INTEGRATION'


def ancestors(path):
    ancestors = []
    for parent in path.parents:
        row = parent.lstat()
        if (parent.resolve() != parent or parent.is_symlink()
                or not stat.S_ISDIR(row.st_mode)
                or getattr(row, 'st_file_attributes', 0) & 0x400):
            raise ValueError('Physical original ancestor required.')
        ancestors.append([str(parent), row.st_dev, row.st_ino, row.st_mode])
    return ancestors


def physical(path):
    path = Path(path)
    value = path.lstat()
    if (not path.is_absolute() or path.resolve() != path or path.is_symlink()
            or not stat.S_ISREG(value.st_mode) or value.st_nlink != 1
            or getattr(value, 'st_file_attributes', 0) & 0x400
            or not 0 <= value.st_size <= 16*1024**2):
        raise ValueError('Physical bounded single-link original required: '+str(path))
    return {'leaf': [value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                     value.st_size, value.st_mtime_ns, value.st_ctime_ns],
            'ancestors': ancestors(path)}


def read(path, expected=None):
    before = physical(path)
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        if [opened.st_dev, opened.st_ino, opened.st_mode, opened.st_nlink,
                opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns] != before['leaf']:
            raise ValueError('Opened original differs from original physical leaf.')
        raw = stream.read(before['leaf'][4]+1)
    result = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if physical(path) != before or len(raw) != before['leaf'][4] or expected is not None and result != expected:
        raise ValueError('Original byte/physical authority changed: '+str(path))
    return raw, result, before


def write_new(path, raw):
    before = ancestors(path)
    with path.open('xb') as stream:
        opened = os.fstat(stream.fileno())
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    expected = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    observed = read(path, expected)[1:]
    if (observed[1]['ancestors'] != before
            or observed[1]['leaf'][:2] != [opened.st_dev, opened.st_ino]):
        raise ValueError('Exclusive publication directory/descriptor association changed.')
    return observed


def make_directory(path):
    before = ancestors(path)
    path.mkdir(exist_ok=False)
    created = path.lstat()
    if (path.resolve() != path or not stat.S_ISDIR(created.st_mode)
            or getattr(created, 'st_file_attributes', 0) & 0x400
            or ancestors(path) != before):
        raise ValueError('Exclusive original directory creation changed ancestry.')
    return [created.st_dev, created.st_ino, created.st_mode]


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def functions(raw):
    return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(raw).body
            if isinstance(n, (ast.FunctionDef, ast.ClassDef))}


def source_members():
    return sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))


def main():
    if sys.argv[1:] != ['--integrate-root-owned'] or not sys.dont_write_bytecode:
        raise ValueError('Parent alone may use -B and --integrate-root-owned after old runtime gates close.')
    own = read(Path(__file__).resolve())
    frozen = read(FREEZE, {'bytes': FREEZE_PIN[0], 'sha256': FREEZE_PIN[1]})
    specification = json.loads(frozen[0])
    captured = {}
    for key, prefix in (('files', FAMILY), ('external_files', ROOT)):
        for name, expected in specification[key].items():
            relative = Path(name)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('Frozen input escapes the fixed family.')
            path = prefix/relative
            raw, observed, identity = read(path, expected)
            captured[str(path)] = (raw, observed, identity)
    sources = {name: row for name, row in specification['external_files'].items()
               if name.startswith('src/djai/') and name.endswith('.py')}
    if len(sources) != 114 or source_members() != sorted(sources):
        raise ValueError('Original complete114 source membership differs.')
    target = ROOT/'src/djai/automatic_analysis.py'
    test_target = ROOT/'tests/test_hdemucs_admission.py'
    try:
        test_target.lstat()
    except FileNotFoundError:
        pass
    else:
        raise ValueError('Permanent target already exists; no replay/overwrite.')
    original, original_row, original_physical = captured[str(target)]
    if (original_row['bytes'], original_row['sha256']) != OLD:
        raise ValueError('Old automatic source differs.')
    replacement = captured[str(FAMILY/'automatic_analysis.py')][0]
    permanent = captured[str(FAMILY/'production-integration/test_hdemucs_admission.py')][0]
    for raw, pin in ((replacement, NEW), (permanent, TEST)):
        if (len(raw), hashlib.sha256(raw).hexdigest()) != pin:
            raise ValueError('Reviewed replacement bytes differ.')
        compile(ast.parse(raw), '<reviewed-source>', 'exec')
    if functions(original) != functions(replacement):
        raise ValueError('Admission repair changed executable function/class bodies.')
    staged_test = captured[str(FAMILY/'test_hdemucs_admission.py')][0]
    if functions(staged_test) != functions(permanent):
        raise ValueError('Permanent test changed earned functions/assertions.')
    # Exclusive directory is the one-use reservation. Never rerun after it exists.
    directory_identity = make_directory(DESTINATION)
    make_directory(DESTINATION/'originals')
    make_directory(DESTINATION/'originals/src')
    make_directory(DESTINATION/'originals/src/djai')
    archive_rows = {}
    for name, expected in sorted(sources.items()):
        saved = DESTINATION/'originals'/name
        raw = captured[str(ROOT/name)][0]
        write_new(saved, raw)
        if read(saved, expected)[0] != raw:
            raise ValueError('Original114 archive readback differs.')
        archive_rows[name] = {'archive_path': str(saved), **expected,
                              'original_physical': captured[str(ROOT/name)][2]}
    execution = {'schema': 'one-use-hdemucs-admission-integration-v1',
                 'status': 'reserved_before_first_production_write',
                 'source_helper_reference': {'path': str(Path(__file__).resolve()), **own[1]},
                 'closed_family_reference': {'path': str(FREEZE), **frozen[1]},
                 'original114': archive_rows,
                 'allowlist': ['src/djai/automatic_analysis.py', 'tests/test_hdemucs_admission.py'],
                 'scope': 'One declared minimum keyword and identical permanent test bodies; no runtime verification.'}
    write_new(DESTINATION/'EXECUTION.json', encode(execution))
    # Recheck original leaves/archives immediately before the only replacement.
    for name, expected in sources.items():
        if read(ROOT/name, expected)[2] != captured[str(ROOT/name)][2]:
            raise ValueError('Original114 physical authority changed before integration.')
        if read(Path(archive_rows[name]['archive_path']), expected)[0] != captured[str(ROOT/name)][0]:
            raise ValueError('Original114 archive changed before integration.')
    if read(FREEZE, frozen[1])[2] != frozen[2] or read(Path(__file__).resolve(), own[1])[2] != own[2]:
        raise ValueError('Original helper/freeze authority changed.')
    if physical(target) != original_physical:
        raise ValueError('Original target changed immediately before replacement.')
    with target.open('r+b') as stream:
        opened = os.fstat(stream.fileno())
        if [opened.st_dev, opened.st_ino, opened.st_mode, opened.st_nlink,
                opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns] != original_physical['leaf']:
            raise ValueError('Opened replacement target is no longer the admitted original.')
        stream.write(replacement)
        stream.truncate()
        stream.flush()
        os.fsync(stream.fileno())
    changed = read(target, {'bytes': NEW[0], 'sha256': NEW[1]})
    if (changed[2]['leaf'][:4] != original_physical['leaf'][:4]
            or changed[2]['ancestors'] != original_physical['ancestors']):
        raise ValueError('Only original target bytes may change; physical binding changed.')
    test_row, test_physical = write_new(test_target, permanent)
    if source_members() != sorted(sources):
        raise ValueError('Original source membership changed.')
    for name, expected in sources.items():
        if name != 'src/djai/automatic_analysis.py':
            if read(ROOT/name, expected)[2] != captured[str(ROOT/name)][2]:
                raise ValueError('An unrelated original113 source changed.')
        read(Path(archive_rows[name]['archive_path']), expected)
    # Other reviewed inputs remain immutable, including test and staged buffers.
    for name, (_, expected, identity) in captured.items():
        if name != str(target) and read(Path(name), expected)[2] != identity:
            raise ValueError('A reviewed input changed during integration.')
    if read(target, changed[1])[2] != changed[2] or read(test_target, test_row)[2] != test_physical:
        raise ValueError('Integrated source/test changed before final receipt.')
    directory = DESTINATION.lstat()
    if ([directory.st_dev, directory.st_ino, directory.st_mode] != directory_identity
            or DESTINATION.resolve() != DESTINATION):
        raise ValueError('Original one-use reservation directory changed.')
    result = {'schema': 'one-use-hdemucs-admission-result-v1',
              'status': 'integrated_pending_fresh_source_and_runtime_tests',
              'source_modules': 114, 'original_archives': 114, 'unchanged_sources': 113,
              'files': {'src/djai/automatic_analysis.py': changed[1],
                        'tests/test_hdemucs_admission.py': test_row},
              'physical': {'src/djai/automatic_analysis.py': changed[2],
                           'tests/test_hdemucs_admission.py': test_physical},
              'historical_freezes_mutated': False,
              'test_functions_and_assertions_unchanged': True,
              'scope': 'Exact source integration only. Permanent/focused/full/CI/public20 gates remain pending.'}
    result_row, _ = write_new(DESTINATION/'RESULT.json', encode(result))
    print(json.dumps({'status': result['status'], 'result_path': str(DESTINATION/'RESULT.json'),
                      **result_row}, sort_keys=True))


if __name__ == '__main__':
    main()
