import hashlib, json, subprocess
from pathlib import Path
root=Path(__file__).resolve().parent.parent
p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old=p.read_bytes();v=json.loads(old)
def row(path):
    b=(root/path).read_bytes();return {'path':path,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
head=subprocess.run(['git','rev-parse','HEAD'],cwd=root,capture_output=True,check=True).stdout.decode().strip()
assert head=='2b3efd9f0a09a75e29c41854027072441bc82820'
changed=subprocess.run(['git','diff','--cached','--name-only','-z'],cwd=root,capture_output=True,check=True).stdout.split(b'\0')
changed=[x.decode() for x in changed if x];assert len(changed)==365
assert v['current_numerical_job']['actual_running_job'] is False
with (root/'.runtime/checkpoint-before-adjacent-staged609.json').open('xb') as f:f.write(old)
v['adjacent_ci_source_setup'].update(current_workflows_modified=True,source_setup_review=row('.runtime/adjacent-set-ci-activation-source-review/SUCCESSOR28-REVIEW.json'),workflow_installation=row('.runtime/adjacent-workflow-root-installation.json'),exact_staging_allowlist_paths=609,staged_changed_files=365,staged_independent_review='pending',prospective_exact_commit_ci='not_run',merge_clearance=False)
v['current_git_stage']={'branch':'codex/generated-intro-paired-verification','head':head,'changed_files':changed,'no_commit_or_push_yet':True,'checks':{'git_diff_cached_check_all':{'exit':1,'reason':'original whitespace in three byte-preserved historical original-244-connected-tests.xml fixtures'},'git_diff_cached_check_exact_three_fixture_exclusions':{'exit':0},'git_diff_cached_check_four_docs':{'exit':0},'git_diff_check_worktree':{'exit':0}}}
v['next_bounded_work']='Independent staged-scope review, source commit, metadata association, push and fresh exact-SHA selected CI; no merge'
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode());print('reviewed workflows installed;365 changed staged from609 exactpaths; independent stage review pending; no commit/push or merge')
