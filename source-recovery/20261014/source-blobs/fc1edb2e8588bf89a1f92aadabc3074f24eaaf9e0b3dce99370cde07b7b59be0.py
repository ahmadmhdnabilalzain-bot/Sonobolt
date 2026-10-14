import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent;p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old)
assert all(v['artbeat_prediction_results'][k]['status']=='qualified' for k in ['02','03','04','05','06','15','16','23'])
assert v['current_numerical_job']['status']=='CLOSED0'
def row(path):
 q=root/path;b=q.read_bytes();return {'path':path,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
g='.runtime/adjacent-ci-software53-actual/guarded-9c8e76b3f14040ad983fd701a6a931c0/result.json'
r=json.loads((root/g).read_bytes());assert r['status']=='complete' and r['returncode']==0
with (root/'.runtime/checkpoint-before-art8-sealed-software53-closed.json').open('xb') as f:f.write(old)
v['adjacent_ci_source_setup']={'status':'source_only_independently_reviewed','admission':row('development/adjacent-set-ci-admission-candidate/SOURCE-FINALITY-SUCCESSOR-FREEZE.json'),'qualification':row('development/adjacent-set-ci-qualification-candidate/SOURCE-FREEZE.json'),'review':row('.runtime/adjacent-set-ci-qualification-source-review/AUDIO-REVIEW.json'),'current_workflows_modified':False,'prospective_exact_commit_ci':'not_run','merge_clearance':False}
v['adjacent_ci_software53']={'status':'actual_complete0_independent_qualification_pending','passed':53,'failures':0,'errors':0,'skips':0,'guard':row(g),'junit':row('.runtime/adjacent-ci-software53-actual/tests.xml'),'selection':row('.runtime/adjacent-ci-software53-selection.json'),'fresh_cloud511_pre_post':[0,0],'fresh_cloud520_pre_post':[0,0],'elapsed_seconds':r['elapsed_seconds'],'peak_mib':r['peak_process_tree_rss_mib'],'live_ci_executed':False}
v['current_numerical_job']={'status':'CLOSED0','task':'53 source/software controls, actual guard complete','guard':row(g),'actual_running_job':False,'parent_observed_exit':0,'limits':r['limits']}
v['artbeat_eight_software_controls'].update(numerical_phase='all8_actual_predictions_independently_qualified',assessment='new_all8_selector_sealed_and_independently_setup_reviewed; numericCSV still unopened',assessment_inputs=row('.runtime/artbeat-eight-assessment-inputs.json'),assessment_selection=row('.runtime/cloud-reports/artbeat-eight-assessment-selection.json'),assessment_setup_review=row('.runtime/artbeat-eight-assessment-selection-review/AUDIO-REVIEW.json'))
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode());print('all8qualified; selector sealed; software53actualCLOSED0; no liveCI or merge clearance')
