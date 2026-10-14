"""Collect the completed build's original text streams only; no native execution."""
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile

ROOT = Path('/workspaces/djai-engine')
BASE = ROOT / '.runtime/rubberband-anchor-cli-build-6e433ce6c1914a7e925af4af4aedca28'
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')


def read(path, size, digest, physical=None):
    assert path.resolve(strict=True) == path and path.is_relative_to(ROOT)
    ancestry = []
    for parent in path.parents:
        item = parent.lstat()
        assert stat.S_ISDIR(item.st_mode) and not stat.S_ISLNK(item.st_mode)
        ancestry.append((parent, item.st_dev, item.st_ino, item.st_mode))
    before = path.lstat()
    current = tuple(getattr(before, field) for field in FIELDS)
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
    assert physical is None or current == tuple(physical)
    with path.open('rb') as stream:
        assert tuple(getattr(os.fstat(stream.fileno()), field) for field in FIELDS) == current
        body = stream.read(size + 1)
        assert tuple(getattr(os.fstat(stream.fileno()), field) for field in FIELDS) == current
    assert tuple(getattr(path.lstat(), field) for field in FIELDS) == current
    assert all((p.lstat().st_dev, p.lstat().st_ino, p.lstat().st_mode) == (dev, ino, mode)
               for p, dev, ino, mode in ancestry)
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    return body


record = read(BASE / 'BUILD-OBSERVATION.json', 988773,
    '5e5d5e69296bc1d29104c7d76b7dc051d5cc8039922ac284a42eb7458fcc4a1e')
observation = json.loads(record)
assert observation['status'] == 'complete_compiler_and_metadata_observation_only'
assert observation['audio_processed'] is False and len(observation['stages']) == 19
rows = [stage[key] for stage in observation['stages'] for key in ('stdout', 'stderr')]
assert len(rows) == len({row['path'] for row in rows}) == 38
archive = ROOT / '.runtime/rubberband-anchor-cli-native-build-stage-metadata.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as output:
    for row in rows:
        path = Path(row['path'])
        assert path.parent == BASE and path.suffix == '.txt'
        output.writestr(path.name, read(path, row['bytes'], row['sha256'], row['physical']))
assert read(BASE / 'BUILD-OBSERVATION.json', 988773,
    '5e5d5e69296bc1d29104c7d76b7dc051d5cc8039922ac284a42eb7458fcc4a1e') == record
body = archive.read_bytes()
print(json.dumps({'archive': str(archive), 'bytes': len(body),
    'sha256': hashlib.sha256(body).hexdigest(), 'members': 38,
    'audio_processed': False, 'native_execution': False}))
