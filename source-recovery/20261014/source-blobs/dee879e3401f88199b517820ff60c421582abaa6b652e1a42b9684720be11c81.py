"""Declare exact test cases with fresh scratch paths on the existing temp volume."""
from copy import deepcopy
import hashlib,json,shlex,uuid
from pathlib import Path
root=Path(__file__).resolve().parent.parent
freeze=root/'development/adjacent-tempo-set-performance-candidate/SOURCE-SNAPSHOT-REPAIR-FREEZE.json'
body=freeze.read_bytes()
if len(body)!=58161 or hashlib.sha256(body).hexdigest()!='1262ff33f6e86dcefda64ef70948ffe75651032747d06caf6b11cf61d25e4a18':raise ValueError('original268 freeze required')
source=root/'development/adjacent-tempo-set-performance-candidate/SNAPSHOT-REPAIR-SELECTION.json'
data=source.read_bytes();doc=json.loads(body)
expected=[r for r in doc['files'] if r['path'].endswith('/SNAPSHOT-REPAIR-SELECTION.json')]
if len(expected)!=1 or (len(data),hashlib.sha256(data).hexdigest())!=(expected[0]['bytes'],expected[0]['sha256']):raise ValueError('frozen selector required')
value=deepcopy(json.loads(data));base='/tmp/djai-performance-'+uuid.uuid4().hex
if [g['expected_case_count'] for g in value['groups']]!=[16,1]:raise ValueError('same fixed16+1 groups')
for group in value['groups']:
    if group['argv'][:11]!=['.venv/bin/python','-B','scripts/run_guarded_check.py','--minimum-launch-mib','1536','--','.venv/bin/python','-B','-m','pytest','-q']:raise ValueError('original guard/inner launch')
    path=base+'-'+group['name'];group['argv'].insert(11,'--basetemp='+path)
    group['command']='PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 '+shlex.join(group['argv'])
    group['scratch_root']=path
value['schema']='snapshot-repair268-existing-temp-volume-selection-v1'
value['source_freeze_reference']={'path':str(freeze),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
value['original_selector_reference']={'path':str(source),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
value['scratch_admission']={'existing_host_volume':'/tmp','observed_available':'108 GiB',
 'minimum_available_bytes':8*1024**3,'must_be_fresh_nonexistent_direct_path':True,
 'new_resources_created':False,'timing_limit':'Changed scratch filesystem; no speedup is attributed solely to source repair.'}
value['status']='declared_before_execution_source_and_scratch_review_pending'
out=root/'.runtime/adjacent-set-snapshot-scratch-selection.json'
with out.open('xb') as f:f.write(json.dumps(value,sort_keys=True,indent=2).encode())
print(json.dumps({'path':str(out),'groups':[{'name':g['name'],'expected_cases':g['expected_case_count'],'scratch_root':g['scratch_root']} for g in value['groups']]}))
