"""Check the reached-final-observation RED packet before its cloud gate."""
import hashlib
import json
from pathlib import Path

folder = Path('development/spleeter-product-integration-candidate')
freeze = folder/'FINAL-ORDER-RED-FREEZE.json'
raw = freeze.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (2732, '6b39e48b326f9165d6579dca0eb7c784de108f207d1f3cdd74535b62d1dfb680')
manifest = json.loads(raw)
errors = []
for name, row in manifest['files'].items():
    data = (folder/name).read_bytes()
    if (len(data), hashlib.sha256(data).hexdigest()) != (row['bytes'], row['sha256']):
        errors.append(name)
print(json.dumps({'checked': len(manifest['files']), 'errors': errors}))
assert not errors
