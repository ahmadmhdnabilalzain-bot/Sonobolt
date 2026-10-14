import hashlib, json, subprocess
from pathlib import Path
root=Path(__file__).resolve().parent.parent
p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old)
def row(path):
    b=(root/path).read_bytes();return {'path':path,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
sha='32cf9f63360bceaa8a209e4b7f6732a0dbc125f4'
assert subprocess.run(['git','rev-parse','HEAD'],cwd=root,capture_output=True,check=True).stdout.decode().strip()==sha
raw=subprocess.run(['gh','api','repos/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/37933507955'],cwd=root,capture_output=True,check=True,timeout=45).stdout
r=json.loads(raw)
assert r['id']==37933507955 and r['head_sha']==sha and r['event']=='workflow_dispatch' and r['run_attempt']==1
packet=root/'.runtime/ci-32cf9f6-review';packet.mkdir(exist_ok=False)
with (packet/'selected-run-dispatch-snapshot.json').open('xb') as f:f.write(raw)
association=row('.runtime/adjacent-set-ci-workflow-activation-association.json')
assert (association['bytes'],association['sha256'])==(4465,'ade28ac1f60a78860606b6ea9a990a0155b0b10f06b7d57e2cff028ee956e227')
with (root/'.runtime/checkpoint-before-ci32cf-running.json').open('xb') as f:f.write(old)
v['github_commit']={'head':sha,'branch':'codex/generated-intro-paired-verification','commit_and_push_actual_exit':0,'draft_pr':1,'merged':False,'auto_merge':False,'main':'524b1deeddbe176b20a175de13b7d55ca4b92c51'}
v['adjacent_ci_source_setup'].update(status='committed_pushed_actual_ci_pending',prospective_exact_commit_ci='RUNNING',activation_association=association,activation_shape_failed_attempt=row('.runtime/adjacent-activation-attempt28-root.json'),staged_independent_review=row('.runtime/adjacent-staged-scope-independent-review/REVIEW.json'),merge_clearance=False)
v['current_ci_job']={'status':r['status'],'run_id':r['id'],'attempt':1,'head_sha':sha,'actual_running_job':r['status'] in ('queued','in_progress'),'event':'workflow_dispatch','selected_inputs':{'check_candidates':True,'check_native':True,'check_public_path':True,'check_torch':True,'check_effects':True,'check_staged':False,'check_container':False},'required_selected_jobs':9,'declared_excluded_jobs':2,'raw_dispatch_snapshot':row('.runtime/ci-32cf9f6-review/selected-run-dispatch-snapshot.json'),'push_bootstrap_run':37933481659,'push_bootstrap_attempt1':'failed_closed_before_selected_verification_completed','fresh_verified_integration':'pending','merge_clearance':False}
v['current_git_stage']={'status':'committed','changed_files':365,'explicit_allowlist_paths':609,'fresh_exact_head_ci':'running','merge_clearance':False}
v['next_bounded_work']='Complete fresh nine-job selected CI, qualify exact run/attempt/SHA with expanded Verified integration and independent receipt review; diagnostic implementation proceeds separately; no merge'
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode());print('32cf pushed;actual selected37933507955 attempt1 '+r['status']+'; no merge clearance')
