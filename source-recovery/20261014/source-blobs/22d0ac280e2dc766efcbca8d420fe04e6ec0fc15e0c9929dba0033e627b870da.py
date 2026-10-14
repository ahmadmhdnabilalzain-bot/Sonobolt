"""Read-only stdlib build-prerequisite observation; no target imports/build."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig


def reference(path):
    path = Path(path)
    before = path.stat()
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024**2), b''):
            digest.update(block)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError('Build prerequisite changed during read.')
    return {'path': str(path.resolve()), 'bytes': before.st_size, 'sha256': digest.hexdigest()}


def main():
    rows = {}
    for name in ('numpy', 'scipy', 'mido', 'Cython', 'setuptools', 'wheel', 'pytest-runner',
                 'pip', 'madmom', 'beat-this'):
        try:
            distribution = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            rows[name] = {'status': 'missing'}
            continue
        metadata = [p for p in distribution.files or () if str(p).endswith('.dist-info/METADATA')]
        rows[name] = {'status': 'present', 'version': distribution.version,
                      'requires': list(distribution.requires or ()),
                      'metadata_references': [reference(distribution.locate_file(p)) for p in metadata]}
    compilers = {}
    for name in ('gcc', 'cc', 'g++', 'make'):
        path = shutil.which(name)
        if path is None:
            compilers[name] = {'status': 'missing'}
            continue
        observed = subprocess.run([path, '--version'], capture_output=True, timeout=10)
        compilers[name] = {'status': 'observed', 'command': [path, '--version'],
            'returncode': observed.returncode, 'stdout': observed.stdout.decode('utf-8', errors='strict'),
            'stderr': observed.stderr.decode('utf-8', errors='strict'), 'reference': reference(path)}
    header = Path(sysconfig.get_path('include')) / 'Python.h'
    record = {'schema': 'madmom-build-environment-read-only-v1',
        'scope': 'No package import, build, installation, model or numerical execution.',
        'python': sys.version, 'executable_alias': sys.executable,
        'executable_target_reference': reference(Path(sys.executable).resolve()),
        'prefix': sys.prefix, 'base_prefix': sys.base_prefix,
        'config': {k: sysconfig.get_config_var(k) for k in ('CC', 'CXX', 'SOABI', 'EXT_SUFFIX')},
        'python_header': reference(header) if header.is_file() else {'status': 'missing'},
        'distributions': rows, 'compilers': compilers}
    print(json.dumps(record, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
