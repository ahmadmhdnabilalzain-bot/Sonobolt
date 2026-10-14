import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent
p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json';old=p.read_bytes();v=json.loads(old)
assert v['current_numerical_job']['session_id']==90606 and v['current_numerical_job']['status']=='RUNNING'
packet=root/'.runtime/adjacent-set-snapshot-twenty-actual';g=packet/'guarded-346a4f0adfd9470f8048a418d58a3dd8/result.json';r=json.loads(g.read_bytes())
assert r['status']=='complete' and r['returncode']==0 and r['source_inventory_unchanged'] is True
assert r['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
with (root/'.runtime/checkpoint-before-snapshot268-twenty-closed.json').open('xb') as f:f.write(old)
def row(q):
 b=q.read_bytes();return {'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
v['current_numerical_job'].update(status='CLOSED0',guard=row(g),elapsed_seconds=r['elapsed_seconds'],peak_process_tree_rss_mib=r['peak_process_tree_rss_mib'],fresh_cloud268_postflight=0)
v['snapshot_repair268'].update(status='sixteen_qualified_twenty_passed_pending_independent_qualification',twenty_junit=row(packet/'tests.xml'),composite_seventeen_qualified=False,subprocess_bridge_admitted=False)
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint:90606 CLOSED0; twenty reported PASS awaits independent review; no bridge/merge clearance')
