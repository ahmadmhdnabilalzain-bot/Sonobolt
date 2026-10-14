"""Checkpoint actual CI and currently running metadata work."""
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
value['updated_utc'] = datetime.now(timezone.utc).isoformat()
value['selected_current_ci'].update(status='completed', conclusion='success', all_nine_selected_jobs_green=True,
    independent_new_head_verification='running_original_artifact_intake_then_peer_review',
    verified_integration='rerun_requested_after_green_CI')
value['selected_current_ci']['original_metadata_intake'] = {
    'pty': 67875, 'last_observed': 'running', 'numeric_work': False,
    'helper': ref('.runtime/collect_ci96c1e07_metadata_archives_once.py')}
value['selected_current_ci']['qualification_rerun'] = {
    'run_id': 37937747078, 'rerun_command_returncode': 0,
    'original_failed_attempt': ref('.runtime/ci-96c1e07-review/qualification-attempt1/INTAKE.json')}
value['timing_diagnostic333']['actual_eight_controls'] = ref('.runtime/artbeat-timing333-controls-actual/QUALIFIED.json')
value['timing_diagnostic333']['runtime_composition'] = {
    'pty': 53594, 'last_observed': 'running', 'metadata_allowance_seconds': 300,
    'source349': ref('development/artbeat-timing-runtime-composition-candidate/SOURCE-FREEZE.json'),
    'command_review': ref('.runtime/artbeat-timing-runtime-source-review/COMMAND-REVIEW.json'),
    'cloud349_preflight': 0, 'actual_runtime_qualified': False}
value['current_cloud_guarded_job'] = {'status': 'no_numerical_job_running', 'cloud_metadata_composer_pty': 53594}
value['merge_clearance'] = False
value['next_steps_current'] = [
    'Close original9archive intake; independently verify fouradjacent+53 and otherfive exact96c1 scopes.',
    'Inspect exact-head integration qualifier rerun and original artifact; preserve failed attempt1.',
    'Close actual metadata composer349, original runtime receipt+streams+source postflight; independent qualification.',
    'Seal separate diagnostic selection and run original fixed8 under one600 guard only after runtime qualification.',
    'Continue full customer product objective; CI green and controlled passes do not establish musical acceptance.',
]
path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')
print(json.dumps({'ci': 'nine_selected_success', 'independent_ci': 'pending', 'metadata_ptys': [67875,53594], 'merged': False}))
