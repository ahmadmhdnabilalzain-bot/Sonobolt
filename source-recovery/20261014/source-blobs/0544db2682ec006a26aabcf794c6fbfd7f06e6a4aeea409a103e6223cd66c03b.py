"""Read-only stdlib check of the frozen candidate packet."""
import hashlib
import json
from pathlib import Path

folder = Path('development/spleeter-product-integration-candidate')
release = folder/'SOURCE-RELEASE.json'
raw = release.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (2453, '27335fcf0cb4c0aa975882078b0a127e72f2b9b83019a40964d4f1df6d10b473')
manifest = json.loads(raw)
errors = []
for name, row in manifest['files'].items():
    data = (folder/name).read_bytes()
    if (len(data), hashlib.sha256(data).hexdigest()) != (row['bytes'], row['sha256']):
        errors.append(name)
print(json.dumps({'checked': len(manifest['files']), 'errors': errors}))
assert not errors
