import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent;p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old);assert v['current_numerical_job']['session_id']==91239 and v['current_numerical_job']['status']=='CLOSED0'
def row(q):
 b=q.read_bytes();return {'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
q=row(root/'.runtime/adjacent-set-bridge328-six-actual/QUALIFIED.json')
assert(q['bytes'],q['sha256'])==(5910,'cae723cf74882c58995c51fd00129b4f91095dee7c8977915b78901bf06945b6')
with (root/'.runtime/checkpoint-before-bridge-qualified-art8-capacity-running.json').open('xb') as f:f.write(old)
v['snapshot_repair268'].update(subprocess_actual_result='six independently qualified in three-track TEST scope',subprocess_qualification=q,twenty_track_subprocess_qualified=False,production_activation=False,merge_clearance=False)
phase=json.loads((root/'.runtime/artbeat-eight-phase-preparation/PHASE-PREPARATION.json').read_bytes())
v['current_numerical_job']={'session_id':21255,'status':'RUNNING','task':'ART8 original capacity phase all eight WAVs; no model forward','command':phase['capacity_shell_command'],'fresh_cloud311_preflight':0,'limits':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536},'runtime':row(root/'.runtime/cloud-reports/artbeat-eight-runtime-admission1.json'),'selection':row(root/'.runtime/cloud-reports/artbeat-eight-capacity-selection.json')}
v['artbeat_eight_software_controls'].update(numerical_phase='capacity_running',predictions='eight inactive/null until capacity qualified',assessment='inactive; no numeric CSV read')
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint:21255 capacity RUNNING; six bridge independently qualified; prediction/assessment inactive')
