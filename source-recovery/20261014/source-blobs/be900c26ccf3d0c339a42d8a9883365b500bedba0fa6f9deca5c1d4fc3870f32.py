"""Read-only stdlib verification of explicitly root-relative source pins."""
import hashlib
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
raw = path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (int(sys.argv[2]), sys.argv[3])
errors = []
rows = json.loads(raw)['files']
for name, row in rows.items():
    content = Path(name).read_bytes()
    if (len(content), hashlib.sha256(content).hexdigest()) != (row['bytes'], row['sha256']):
        errors.append(name)
print(json.dumps({'checked': len(rows), 'errors': errors, 'manifest': str(path)}))
raise SystemExit(bool(errors))
