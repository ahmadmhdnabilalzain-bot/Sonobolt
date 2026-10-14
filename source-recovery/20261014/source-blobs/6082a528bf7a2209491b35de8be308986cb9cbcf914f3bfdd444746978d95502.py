"""Record the actual new-head push and selected dispatch; metadata only."""
from datetime import datetime, timezone
import json
from pathlib import Path
root = Path(__file__).resolve().parents[1]
path = root / '.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
value = json.loads(path.read_bytes())
value['prior_failed_ci32cf'] = value['selected_current_ci']
value['current_head'] = '96c1e07c34925614801fabf9b7c168e2de0d67b8'
value['selected_current_ci'] = {
    'run_id': 37937753591, 'attempt': 1, 'status': 'pending', 'event': 'workflow_dispatch',
    'head_sha': value['current_head'], 'all_nine_selected_jobs_green': False,
    'independent_new_head_verification': 'pending', 'verified_integration': 'pending',
}
value['literal_whitespace_controls']['staged_or_committed'] = 'committed_exact_two_file_scope'
value['literal_whitespace_controls']['new_head'] = value['current_head']
value['current_pr'] = {'number': 1, 'state': 'OPEN', 'isDraft': True,
    'mergedAt': None, 'autoMergeRequest': None, 'headRefOid': value['current_head']}
value['merge_clearance'] = False
value['updated_utc'] = datetime.now(timezone.utc).isoformat()
path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')
print(json.dumps({'current_head': value['current_head'], 'selected_run': 37937753591,
                  'ci_status_last_observed': 'pending', 'merged': False}))
