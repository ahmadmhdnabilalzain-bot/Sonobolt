"""Read-only stdlib verification of twenty-admission original and candidate epochs."""
import hashlib
import json
from pathlib import Path
import sys

root = Path.cwd()
path = root/sys.argv[1]
raw = path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (int(sys.argv[2]), sys.argv[3])
packet = json.loads(raw)
count = 0
for name, expected in packet['files'].items():
    value = (path.parent/name).read_bytes()
    assert {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()} == expected, name
    count += 1
origin = json.loads((path.parent/'SOURCE-ORIGIN.json').read_bytes())
for name, expected in origin['external_files'].items():
    value = (root/name).read_bytes()
    assert {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()} == expected, name
    count += 1
for name, expected in origin['original_copies'].items():
    value = (path.parent/name).read_bytes()
    assert {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()} == expected, name
print(json.dumps({'checked_file_rows': count, 'errors': 0, 'freeze': str(path)}))
