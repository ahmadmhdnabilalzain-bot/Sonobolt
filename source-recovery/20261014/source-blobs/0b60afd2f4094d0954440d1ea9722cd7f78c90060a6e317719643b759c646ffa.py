from pathlib import Path
import ast,json,hashlib,zipfile
R=Path.cwd();H=R/'.runtime/prepared-refusal-propagation-green-independent';P=R/'.runtime/customer-readiness-next-step/prepared-refusal-propagation-green';O=R/'.runtime/customer-readiness-next-step/prepared-refusal-propagation-red'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':sha(b)}
def pin(b,v):assert(len(b),sha(b))==(v['bytes'],v['sha256'])
def stamp(p):
 s=p.lstat();return(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def funcs(p):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(p.read_text()).body if isinstance(n,ast.FunctionDef)}
s=json.loads((P/'SOURCE-PROPOSAL.json').read_bytes());d=json.loads((P/'SOURCE-DELTA.json').read_bytes());f=json.loads((P/'packet/SOURCE-FREEZE.json').read_bytes());m=json.loads((P/'packet/COMMAND-MANIFEST.json').read_bytes())
for v in list(s['references'].values())+[s['actual_RED_reference'],s['preserved_RED_proposal_reference']]:pin((R/v['path']).read_bytes(),v)
held={}
for base,rows in ((P/'packet',f['candidate_files']),(R,f['canonical_external_files'])):
 for v in rows:
  p=base/v['path'];first=stamp(p);raw=p.read_bytes();pin(raw,v);assert stamp(p)==first;held[p]=(first,raw)
assert len(held)==449 and len(f['candidate_files'])==135 and len(f['canonical_external_files'])==314
for base,folder,key,count in ((P/'packet','src/djai','candidate_production_members',129),(R,'src/djai','canonical_production_members',116),(R,'tests','canonical_permanent_test_members',126),(R,'scripts','canonical_script_members',53)):
 assert sorted(p.relative_to(base).as_posix() for p in (base/folder).rglob('*.py'))==f[key] and len(f[key])==count
with zipfile.ZipFile(P/'GREEN-SOURCE136.zip') as z:
 assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==136
 assert z.namelist()==sorted(v['path'] for v in f['candidate_files'])+['SOURCE-FREEZE.json']
 for v in f['candidate_files']:assert z.read(v['path'])==(P/'packet'/v['path']).read_bytes()
 assert z.read('SOURCE-FREEZE.json')==(P/'packet/SOURCE-FREEZE.json').read_bytes()
after=(R/d['after']['path']).read_bytes();before=(R/d['before']['path']).read_bytes()
assert after.count(d['new_hunk'].encode())==1 and after.replace(d['new_hunk'].encode(),d['old_hunk'].encode())==before
for name in f['candidate_production_members']:
 if name!='src/djai/prepared_set/__init__.py':assert(P/'packet'/name).read_bytes()==(O/'packet'/name).read_bytes()
assert(P/'packet/tests/test_refusal_propagation.py').read_bytes()==(O/'packet/tests/test_refusal_propagation.py').read_bytes()
op=P/'dispatch_green_once.py';oldop=O/'dispatch_once.py'
if not oldop.exists():oldop=O/'dispatch_red_once.py'
nf,of=funcs(op),funcs(oldop);assert len(nf)==11 and all(v==of[k] for k,v in nf.items() if k!='main')
raw=op.read_bytes()
for change in reversed(d['operator_exact_substitutions']):
 assert raw.count(change['new'].encode())==change['count'];raw=raw.replace(change['new'].encode(),change['old'].encode())
assert raw==oldop.read_bytes()
oldm=json.loads((O/'packet/COMMAND-MANIFEST.json').read_bytes())
assert m['expected_cases']==oldm['expected_cases'] and m['expected_count']==2 and m['meaningful_policy_GREEN_required'] is True and 'intended_RED_failure_cases' not in m
assert m['limits']==oldm['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert m['maximum_final_renders']==m['new_model_calls']==0
for p,(first,raw) in held.items():assert stamp(p)==first and p.read_bytes()==raw and stamp(p)==first
q={'schema':'prepared-refusal-propagation-green-source-review-v1','status':'clear_source_only_requires_actual_two_pass',
 'source_proposal_reference':ref(P/'SOURCE-PROPOSAL.json'),'operator_reference':ref(op),'archive_reference':ref(P/'GREEN-SOURCE136.zip'),'freeze_reference':ref(P/'packet/SOURCE-FREEZE.json'),'actual_RED_reference':s['actual_RED_reference'],
 'checks':{'all449_source_rows_exact_before_after':True,'whole129_private116_canonical126_tests53_scripts':True,'literal136_zip_order_CRC_bodies':True,'exact_single_hunk_reverse_to_original':True,'other128_source_bodies_unchanged':True,'entire_two_test_file_unchanged':True,'ten_operator_helper_ASTs_unchanged':True,'entire_operator_reverse_to_RED':True},
 'semantic_review':'Only unsupported from_reports return propagates the flag when supplied.get(refuse_playable_output) is True. Saved original observation/deep-copied policy payload, reason and unknown fields remain intact. Absent/false/nonboolean values retain previous default source behavior. No planner, model, rendering, score, tolerance or eligibility change.',
 'test_scope':'The unchanged actual-RED explicit-true case must now avoid ordinary planning and preserve refusal; unchanged absent-flag case must still reach the one controlled nonrender sentinel. False/nonboolean input behavior is source-reviewed, not an added reached test claim.',
 'operator_review':'Fixed fresh roots and pins, meaningful two-pass expectation, clean CPU2 environment and original600/3072/256/1536 caps. Original source/metadata/owner checks and final same-connection footer preserved; exact actual CONNECTED_RANGE_EIGHT frame declaration retained.',
 'findings':[],'no_execution_or_target_imports_by_reviewer':True,'canonical_activation':False,'natural_acceptance':False,'checker_reference':ref(H/'review_source.py')}
out=H/'SOURCE-REVIEW.json'
with out.open('xb') as v:v.write((json.dumps(q,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out)))
