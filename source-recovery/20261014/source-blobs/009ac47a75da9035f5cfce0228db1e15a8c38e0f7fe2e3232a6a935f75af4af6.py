import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent
p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old)
assert v['current_numerical_job']['status']=='RUNNING' and v['current_numerical_job']['session_id']==75238
g=root/'.runtime/adjacent-set-twenty340-actual/guarded-1fb4c23e25a74161963f63f2a74e6366/result.json'
r=json.loads(g.read_bytes());assert r['status']=='complete' and r['returncode']==0
def row(q):
 b=q.read_bytes();return {'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
backup=root/'.runtime/checkpoint-before-twenty340-closed.json'
# The first metadata-only invocation failed before checkpoint write; retain its backup.
assert backup.read_bytes()==old
v['current_numerical_job'].update(status='CLOSED0',actual_running_job=False,guard=row(g),fresh_cloud340_postflight=0)
q=root/'.runtime/adjacent-set-twenty340-actual/QUALIFIED.json'
assert(row(q)['bytes'],row(q)['sha256'])==(5226,'0ca2b34379a3fe3133b2047a7ff6030849a7a7f34cd3c67e7a942fc69a267a9e')
v['twenty_track_subprocess340'].update(status='actual_complete0_independently_qualified',qualified=True,qualification=row(q),cases_passed=1,guard=row(g),elapsed_seconds=r['elapsed_seconds'],peak_mib=r['peak_process_tree_rss_mib'],fresh_cloud340_postflight=0)
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('75238 CLOSED0 actual guard; 340 postflight0; independent qualification pending; no merge clearance')
