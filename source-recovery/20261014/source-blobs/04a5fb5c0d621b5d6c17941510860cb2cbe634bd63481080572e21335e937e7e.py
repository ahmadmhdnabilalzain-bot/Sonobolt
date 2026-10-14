import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent;p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old);assert v['current_numerical_job']['session_id']==21255 and v['current_numerical_job']['status']=='RUNNING'
g=root/'.runtime/artbeat-eight-capacity-actual/guarded-708e4200f8784f4b8ec6ab3529457b38/result.json';r=json.loads(g.read_bytes())
assert r['status']=='complete' and r['returncode']==0 and r['source_inventory_unchanged'] is True
with (root/'.runtime/checkpoint-before-art8-capacity-closed.json').open('xb') as f:f.write(old)
def row(q):
 b=q.read_bytes();return {'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
v['current_numerical_job'].update(status='CLOSED0',guard=row(g),elapsed_seconds=r['elapsed_seconds'],peak_process_tree_rss_mib=r['peak_process_tree_rss_mib'],fresh_cloud311_postflight=0,actual_running_job=False)
v['artbeat_eight_software_controls'].update(numerical_phase='capacity_complete_pending_independent_qualification',capacity_result=row(root/'.runtime/artbeat-eight-capacity-actual/results.json'),predictions='eight inactive until capacity qualified',assessment='inactive; numericCSV unopened')
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint:21255 CLOSED0 capacityeight complete pending review; no active numerical job')
