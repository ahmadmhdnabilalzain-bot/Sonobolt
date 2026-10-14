"""Fresh metadata and documentation checks only; no target imports."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT / '.runtime/decoded-supervised-parent-control-preparation'
proposal_path = HERE / 'SOURCE-PROPOSAL.json'
body = proposal_path.read_bytes()
proposal = json.loads(body)


def verify(row):
    data = (ROOT / row['path']).read_bytes()
    assert len(data) == row['bytes']
    assert hashlib.sha256(data).hexdigest() == row['sha256']
    return data


for target in proposal['targets']:
    source = verify(target['after'])
    ast.parse(source, filename=target['target'])
    assert source.endswith(b'\n')
    assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in source.splitlines(keepends=True))
for row in proposal['unchanged_source_reuse_and_controls']:
    verify(row)
documentation = verify(proposal['documentation'])
documentation.decode('utf-8')
assert documentation.endswith(b'\n')
assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in documentation.splitlines(keepends=True))
verify(proposal['source_archive'])
with zipfile.ZipFile(ROOT / proposal['source_archive']['path']) as handle:
    assert handle.testzip() is None
    assert handle.namelist() == [row['target'] for row in proposal['targets']]
    for target in proposal['targets']:
        assert handle.read(target['target']) == verify(target['after'])
assert len(proposal['prospective_control_ids']) == len(set(proposal['prospective_control_ids'])) == 3
receipt = {'schema': 'genuine-supervised-normalizer-parent-source-metadata-checks-v1',
    'proposal': {'path': proposal_path.relative_to(ROOT).as_posix(), 'bytes': len(body),
                 'sha256': hashlib.sha256(body).hexdigest()},
    'outcome': 'PASS', 'prospective_cases': 3,
    'checks': ['All pinned proposed/reused source bodies unchanged.', 'Test AST and source/document whitespace pass.',
               'Archive CRC/members/bodies exact;three unique prospective IDs.'],
    'target_imports': 0, 'executed_tests': 0,
    'unverified': ['Independent source review and genuine3case execution, publicMixController, frontend clocks, musical readiness and CI.']}
path = HERE / 'METADATA-CHECKS.json'
path.write_bytes(json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
data = path.read_bytes()
print(json.dumps({'receipt': {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(data),
                             'sha256': hashlib.sha256(data).hexdigest()}, 'outcome': 'PASS'}, sort_keys=True))
