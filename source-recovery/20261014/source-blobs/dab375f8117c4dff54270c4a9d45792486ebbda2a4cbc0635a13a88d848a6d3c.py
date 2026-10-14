"""Stdlib-only fresh source admission, executed only by root after integration.

No imports of project/tests, runtime inspection, media reads or test launches.
Exclusively writes one NEW fixed metadata file; prior epochs are never rebased.
"""
import hashlib
import json
from pathlib import Path
import stat
import os

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p/'src/djai/__init__.py').is_file() and (p/'pyproject.toml').is_file())
OUTPUT = ROOT/'.runtime/HDEMUCS-ADMISSION-INTEGRATED-PINS.json'
EXPECTED_INTEGRATION = {
    'src/djai/automatic_analysis.py': (43578, '32ab0aac8317959c412b7cafb253c7ff411c951f1230b31bfd5d8c1a4e82eeb9'),
    'tests/test_hdemucs_admission.py': (8600, 'bec71c526c7238b096ff16cd0216d1fb969fb8cdbcba79b6ee21678ef82c73fc'),
    'src/djai/word_execution.py': (15541, '7a5558347aeb8fe361fd10a60931d9fed6129f5d333aeb6fb28b5653f5c90f18'),
    'src/djai/set_planner.py': (17497, '9ba0136a9f97d4426e99c0e1c5c4d2b536f7ae1665bdfcde42f34320202e7dd6'),
    'src/djai/mix_job.py': (18808, 'd1c80bce4c5bed2e19b60179deabff2bb14a22e2f34025cc71ca9f2461fffa4d'),
    'tests/test_paired_word_overlap.py': (27701, 'a64f1c1d368cbddeeeab457d9589eb6ddaffb5ff0663b8d4256007f499ad250f'),
    'tests/fixtures/paired-word/set_planner.py.txt': (13984, 'b833d6dcf7e4ee1992ba2cee52b93fb7fb27778d13733548cc627cdbf07beb22'),
    'tests/fixtures/paired-word/word_execution.py.txt': (7665, 'c86a6d70b61eb464a7865efeafe01c6fd47922fed3f28afa0943190e8194164c'),
}


def parents(path):
    result = []
    for parent in path.parents:
        row = parent.lstat()
        if (not stat.S_ISDIR(row.st_mode) or parent.is_symlink()
                or parent.resolve() != parent
                or getattr(row, 'st_file_attributes', 0) & 0x400):
            raise ValueError('Source ancestor is indirect: '+str(parent))
        result.append([str(parent), row.st_dev, row.st_ino, row.st_mode])
    return result


def physical(path):
    row = path.lstat()
    if (not path.is_absolute() or path.resolve() != path or path.is_symlink()
            or not stat.S_ISREG(row.st_mode) or row.st_nlink != 1
            or getattr(row, 'st_file_attributes', 0) & 0x400):
        raise ValueError('Source must be physical single-link regular bytes: '+str(path))
    return {'leaf': [row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,
                     row.st_mtime_ns,row.st_ctime_ns], 'ancestors': parents(path)}


def file_row(path):
    before = physical(path)
    digest = hashlib.sha256()
    count = 0
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        if [opened.st_dev,opened.st_ino,opened.st_mode,opened.st_nlink,opened.st_size,opened.st_mtime_ns,opened.st_ctime_ns] != before['leaf']:
            raise ValueError('Opened source differs from original physical leaf.')
        for block in iter(lambda: stream.read(1024*1024), b''):
            count += len(block)
            digest.update(block)
    if physical(path) != before or count != before['leaf'][4]:
        raise ValueError('Source changed during full hashing: '+str(path))
    return {'bytes': count, 'sha256': digest.hexdigest()}, before


def membership():
    result = {p.relative_to(ROOT).as_posix()
              for base in ('src/djai','tests') for p in (ROOT/base).rglob('*.py')}
    result.update(EXPECTED_INTEGRATION)
    result.update(('pyproject.toml','scripts/run_guarded_check.py',
                   Path(__file__).relative_to(ROOT).as_posix()))
    if 'src/djai/__init__.py' not in result or 'tests/test_paired_word_overlap.py' not in result:
        raise ValueError('Fresh source/test membership is incomplete.')
    return sorted(result)


def main():
    if not OUTPUT.parent.is_dir() or OUTPUT.parent.resolve() != OUTPUT.parent:
        raise ValueError('The original owned runtime metadata directory is required.')
    runtime_ancestry = parents(OUTPUT)
    if OUTPUT.exists() or OUTPUT.is_symlink():
        raise ValueError('Fresh admission output already exists; no overwrite/rebase allowed.')
    names = membership()
    if sum(n.startswith('src/djai/') for n in names) != 114 or sum(n.startswith('tests/') and n.endswith('.py') for n in names) != 124:
        raise ValueError('Fresh expected114 source/124 test membership differs.')
    rows, identities = {}, {}
    for name in names:
        rows[name], identities[name] = file_row(ROOT/name)
    for name, expected in EXPECTED_INTEGRATION.items():
        if (rows[name]['bytes'],rows[name]['sha256']) != expected:
            raise ValueError('Root has not integrated the exact reviewed buffer: '+name)
    def verify():
        if parents(OUTPUT) != runtime_ancestry:
            raise ValueError('Original owned runtime metadata ancestry changed.')
        if membership() != names:
            raise ValueError('Fresh source/test membership changed.')
        for name in names:
            current, stamp = file_row(ROOT/name)
            if current != rows[name] or stamp != identities[name]:
                raise ValueError('Fresh original source authority changed: '+name)
    verify()
    value = {'schema':'hdemucs-admission-integrated-source-admission-v1',
        'status':'captured_after_exact_integration_not_tested', 'files':rows,
        'physical':identities,'source_python_count':sum(n.startswith('src/djai/') for n in names),
        'test_python_count':sum(n.startswith('tests/') and n.endswith('.py') for n in names),
        'identity_count':len(names),'exact_integration_names':sorted(EXPECTED_INTEGRATION),
        'limits':{'deadline_seconds':600,'process_tree_mib':3072,
                  'available_floor_mib':256,'minimum_launch_mib':1536},
        'scope':'Fresh114 Python sources/124 tests, exact two predecessor text witnesses, pyproject and original guard bytes only; runtime/native/model/media/accuracy and actual tests remain unqualified.',
        'historical_manifests_mutated':False}
    payload = (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode('utf-8')
    if parents(OUTPUT) != runtime_ancestry:
        raise ValueError('Original output ancestry changed immediately before exclusive publication.')
    with OUTPUT.open('xb') as handle:
        handle.write(payload)
    output, output_identity = file_row(OUTPUT)
    if output != {'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}:
        raise ValueError('New admission publication differs from original serialized payload.')
    verify()
    if file_row(OUTPUT) != (output,output_identity):
        raise ValueError('New admission publication changed after final original source proof.')
    print(json.dumps({'status':'fresh_metadata_captured_not_tested','output_path':str(OUTPUT),
                      **output,'identity_count':len(names)},sort_keys=True))


if __name__ == '__main__':
    main()
