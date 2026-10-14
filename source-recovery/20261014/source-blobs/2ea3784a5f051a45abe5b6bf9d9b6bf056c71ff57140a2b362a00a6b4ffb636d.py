import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent;p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old)
assert v['current_numerical_job']['session_id']==90606 and v['current_numerical_job']['status']=='CLOSED0'
def row(q):
 b=q.read_bytes();return {'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
q=root/'.runtime/adjacent-set-snapshot-composite/QUALIFIED-PREREQUISITE.json';ref=row(q)
assert(ref['bytes'],ref['sha256'])==(12293,'f2ff1993a122819c06185f4a1f92a295ac6c007b158f5ffc098e81d89791a820')
g=root/'.runtime/artbeat-eight-software-actual/guarded-d90ad14ef8494f2c8dad5cdeb646bcf2/result.json';r=json.loads(g.read_bytes())
assert r['status']=='complete' and r['returncode']==0 and r['source_inventory_unchanged'] is True
with (root/'.runtime/checkpoint-before-snapshot268-qualified-art8-controls.json').open('xb') as f:f.write(old)
v['snapshot_repair268'].update(status='actual_seventeen_independently_qualified',composite_seventeen_qualified=True,composite_qualification=ref,subprocess_bridge_admitted=False,production_activation=False,merge_clearance=False)
v['artbeat_eight_software_controls']={'status':'eight_passed_pending_independent_qualification','guard':row(g),'junit':row(root/'.runtime/artbeat-eight-software-actual/tests.xml'),'fresh_cloud311_preflight':0,'fresh_cloud311_postflight':0,'elapsed_seconds':r['elapsed_seconds'],'peak_process_tree_rss_mib':r['peak_process_tree_rss_mib'],'extraction':'not_run','runtime_composition':'not_run','numerical_phase':'not_run'}
v['current_numerical_job']={'status':'CLOSED0','task':'ART8 software controls','guard':row(g),'actual_running_job':False}
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint: seventeen qualified, no bridge admitted; ART8 software eight passes pending review; no active job')
