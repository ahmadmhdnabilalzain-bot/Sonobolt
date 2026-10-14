from pathlib import Path
import hashlib,json
r=Path.cwd();p=r/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json';d=json.loads(p.read_bytes())
g=r/'.runtime/cloud-reports/guarded-42f227635199412493d17b13f7bc3d01/result.json';raw=g.read_bytes();v=json.loads(raw)
assert v['status']=='complete' and v['returncode']==0 and v['source_inventory_unchanged'] is True
footer=json.loads((g.parent/'stdout.txt').read_bytes())
assert footer['terminal_finite_b03_final0_fixed_decoders_complete'] is True
assert footer['original_started_monotonic']==v['execution']['started_monotonic'] and footer['original_deadline_monotonic']==v['execution']['deadline_monotonic']
d['final0_two_source_actual']={'guard':'42f227635199412493d17b13f7bc3d01','session':45431,'status':'complete','returncode':0,'guard_bytes':len(raw),'guard_sha256':hashlib.sha256(raw).hexdigest(),'elapsed_seconds':v['elapsed_seconds'],'peak_mib':v['peak_process_tree_rss_mib'],'source_postflight':{'rows':142,'errors':[],'actual_exit':0},'original_limits':v['limits'],'result_reference':footer['result_reference'],'whole_owned_launch_copy':{'session':71822,'status':'pending_actual_closure'},'independent_qualification_pending':True,'musical_metrics':'not yet reviewed','provider_promotion':False}
d['current_numerical_job']={'status':'no numerical job; final0 actualclosed0; ownedlaunchcopy71822 andindependentqualification pending','session':None,'another_numeric_job_allowed':False}
d['next']='Close ownedlaunch71822 literalcopy; independentouter/runtime/archive/result musicalrecords reviews. Preserve publicinitial136 unexecuted andreviewownershipsuccessor before any publicgate. No merges.'
p.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8')
print('actual final0 guard closed0; no ongoing numerical job or musical claim')
