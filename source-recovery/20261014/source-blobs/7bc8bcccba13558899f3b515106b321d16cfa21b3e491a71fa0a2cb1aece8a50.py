"""Add only peer-reviewed source-only CI fixture paths; preserve original tests."""
from pathlib import Path
import hashlib
import json

root = Path.cwd()
candidate = root / 'development/ci-veracity-source-candidate'
freeze_bytes = (candidate / 'SOURCE-FREEZE.json').read_bytes()
assert (len(freeze_bytes), hashlib.sha256(freeze_bytes).hexdigest()) == (3337, '260ce4c15b23a7eebd31c29b5ffa9f77c86f77eb6af9169bf8f49205dd852b55')
freeze = json.loads(freeze_bytes)
for key in ('owned', 'external'):
    for name, row in freeze[key].items():
        path = candidate / name if key == 'owned' else root / name
        raw = path.read_bytes()
        assert (len(raw), hashlib.sha256(raw).hexdigest()) == (row['bytes'], row['sha256']), str(path)
payload = candidate / 'payload'
assert (payload / 'third_party/veracity-svd/LICENSE').read_bytes() == (root / 'third_party/veracity-svd/LICENSE').read_bytes()
test = root / 'tests/test_veracity_network.py'
before_test = test.read_bytes()
rows = ('third_party/veracity-svd/model.py', 'third_party/veracity-svd/SOURCE.json', 'scripts/prepare_veracity_test_source.py')
buffers = {name: (payload / name).read_bytes() for name in rows}
assert all(not (root / name).exists() for name in rows)
result = []
for name, raw in buffers.items():
    target = root / name
    assert target.parent.is_dir()
    with target.open('xb') as stream:
        stream.write(raw)
    assert target.read_bytes() == raw
    result.append({'path': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
assert test.read_bytes() == before_test
print(json.dumps({'integrated_source_only_paths': result, 'original_test_unchanged': True, 'workflow_changed': False, 'weights_copied': False}))
