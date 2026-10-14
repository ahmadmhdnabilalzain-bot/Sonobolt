"""Change only the reviewed connected fixture family in the held proposal."""
from pathlib import Path
import hashlib
import json

root = Path.cwd()
raw = (root / '.runtime/verify-workflow-final-review.yml').read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (31953, '1e4623f1db40fd1e8f38cf211d9a19071faa89bae8dc85b6212494b6e67324d9')
before = b'PYTHONPATH: development/ci-connected-current-admission-candidate:src'
after = b'PYTHONPATH: development/ci-connected-pytest-root-successor:src'
assert raw.count(before) == 1
value = raw.replace(before, after)
target = root / '.runtime/verify-workflow-connected-root-review.yml'
with target.open('xb') as stream:
    stream.write(value)
print(json.dumps({'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest(), 'change': 'one reviewed connected fixture PYTHONPATH', 'workflow_mutated': False}))
