import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent
p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json';old=p.read_bytes();v=json.loads(old)
assert v['current_numerical_job']['status']=='CLOSED0' and v['current_numerical_job']['session_id']==6195
q=root/'.runtime/adjacent-set-snapshot-sixteen-actual/QUALIFIED.json';b=q.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(7853,'525537a427088d1436c532423170fed7ee2392e0375239be3cfb1ce253decffc')
with (root/'.runtime/checkpoint-before-snapshot268-twenty-running.json').open('xb') as f:f.write(old)
s=json.loads((root/'.runtime/adjacent-set-snapshot-scratch-selection.json').read_bytes());g=s['groups'][1]
v['snapshot_repair268'].update(status='sixteen_independently_qualified_twenty_running',sixteen_qualification={'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
v['current_numerical_job']={'session_id':90606,'status':'RUNNING','task':'snapshot268 original twenty-track 600-second set whole PCM case','command':g['command'],'source_freeze':s['source_freeze_reference'],'fresh_cloud268_preflight':0,'fresh_scratch_preflight':0,'available_scratch_bytes_at_preflight':111063900160,'limits':g['limits'],'sixteen_prerequisite_independently_qualified':True}
v['github_merge_constraint']={'required_exact_commit_green_ci_and_independent_verification':True,'fresh_main_protection_strict':True,'fresh_admins_enforced':True,'required_contexts':6,'pr1_draft':True,'auto_merge':False,'merged':False,'new_work_merge_clearance':False}
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint:90606 RUNNING twenty; sixteen independently qualified; no merge clearance')
