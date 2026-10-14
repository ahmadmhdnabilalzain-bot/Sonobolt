import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent
cp=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=cp.read_bytes();v=json.loads(old)
assert v['current_numerical_job']['session_id']==6195 and v['current_numerical_job']['status']=='RUNNING'
packet=root/'.runtime/adjacent-set-snapshot-sixteen-actual'
guard=packet/'guarded-ba114bc9829746a58555eb2a7e2e5ad8/result.json'
r=json.loads(guard.read_bytes())
assert r['status']=='complete' and r['returncode']==0 and r['source_inventory_unchanged'] is True
assert r['limits']=={'process_tree_mib':3072,'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536}
with (root/'.runtime/checkpoint-before-snapshot268-sixteen-closed.json').open('xb') as f:f.write(old)
def row(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
v['current_numerical_job'].update(status='CLOSED0',guard=row(guard),elapsed_seconds=r['elapsed_seconds'],peak_process_tree_rss_mib=r['peak_process_tree_rss_mib'],fresh_cloud268_postflight=0)
v['snapshot_repair268'].update(status='sixteen_passed_pending_independent_qualification_twenty_not_run',sixteen_junit=row(packet/'tests.xml'))
cp.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint: numerical6195 CLOSED0; 16 reported passes await independent qualification; twenty unrun')
