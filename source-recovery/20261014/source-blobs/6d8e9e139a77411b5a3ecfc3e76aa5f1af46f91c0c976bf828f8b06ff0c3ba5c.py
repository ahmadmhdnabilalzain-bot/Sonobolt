"""Read only the retained push integration attempts; no cloud or target imports."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT=Path('C:/Users/Opera/Projects/DJAI')
P=ROOT/'.runtime/ci-799b-push-integration-original-archives'
HEAD='799b02783963bfb45860f9eb19f8088c885f9ec9'
def digest(b):return hashlib.sha256(b).hexdigest()
def reference(p):
    b=p.read_bytes();return dict(path=p.relative_to(ROOT).as_posix(),bytes=len(b),sha256=digest(b))
metadata={n:json.loads((P/(n+'.json')).read_bytes()) for n in ['RUN','RUN-ATTEMPT1','JOBS','CHECKS','ARTIFACTS','RETAINED']}
refs=[reference(P/(n+'.json')) for n in metadata]
for name,attempt,result in [('RUN',2,'success'),('RUN-ATTEMPT1',1,'failure')]:
    r=metadata[name]
    assert (r['id'],r['head_sha'],r['run_attempt'],r['event'],r['path'],r['status'],r['conclusion'])==(38037858376,HEAD,attempt,'push','.github/workflows/qualify-integration.yml','completed',result)
jobs=metadata['JOBS']['jobs'];assert len(jobs)==1
j=jobs[0];assert (j['name'],j['id'],j['run_attempt'],j['conclusion'],j['head_sha'])==('Verified integration',114176505005,2,'success',HEAD)
check=next(c for c in metadata['CHECKS']['check_runs'] if c['id']==j['id'])
assert check['conclusion']=='success' and check['head_sha']==HEAD and '/38037858376/job/114176505005' in check['details_url']
archives={}
for a in metadata['ARTIFACTS']['artifacts']:
    assert a['workflow_run']['id']==38037858376 and a['workflow_run']['head_sha']==HEAD
    p=P/(str(a['id'])+'.zip');b=p.read_bytes()
    assert 'sha256:'+digest(b)==a['digest'] and len(b)==a['size_in_bytes']
    r=next(x for x in metadata['RETAINED']['archives'] if x['artifact_id']==a['id'])
    assert r['bytes']==len(b) and r['sha256']==digest(b)
    with zipfile.ZipFile(p) as z:
        names=z.namelist();assert len(names)==len(set(names))
        archives[a['id']]={n:z.read(n) for n in names}
    assert len(names)==r['members'] and sum(map(len,archives[a['id']].values()))==r['expanded_bytes']
    refs.append(reference(p))
assert set(archives)=={11664650744,11664967977}
prior=archives[11664650744];assert set(prior)=={'qualification-bootstrap.json'}
failed=json.loads(prior['qualification-bootstrap.json'])
assert failed['status']=='unqualified' and failed['expected_sha']==HEAD
assert failed['error']==dict(type='ValueError',message='No exact-head selected verification run exists.')
now=archives[11664967977];assert set(now)=={'qualification-bootstrap.json','merge-qualification.json'}
manual=ROOT/'.runtime/ci-799b-integration-original-archives/11664499634.zip'
with zipfile.ZipFile(manual) as z:
    assert all(now[n]==z.read(n) for n in now)
bootstrap=json.loads(now['qualification-bootstrap.json']);qualified=json.loads(now['merge-qualification.json'])
assert bootstrap['status']=='verified_original_selected_software_scope' and bootstrap['original_qualifier_returncode']==0
assert bootstrap['selected_run']['id']==38037876634 and bootstrap['selected_run']['head_sha']==HEAD
assert bootstrap['original_qualification']==dict(bytes=len(now['merge-qualification.json']),sha256=digest(now['merge-qualification.json']))
assert qualified['qualification']['verification_run_id']==38037876634 and qualified['qualification']['verification_attempt']==1
assert qualified['merge_performed'] is False and bootstrap['merge_performed'] is False
prior_review=ROOT/'.runtime/ci799b-actual-independent/REVIEW.json'
assert reference(prior_review)['sha256']=='cab094d9df324d93884a79c9681fc4150bce1c45c697bb7bc5040e4d86d90e8c'
for r in refs:
    b=(ROOT/r['path']).read_bytes();assert len(b)==r['bytes'] and digest(b)==r['sha256']
result=dict(schema='ci799b-push-integration-attempts-independent-review-v1',status='verified_original_failed_attempt_and_fresh_successor',head=HEAD,run_id=38037858376,
    attempts=[dict(attempt=1,outcome='failure',artifact_id=11664650744,error=failed['error'],credit='none'),dict(attempt=2,outcome='success',job_id=114176505005,artifact_id=11664967977,selected_dependency_run_id=38037876634)],
    reason_retry_is_changed_dependency='Attempt1 preceded the exact-head selected run. Attempt2 consumed the now successful exact-head nine-job run; no unchanged failure rerun or source relaxation is inferred.',
    current_push_check=dict(id=check['id'],name=check['name'],conclusion=check['conclusion'],details_url=check['details_url'],github_app_id=check['app']['id']),
    payloads_byte_equal_independently_reviewed_manual_success=True,prior_nine_job_and_manual_review=reference(prior_review),retained_references=refs,
    policy_scope='Exact retained push run and check record only. Live PR rollup and branch-protection selection are not independently fetched here.',merge_clearance=False,cloud_actions=False,tests_run=False,project_imports=False)
dest=ROOT/'.runtime/ci799b-actual-independent/PUSH-INTEGRATION-REVIEW.json'
with dest.open('x',encoding='utf-8',newline='\n') as f:f.write(json.dumps(result,indent=2)+'\n')
print(json.dumps(reference(dest)))
