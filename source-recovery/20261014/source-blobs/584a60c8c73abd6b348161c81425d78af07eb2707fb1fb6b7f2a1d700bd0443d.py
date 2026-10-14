"""Root-only future source preparation; no build/install/import/model execution.

Two explicit BSD-code packaging changes preserve the official DBN/HMM bodies.
The untouched publisher archive remains the original authority. No NC model
initializer/assets or tests/data are copied into the product build tree.
"""
import argparse
import ast
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import tarfile

ARCHIVE_PIN = (2469298, '9ed8d684642891cb51b78231ee6226143f5d45aee5dcfc3ba7cfeb7c97ab8900')
OBSERVATION_PIN = (69312, 'd5dcc1846662658d5cdac9cd60289fa91d37fee4d5a84e3f98d17de371252f7b')
REVISION = '27f032e8947204902c675e5e341a3faf5dc86dae'
ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'src/djai/__init__.py').is_file())
HERE = Path(__file__).resolve().parent


def regular(path):
    value = path.lstat()
    if (path.resolve() != path or path.is_symlink() or not stat.S_ISREG(value.st_mode)
            or value.st_nlink != 1):
        raise ValueError('Original physical single-link source required.')
    return value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args()
    archive, destination = args.archive.absolute(), args.destination.absolute()
    runtime = ROOT / '.runtime'
    if (destination.parent != runtime or not destination.name.startswith('madmom-code-only-27f032-')
            or destination.exists() or runtime.resolve() != runtime or runtime.is_symlink()):
        raise ValueError('Fresh direct-child runtime source tree required.')
    before = regular(archive)
    with archive.open('rb') as stream:
        raw = stream.read(ARCHIVE_PIN[0] + 1)
    if regular(archive) != before or (len(raw), hashlib.sha256(raw).hexdigest()) != ARCHIVE_PIN:
        raise ValueError('Untouched fixed publisher archive required.')
    observation_path = HERE / 'SOURCE-ARCHIVE-OBSERVATION.json'
    with observation_path.open('rb') as stream:
        observation_raw = stream.read(OBSERVATION_PIN[0] + 1)
    if (len(observation_raw), hashlib.sha256(observation_raw).hexdigest()) != OBSERVATION_PIN:
        raise ValueError('Original bounded source observation required.')
    observation = json.loads(observation_raw)
    members = {r['path']: r for r in observation['members']}
    destination.mkdir(exist_ok=False)
    rows, patches = [], []
    top = {'LICENSE', 'README.rst', 'CHANGES.rst', 'setup.py', 'setup.cfg', 'pyproject.toml', 'MANIFEST.in'}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as reader:
        for member in reader:
            path = PurePosixPath(member.name)
            if path.parts[0] != 'madmom-' + REVISION or '..' in path.parts:
                raise ValueError('Original archive path differs.')
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError('Only original regular source files may be copied.')
            name = PurePosixPath(*path.parts[1:]).as_posix()
            admitted = (name in top or name.startswith('madmom/')
                        and path.suffix in ('.py', '.pyx', '.pxd', '.h', '.c', '.cpp'))
            if not admitted:
                continue
            if name.startswith('madmom/models/') or member.size > 1024**2:
                raise ValueError('No model-submodule or unbounded source may be copied.')
            data = reader.extractfile(member).read(member.size + 1)
            original_sha = hashlib.sha256(data).hexdigest()
            if len(data) != member.size or original_sha != members[name]['sha256']:
                raise ValueError('Original selected source differs from publisher metadata.')
            old = None
            if name == 'madmom/__init__.py':
                old = b'from . import audio, evaluation, features, io, ml, models, processors, utils'
                new = b'from . import audio, evaluation, features, io, ml, processors, utils'
            elif name == 'setup.py':
                old = b"version = '0.17.dev0'"
                new = b"version = '0.17.dev0+djai.dbncode1'"
            if old is not None:
                if data.count(old) != 1:
                    raise ValueError('Exact two original packaging statements required.')
                data = data.replace(old, new, 1)
                patches.append({'path': name, 'original_sha256': original_sha,
                    'new_sha256': hashlib.sha256(data).hexdigest(),
                    'old_statement': old.decode(), 'new_statement': new.decode(),
                    'scope': 'BSD-code packaging only; DBN/HMM implementation is unchanged.'})
            if name.endswith('.py'):
                ast.parse(data, filename=name)
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(data)
            rows.append({'path': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                         'original_sha256': original_sha})
    if sorted(p['path'] for p in patches) != ['madmom/__init__.py', 'setup.py']:
        raise ValueError('Exactly the two declared packaging changes required.')
    if (destination / 'tests').exists() or (destination / 'madmom/models').exists():
        raise ValueError('Separate test/model material entered the product source tree.')
    record = {'schema': 'fixed-madmom-code-only-tree-v1', 'status': 'prepared_not_built_or_installed',
        'publisher_revision': REVISION, 'package_version': '0.17.dev0+djai.dbncode1',
        'archive_reference': {'path': str(archive), 'bytes': ARCHIVE_PIN[0], 'sha256': ARCHIVE_PIN[1]},
        'source_observation_reference': {'path': str(observation_path), 'bytes': len(observation_raw),
            'sha256': hashlib.sha256(observation_raw).hexdigest()},
        'destination': str(destination), 'files': sorted(rows, key=lambda r: r['path']),
        'packaging_patches': patches, 'trained_model_material_copied': False,
        'test_data_copied': False, 'numerical_or_import_execution': False}
    with (destination / 'DJAI-CODE-ONLY-PROVENANCE.json').open('xb') as stream:
        stream.write((json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + '\n').encode())
    print(json.dumps({'status': record['status'], 'files': len(rows), 'destination': str(destination)}))


if __name__ == '__main__':
    main()
