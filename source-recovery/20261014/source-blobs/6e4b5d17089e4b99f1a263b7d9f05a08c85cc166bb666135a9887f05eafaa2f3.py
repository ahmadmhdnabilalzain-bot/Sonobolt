"""Read-only stdlib byte check of an explicit frozen candidate manifest."""
import hashlib
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
raw = path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (int(sys.argv[2]), sys.argv[3])
manifest = json.loads(raw)
errors = []
count = 0
for key in ('files', 'preserved_initial_packet'):
    for name, row in manifest.get(key, {}).items():
        data = (path.parent/name).read_bytes()
        count += 1
        if (len(data), hashlib.sha256(data).hexdigest()) != (row['bytes'], row['sha256']):
            errors.append(name)
print(json.dumps({'checked': count, 'errors': errors, 'manifest': str(path)}))
assert not errors
