"""Assemble an explicit metadata-only publication allowlist; never publish or delete."""
import hashlib
import json
from pathlib import Path

ROOT = Path('C:/Users/Opera/Projects/DJAI')
RUNTIME = ROOT / '.runtime'
OUT = RUNTIME / 'handover-github-publication-root'
FINAL = 'evidence/handover/20261016/final/'
HELPERS = 'development/github-recovery/handover/'
rows = []


def add(source, target, role='handover_evidence'):
    source = ROOT / source
    raw = source.read_bytes()
    assert len(raw) < 1024 * 1024 and b'\0' not in raw
    raw.decode('utf-8-sig')
    rows.append({'source_path': str(source), 'target': target, 'role': role,
        'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})


add('CLAUDE_HANDOVER_20261016.md', 'CLAUDE_HANDOVER_20261016.md', 'complete_Claude_handover')
evidence = [
    ('handover-github-publication-root/SOURCE-ARCHIVE-IDENTITY.json', 'source-archive-identity.json'),
    ('handover-source-refresh-20261016/FINAL-LOCAL-VERIFICATION-v2.json', 'source-local-verification.json'),
    ('handover-source-refresh-20261016/FINAL-COVERAGE-v2.json', 'source-coverage.json'),
    ('handover-final-independent/SOURCE-ARCHIVE-REVIEW.json', 'source-archive-review.json'),
    ('handover-final-independent/PROTECTED-CHECKOUT-PRE-CLEANUP-SNAPSHOT.json', 'protected-checkout-before.json'),
    ('handover-preservation-actual-independent/range-38929189959/ACTUAL-REVIEW.json', 'preservation-actual-review.json'),
    ('handover-preservation-actual-independent/range-38929189959/VERIFIED-PORTABLE-INPUT-MAP.json', 'verified-portable-input-map.json'),
    ('handover-preservation-actual-independent/range-38929189959/extracted/PRESERVATION-RESULT.json', 'preservation-cloud-result.json'),
    ('handover-preservation-actual-independent/range-38929189959/RANGE-PARTITION-SUPPLEMENT.json', 'preservation-range-partitions.json'),
    ('handover-preservation-actual-independent/range-38929189959/RETENTION.json', 'preservation-metadata-retention.json'),
    ('handover-preservation-actual-independent/ACTUAL-REVIEW.json', 'preservation-failed-accept-header-review.json'),
    ('handover-preservation-actual-independent/SAFE-HTTP-CLASSIFICATION.json', 'preservation-header-probe.json'),
    ('handover-preservation-actual-independent/retry-38925130994/ACTUAL-REVIEW.json', 'preservation-failed-timeout-review.json'),
    ('handover-github-publication-root/FINAL-CLEANUP-GITHUB-GRAPH.json', 'cleanup-GitHub-graph.json'),
    ('handover-github-publication-root/FINAL-CLEANUP-PRESERVATION-PRECONDITION.json', 'cleanup-preservation-precondition.json'),
    ('handover-github-publication-root/FROZEN-DEPENDENCIES-v2.json', 'cleanup-frozen-dependencies.json'),
    ('handover-github-publication-root/CLEANUP-TIMESTAMP-REFUSAL.json', 'cleanup-timestamp-refusal.json'),
    ('handover-github-publication-root/CLEANUP-SUMMARY.json', 'cleanup-summary.json'),
    ('handover-final-independent/FINAL-CLEANUP-PLAN-REVIEW.json', 'cleanup-exact-plan-review.json'),
    ('handover-final-independent/CLEANUP-TIMESTAMP-REPAIR-SOURCE-REVIEW.json', 'cleanup-timestamp-repair-source-review.json'),
    ('handover-cleanup-post-independent/POST-CLEANUP-REVIEW.json', 'cleanup-independent-post-review.json'),
    ('handover-cleanup-audit-published-20261016/PUBLICATION-RESULT.json', 'cleanup-audit-publication.json'),
    ('handover-final-independent/FINAL-CLEANUP-AUDIT-CONTENT-REVIEW.json', 'cleanup-audit-content-review.json'),
    ('handover-local-environment-ownership-independent/OWNERSHIP-REVIEW.json', 'retained-environment-ownership-review.json'),
    ('handover-final-independent/CLEANUP-SOURCE-REVIEW.json', 'cleanup-planner-source-review.json'),
    ('handover-final-independent/CLEANUP-AUDIT-PUBLISHER-SOURCE-REVIEW.json', 'cleanup-audit-publisher-source-review.json'),
    ('handover-final-independent/AUDIT-INPUT-CONSTRUCTOR-SOURCE-REVIEW.json', 'audit-input-constructor-source-review.json'),
    ('handover-final-independent/FINAL-ASSEMBLER-SOURCE-REVIEW.json', 'final-assembler-source-review.json'),
    ('handover-github-publication-root/AUTOMATION-DISABLED.json', 'automation-disabled.json'),
]
for source, name in evidence:
    add('.runtime/' + source, FINAL + name)
for source, alias in [
    ('handover-publication-source-20261016', 'initial'),
    ('handover-preservation-transport-repair-root-20261016', 'header-repair'),
    ('handover-preservation-range-root-20261016', 'range-repair'),
]:
    for name in ('MANIFEST.json', 'ROOT-REMOTE-READBACK.json'):
        add('.runtime/' + source + '/sealed-publication/' + name,
            FINAL + alias + '-' + name.lower())
helpers = [
    ('handover-cleanup-source/prepare_cleanup.py', 'prepare_cleanup.py'),
    ('handover-cleanup-source/Remove-VerifiedDJAI.ps1', 'Remove-VerifiedDJAI-v1.ps1'),
    ('handover-cleanup-source/Remove-VerifiedDJAI-v2.ps1', 'Remove-VerifiedDJAI-v2.ps1'),
    ('handover-github-publication-root/refresh_remote_graph.py', 'refresh_remote_graph.py'),
    ('handover-github-publication-root/prepare_final_cleanup.py', 'prepare_final_cleanup.py'),
    ('handover-github-publication-root/build_final_closure.py', 'build_final_closure.py'),
    ('handover-github-publication-root/constrain_cleanup_freeze.py', 'constrain_cleanup_freeze.py'),
    ('handover-github-publication-root/upload_source_archive.py', 'upload_source_archive.py'),
    ('handover-cleanup-audit-input-preparation/prepare_audit_input.py', 'prepare_audit_input.py'),
    ('handover-cleanup-audit-publication-source/publish_cleanup_audit.py', 'publish_cleanup_audit.py'),
    ('handover-final-publication-20261016/assemble_handover.py', 'assemble_handover.py'),
    ('seal-reviewed-payload.py', 'seal-reviewed-payload.py'),
    ('verify-rebinding-repair-publication-20261015.py', 'verify-remote-publication.py'),
]
for source, name in helpers:
    add('.runtime/' + source, HELPERS + name, 'inactive_explicit_historical_handover_utility')
supplement_root = RUNTIME / 'handover-final-independent/inactive-supplement-v3'
supplement = json.loads((supplement_root / 'ASSEMBLED.json').read_bytes())
assert len(supplement['files']) == 25
for target, expected in supplement['files'].items():
    add(str((supplement_root / 'assembled' / target).relative_to(ROOT)), target,
        'inactive_licensed_source_recovery_supplement')
    assert {'bytes': rows[-1]['bytes'], 'sha256': rows[-1]['sha256']} == expected
assert len({row['target'].casefold() for row in rows}) == len(rows)
closure = {'schema': 'djai-final-handover-publication-closure-v1',
    'authorized_to_assemble': True, 'engine_features_frozen': True,
    'engine_head': '6d6b218a3216499b88836afcb1b71a736015a585',
    'parent_head': '74b53a479d87bbb26ae5dce65e0db17efacd4406',
    'branch': 'codex/claude-handover-20261016', 'files': rows}
path = OUT / 'FINAL-PUBLICATION-CLOSURE.json'
with path.open('x', encoding='utf-8', newline='\n') as stream:
    json.dump(closure, stream, indent=2)
    stream.write('\n')
print(json.dumps({'path': str(path), 'files': len(rows), 'bytes': path.stat().st_size,
    'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'published': False}))
