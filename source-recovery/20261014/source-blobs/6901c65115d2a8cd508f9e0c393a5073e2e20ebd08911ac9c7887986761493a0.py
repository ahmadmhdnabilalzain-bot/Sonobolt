"""Read-only stdlib verification of the explicit optional-budget packet."""
import hashlib
import json
from pathlib import Path
import sys

root = Path.cwd()
manifest = root / sys.argv[1]
raw = manifest.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (int(sys.argv[2]), sys.argv[3])
data = json.loads(raw)
errors = []
count = 0
for field, base in [('files', manifest.parent), ('external_files', root)]:
    for name, row in data.get(field, {}).items():
        path = base / name
        count += 1
        if not path.is_file():
            errors.append({'path': str(path), 'error': 'missing'})
            continue
        contents = path.read_bytes()
        if (len(contents), hashlib.sha256(contents).hexdigest()) != (row['bytes'], row['sha256']):
            errors.append({'path': str(path), 'error': 'identity mismatch'})
print(json.dumps({'checked': count, 'errors': errors, 'manifest': str(manifest)}))
assert not errors
