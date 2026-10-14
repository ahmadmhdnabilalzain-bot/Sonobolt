"""Preserve existing identical literal records; exclusively add missing leaves."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import zipfile

root = Path.cwd().resolve()
archive_path = root / '.runtime/ci-closed-controls-results-transfer.zip'
raw = archive_path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (15735, '1a47e6e99f83e9ce7a7ef75690d84dd31264959eb738b1c8b1dcb4a49aa098c2')
with zipfile.ZipFile(archive_path) as archive:
    rows = json.loads(archive.read('TRANSFER-MANIFEST.json'))['files']
    assert len(rows) == 8 and sorted(archive.namelist()) == sorted(['TRANSFER-MANIFEST.json', *rows])
    buffers = {}
    for name, row in rows.items():
        path = PurePosixPath(name)
        assert not path.is_absolute() and '..' not in path.parts and name.startswith('.runtime/cloud-reports/')
        value = archive.read(name)
        assert (len(value), hashlib.sha256(value).hexdigest()) == (row['bytes'], row['sha256'])
        target = root / name
        assert target.resolve().is_relative_to(root) and not target.is_symlink()
        if target.exists():
            assert target.is_file() and target.read_bytes() == value
        buffers[target] = value
    written = 0
    for target, value in buffers.items():
        if not target.exists():
            with target.open('xb') as stream:
                stream.write(value)
            written += 1
        assert target.read_bytes() == value
print(json.dumps({'literal_records': 8, 'exclusively_added': written, 'identical_existing_preserved': 8 - written}))
