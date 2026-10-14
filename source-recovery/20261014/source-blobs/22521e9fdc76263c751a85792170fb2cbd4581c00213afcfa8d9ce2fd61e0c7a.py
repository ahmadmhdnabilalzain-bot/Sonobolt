"""Validate a fixed source-only ZIP before creating its absent cloud directory."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

root = Path.cwd()
archive = root/'.runtime/compact-pilot-source-transfer.zip'
target = root/'development/jam-alt-compact-pilot-candidate'
assert not target.exists()
raw = archive.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest()) == (int(sys.argv[1]),sys.argv[2])
with zipfile.ZipFile(archive) as stream:
    freeze = stream.read('GATE10-FREEZE.json')
    assert (len(freeze),hashlib.sha256(freeze).hexdigest()) == (28752,'eabef5cc798afbdc7f3e77af7320e8d9c08935e4a727af37c643f39dfaf33996')
    data = json.loads(freeze)
    names = [*data['files'],'GATE10-FREEZE.json']
    assert set(stream.namelist()) == set(names) and len(stream.namelist()) == len(names)
    for name in names:
        path = Path(name)
        assert not path.is_absolute() and '..' not in path.parts
        contents = stream.read(name)
        expected = data['files'].get(name)
        if expected:
            assert (len(contents),hashlib.sha256(contents).hexdigest()) == (expected['bytes'],expected['sha256']), name
    for name in names:
        output = target/name
        assert output.resolve().is_relative_to(target.resolve())
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_bytes(stream.read(name))
print(json.dumps({'source_files':len(names),'status':'exact_source_copy_no_activation'}))
