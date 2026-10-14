"""Join frozen source-analysis roles after acoustic inference; never human GT."""
import hashlib
import json
from pathlib import Path

ROOT = Path('/tmp/djai-panns-first-voice-diagnostic-20261014')
def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

assert not (ROOT / 'DIAGNOSTIC-SUMMARY.json').exists()
frozen_path = ROOT / 'PROTOCOL-FREEZE.json'
assert sha(frozen_path) == '5c0e977483d4f23b35a589b92128e2ef519279fd076795416f03f86b4d5e1f40'
freeze = json.loads(frozen_path.read_bytes())
scored_path = ROOT / 'RAW-SCORES.json'; scored = json.loads(scored_path.read_bytes())
assert scored['status'] == 'diagnostic_acoustic_scores_only' and scored['protocol_sha256'] == sha(frozen_path)
assert scored['human_annotations_read'] is False and scored['professional_qualified'] is False
assert scored['diagnostic_implementation_sha256'] == sha(ROOT / 'score_cloud.py')
checks = [json.loads(path.read_bytes()) for path in (ROOT / 'checks').glob('score-*/CHECK.json')]
assert len(checks) == 1
check = checks[0]; assert check['exit_code'] == 0 and check['guard_status'] == 'complete' and check['scores_sha256'] == sha(scored_path)
guard_path = Path(check['guard_receipt']); assert sha(guard_path) == check['guard_receipt_sha256']
guard = json.loads(guard_path.read_bytes())
assert guard['returncode'] == 0 and guard['status'] == 'complete' and guard['source_inventory_unchanged'] is True
assert guard['command'][-1] == str(ROOT / 'score_cloud.py')
association_path = ROOT / 'ASSOCIATIONS.json'; assert sha(association_path) == freeze['association_sha256']
associations = json.loads(association_path.read_bytes())['segments']
request_path = ROOT / 'BLIND-REQUEST.json'; assert sha(request_path) == freeze['request_sha256']
requests = {row['id']: row for row in json.loads(request_path.read_bytes())['segments']}
lookup = {row['id']: row for row in scored['segments']}
assert len(lookup) == len(requests) == len(associations) == 14 and set(lookup) == set(requests)
joined = []
for role in associations:
    row = lookup[role['id']]; request = requests[role['id']]
    assert row['native_pcm_sha256'] == request['native_pcm_sha256']
    assert (row['source_start_frame'], row['source_end_frame']) == (request['start_frame'], request['end_frame'])
    joined.append({**role, 'target_class_raw_scores': row['target_class_raw_scores'], 'top_classes': row['top_classes'][:8],
                   'native_pcm_sha256': row['native_pcm_sha256'], 'source_start_frame': row['source_start_frame'], 'source_end_frame': row['source_end_frame']})
contrasts = []
for case_id in sorted({row['case_id'] for row in joined}):
    for view in ('original', 'separated_vocals'):
        before = next(row for row in joined if row['case_id'] == case_id and row['view'] == view and row['role'] == 'before_first_svd')
        after = next(row for row in joined if row['case_id'] == case_id and row['view'] == view and row['role'] == 'straddling_first_svd')
        contrasts.append({'case_id': case_id, 'view': view, 'straddle_minus_before_raw_score': {
            name: after['target_class_raw_scores'][name] - before['target_class_raw_scores'][name] for name in freeze['target_class_names']},
            'unequal_duration_control': before['short_unpadded_pre_interval'], 'statistical_significance_claimed': False})
result = {'status': 'source_analysis_roles_joined_after_blind_acoustic_scores', 'protocol_sha256': sha(frozen_path),
          'raw_scores_sha256': sha(scored_path), 'guard_receipt_sha256': sha(guard_path),
          'model_inventory_sha256': scored['model_inventory_sha256'], 'windows': joined, 'contrasts': contrasts,
          'human_annotations_read': False, 'accuracy_estimated': False, 'professional_qualified': False,
          'automatic_cue_acceptance_change': False, 'hold_preserved': True, 'limitations': scored['limits'] + [
              'A straddling10s window can include nearby later activity; it cannot locate an onset inside that window.',
              'The Rxbyn pre-interval control is8.214s, so its clip-level score comparison is duration-confounded.',
              'Source-SVD window roles are acoustic-analysis proposals, not human ground truth.']}
with (ROOT / 'DIAGNOSTIC-SUMMARY.json').open('x') as stream:
    json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False); stream.write('\n')
print(json.dumps({'status': result['status'], 'summary_sha256': sha(ROOT / 'DIAGNOSTIC-SUMMARY.json'),
                  'windows': [{key: row[key] for key in ('case_id', 'view', 'role', 'start_seconds', 'end_seconds', 'target_class_raw_scores')} for row in joined],
                  'contrasts': contrasts, 'professional_qualified': False}, indent=2))
