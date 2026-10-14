import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent;p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old)
assert v['current_numerical_job']['status']=='CLOSED0'
with (root/'.runtime/checkpoint-before-art8-composition-running.json').open('xb') as f:f.write(old)
def row(q):
 b=q.read_bytes();return {'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
q=row(root/'.runtime/artbeat-eight-extraction-actual/QUALIFIED.json')
assert(q['bytes'],q['sha256'])==(3926,'f0d03ac0a02a271637990777ca2263d0e84ff399a8ef697e1074a0caacb2911a')
v['artbeat_eight_software_controls'].update(status='eight_independently_qualified',qualification=row(root/'.runtime/artbeat-eight-software-actual/QUALIFIED.json'),extraction='complete_independently_qualified',extraction_qualification=q,runtime_composition='running_metadata_only',numerical_phase='not_run')
v['current_metadata_job']={'session_id':41945,'status':'RUNNING','task':'ART8 runtime composition','source_freeze':row(root/'development/artbeat-eight-runtime-composition-candidate/SOURCE-FREEZE.json'),'selection':row(root/'.runtime/cloud-reports/artbeat-eight-runtime-composition-selection.json'),'deadline_seconds':300,'target_imports':False,'numeric_evaluation':False,'fresh_cloud320_preflight':0,'original_runtime_rows_required':20339,'original_distributions_required':45,'original_fingerprint_states_required':18}
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint:41945 metadata composition RUNNING; no numerical job/model forwarding; no merge clearance')
