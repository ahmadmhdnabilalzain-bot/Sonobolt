"""Metadata-only checkpoint update; preserve the exact preceding body."""
from pathlib import Path
import hashlib
import json
from datetime import datetime, timezone

root = Path(r'C:\Users\Opera\Projects\DJAI')
path = root / '.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old = path.read_bytes()
backup = root / '.runtime/recovery-snapshots' / ('checkpoint-' + hashlib.sha256(old).hexdigest() + '.json')
if backup.exists():
    assert backup.read_bytes() == old
else:
    with backup.open('xb') as stream:
        stream.write(old)
value = json.loads(old)
qpath = root / '.runtime/rubberband-anchor-waveforms-actual/QUALIFIED.json'
body = qpath.read_bytes()
assert len(body) == 37833 and hashlib.sha256(body).hexdigest() == '4a235bb24f6862c97443fe2039a76d548a12adbace7696685770a822149f19c2'
value['native_anchor_waveforms_current'].update(
    status='actual_complete6_independently_qualified_standalone_synthetic',
    qualification={'path': str(qpath.relative_to(root)).replace('\\', '/'), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()},
    integrated_public_remedy=False, natural_activation=False, merge_clearance=False)
guard = json.loads((root / '.runtime/jamalt-current-word-loader14-red-actual/guarded-a76ce75be9944deab187300c845b4e5e/result.json').read_bytes())
assert guard['status'] == 'failed' and guard['returncode'] == 1
value['word_loader14_current'].update(
    status='actual_failed12_passed2_failed_fixture_relative_path', actual_execution=True,
    guard='a76ce75be9944deab187300c845b4e5e', returncode=1, passed=12, failed=2,
    errors=0, skipped=0, elapsed_seconds=guard['elapsed_seconds'], peak_mib=guard['peak_process_tree_rss_mib'],
    fresh_cloud308_postflight=0,
    failure='Fixture absolute reference refused before intended qualification scope/source assertions; those assertions not reached',
    original_failed_producer_missing_fields_preserved=True)
value['current_cloud_guarded_job'] = {'status': 'none', 'last_closed_session': 88339, 'last_returncode': 1}
value['tracked_doc_mutation'].update(last_diff_check_exit=0, published=False)
value['whole_product_accepted'] = False
value['updated_utc'] = datetime.now(timezone.utc).isoformat()
assert path.read_bytes() == old
path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')
print(json.dumps({'backup': str(backup), 'native6_qualified': True, 'loader14_failed': True, 'cloud_job_live': False, 'merge_clearance': False}))
