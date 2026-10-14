"""Verify an exact packet and unpack only into a new named temporary workspace."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

archive=Path(sys.argv[1]).resolve(strict=True)
expected=sys.argv[2]
target=Path(sys.argv[3]).absolute()
if target.parent!=Path('/tmp') or target.exists() or not target.name.startswith('djai-three-song-'):
    raise ValueError('Only a new named /tmp experiment is supported')
if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:
    raise ValueError('Transfer hash mismatch')
with zipfile.ZipFile(archive) as z:
    names=z.namelist()
    if len(names)!=len(set(names)) or any(n.startswith('/') or '..' in Path(n).parts for n in names):
        raise ValueError('Unsafe or duplicate packet member')
    manifest=json.loads(z.read('BASE-MANIFEST.json'))
    if set(names)!={'BASE-MANIFEST.json',*(r['name'] for r in manifest['files'])}:
        raise ValueError('Packet inventory mismatch')
    for row in manifest['files']:
        data=z.read(row['name'])
        if len(data)!=row['bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256']:
            raise ValueError('Packet member changed')
    target.mkdir()
    z.extractall(target)
# Explicit read-only model reuse from the existing installed machine. Actual
# resolved checkpoint hashes are verified by the engine and stage driver.
(target/'models').symlink_to('/workspaces/djai-engine/models',target_is_directory=True)
for row in manifest['files']:
    p=target/row['name']
    if p.stat().st_size!=row['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:
        raise ValueError('Extracted member differs')
(target/'SETUP.json').write_text(json.dumps({'status':'complete','archive_sha256':expected,
    'files_verified':len(manifest['files']),'workspace':str(target),'models_link':'/workspaces/djai-engine/models',
    'source_is_experimental_candidate':True,'production_installation_changed':False},indent=2))
print((target/'SETUP.json').read_text())
