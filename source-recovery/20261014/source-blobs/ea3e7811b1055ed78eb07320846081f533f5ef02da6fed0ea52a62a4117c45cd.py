"""Finite serial intro checks; every real classifier stage has its own guard."""
import hashlib
import json
from pathlib import Path
import subprocess
import time

base=Path('/tmp/djai-three-song-demo-20261013')
driver=Path('/tmp/djai-three-song-intro-qa-v2-20261013.py')
expected='787c20d40fc2b6dbcd02b5b7f7f527b825a9a165d2fff91837c4b87a6b5f9e5b'
result=base/'demo/run-v1/result.json'
result_sha='43469f764fa3861f1d45d37d2df816343fa0388279ba13f9af576251adc9fd19'
python='/workspaces/djai-engine/.venv/bin/python'
if hashlib.sha256(driver.read_bytes()).hexdigest()!=expected or hashlib.sha256(result.read_bytes()).hexdigest()!=result_sha:
    raise ValueError('Frozen QA source/render selection changed')
folder=base/'demo/run-v1/intro-qa'
folder.mkdir(exist_ok=False)
state={'status':'running','driver_sha256':expected,'render_result_sha256':result_sha,'started_unix':time.time(),'completed':[]}
for track in ('rebound','already-there','the-vagabond'):
    if hashlib.sha256(driver.read_bytes()).hexdigest()!=expected:raise ValueError('Frozen QA driver changed')
    state['active']=track
    (folder/'QUEUE.json').write_text(json.dumps(state,indent=2))
    command=[python,'-I','-B',str(base/'scripts/run_guarded_check.py'),'--',python,'-I','-B',str(driver),
        '--render-result',str(result),'--render-result-sha256',result_sha,'--track-id',track,
        '--engine-root',str(base),'--output-dir',str(folder/track)]
    process=subprocess.run(command,capture_output=True,timeout=630)
    row={'track':track,'returncode':process.returncode,'stdout':process.stdout.decode(errors='replace'),'stderr':process.stderr.decode(errors='replace')}
    state['completed'].append(row)
    print(json.dumps(row),flush=True)
    if process.returncode:
        state['status']='failed'
        (folder/'QUEUE.json').write_text(json.dumps(state,indent=2))
        raise SystemExit(process.returncode)
state.pop('active',None)
state.update(status='complete',finished_unix=time.time())
(folder/'QUEUE.json').write_text(json.dumps(state,indent=2))
print('Intro QA queue completed.',flush=True)
