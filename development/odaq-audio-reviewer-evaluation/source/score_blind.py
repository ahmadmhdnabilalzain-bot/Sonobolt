"""Blind offline ODAQ scoring, two CPU workers maximum, original guard per batch."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import time
import psutil

ROOT=Path('/tmp/djai-odaq-quality-reference-20261014')
PREP=ROOT/'audio-prepared-v1'
FROZEN=ROOT/'benchmark-frozen-v2'
OUT=ROOT/'blind-predictions-v1'
MODEL=Path('/tmp/djai-audiobox-aesthetics-20261014')
SCORER=Path('/tmp/djai-odaq-blind-score.py')
ENGINE=Path('/tmp/djai-ci-current134-successor-20261014')
PYTHON='/workspaces/djai-engine/.venv/bin/python'
PROTOCOL_SHA='3753d1892a84d992f841b84309420011c7a27c21b1f2f5a774d40f7c7a0035da'
PREP_SHA='c92ffd2556268abdf4abdc9a11611c0ee67269a9e7ddb7cb8ff648d6f60c4cf7'
SCORER_SHA='ea82ec4141c39d4a935ea907b8e47e2d169cbd7defdbb0e30075e4b7b0df0150'
digest=lambda path:hashlib.file_digest(path.open('rb'),'sha256').hexdigest()
load=lambda path:json.loads(path.read_bytes())
parser=argparse.ArgumentParser();parser.add_argument('--workers',type=int,choices=(1,2),default=2);args=parser.parse_args()
assert not OUT.exists()
assert digest(FROZEN/'PROTOCOL-FREEZE.json')==PROTOCOL_SHA
assert digest(PREP/'PREPARATION.json')==PREP_SHA and digest(SCORER)==SCORER_SHA
preparation=load(PREP/'PREPARATION.json')
assert preparation['status']=='prepared_license_filtered_full_coverage_blind_audio'
assert preparation['whole_archive_checksum_verified'] is True
assert preparation['excluded_noncommercial_conditions']==104
assert len(preparation['sources'])==136
installation_sha=digest(MODEL/'INSTALLATION.json')
assert load(MODEL/'INSTALLATION.json')['model_sha256']=='a5a3c2412649cc2384ec525ffd5180ce6c4778f43bed6108e0a1303de04d014e'
mapping=load(PREP/'WINDOW-MAP.json')['windows']
assert digest(PREP/'WINDOW-MAP.json')==preparation['window_map_sha256']
indexed={item['id']:item for item in mapping};assert len(indexed)==len(mapping)==184
for item in preparation['packs']:
    assert digest(Path(item['path']))==item['sha256']
    assert digest(Path(item['request']))==item['request_sha256']
OUT.mkdir();started=time.monotonic()
workers=args.workers
if psutil.virtual_memory().available<(workers*3072+256)*1024**2:
    workers=1
env=dict(os.environ,PYTHONPATH=str(ENGINE/'src'),PYTHONDONTWRITEBYTECODE='1',
    OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',
    HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')

def one(pack):
    folder=OUT/pack['id'];folder.mkdir()
    output=folder/'raw-scores.json'
    child=[PYTHON,'-B',str(SCORER),'--installation',str(MODEL),
        '--request',pack['request'],'--output',str(output)]
    command=[PYTHON,'-B',str(ENGINE/'scripts/run_guarded_check.py'),
        '--minimum-launch-mib','1536','--',*child]
    result=subprocess.run(command,cwd=ENGINE,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=650,check=False)
    (folder/'guard-stdout.txt').write_bytes(result.stdout);(folder/'guard-stderr.txt').write_bytes(result.stderr)
    row={'id':pack['id'],'command':command,'exit_code':result.returncode,
        'stdout_sha256':hashlib.sha256(result.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(result.stderr).hexdigest(),
        'professional_qualified':False}
    assert result.returncode==0,(pack['id'],result.stdout.decode(),result.stderr.decode())
    receipt_path=Path(result.stdout.decode().strip())
    assert receipt_path.is_relative_to(ENGINE/'.runtime/verification') and receipt_path.name=='result.json'
    receipt_raw=receipt_path.read_bytes();receipt=json.loads(receipt_raw)
    assert receipt['status']=='complete' and receipt['returncode']==0 and receipt['command']==child
    scores=load(output)
    assert scores['status']=='diagnostic_scored' and scores['professional_qualified'] is False
    assert scores['source_sha256']==pack['sha256'] and scores['request_sha256']==pack['request_sha256']
    assert scores['installation_sha256']==installation_sha and scores['implementation_sha256']==SCORER_SHA
    assert len(scores['segments'])==pack['windows']
    for segment in scores['segments']:
        expected=indexed[segment['id']]
        assert expected['pack_id']==pack['id'] and segment['native_pcm_sha256']==expected['native_pcm_sha256']
        assert segment['source_start_frame']==expected['pack_start_frame'] and segment['source_end_frame']==expected['pack_end_frame']
        assert set(segment['scores'])=={'CE','CU','PC','PQ'}
        assert all(math.isfinite(value) for value in segment['scores'].values())
    row.update(status='diagnostic_scored',guard_receipt=str(receipt_path),
        guard_receipt_sha256=hashlib.sha256(receipt_raw).hexdigest(),scores=str(output),scores_sha256=digest(output))
    (folder/'BATCH.json').write_text(json.dumps(row,indent=2)+'\n')
    return row

rows=[];failures=[]
with ThreadPoolExecutor(max_workers=workers) as pool:
    pending={pool.submit(one,item):item['id'] for item in preparation['packs']}
    for future in as_completed(pending):
        name=pending[future]
        try:
            item=future.result();rows.append(item)
            print(json.dumps({'batch':name,'status':'diagnostic_scored','completed':len(rows),'total':len(pending)}),flush=True)
        except Exception as error:
            failures.append({'id':name,'error_type':type(error).__name__,'error':str(error)})
            print(json.dumps({'batch':name,'status':'failed','error_type':type(error).__name__,'error':str(error)}),flush=True)
assert digest(FROZEN/'PROTOCOL-FREEZE.json')==PROTOCOL_SHA and digest(PREP/'PREPARATION.json')==PREP_SHA
assert digest(MODEL/'INSTALLATION.json')==installation_sha and digest(SCORER)==SCORER_SHA
record={'status':'complete_blind_diagnostic_predictions' if not failures else 'incomplete_blind_diagnostic_predictions',
    'protocol_sha256':PROTOCOL_SHA,'preparation_sha256':PREP_SHA,'installation_sha256':installation_sha,
    'scorer_sha256':SCORER_SHA,'driver_sha256':digest(Path(__file__)),
    'workers':workers,'torch_threads_per_worker':2,'elapsed_seconds':time.monotonic()-started,
    'batches':sorted(rows,key=lambda item:item['id']),'failures':failures,
    'human_labels_read':False,'professional_qualified':False,'musical_acceptance_claimed':False}
(OUT/'PREDICTIONS.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'status':record['status'],'output':str(OUT/'PREDICTIONS.json'),'batches':len(rows),'failed':len(failures)},indent=2))
assert not failures
