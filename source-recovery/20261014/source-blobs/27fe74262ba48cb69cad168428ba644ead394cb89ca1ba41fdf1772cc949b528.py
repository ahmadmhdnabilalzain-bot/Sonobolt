"""Fresh metadata checks for both sealed repair proposals; no target imports."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT / '.runtime/customer-readiness-next-step/natural-original-proof-roundtrip-successor'


def verify(row):
    body = (ROOT / row['path']).read_bytes()
    assert len(body) == row['bytes']
    assert hashlib.sha256(body).hexdigest() == row['sha256']
    return body


checks = []
for folder in (HERE, HERE / 'ordering-composition'):
    proposal_path = folder / 'SOURCE-PROPOSAL.json'
    proposal_body = proposal_path.read_bytes()
    proposal = json.loads(proposal_body)
    for target in proposal['targets']:
        if target['before'] is not None:
            assert verify(target['before']) == verify(target['retained_original'])
        after = verify(target['after'])
        ast.parse(after, filename=target['target'])
        assert after.endswith(b'\n')
        assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in after.splitlines(keepends=True))
    for row in proposal['unchanged_reuse_and_existing_controls']:
        verify(row)
    archive_body = verify(proposal['source_archive'])
    with zipfile.ZipFile(ROOT / proposal['source_archive']['path']) as handle:
        assert handle.testzip() is None
        assert handle.namelist() == [row['target'] for row in proposal['targets']]
        for target in proposal['targets']:
            assert handle.read(target['target']) == verify(target['after'])
    assert len(proposal['prospective_control_ids']) == len(set(proposal['prospective_control_ids'])) == 12
    checks.append({'proposal': proposal_path.relative_to(ROOT).as_posix(),
                   'proposal_bytes': len(proposal_body), 'proposal_sha256': hashlib.sha256(proposal_body).hexdigest(),
                   'metadata_checks': 'PASS', 'prospective_cases': 12,
                   'target_imports': 0, 'executed_tests': 0})
receipt = {'schema': 'natural-original-proof-repair-metadata-checks-v1', 'checks': checks,
           'outcomes': ['Pinned bodies, unchanged source controls, retained originals, AST parse, ZIP CRC/members/bodies, unique prospective IDs, and source whitespace all pass.'],
           'git_no_index_check': {'direct': {'exit_code': 1, 'output': ''}, 'ordering': {'exit_code': 1, 'output': ''},
                                  'meaning': 'Files differ; no whitespace diagnostics emitted. Exit 1 is not a runtime-test pass.'},
           'unverified': ['Runtime execution, integration behavior, independent review, CI, musical calibration, readiness, activation, and merge clearance.']}
path = HERE / 'METADATA-CHECKS.json'
path.write_bytes(json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
body = path.read_bytes()
print(json.dumps({'checks': checks, 'receipt': {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
                                             'sha256': hashlib.sha256(body).hexdigest()}}, sort_keys=True))
