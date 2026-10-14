"""Check declared own/external CI source freeze rows without importing targets."""
from pathlib import Path
import hashlib
import json
import sys

root = Path.cwd().resolve()
manifest = root / sys.argv[1]
raw = manifest.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (int(sys.argv[2]), sys.argv[3])
spec = json.loads(raw)
own = spec['owned'] if 'owned' in spec else spec['files']
external = spec['external'] if 'external' in spec else spec['external_files']
assert isinstance(own, dict) and isinstance(external, dict) and len(own) + len(external) == int(sys.argv[4])
errors = []
for rows, base in ((own, manifest.parent), (external, root)):
    for name, row in rows.items():
        path = base / name
        assert not path.is_symlink() and path.resolve().is_relative_to(root)
        data = path.read_bytes()
        if (len(data), hashlib.sha256(data).hexdigest()) != (row['bytes'], row['sha256']):
            errors.append(str(path))
print(json.dumps({'checked': len(own) + len(external), 'errors': errors, 'manifest': str(manifest)}))
assert not errors
