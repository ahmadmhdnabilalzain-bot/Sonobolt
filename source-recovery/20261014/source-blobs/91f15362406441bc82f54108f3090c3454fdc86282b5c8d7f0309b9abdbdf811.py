"""Preserve completed cleanup metadata; no cleanup or project imports."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / '.runtime/cleanup-post4fede'
DEST = ROOT / 'evidence/cleanup/post4fede'
NAMES = [
    'read-only-allowlist.json', 'process-observation.json', 'validate_cleanup.py',
    'execute_cleanup.ps1', 'EXECUTION-REVIEW.md',
    'execution-20d9a9cf2b024a34bc635ab46de3caac.json',
    'execution-9723bb82639a4ae38ef933f152a4861a.json',
    'independent-postflight.json',
]
result = json.loads((SOURCE / NAMES[-2]).read_bytes())
fresh = json.loads((SOURCE / NAMES[-1]).read_bytes())
assert result['status'] == 'complete' and len(result['deleted_files']) == 54
assert result['logical_deleted_bytes'] == 6991596 and result['directory_allowance'] == 0
assert len(result['per_file_checks']) == 54
assert fresh['mode'] == 'postflight' and len(fresh['candidates']) == 54
assert len(fresh['retained_files']) == 27
assert all(row['absent'] for row in fresh['candidates'])
for row in fresh['preserved_counterparts']:
    pin = row['counterpart']
    raw = Path(pin['path']).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (pin['bytes'], pin['sha256'])
for row in fresh['retained_files']:
    raw = Path(row['path']).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (row['bytes'], row['sha256'])
DEST.mkdir(parents=True, exist_ok=True)
records = []
for name in NAMES:
    raw = (SOURCE / name).read_bytes()
    target = DEST / name
    if target.exists():
        assert target.read_bytes() == raw
    else:
        target.write_bytes(raw)
    records.append({'original_path': str(SOURCE / name),
                    'tracked_path': target.relative_to(ROOT).as_posix(),
                    'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
(DEST / 'RECEIPTS.json').write_text(json.dumps({
    'schema': 'djai.post4fede-cleanup-preservation.v1',
    'published_commit_before_cleanup': result['published_commit'],
    'records': records, 'verified_deleted_files': 54,
    'verified_logical_deleted_bytes': 6991596, 'directory_removals': 0,
    'retained_authorities_checked': 27, 'fresh_postflight_passed': True,
    'cumulative_deleted_files': 982, 'cumulative_logical_deleted_bytes': 208275318,
    'limits': 'No physical disk-free delta or exhaustive process/open-handle observation.'
}, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'preserved_records': len(records), 'deleted': 54,
                  'bytes': 6991596, 'cumulative_files': 982,
                  'cumulative_bytes': 208275318, 'retained': 27}))
