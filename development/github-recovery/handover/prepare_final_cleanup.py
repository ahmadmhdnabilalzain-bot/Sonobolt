"""Write a preservation-bound metadata precondition and invoke the approved planner."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path('C:/Users/Opera/Projects/DJAI')
OUT = ROOT / '.runtime/handover-github-publication-root'
ACTUAL = ROOT / '.runtime/handover-preservation-actual-independent/range-38929189959'


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


review_path = ACTUAL / 'ACTUAL-REVIEW.json'
assert pin(review_path)['sha256'] == 'e0689deca0c40c3b1b74dd67e28717426d5608a9d5d6ad7d12da346fb6f73be5'
review = json.loads(review_path.read_bytes())
assert review['decision'] == 'PASS_PRIVATE_SOURCE_RECOVERY_AND_ALL32_DURABLE_ARCHIVE_COPIES'
assert review['run_id'] == 38929189959 and review['conclusion'] == 'success'
result_path = ACTUAL / 'extracted/PRESERVATION-RESULT.json'
assert pin(result_path)['sha256'] == '1e767c2e02de9830c7d7afbc74c4480ad57ea0ecebc69b2e59961c0843343c27'
result = json.loads(result_path.read_bytes())
assert result['status'] == 'passed' and result['release_id'] == 415087261
assert len(result['artifacts']) == 32
assert sum(row['bytes'] for row in result['artifacts']) == 4753079081
assert all(row['private_uploaded_and_redownloaded'] for row in result['artifacts'])
source = json.loads((ACTUAL / 'extracted/source-recovery-readback.json').read_bytes())
duplicates = json.loads((ACTUAL / 'extracted/published-duplicates-readback.json').read_bytes())
assert source['five_commit_bundle_verify_exit'] == 0 and len(source['advertised_heads']) == 5
assert duplicates['git_cat_file_exit'] == 0 and duplicates['all_saved_local_SHA256_joined_to_GitHub_clone']
assert duplicates['files'] == 19583 and duplicates['unique_blobs'] == 5129
graph = OUT / 'FINAL-CLEANUP-GITHUB-GRAPH.json'
assert pin(graph)['sha256'] == '567ff1a3fe044a5573fb6dc3dcfa8ff143372b2714c6816cf5f459a9ba3dd949'
record = {'schema': 'djai-durable-cleanup-precondition-v1',
    'status': 'verified_durable_github_recovery', 'cloud_utility_status': 'passed',
    'duplicate_graph_verification_exit_code': 0,
    'source_zip_sha256': source['restore']['ZIP_sha256'],
    'source_zip_download_readback_sha256': source['sha256'],
    'release_id': 415087261, 'graph_sha256': pin(graph)['sha256'],
    'verified_utc': datetime.now(timezone.utc).isoformat(),
    'dependency_metadata_durable': False,
    'actual_run': 38929189959, 'actual_result_identity': pin(result_path),
    'independent_review_identity': pin(review_path),
    'no_rebuildable_subtree_deletion': True}
precondition = OUT / 'FINAL-CLEANUP-PRESERVATION-PRECONDITION.json'
with precondition.open('x', encoding='utf-8', newline='\n') as stream:
    json.dump(record, stream, indent=2)
    stream.write('\n')
inputs = {
    'duplicates': ROOT / '.runtime/ignored-source-preservation-audit/PUBLISHED-DUPLICATE-CLEANUP-CANDIDATES.json',
    'bundles': ROOT / '.runtime/github-handover-storage-audit/BUNDLE-CANDIDATES.json',
    'graph': graph, 'preservation': precondition,
    'frozen-dependencies': OUT / 'FROZEN-DEPENDENCIES-v2.json'}
planner = ROOT / '.runtime/handover-cleanup-source/prepare_cleanup.py'
assert pin(planner)['sha256'] == '10de49f49ebfc3c75138f080c23d40211e240d74c7ab45ac04ec443562f51976'
args = [sys.executable, '-B', str(planner)]
for role, path in inputs.items():
    args.extend(['--' + role, str(path), '--' + role + '-sha256', pin(path)['sha256']])
args.extend(['--git-dir', str(ROOT / '.runtime/intro-corpus-20261014/github-sync.git'),
    '--powershell', 'pwsh', '--output', str(OUT / 'FINAL-CLEANUP-PLAN.json')])
completed = subprocess.run(args, check=False, timeout=900)
raise SystemExit(completed.returncode)
