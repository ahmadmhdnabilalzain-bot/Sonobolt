from pathlib import Path
import hashlib
import json

root = Path(r'C:\Users\Opera\Projects\DJAI')
base = root / '.runtime/decoded-pcm-normalizer-preparation'
proposal = base / 'SOURCE-PROPOSAL.json'
body = proposal.read_bytes()
assert len(body) == 2161 and hashlib.sha256(body).hexdigest() == 'f97ea01b2bc615d06da1f89ad545332bc561c7845bbea00e8494a40c4cdac56e'
rows = json.loads(body)['targets']
names = [row['target'] for row in rows] + ['tests/test_decoded_source.py']
target = base / 'inherited-grant-successor'
target.mkdir(exist_ok=False)
for name in names:
    old = base / 'proposed' / name
    raw = old.read_bytes()
    if name in [row['target'] for row in rows]:
        expected = next(row['after'] for row in rows if row['target'] == name)
        assert len(raw) == expected['bytes'] and hashlib.sha256(raw).hexdigest() == expected['sha256']
    new = target / 'proposed' / name
    new.parent.mkdir(parents=True, exist_ok=True)
    with new.open('xb') as handle:
        handle.write(raw)
    assert new.read_bytes() == raw and old.read_bytes() == raw
print(str(target))
