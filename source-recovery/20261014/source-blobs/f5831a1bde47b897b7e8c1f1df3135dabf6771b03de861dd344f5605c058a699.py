import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent;p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old)
assert v['current_metadata_job']['session_id']==41945 and v['current_metadata_job']['status']=='RUNNING'
def row(q):
 b=q.read_bytes();return {'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
q=row(root/'.runtime/artbeat-eight-runtime-actual/QUALIFIED.json')
assert(q['bytes'],q['sha256'])==(4387,'41a015a0458fe94d6b427c7dbd4ee353860c6a7e5ce6550284f89fa1a593b9b1')
with (root/'.runtime/checkpoint-before-art8-qualified-bridge-running.json').open('xb') as f:f.write(old)
v['current_metadata_job'].update(status='CLOSED0',qualification=q,elapsed_seconds=134.5585089260003,actual_running_job=False)
v['artbeat_eight_software_controls'].update(runtime_composition='complete_independently_qualified',runtime_qualification=q,runtime_receipt=row(root/'.runtime/cloud-reports/artbeat-eight-runtime-admission1.json'),numerical_phase='not_run')
s=json.loads((root/'development/adjacent-tempo-set-performance-subprocess-candidate/SUBPROCESS-SIX-SELECTION.json').read_bytes())
v['current_numerical_job']={'session_id':91239,'status':'RUNNING','task':'source268-admitted328 six subprocess controls','command':s['command'],'limits':s['limits'],'fresh_cloud328_preflight':0,'original_cloud_records_checked':12,'alias_occurrences_checked':12,'fresh_scratch_preflight':0,'available_scratch_bytes':106599157760,'source_freeze':row(root/'development/adjacent-tempo-set-performance-subprocess-candidate/SOURCE-ADMITTED268-FREEZE.json'),'source_review':row(root/'.runtime/adjacent-set-admitted268-bridge-source-review/REVIEW.json'),'actual_process_scope':'three tracks; no20 subprocess qualification'}
v['snapshot_repair268'].update(subprocess_bridge_admitted=True,subprocess_actual_result='pending six running',production_activation=False,merge_clearance=False)
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint:91239 numerical six RUNNING;41945 metadata CLOSED0 qualified; ART capacity/prediction not run')
