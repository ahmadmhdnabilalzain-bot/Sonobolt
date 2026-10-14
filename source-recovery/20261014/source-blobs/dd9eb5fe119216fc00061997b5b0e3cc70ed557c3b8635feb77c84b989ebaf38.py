"""Record the closed diagnostic failure without erasing its historical evidence."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
path = root / '.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
value = json.loads(path.read_bytes())
def ref(name):
    raw = (root / name).read_bytes()
    return {'path': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
base = '.runtime/artbeat-timing-diagnostic-attempt1-actual/guarded-c8d91fce82da4748a1e8bf58e76b44ba/'
result = json.loads((root / (base + 'result.json')).read_bytes())
assert result['status'] == 'failed' and result['returncode'] == 1
value['updated_utc'] = datetime.now(timezone.utc).isoformat()
value['timing_diagnostic333']['actual_diagnostic'].update(
    last_observed='closed_failed', state='closed', returncode=1,
    guard='c8d91fce82da4748a1e8bf58e76b44ba',
    elapsed_seconds=result['elapsed_seconds'],
    peak_process_tree_rss_mib=result['peak_process_tree_rss_mib'],
    raw_records=[ref(base + name) for name in ('result.json', 'stdout.txt', 'stderr.txt')],
    source333_input2_postflight=ref('.runtime/artbeat-timing-diagnostic-attempt1-source-input-postflight.txt'),
    postflight_exit=0, results_qualified=False,
    failure='First source observer: saved logit extent differs; pinned centered-STFT extent investigation and narrow successor required.')
value['current_cloud_guarded_job'] = None
value['next_steps_current'] = [
    'Independently verify pinned producer centered-STFT extent; preserve source333/runtime349/failed attempt.',
    'Create narrow validator and genuine producer shape-control successor without changing scores, events, labels, clocks or caps.',
    'Fresh guarded controls and independent qualification; new runtime source association before actual fixed8 diagnostic.',
    'Keep current96c1 software verification scope distinct from incomplete music/product acceptance; no merge authorized.',
]
path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')
print(json.dumps({'diagnostic': 'closed_failed1', 'active_cloud_guard': None,
                  'software_gate_verified': value['software_gate_verified'], 'merged': False}))
