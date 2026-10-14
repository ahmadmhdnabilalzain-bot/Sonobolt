"""Check explicit candidate members and root-relative dependencies; stdlib only."""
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
for field, base in [('files', manifest.parent), ('preserved_initial_packet', manifest.parent), ('external_dependencies', root)]:
    for name, row in data.get(field, {}).items():
        path = base / name
        contents = path.read_bytes()
        count += 1
        if (len(contents), hashlib.sha256(contents).hexdigest()) != (row['bytes'], row['sha256']):
            errors.append(str(path))
print(json.dumps({'checked': count, 'errors': errors, 'manifest': str(manifest)}))
assert not errors
