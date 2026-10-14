import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent;p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old);assert v['current_numerical_job']['session_id']==91239 and v['current_numerical_job']['status']=='RUNNING'
g=root/'.runtime/adjacent-set-bridge328-six-actual/guarded-e2b4fcec3a644335a64599769c489ff4/result.json';r=json.loads(g.read_bytes())
assert r['status']=='complete' and r['returncode']==0 and r['source_inventory_unchanged'] is True
with (root/'.runtime/checkpoint-before-bridge328-six-closed.json').open('xb') as f:f.write(old)
def row(q):
 b=q.read_bytes();return {'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
v['current_numerical_job'].update(status='CLOSED0',guard=row(g),elapsed_seconds=r['elapsed_seconds'],peak_process_tree_rss_mib=r['peak_process_tree_rss_mib'],fresh_cloud328_postflight=0,actual_running_job=False)
v['snapshot_repair268'].update(subprocess_actual_result='six reported PASS pending independent qualification',subprocess_result_xml=row(root/'.runtime/adjacent-set-bridge328-six-actual/tests.xml'),twenty_track_subprocess_qualified=False,production_activation=False,merge_clearance=False)
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint:91239 CLOSED0 six reported passes pending review; no active job')
