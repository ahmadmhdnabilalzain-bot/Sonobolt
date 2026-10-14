"""Retain the already controlled q9 validator at its new policy call site."""
import ast, copy, difflib, hashlib, json
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI')
HERE=Path(__file__).resolve().parent
OLD=HERE.parent
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
prior=json.loads((OLD/'SOURCE-PROPOSAL.json').read_bytes())
name='tests/test_analysis_obligation_queue.py'
old=ROOT/next(r['proposed']['path'] for r in prior['changes'] if r['target']==name)
before=old.read_text();after=before.replace('all ten qualified case bodies remain unchanged.', 'all ten original case assertions remain unchanged.')
first="    subject.monkeypatch.setattr(job, 'validate_report', c.adapters.validate)\n"
assert after.count(first)==1
after=after.replace(first,first+"    # Queue scheduling uses the same declared controlled report validator at\n"
    "    # the prepared boundary; source/map/closure/owner checks remain genuine.\n"
    "    from djai import contracts\n"
    "    subject.monkeypatch.setattr(contracts, 'validate_report', c.adapters.validate)\n")
old_track="'source_sha256': subject.module.file_digest(p), 'source_header': {'duration_seconds': 5.}"
assert after.count(old_track)==1
after=after.replace(old_track,"'source_sha256': subject.module.file_digest(p), 'source_bytes': p.stat().st_size,\n                'source_header': {'duration_seconds': 5.}")
before_tree,after_tree=ast.parse(before),ast.parse(after)
cases=lambda tree:{n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')}
changed=[k for k,v in cases(before_tree).items() if v!=cases(after_tree)[k]]
assert changed==['test_q9_genuine_create_mix_retains_both_closures_before_planning']
assert [ast.dump(n,include_attributes=False) for n in ast.walk(before_tree) if isinstance(n,ast.Assert)]==[ast.dump(n,include_attributes=False) for n in ast.walk(after_tree) if isinstance(n,ast.Assert)]
target=HERE/'proposed'/name;save(target,after.encode())
patch=''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='reviewed-fixture/'+name,tofile='q9-successor/'+name))
save(HERE/'q9.patch',patch.encode())
rows=copy.deepcopy(prior['changes'])
for row in rows:
    if row['target']==name:
        row['prior_reviewed_proposed']=row['proposed'];row['proposed']=ref(target)
        row['all_original_test_function_asts_unchanged']=False
        row['all_original_assertion_asts_unchanged']=True
        row['q9_setup_only_delta']='Same existing Adapters.validate also bound at contracts import; source_bytes captured from real original fixture file before request digest.'
        row['changed_case_setup_only']=changed
proposal={'schema':'canonical128-fixture-migration-q9-validation-successor-v1','status':'inactive_source_only_requires_peer_and_actual',
 'predecessor_proposal_reference':ref(OLD/'SOURCE-PROPOSAL.json'),
 'predecessor_source_review_reference':ref(ROOT/'.runtime/canonical128-fixture-migration-independent/SOURCE-REVIEW.json'),
 'original_failed_archive_reference':prior['original_failed_archive_reference'],'changes':rows,'patch_reference':ref(HERE/'q9.patch'),
 'exact_delta':['One q9 setup binding adds the same originally controlled validator at contracts.validate_report, the newly connected prepared policy call site.',
  'One original q9 track field adds actual p.stat().st_size before original request digest. No source/map identity or artifact is rebased.',
  'All original assertions, q1–q8/q10 case ASTs, queue helpers and production modules remain exact relative to reviewed four-fixture packet.'],
 'scope':['Scheduling/closure fixture only; does not test report-schema validity. Its adapter already validated only source digest/duration, and that boundary is now explicit at both consumers.',
  'Actual prepared_set.from_reports remains in the route with real map/source/closure/owner checks and controlled unsupported observer; no policy method or lifecycle stub.',
  'The separate genuine public refusal regression retains real report validation and default observer, so this fixture cannot qualify public natural completion.',
  'No skipped tests, weakened assertions, target imports, cloud, numerical or canonical edits. Observed outcomes must come from a new root-run suite.']}
save(HERE/'SOURCE-PROPOSAL.json',(json.dumps(proposal,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'proposal':ref(HERE/'SOURCE-PROPOSAL.json'),'test':ref(target)}))
