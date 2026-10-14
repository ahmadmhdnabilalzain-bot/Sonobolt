"""Root durable prediction state; stdlib metadata only, no dispatch or numerical work."""
import hashlib,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent.parent;p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old);mode,case,session=sys.argv[1:4];session=int(session)
def row(q):
 b=q.read_bytes();return {'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
manifest=root/'.runtime/artbeat-eight-prediction-selections/DISPATCH-PREPARATION.json';ref=row(manifest)
assert(ref['bytes'],ref['sha256'])==(27265,'0a2f1114191108594aec093f696c39896f1fd540de300d7913969bffd2052d1a')
m=json.loads(manifest.read_bytes());job=next(j for j in m['jobs'] if j['case_id']==case)
packet=root/f'.runtime/artbeat-eight-prediction-{case}-actual'
results=v.setdefault('artbeat_prediction_results',{})
if mode=='start':
 assert v['current_numerical_job']['status']=='CLOSED0'
 q=row(root/'.runtime/artbeat-eight-capacity-actual/QUALIFIED.json')
 assert(q['bytes'],q['sha256'])==(8677,'8a16588e7065e45cc4943e0ccba4b4e259550118e2060dddc26537bbd913f4f6')
 index=m['fixed_order'].index(case)
 if index:
  assert results[m['fixed_order'][index-1]]['status']=='qualified'
 assert case not in results
 results[case]={'status':'running','session_id':session,'selection':job['selection_reference'],'model_configuration':'one original final0/DBN fixed CPU forward; no annotation bodies'}
 v['current_numerical_job']={'status':'RUNNING','session_id':session,'task':'ART8 fixed prediction '+case,'command':job['shell_command'],'selection':job['selection_reference'],'limits':m['limits'],'fresh_cloud311_preflight':0,'capacity_qualification':q}
 v['artbeat_eight_software_controls'].update(numerical_phase='prediction_'+case+'_running',capacity_qualification=q,predictions='fixed order '+','.join(m['fixed_order']),assessment='inactive; numericCSV unopened')
elif mode=='close':
 assert v['current_numerical_job']['status']=='RUNNING' and v['current_numerical_job']['session_id']==session
 g=packet/sys.argv[4]/'result.json';r=json.loads(g.read_bytes());assert r['status'] in ('complete','failed')
 status='CLOSED0' if r['status']=='complete' and r['returncode']==0 else 'CLOSED1'
 v['current_numerical_job'].update(status=status,guard=row(g),actual_running_job=False,fresh_cloud311_postflight=0)
 results[case].update(status='completed_pending_qualification' if status=='CLOSED0' else 'failed',guard=row(g))
elif mode=='qualified':
 assert v['current_numerical_job']['status']=='CLOSED0' and results[case]['status']=='completed_pending_qualification'
 results[case].update(status='qualified',qualification=row(packet/'QUALIFIED.json'))
else:raise ValueError('Unsupported checkpoint mode')
backup=root/f'.runtime/checkpoint-before-art-prediction-{mode}-{case}-{session}.json'
with backup.open('xb') as f:f.write(old)
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('checkpoint:',mode,case,session,'no merge clearance')
