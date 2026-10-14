"""Stdlib-only check of an explicit root-relative source/test manifest."""
import hashlib
import json
from pathlib import Path
import sys

root = Path.cwd()
path = root/sys.argv[1]
raw = path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (int(sys.argv[2]), sys.argv[3])
rows = json.loads(raw)['files']
errors = []
for name, row in rows.items():
    data = (root/name).read_bytes()
    if (len(data), hashlib.sha256(data).hexdigest()) != (row['bytes'], row['sha256']):
        errors.append(name)
print(json.dumps({'checked':len(rows), 'errors':errors}))
assert not errors
