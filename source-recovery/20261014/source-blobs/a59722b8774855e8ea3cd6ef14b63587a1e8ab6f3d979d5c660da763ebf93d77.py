"""Fixed source-only admission; never imports or launches the public driver."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def physical(path):
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Source authority requires an absolute physical path.')
    directories = []
    for parent in reversed(path.parents):
        value = parent.lstat()
        if (not stat.S_ISDIR(value.st_mode) or stat.S_ISLNK(value.st_mode)
                or getattr(value,'st_file_attributes',0)&0x400):
            raise ValueError('Source ancestor is aliased.')
        directories.append((str(parent),value.st_dev,value.st_ino))
    value = path.lstat()
    if (not stat.S_ISREG(value.st_mode) or value.st_nlink != 1
            or getattr(value,'st_file_attributes',0)&0x400 or not 0 <= value.st_size <= 2*1024**3):
        raise ValueError('Source must be a bounded single-link regular file.')
    return (value.st_dev,value.st_ino,value.st_size,value.st_mtime_ns,value.st_ctime_ns),tuple(directories)


def digest(path):
    original = physical(path); sha = hashlib.sha256(); size = 0
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev,opened.st_ino,opened.st_size,opened.st_mtime_ns,opened.st_ctime_ns) != original[0]:
            raise ValueError('Opened source authority differs.')
        while True:
            block = stream.read(min(1024**2,original[0][2]-size+1))
            if not block: break
            size += len(block)
            if size > original[0][2]: raise ValueError('Frozen source grew.')
            sha.update(block)
    if size != original[0][2] or physical(path) != original:
        raise ValueError('Frozen source changed during byte proof.')
    return {'bytes':size,'sha256':sha.hexdigest()},original


def main():
    if sys.argv[1:] != ['--check'] or not sys.dont_write_bytecode:
        raise ValueError('Use -B and --check for metadata-only source admission.')
    freeze = HERE/'CURRENT-FREEZE.json'; original = physical(freeze)
    if original[0][2] > 1024**2: raise ValueError('Small source freeze exceeded.')
    with freeze.open('rb') as stream: raw = stream.read(original[0][2]+1)
    if len(raw) != original[0][2] or physical(freeze) != original:
        raise ValueError('Original freeze changed during bounded parse.')
    specification = json.loads(raw)
    if (specification.get('schema') != 'public-twenty-word-source-freeze-v1'
            or specification.get('status') != 'prepared_NOT_admitted_for_numerical_execution'):
        raise ValueError('Fixed source preparation epoch differs.')
    snapshots = []
    for key,prefix in (('files',HERE),('external_files',ROOT)):
        for relative,expected in specification[key].items():
            name = Path(relative)
            if name.is_absolute() or '..' in name.parts:
                raise ValueError('Frozen member escaped explicit relative allowlist.')
            path = prefix/name; observed,stamp = digest(path)
            if observed != expected: raise ValueError('Current frozen source differs: '+relative)
            snapshots.append((path,expected,stamp))
    sources = tuple(sorted(path.relative_to(ROOT).as_posix() for path in (ROOT/'src/djai').glob('*.py')))
    expected = tuple(sorted(specification['production_source_members']))
    if sources != expected or len(sources) != 114:
        raise ValueError('Current114 production membership differs.')
    tests = tuple(sorted(path.relative_to(ROOT).as_posix() for path in (ROOT/'tests').rglob('*.py')))
    if tests != tuple(sorted(specification['production_test_members'])) or len(tests) != 124:
        raise ValueError('Current124 production test membership differs.')
    for path,expected,stamp in snapshots:
        observed,after = digest(path)
        if observed != expected or after != stamp: raise ValueError('Original source changed after admission.')
    if physical(freeze) != original or tuple(sorted(path.relative_to(ROOT).as_posix() for path in (ROOT/'src/djai').glob('*.py'))) != sources:
        raise ValueError('Original source/freeze membership changed after admission.')
    if tuple(sorted(path.relative_to(ROOT).as_posix() for path in (ROOT/'tests').rglob('*.py'))) != tests:
        raise ValueError('Original test membership changed after admission.')
    print(json.dumps({'status':'source_checked_NOT_numerical_authorization',
        'source_members':114,'regression_members':124,'predecessor_witnesses':2,'checked_members':len(snapshots),
        'freeze_sha256':hashlib.sha256(raw).hexdigest(),
        'scope':'Explicit source/metadata only; no recording stat/hash/decode, project/package import, model, public CLI or worker execution.'},sort_keys=True))


if __name__ == '__main__':
    main()
