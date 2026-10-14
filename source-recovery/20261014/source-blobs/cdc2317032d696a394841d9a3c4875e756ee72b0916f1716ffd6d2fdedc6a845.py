import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent;p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old);assert v['current_numerical_job']['status']=='CLOSED0' and v['artbeat_prediction_results']['02']['status']=='qualified'
with (root/'.runtime/checkpoint-before-twenty340-running.json').open('xb') as f:f.write(old)
def row(q):
 b=q.read_bytes();return {'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
s=json.loads((root/'development/adjacent-tempo-set-twenty-subprocess-candidate/SELECTION.json').read_bytes())
v['current_numerical_job']={'session_id':75238,'status':'RUNNING','task':'additive340 genuine20 controller/worker and original wholePCM oracle','command':s['command'],'limits':s['limits'],'source_freeze':row(root/'development/adjacent-tempo-set-twenty-subprocess-candidate/SOURCE-PROPOSAL.json'),'source_review':row(root/'.runtime/adjacent-set-twenty-process-source-review/REVIEW.json'),'fresh_cloud340_preflight':0,'fresh_scratch_preflight':0,'available_scratch_bytes':105055698944,'original_controller_worker_changed':False,'source_scope':'controlled TEST inputs; no automatic or natural provider qualification'}
v['twenty_track_subprocess340']={'status':'running','cases':1,'scope':'same20 fixture/600request/unchanged328 actualcontroller and worker; original20ms/wholePCM oracle after exit','qualified':False,'production_activation':False,'merge_clearance':False}
v['artbeat_eight_software_controls'].update(numerical_phase='prediction02 independently qualified; remaining7notrun',assessment='inactive; numeric CSV unopened')
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint:75238 actual twenty RUNNING; ART02 qualified; remaining7 predictions not run')
