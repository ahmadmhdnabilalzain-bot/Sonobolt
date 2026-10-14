"""Record only retained terminal metadata and preserve the previous checkpoint."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json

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
guard = json.loads((root / '.runtime/anchor-cli-public-actual/guarded-4f974c6584ce48c3be33c8fed91f8043/result.json').read_bytes())
assert guard['status'] == 'failed' and guard['returncode'] == 1
value['anchor_cli_public_current'].update(
    status='actual_failed_before_native_backend_dedicated_voice_worker_time_budget',
    actual_execution=True, guard='4f974c6584ce48c3be33c8fed91f8043',
    elapsed_seconds=guard['elapsed_seconds'], peak_mib=guard['peak_process_tree_rss_mib'],
    session=80674, returncode=1, passed=0, failed=1, fresh_cloud469_postflight=0,
    waveform_assertions_reached=False, native_backend_reached=False,
    independent_failed_qualification='pending', retained_metadata_members=141,
    original_worker_log_separately_retained=True,
    secondary_controller_error='JSONDecodeError from empty worker stdout',
    cleanup_complete=True, original_failed_producer_fields_absent_preserved=True)
value['current_cloud_guarded_job'] = {'status': 'none', 'last_closed_session': 80674, 'last_returncode': 1}
value['updated_utc'] = datetime.now(timezone.utc).isoformat()
assert path.read_bytes() == old
path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')
print(json.dumps({'backup': str(backup), 'public_case_failed': True, 'waveform_remedy_tested': False, 'cloud_job_live': False}))
