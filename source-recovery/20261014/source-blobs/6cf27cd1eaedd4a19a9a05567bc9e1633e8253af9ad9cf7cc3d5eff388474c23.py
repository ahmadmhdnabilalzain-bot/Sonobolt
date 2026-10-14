"""Fresh source/document checks for the two preserved source successors."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT / '.runtime/decoded-source-production-integration-design/completion-grant-successor'
FOLDERS = [ROOT / '.runtime/decoded-supervised-parent-control-preparation/exact-tmp-guard-successor', HERE]


def verify(row):
    body = (ROOT / row['path']).read_bytes()
    assert len(body) == row['bytes']
    assert hashlib.sha256(body).hexdigest() == row['sha256']
    return body


checks = []
for folder in FOLDERS:
    proposal_path = folder / 'SOURCE-PROPOSAL.json'
    proposal_body = proposal_path.read_bytes()
    proposal = json.loads(proposal_body)
    for target in proposal['targets']:
        if target['before'] is not None:
            assert verify(target['before']) == verify(target['retained_original'])
        body = verify(target['after'])
        ast.parse(body, filename=target['target'])
        assert body.endswith(b'\n')
        assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in body.splitlines(keepends=True))
    document = proposal.get('documentation', proposal.get('design'))
    body = verify(document)
    body.decode('utf-8')
    assert body.endswith(b'\n')
    assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in body.splitlines(keepends=True))
    verify(proposal['source_archive'])
    with zipfile.ZipFile(ROOT / proposal['source_archive']['path']) as handle:
        assert handle.testzip() is None
        assert handle.namelist() == [target['target'] for target in proposal['targets']]
        for target in proposal['targets']:
            assert handle.read(target['target']) == verify(target['after'])
    for key in ('unchanged_source_reuse_and_controls', 'unchanged_source_reuse_and_reviewed_controls', 'reuse_patterns'):
        for row in proposal.get(key, []):
            verify(row)
    for key in ('base_proposal', 'independent_prior_source_peer', 'independent_prior_hold', 'original_design'):
        if key in proposal:
            verify(proposal[key])
    assert len(proposal['prospective_control_ids']) == len(set(proposal['prospective_control_ids'])) == proposal['prospective_cases']
    checks.append({'proposal': proposal_path.relative_to(ROOT).as_posix(), 'proposal_bytes': len(proposal_body),
                   'proposal_sha256': hashlib.sha256(proposal_body).hexdigest(), 'outcome': 'PASS',
                   'prospective_cases': proposal['prospective_cases'], 'executed_tests': 0, 'target_imports': 0})
receipt = {'schema': 'decoded-source-preserved-successors-metadata-checks-v1', 'checks': checks,
           'outcomes': ['All proposed/original/base/peer/reuse body pins exact; Python ASTs and documentation whitespace pass.',
                        'Source archives CRC/member order/body joins exact;three and33 unique prospective IDs.'],
           'unverified': ['Independent successor peer review, runtime tests, public launch binding, frontend clocks, CI and customer readiness.']}
path = HERE / 'METADATA-CHECKS.json'
path.write_bytes(json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
body = path.read_bytes()
print(json.dumps({'checks': checks, 'receipt': {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
                                             'sha256': hashlib.sha256(body).hexdigest()}}, sort_keys=True))
