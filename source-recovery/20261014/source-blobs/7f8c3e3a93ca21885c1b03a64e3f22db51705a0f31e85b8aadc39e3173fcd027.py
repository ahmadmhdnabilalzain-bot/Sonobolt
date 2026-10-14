"""Run a finite serial queue, each stage retaining the original resource guard."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

base=Path('/tmp/djai-three-song-demo-20261013')
driver=Path('/tmp/djai-three-song-analysis-v1-20261013.py')
expected='e80c5d1e082cd516c95d60aa644af5f376135864b9e16bd0ad734ef4c946bcc2'
python='/workspaces/djai-engine/.venv/bin/python'
state_path=base/'REMAINING-QUEUE.json'
if state_path.exists():
    raise ValueError('Queue already exists; inspect before recovery')
if hashlib.sha256(driver.read_bytes()).hexdigest()!=expected:
    raise ValueError('Analysis driver transfer identity mismatch')
first=json.loads((base/'analysis/rebound/lyrics/result.json').read_bytes())
if first['status'] not in ('complete','unavailable'):
    raise ValueError('First track preceding stage must be closed')
state={'status':'running','started_unix':time.time(),'driver_sha256':expected,
       'queue_policy':'serial; stop on first failed guard; no installs or downloads',
       'tracks':['already-there','the-vagabond'],'stages':['separation','beat','structure','lyrics'],'completed':[]}
state_path.write_text(json.dumps(state,indent=2))
for track in state['tracks']:
    for stage in state['stages']:
        if hashlib.sha256(driver.read_bytes()).hexdigest()!=expected:
            raise ValueError('Frozen driver changed during finite queue')
        command=[python,'-I','-B',str(base/'scripts/run_guarded_check.py'),'--',python,'-I','-B',str(driver),
            '--engine-root',str(base),'--source',str(base/'inputs'/(track+'.mp3')),
            '--track-dir',str(base/'analysis'/track),'--stage',stage,'--structure-model','fold0','--lyric-backend','turbo-int8']
        state['active']={'track':track,'stage':stage,'started_unix':time.time()}
        state_path.write_text(json.dumps(state,indent=2))
        process=subprocess.run(command,capture_output=True,timeout=630)
        row={'track':track,'stage':stage,'returncode':process.returncode,
             'stdout':process.stdout.decode(errors='replace'),'stderr':process.stderr.decode(errors='replace')}
        state['completed'].append(row)
        print(json.dumps(row),flush=True)
        if process.returncode:
            state['status']='failed'
            state_path.write_text(json.dumps(state,indent=2))
            raise SystemExit(process.returncode)
        state_path.write_text(json.dumps(state,indent=2))
state.pop('active',None)
state.update(status='complete',finished_unix=time.time())
state_path.write_text(json.dumps(state,indent=2))
print('Finite queue completed.',flush=True)
