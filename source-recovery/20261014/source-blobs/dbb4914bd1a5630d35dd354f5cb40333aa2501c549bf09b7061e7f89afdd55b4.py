"""Preserve qualified natural metadata without changing the CI source commit."""
import hashlib
import json
from pathlib import Path

root = Path.cwd()
source = root / '.runtime/cloud-reports'
review_path = root / '.runtime/natural-reference-terminal-review/QUALIFIED.json'
review_bytes = review_path.read_bytes()
assert len(review_bytes) == 4791
assert hashlib.sha256(review_bytes).hexdigest() == '08009e65e6de8b5299f5e6d56d5d849e35941e6e2c163b6890786b5188894f92'
review = json.loads(review_bytes)
assert review['qualification_activated'] is False
raw = {name: Path(row['path']).read_bytes() for name, row in review['inputs'].items()}
for name, payload in raw.items():
    row = review['inputs'][name]
    assert len(payload) == row['bytes'] and hashlib.sha256(payload).hexdigest() == row['sha256']
guard = json.loads(raw['guard'])
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
assert guard['output_directory'].endswith('guarded-6224c347a3064e12aa1b70ff3517901a')
for name in ('stdout', 'stderr'):
    assert hashlib.sha256(raw[name]).hexdigest() == guard[name + '_sha256']
destination = root / '.runtime/closed-natural-terminal-snapshot'
destination.mkdir(exist_ok=False)
members = {}
for name, payload in {**raw, 'independent-review': review_bytes}.items():
    path = destination / (name + ('.txt' if name in ('stdout', 'stderr') else '.json'))
    with path.open('xb') as stream:
        stream.write(payload)
    assert path.read_bytes() == payload
    members[path.name] = {'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
manifest = {'schema': 'closed-natural-terminal-snapshot-v1', 'guard_id': '6224c347a3064e12aa1b70ff3517901a',
    'source_commit': '244e6a230a08e81bb8258d24f2c6fea733f8d1cc',
    'preflight_and_postflight': {'members': 159, 'errors': 0},
    'preserved_invocation_failure': 'First postflight omitted manifest size/hash arguments and failed before checks; corrected exact invocation passed. No numerical replay.',
    'scope': 'One constructed eight-second mixture from separate VocalSet and GuitarSet recordings. Seven of eight fixed windows improve over unchanged mixture; first second is worse. No vocal absence, musical quality, generated intro, held-out generalization or production activation certificate.',
    'files': members, 'published': False, 'registry_mutated': False}
payload = (json.dumps(manifest, indent=2, allow_nan=False) + '\n').encode()
with (destination / 'MANIFEST.json').open('xb') as stream:
    stream.write(payload)
print(json.dumps({'literal_records_preserved': len(members), 'manifest_sha256': hashlib.sha256(payload).hexdigest(), 'registry_mutated': False}))
