"""Preserve the held23 inputs before a narrow completion-deadline successor."""
import hashlib
import json
from pathlib import Path

ROOT = Path('C:/Users/Opera/Projects/DJAI')
BASE = ROOT / '.runtime/decoded-source-production-integration-design'
HERE = BASE / 'completion-grant-successor'
proposal_body = (BASE / 'SOURCE-PROPOSAL.json').read_bytes()
assert len(proposal_body) == 11521
assert hashlib.sha256(proposal_body).hexdigest() == 'd370c693217588b67739c2217eeee90aac6b2f3ecc6b019c794645a6114430b7'
proposal = json.loads(proposal_body)
for row in proposal['targets']:
    source = ROOT / row['after']['path']
    body = source.read_bytes()
    assert len(body) == row['after']['bytes'] and hashlib.sha256(body).hexdigest() == row['after']['sha256']
    for folder in ('originals', 'proposed'):
        path = HERE / folder / row['target']
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as handle:
            handle.write(body)
print('Preserved all four held23 bodies in exclusive completion-grant successor.')
