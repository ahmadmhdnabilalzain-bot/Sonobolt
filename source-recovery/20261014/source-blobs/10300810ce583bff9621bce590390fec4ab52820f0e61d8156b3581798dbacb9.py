from pathlib import Path
import hashlib,json
r=Path.cwd();p=r/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json';d=json.loads(p.read_bytes())
q=r/'.runtime/nonzero-entry-20ms-actual-qualification/QUALIFIED.json';b=q.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(3821,'e066c4902a9edb920d04a9e340804814766db2f94221b0bef13f10c20cf07533')
guard=json.loads((r/'.runtime/cloud-reports/guarded-ada87b4f70614e71bafec2bf9f715ebf/result.json').read_bytes())
assert guard['status']=='complete' and guard['returncode']==0
d['strict20_candidate']['status']='actual one finite genuine PCM case passed and independently metadata qualified'
d['strict20_candidate']['actual_guard']={'id':'ada87b4f70614e71bafec2bf9f715ebf','status':guard['status'],'returncode':guard['returncode'],'elapsed_seconds':guard['elapsed_seconds'],'peak_mib':guard['peak_process_tree_rss_mib']}
d['strict20_candidate']['source_postflight']={'checked':169,'errors':[],'actual_exit':0}
d['strict20_candidate']['qualification']={'path':q.relative_to(r).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
d['current_numerical_job']={'status':'no numerical job; strict20 closed0; final0 controlled setup source admitted, actual controls and runtime pending','session':None,'another_numeric_job_allowed':True}
d['final0_comparison_preparation']['source_proposal']={'bytes':30262,'sha256':'c71e1c39d9b29f3ac7c9438826f81e53093204ebb18e115ccfe9c2a134d3780c','rows':142,'root_and_two_peer_source_review':'CLEAR'}
d['next']='Run exact frozen13 final0 software controls under originalguard; finish source-reviewed metadata-only fresh final0 runtime composition; then sole bounded two-source genuine model comparison. No merges.'
p.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8')
print('strict20 actual closed and qualified; no model job claimed')
