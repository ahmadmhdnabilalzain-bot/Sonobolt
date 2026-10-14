"""Fresh source/document checks without target imports or runtime execution."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT / '.runtime/decoded-source-production-integration-design'
proposal_path = HERE / 'SOURCE-PROPOSAL.json'
proposal_body = proposal_path.read_bytes()
proposal = json.loads(proposal_body)


def verify(row):
    body = (ROOT / row['path']).read_bytes()
    assert len(body) == row['bytes']
    assert hashlib.sha256(body).hexdigest() == row['sha256']
    return body


for target in proposal['targets']:
    if target['before'] is not None:
        assert verify(target['before']) == verify(target['retained_original'])
    body = verify(target['after'])
    ast.parse(body, filename=target['target'])
    assert body.endswith(b'\n')
    assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in body.splitlines(keepends=True))
for row in proposal['unchanged_source_reuse_and_reviewed_controls']:
    verify(row)
design = verify(proposal['design'])
design.decode('utf-8')
assert design.endswith(b'\n')
assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in design.splitlines(keepends=True))
verify(proposal['source_archive'])
with zipfile.ZipFile(ROOT / proposal['source_archive']['path']) as handle:
    assert handle.testzip() is None
    assert handle.namelist() == [row['target'] for row in proposal['targets']]
    for target in proposal['targets']:
        assert handle.read(target['target']) == verify(target['after'])
assert len(proposal['prospective_control_ids']) == len(set(proposal['prospective_control_ids'])) == 23
receipt = {
    'schema': 'decoded-source-private-input-binding-metadata-checks-v1',
    'proposal': {'path': proposal_path.relative_to(ROOT).as_posix(), 'bytes': len(proposal_body),
                 'sha256': hashlib.sha256(proposal_body).hexdigest()},
    'outcome': 'PASS', 'source_files': 4, 'documentation_files': 1, 'prospective_cases': 23,
    'checks': ['All pinned proposed/before/original/reused bodies exact.', 'Four Python bodies AST parse.',
               'Five Python/documentation bodies have final newline and no trailing whitespace.',
               'Archive CRC/member order/body joins exact;23 unique prospective IDs.'],
    'target_imports': 0, 'executed_tests': 0,
    'unverified': ['Independent review, runtime tests, frontend clock measurement, parent integration, CI, customer readiness, activation and merge clearance.'],
}
path = HERE / 'METADATA-CHECKS.json'
path.write_bytes(json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
body = path.read_bytes()
print(json.dumps({'receipt': {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
                             'sha256': hashlib.sha256(body).hexdigest()}, 'outcome': 'PASS'}, sort_keys=True))
