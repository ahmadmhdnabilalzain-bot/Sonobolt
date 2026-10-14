"""Sequential existing-cloud stages; no GT or model acquisition; guarded receipts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import traceback
from common import ROOT, REPO, load, save, sha, verify_freeze

PYTHON = '/workspaces/djai-engine/.venv/bin/python'

def checkpoint(path, value):
    raw = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n'
    temporary = path.with_suffix('.tmp'); temporary.write_text(raw); temporary.replace(path)

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--split', choices=('development','heldout','all'), default='all'); args = parser.parse_args()
    verify_freeze(); authorization_path = ROOT / 'ROOT-PUBLICATION-AUTHORIZATION.json'; authorization_sha = sha(authorization_path)
    authorization = load(authorization_path); catalogue = load(ROOT / 'BOUND-SOURCE-CATALOGUE.json')
    rows = [row for row in catalogue['tracks'] if args.split == 'all' or row['split'] == args.split]
    assert rows and all(row['recording_family_id'] in authorization['authorized_family_ids'] for row in rows)
    rows.sort(key=lambda row: (row['split'] != 'development', row['recording_family_id']))
    batch = ROOT / ('batch-' + args.split); batch.mkdir(exist_ok=False)
    ledger = {'status': 'running', 'planned': len(rows), 'completed': 0, 'cases': [],
              'rights_refusals': catalogue['rights_refusals'], 'authorization_sha256': authorization_sha,
              'source_freeze_sha256': sha(ROOT / 'SOURCE-FREEZE-V3.json'), 'human_labels_read': False,
              'planned_family_ids': [row['recording_family_id'] for row in rows],
              'professional_qualified': False, 'production_ready': False}
    checkpoint(batch / 'LEDGER.json', ledger)
    env = dict(os.environ, PYTHONPATH=str(REPO / 'src'), PYTHONDONTWRITEBYTECODE='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
               OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2')
    stop_new_launches = False
    for row in rows:
        case = ROOT / 'cases' / row['recording_family_id'].replace(':', '-'); case.mkdir(parents=True, exist_ok=True)
        summary = {'recording_family_id': row['recording_family_id'], 'split': row['split'], 'artist_family': row['artist_family'],
                   'source_sha256': row['source_sha256'], 'status': 'running', 'stages': []}
        if stop_new_launches:
            summary.update(status='unattempted_after_harness_failure', reason='No new launch until supervisor cleanup and bindings independently verified.')
            save(case/'CASE-SUMMARY.json',summary);ledger['cases'].append(summary)
            ledger['completed']=len(ledger['cases']);checkpoint(batch/'LEDGER.json',ledger)
            continue
        for stage in ('svd', 'separate', 'asr', 'panns', 'decide'):
            assert sha(authorization_path) == authorization_sha; verify_freeze()
            stage_folder = case / ('execution-' + stage); stage_folder.mkdir(exist_ok=False)
            child = [PYTHON, '-B', str(ROOT / 'run_case_cloud.py'), '--family', row['recording_family_id'], '--stage', stage]
            command = [PYTHON, '-B', str(REPO / 'scripts/run_guarded_check.py'), '--minimum-launch-mib', '1536', '--', *child]
            started = time.monotonic()
            try:
                actual = subprocess.run(command, cwd=REPO, env=env, capture_output=True, timeout=650, check=False)
                (stage_folder / 'stdout.txt').write_bytes(actual.stdout); (stage_folder / 'stderr.txt').write_bytes(actual.stderr)
                receipt = Path(actual.stdout.decode().strip())
                assert receipt.name == 'result.json' and receipt.is_relative_to(REPO / '.runtime/verification')
                guard = load(receipt)
                assert isinstance(guard['status'],str)
                assert 'source_inventory_unchanged' in guard and 'elapsed_seconds' in guard
            except Exception as error:
                for name, value in (('stdout.txt',getattr(error,'stdout',None)),('stderr.txt',getattr(error,'stderr',None))):
                    if value is not None and not (stage_folder/name).exists():
                        (stage_folder/name).write_bytes(value.encode() if isinstance(value,str) else value)
                record={'stage':stage,'status':'harness_failure','error_type':type(error).__name__,
                        'error':str(error),'traceback':traceback.format_exc(),'command':command,
                        'supervisor_cleanup_verified':False,'human_labels_read':False}
                save(stage_folder/'HARNESS-FAILURE.json',record);summary['stages'].append(record)
                summary.update(status='harness_failure',failed_stage=stage,diagnostics_preserved=True)
                stop_new_launches=True;break
            record = {'stage': stage, 'exit_code': actual.returncode, 'guard_receipt': str(receipt), 'guard_receipt_sha256': sha(receipt),
                      'guard_status': guard['status'], 'elapsed_seconds': guard.get('elapsed_seconds'),
                      'peak_rss_mib': guard.get('peak_process_tree_rss_mib'), 'elapsed_parent_seconds': time.monotonic()-started,
                      'source_inventory_unchanged': guard.get('source_inventory_unchanged'), 'human_labels_read': False}
            save(stage_folder / 'STAGE.json', record); summary['stages'].append(record)
            print(json.dumps({'family': row['recording_family_id'], 'stage': stage, 'exit_code': actual.returncode,
                              'elapsed_seconds': record['elapsed_seconds'], 'professional_qualified': False}), flush=True)
            if actual.returncode != 0 or guard['status'] != 'complete' or guard['source_inventory_unchanged'] is not True:
                summary.update(status='failed_stage', failed_stage=stage, diagnostics_preserved=True); break
        else:
            decision = load(case / 'DECISIONS.json')
            summary.update(status='predicted_experimental_only', decisions_sha256=sha(case / 'DECISIONS.json'),
                           acoustic_status=decision['acoustic_first']['status'], asr_status=decision['asr_first']['status'])
        assert sha(row['source_path']) == row['source_sha256']; verify_freeze()
        save(case / 'CASE-SUMMARY.json', summary)
        ledger['cases'].append(summary); ledger['completed'] = len(ledger['cases']); checkpoint(batch / 'LEDGER.json', ledger)
    ledger['status'] = ('blocked_harness_failure_all_planned_cases_retained' if stop_new_launches
                        else 'complete_experimental_predictions_with_all_refusals_retained')
    checkpoint(batch / 'LEDGER.json', ledger)
    print(json.dumps({'status': ledger['status'], 'completed': ledger['completed'], 'planned': ledger['planned'], 'ledger_sha256': sha(batch/'LEDGER.json'),
                      'human_labels_read': False, 'professional_qualified': False}), flush=True)

if __name__ == '__main__':
    main()
