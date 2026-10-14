import ast
import hashlib
import json
from pathlib import Path

root = Path(r'C:\Users\Opera\Projects\DJAI')
base = root / '.runtime/decoded-pcm-normalizer-preparation'
folder = base / 'inherited-grant-successor'
prior = base / 'SOURCE-PROPOSAL.json'
old = prior.read_bytes()
assert len(old) == 2161 and hashlib.sha256(old).hexdigest() == 'f97ea01b2bc615d06da1f89ad545332bc561c7845bbea00e8494a40c4cdac56e'
value = json.loads(old)
def proof(path):
    body = path.read_bytes()
    ast.parse(body, filename=str(path))
    return {'path': str(path.relative_to(root)).replace('\\', '/'), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
names = [row['target'] for row in value['targets']] + ['tests/test_decoded_source.py']
rows = [{'target': name, 'after': proof(folder / 'proposed' / name), 'before': proof(base / 'proposed' / name)} for name in names]
for name in ('src/djai/pcm_normalize_worker.py', 'tests/test_pcm_normalize.py'):
    assert (folder / 'proposed' / name).read_bytes() == (base / 'proposed' / name).read_bytes()
value.update(targets=rows, expected_worker_cases=11, expected_wrapper_cases=6,
    expected_total_cases=17, predecessor={'path': str(prior.relative_to(root)).replace('\\', '/'),
        'bytes': len(old), 'sha256': hashlib.sha256(old).hexdigest()},
    correction='Capture original context values and callback identities before any resource/clock callback; refuse mutation before adopting allowance or worker result. Retain exact result semantics across final guard before final file proof.',
    status='inactive_source_successor_requires_nonauthor_peer_and_guarded_execution',
    integration_pending=['Source peer and exact worker whitelist in coherent next jobs successor.',
        'Seventeen guarded format/mutation/grant/publication controls.',
        'Report/frontend clock comparison and actual producer use before normalized-input acceptance.'])
path = folder / 'SOURCE-PROPOSAL.json'
with path.open('xb') as handle:
    handle.write((json.dumps(value, sort_keys=True, indent=2) + '\n').encode())
body = path.read_bytes()
print(json.dumps({'path': str(path), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}))
