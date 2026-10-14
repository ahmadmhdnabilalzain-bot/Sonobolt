"""Retain verified exact-head scope and actual numerical dispatch across recovery."""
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
value['selected_current_ci'].update(independent_new_head_verification='complete_selected_software_scope',
    verified_integration='success_attempt2_exact96c1_app15368',
    original_metadata_intake={'pty': 67875, 'state': 'closed', 'returncode': 0, 'archives': 9, 'metadata_leaves': 465},
    reviews=[ref('.runtime/ci-96c1e07-review/independent-four-scopes-review/QUALIFIED.json'),
             ref('.runtime/ci-96c1e07-five-scope-review/QUALIFIED.json'),
             ref('.runtime/ci-96c1e07-review/independent-integration-qualifier-review/REVIEW.json')])
value['selected_current_ci']['qualification_rerun'].update(attempt=2, conclusion='success',
    job_id=113851343375, check_app_id=15368,
    original_success_intake=ref('.runtime/ci-96c1e07-review/qualification-attempt2/INTAKE.json'))
value['selected_current_ci']['scope_boundaries'] = [
    'Declared skips remain exclusions; two unselected workflow jobs skipped; intentional RED preserved.',
    'Three public CLI stderr leaves not uploaded; original driver zero-byte/digest records only.',
    'Controlled software and hidden customer flows do not establish artistic, natural timing, stems or provider acceptance.',
]
value['timing_diagnostic333']['runtime_composition'] = {
    'pty': 53594, 'state': 'closed', 'returncode': 0, 'elapsed_seconds': 249.27728997199983,
    'runtime_rows': 20609, 'old_rows_preserved': 20435,
    'qualification': ref('.runtime/artbeat-timing-runtime349-actual/QUALIFIED-INDEPENDENT.json'),
    'original_transport': 'Combined original SSH footer + parent-observed exit0; separate raw stdout/stderr not captured.',
    'source349_cloud_prepost': [0,0],
}
value['timing_diagnostic333']['actual_diagnostic'] = {
    'pty': 93894, 'last_observed': 'running', 'dispatch_command_returned_live_session': True,
    'association': ref('.runtime/artbeat-timing-diagnostic-dispatch-association.json'),
    'command_review': ref('.runtime/artbeat-timing-diagnostic-command-review/REVIEW.json'),
    'source333_preflight': 0, 'input2_preflight': 0,
    'one_original_deadline_seconds': 600, 'results_qualified': False,
}
value['current_cloud_guarded_job'] = {'pty': 93894, 'last_observed': 'running',
    'kind': 'sole_fixed_eight_artbeat_timing_diagnostic', 'deadline_seconds': 600,
    'process_tree_mib': 3072, 'available_floor_mib': 256, 'minimum_launch_mib': 1536}
value['merge_clearance'] = False
value['software_gate_verified'] = True
value['merge_authorized'] = False
value['whole_product_accepted'] = False
value['next_steps_current'] = [
    'Close actual diagnostic PTY93894; retain original guard/stdout/stderr/full metadata before any conclusions.',
    'Fresh source333/input2 postflight; independently qualify complete fixed8 result and reference-free barrier.',
    'Interpret constant residuals cautiously with primary publisher coordinate evidence; no source/reference shifts or score repair.',
    'Update PR validation to verified96c1 selected scope; keep draft/unmerged/auto-merge off.',
    'Continue bounded natural-music eligibility/default connected product work; full engine remains unfinished.',
]
path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')
print(json.dumps({'exact_commit_software_gate': 'verified', 'diagnostic_pty': 93894,
                  'last_observed': 'running', 'merged': False, 'full_product_complete': False}))
