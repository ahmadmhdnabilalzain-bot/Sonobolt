"""Pack both explicitly declared CI freeze schemas; reject empty own scopes."""
from pathlib import Path
import hashlib
import json
import sys
import zipfile

root = Path.cwd()
path = root / sys.argv[1]
raw = path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (int(sys.argv[2]), sys.argv[3])
spec = json.loads(raw)
assert ('owned' in spec and 'external' in spec) != ('files' in spec and 'external_files' in spec)
own = spec['owned'] if 'owned' in spec else spec['files']
external = spec['external'] if 'external' in spec else spec['external_files']
assert isinstance(own, dict) and isinstance(external, dict) and len(own) >= 10
selected = {}
for rows, base, include_all in ((own, path.parent, True), (external, root, False)):
    for name, row in rows.items():
        target = base / name
        value = target.read_bytes()
        assert (len(value), hashlib.sha256(value).hexdigest()) == (row['bytes'], row['sha256']), name
        if include_all or name.startswith('.runtime/cloud-reports/'):
            selected[target.relative_to(root).as_posix()] = value
selected[path.relative_to(root).as_posix()] = raw
assert len(selected) > len(own)
manifest = {name: {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()} for name, value in selected.items()}
destination = root / sys.argv[4]
with zipfile.ZipFile(destination, 'x', zipfile.ZIP_DEFLATED) as archive:
    archive.writestr('TRANSFER-MANIFEST.json', json.dumps({'files': manifest}, sort_keys=True))
    for name, value in selected.items():
        archive.writestr(name, value)
payload = destination.read_bytes()
print(json.dumps({'own': len(own), 'external_checked': len(external), 'transfer_members': len(selected), 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}))
