"""Fresh guards for six native-frame-equivalent request-clock repairs only."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess

ROOT=Path('/tmp/djai-odaq-quality-reference-20261014')
OUT=ROOT/'blind-predictions-clock-v3'
OLD=ROOT/'blind-predictions-v1/PREDICTIONS.json'
CLOCK=ROOT/'request-clock-successor-v3/REQUEST-CLOCK-SUCCESSOR.json'
ENGINE=Path('/tmp/djai-ci-current134-successor-20261014')
SCORER=Path('/tmp/djai-odaq-blind-score.py')
MODEL=Path('/tmp/djai-audiobox-aesthetics-20261014')
PYTHON='/workspaces/djai-engine/.venv/bin/python'
digest=lambda path:hashlib.file_digest(path.open('rb'),'sha256').hexdigest()
load=lambda path:json.loads(path.read_bytes())
assert not OUT.exists()
assert digest(CLOCK)=='c99785f212cbc6e2316308660b71cafe0068266ddba40b2a0d81dcecbdb5c48a'
clock=load(CLOCK);original=load(OLD)
assert original['status']=='incomplete_blind_diagnostic_predictions'
assert clock['native_frames_changed'] is False and clock['audio_modified'] is False
assert clock['guard_or_scorer_bound_weakened'] is False
assert digest(SCORER)==original['scorer_sha256']==clock['scorer_sha256']
assert digest(MODEL/'INSTALLATION.json')==original['installation_sha256']
packs={item['id']:item for item in clock['packs']}
failed={item['id'] for item in original['failures']}
assert failed=={item['pack_id'] for item in clock['changed_clock_metadata']} and len(failed)==6
for item in original['batches']:
    assert item['id'] not in failed and digest(Path(item['scores']))==item['scores_sha256']
    scores=load(Path(item['scores']))
    assert scores['request_sha256']==packs[item['id']]['predecessor_request_sha256']==packs[item['id']]['request_sha256']
    assert scores['status']=='diagnostic_scored'
mapping=load(ROOT/'audio-prepared-v1/WINDOW-MAP.json')['windows']
indexed={item['id']:item for item in mapping}
OUT.mkdir()
env=dict(os.environ,PYTHONPATH=str(ENGINE/'src'),PYTHONDONTWRITEBYTECODE='1',
    OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',
    HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')

def one(pack):
    assert digest(Path(pack['path']))==pack['sha256'] and digest(Path(pack['request']))==pack['request_sha256']
    folder=OUT/pack['id'];folder.mkdir();output=folder/'raw-scores.json'
    child=[PYTHON,'-B',str(SCORER),'--installation',str(MODEL),'--request',pack['request'],'--output',str(output)]
    command=[PYTHON,'-B',str(ENGINE/'scripts/run_guarded_check.py'),'--minimum-launch-mib','1536','--',*child]
    result=subprocess.run(command,cwd=ENGINE,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=650,check=False)
    (folder/'guard-stdout.txt').write_bytes(result.stdout);(folder/'guard-stderr.txt').write_bytes(result.stderr)
    assert result.returncode==0,(pack['id'],result.stdout.decode(),result.stderr.decode())
    receipt_path=Path(result.stdout.decode().strip())
    assert receipt_path.is_relative_to(ENGINE/'.runtime/verification') and receipt_path.name=='result.json'
    receipt_raw=receipt_path.read_bytes();receipt=json.loads(receipt_raw)
    assert receipt['status']=='complete' and receipt['returncode']==0 and receipt['command']==child
    scores=load(output)
    assert scores['status']=='diagnostic_scored' and scores['professional_qualified'] is False
    assert scores['source_sha256']==pack['sha256'] and scores['request_sha256']==pack['request_sha256']
    assert scores['installation_sha256']==original['installation_sha256'] and scores['implementation_sha256']==original['scorer_sha256']
    assert len(scores['segments'])==pack['windows']
    for segment in scores['segments']:
        expected=indexed[segment['id']]
        assert expected['pack_id']==pack['id'] and segment['native_pcm_sha256']==expected['native_pcm_sha256']
        assert segment['source_start_frame']==expected['pack_start_frame'] and segment['source_end_frame']==expected['pack_end_frame']
        assert all(math.isfinite(value) for value in segment['scores'].values())
    row={'id':pack['id'],'status':'diagnostic_scored','command':command,'exit_code':0,
        'scores':str(output),'scores_sha256':digest(output),'guard_receipt':str(receipt_path),
        'guard_receipt_sha256':hashlib.sha256(receipt_raw).hexdigest(),'professional_qualified':False}
    (folder/'BATCH.json').write_text(json.dumps(row,indent=2)+'\n');return row

fresh=[];errors=[]
with ThreadPoolExecutor(max_workers=2) as pool:
    pending={pool.submit(one,packs[name]):name for name in sorted(failed)}
    for future in as_completed(pending):
        try:
            row=future.result();fresh.append(row)
            print(json.dumps({'id':row['id'],'status':'fresh_guard_scored','completed':len(fresh),'total':6}),flush=True)
        except Exception as error:
            errors.append({'id':pending[future],'type':type(error).__name__,'error':str(error)})
            print(json.dumps(errors[-1]),flush=True)
record={'status':'complete_blind_diagnostic_predictions' if not errors else 'incomplete_blind_diagnostic_predictions',
    'protocol_sha256':original['protocol_sha256'],'preparation_sha256':original['preparation_sha256'],
    'installation_sha256':original['installation_sha256'],'scorer_sha256':original['scorer_sha256'],
    'driver_sha256':digest(Path(__file__)),'predecessor_predictions':str(OLD),'predecessor_predictions_sha256':digest(OLD),
    'request_clock_successor':str(CLOCK),'request_clock_successor_sha256':digest(CLOCK),
    'retained_original_successes':17,'fresh_repaired_batches':len(fresh),'retained_original_failures':original['failures'],
    'batches':sorted(original['batches']+fresh,key=lambda item:item['id']),'failures':errors,
    'human_labels_read':False,'native_audio_changed':False,'professional_qualified':False,'musical_acceptance_claimed':False}
assert digest(SCORER)==original['scorer_sha256'] and digest(MODEL/'INSTALLATION.json')==original['installation_sha256']
(OUT/'PREDICTIONS.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'status':record['status'],'batches':len(record['batches']),'output':str(OUT/'PREDICTIONS.json')},indent=2))
assert not errors and len(record['batches'])==23
