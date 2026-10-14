import hashlib, json
from pathlib import Path
root = Path(__file__).resolve().parent.parent
p = root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes(); v=json.loads(old)
assert v['current_numerical_job']['status']=='CLOSED0'
def row(path):
    b=(root/path).read_bytes()
    return {'path':path,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
q=row('.runtime/artbeat-eight-assessment-actual-review/QUALIFIED.json')
assert (q['bytes'],q['sha256'])==(12050,'704e1f985f6308b9f250fc4fe5681bd193699cdcdb68ca0f16f92d7a4f7b2587')
with (root/'.runtime/checkpoint-before-art8-qualified-pending-ci-activation.json').open('xb') as f:f.write(old)
v['current_numerical_job'].update(independent_review='qualified_publisher_timestamp_agreement_only',qualification=q)
v['artbeat_eight_software_controls']['assessment']='all8 actual outcomes independently metadata-qualified; case23 zero agreement preserved; no provider activation'
v['artbeat_eight_software_controls']['assessment_qualification']=q
v['next_bounded_work']='root-only reviewed CI activation, explicit source staging, exact-future-SHA selected live CI and independent review; PR remains draft/unmerged'
v['latest_docs_check']={'command':'git diff --check','exit_code':0,'scope':'current working tree documentation after actual ART and publication updates'}
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('ART all8 independently metadata-qualified; negative retained; no running numerical job or merge clearance')
