"""Record the literal closed audit; no model/project imports or numerical work."""
import json,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent.parent
p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
body=p.read_bytes();value=json.loads(body)
guardp=root/'.runtime/cloud-reports/guarded-ddb6c626e5ec4b8fb34cd4e5fe46bce4/result.json'
guard=json.loads(guardp.read_bytes())
resultp=root/'.runtime/cloud-reports/beat-unit-pareto-two-source-results.json'
resultbody=resultp.read_bytes();result=json.loads(resultbody)
if guard['status']!='complete' or guard['returncode']!=0 or not guard['source_inventory_unchanged']:
    raise ValueError('exact terminal success required')
if len(resultbody)!=121923 or hashlib.sha256(resultbody).hexdigest()!='79328a4d75bdb7b5a8d01ce698ada89e004e2b9c49b517cdeb620872e401e460':
    raise ValueError('literal result required')
if value['current_numerical_job'].get('session_id',value['current_numerical_job'].get('session')) not in (53576,'53576'):
    raise ValueError('expected prior active session')
with (root/'.runtime/checkpoint-before-saved-pareto-closed.json').open('xb') as f:f.write(body)
value['current_numerical_job']['status']='CLOSED0'
value['saved_pareto_two_source_actual']={'status':'closed_success_independent_qualification_pending',
 'guard_id':'ddb6c626e5ec4b8fb34cd4e5fe46bce4','source252_cloud_postflight':0,
 'elapsed_seconds':guard['elapsed_seconds'],'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib'],
 'result_reference':{'path':str(resultp),'bytes':len(resultbody),'sha256':hashlib.sha256(resultbody).hexdigest()},
 'case_count':result['case_count'],'confident_automatic_profiles':result['confident_automatic_profiles'],
 'new_network_forward_passes':result['new_network_forward_passes'],
 'candidate_counts':[c['bar_cycle_reference_diagnostics']['candidate_count'] for c in result['cases']],
 'old_T05_reclassified':[c['bar_cycle_reference_diagnostics']['old_T05_reclassified'] for c in result['cases']],
 'production_activation':False,'active_numerical_jobs':0}
p.write_bytes(json.dumps(value,sort_keys=True,indent=2).encode())
print(json.dumps({'status':'CLOSED0','active_numerical_jobs':0,'independent_qualification':'pending'}))
