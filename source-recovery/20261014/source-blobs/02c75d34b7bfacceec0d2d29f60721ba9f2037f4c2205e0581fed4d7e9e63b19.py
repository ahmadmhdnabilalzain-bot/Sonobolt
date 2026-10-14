"""Durable parent-observed checkpoint, metadata only."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
path = root / '.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
report = json.loads(path.read_bytes())
def ref(name):
    raw = (root / name).read_bytes()
    return {'path': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
report['updated_utc'] = datetime.now(timezone.utc).isoformat()
report['current_head'] = '32cf9f63360bceaa8a209e4b7f6732a0dbc125f4'
report['merge_clearance'] = False
report['selected_current_ci'] = {
    'run_id': 37933507955, 'attempt': 1, 'status': 'completed', 'conclusion': 'failure',
    'head_sha': report['current_head'], 'base_linux': 'failed_committed_whitespace',
    'base_windows': 'failed_committed_whitespace', 'other_seven_selected_jobs': 'success',
    'fresh_partial_scopes': ref('.runtime/ci-32cf9f6-review/independent-partial-scope-review/QUALIFIED.json'),
    'verified_integration': 'not_qualified',
}
report['literal_whitespace_controls'] = {
    'actual_guard': '3b552c3e0e3e42ee9b2aa6827a475221',
    'parent_pty': 72070, 'pty_state': 'closed', 'returncode': 0,
    'passed': 10, 'other_outcomes': 0,
    'qualified': ref('.runtime/ci-literal-whitespace10-actual/QUALIFIED.json'),
    'source13_cloud_preflight': 0, 'source13_cloud_postflight': 0,
    'installation': ref('.runtime/literal-whitespace-installation.json'),
    'canonical_files_installed': ['scripts/check_literal_whitespace.py', '.github/workflows/verify.yml'],
    'staged_or_committed': False,
    'fresh_exact_new_sha_all_nine_ci_required': True,
}
report['current_cloud_guarded_job'] = {'status': 'none_running', 'last_original_guard_closed': True}
report['timing_diagnostic333'] = {
    'source_review': ref('.runtime/artbeat-timing-successor-source-review/REVIEW.json'),
    'actual_eight_controls': 'not_executed', 'runtime_composition': 'not_executed',
    'actual_diagnostic': 'not_executed', 'provider_activated': False,
}
report['next_steps_current'] = [
    'Resolve narrow checker helper exact-commit association before finite staging.',
    'Commit only reviewed fix scope on codex branch and run all nine fresh selected CI jobs.',
    'Independently qualify exact new head original artifacts; merge remains unauthorized.',
    'Serially admit and run timing333 eight controls, fresh runtime, then fixed eight-case diagnostic.',
    'Continue full product objective; controlled passes are not musical acceptance.',
]
raw = (json.dumps(report, indent=2, sort_keys=True) + '\n').encode()
path.write_bytes(raw)
print(json.dumps({'checkpoint': str(path), 'bytes': len(raw), 'merge_clearance': False, 'cloud_job_running': False}))
