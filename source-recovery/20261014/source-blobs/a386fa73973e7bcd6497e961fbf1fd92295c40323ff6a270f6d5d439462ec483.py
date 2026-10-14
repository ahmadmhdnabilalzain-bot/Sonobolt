from pathlib import Path
import ast,hashlib,json,zipfile
R=Path.cwd();H=R/'.runtime/prepared-connected-range-refusal-independent';P=R/'.runtime/customer-readiness-next-step/prepared-connected-range-refusal-integration';C=P/'packet';O=R/'.runtime/prepared-connected-range-integration-preparation';G=R/'.runtime/customer-readiness-next-step/prepared-refusal-propagation-green/packet'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':sha(b)}
def pin(b,v):assert(len(b),sha(b))==(v['bytes'],v['sha256'])
def stamp(p):
 s=p.lstat();return(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def funcs(p):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(p.read_text()).body if isinstance(n,ast.FunctionDef)}
s=json.loads((P/'SOURCE-PROPOSAL-TRANSPORT-SUCCESSOR.json').read_bytes());old=json.loads((P/'SOURCE-PROPOSAL.json').read_bytes());f=json.loads((C/'SOURCE-FREEZE.json').read_bytes());m=json.loads((C/'COMMAND-MANIFEST.json').read_bytes());delta=json.loads((P/'OPERATOR-DELTA.json').read_bytes())
for v in s['references'].values():pin((R/v['path']).read_bytes(),v)
assert s['transport']['archive_remote']==s['root_only_invocation'][s['root_only_invocation'].index('--archive')+1]
assert s['root_only_invocation']==old['root_only_invocation']
held={}
for base,rows in ((C,f['candidate_files']),(R,f['canonical_external_files'])):
 for v in rows:
  p=base/v['path'];first=stamp(p);raw=p.read_bytes();pin(raw,v);assert stamp(p)==first;held[p]=(first,raw)
assert len(held)==453 and len(f['candidate_files'])==139 and len(f['canonical_external_files'])==314
assert f['external_files']==f['canonical_external_files'] and len(f['owned_files'])==139 and f['row_count']==453
assert [{'path':r['candidate_path'],'bytes':r['bytes'],'sha256':r['sha256']} for r in f['owned_files']]==f['candidate_files']
for base,folder,key,count in ((C,'src/djai','candidate_production_members',129),(R,'src/djai','canonical_production_members',116),(R,'tests','canonical_permanent_test_members',126),(R,'scripts','canonical_script_members',53)):
 assert sorted(p.relative_to(base).as_posix() for p in (base/folder).rglob('*.py'))==f[key] and len(f[key])==count
with zipfile.ZipFile(P/'SOURCE140.zip') as z:
 assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==140 and z.namelist()[-1]=='SOURCE-FREEZE.json'
 assert set(z.namelist())=={v['path'] for v in f['candidate_files']}|{'SOURCE-FREEZE.json'}
 for v in f['candidate_files']:assert z.read(v['path'])==(C/v['path']).read_bytes()
 assert z.read('SOURCE-FREEZE.json')==(C/'SOURCE-FREEZE.json').read_bytes()
for path in (O/'packet/tests').rglob('*.py'):assert path.read_bytes()==(C/path.relative_to(O/'packet')).read_bytes()
assert (C/'tests/test_refusal_propagation.py').read_bytes()==(G/'tests/test_refusal_propagation.py').read_bytes()
assert (C/'tests/conftest.py').read_bytes()==(G/'tests/conftest.py').read_bytes()
assert (C/'src/djai/prepared_set/__init__.py').read_bytes()==(G/'src/djai/prepared_set/__init__.py').read_bytes()
for path in (C/'src/djai').rglob('*.py'):
 name=path.relative_to(C).as_posix()
 if name=='src/djai/prepared_set/__init__.py':continue
 previous=(O/'packet'/name).read_bytes();current=path.read_bytes()
 if name=='src/djai/private_prepared_control.py':
  assert current.replace(m['candidate_root'].encode(),b'/tmp/djai-connected-range-cf22b4bed40c465a8223009ff2b23ca2')==previous
 else:assert current==previous
op=P/'dispatch_once.py';previous=R/delta['predecessor']['path'];pin(previous.read_bytes(),delta['predecessor'])
nf,pf=funcs(op),funcs(previous);assert len(nf)==11 and all(pf[k]==v for k,v in nf.items() if k!='main')
raw=op.read_bytes()
for sub in reversed(delta['substitutions']):
 assert raw.count(sub['new'].encode())==sub['count'];raw=raw.replace(sub['new'].encode(),sub['old'].encode())
assert raw==previous.read_bytes()
om=json.loads((O/'packet/COMMAND-MANIFEST.json').read_bytes());gm=json.loads((G/'COMMAND-MANIFEST.json').read_bytes())
assert m['expected_cases']==om['expected_cases']+gm['expected_cases'] and len(m['expected_cases'])==m['expected_count']==10
assert m['limits']==om['limits']==gm['limits'] and m['maximum_final_renders']==4 and m['maximum_create_mix_calls']==6 and m['meaningful_policy_GREEN_required'] is True
assert m['environment']['PYTHONPATH']==m['candidate_root']+'/src' and all(m['environment'][k]=='2' for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'))
assert m['guard_argv'][6:]==m['child_argv'] and len([v for v in m['child_argv'] if v.endswith('.py')])==4
for p,(first,raw) in held.items():assert stamp(p)==first and p.read_bytes()==raw and stamp(p)==first
out={'schema':'prepared-connected-range-refusal-ten-independent-source-review-v1','status':'clear_source_setup_only_requires_fresh_ten_actual',
 'proposal_reference':ref(P/'SOURCE-PROPOSAL-TRANSPORT-SUCCESSOR.json'),'preserved_original_proposal_reference':ref(P/'SOURCE-PROPOSAL.json'),'operator_reference':ref(op),'freeze_reference':ref(C/'SOURCE-FREEZE.json'),'manifest_reference':ref(C/'COMMAND-MANIFEST.json'),'archive_reference':ref(P/'SOURCE140.zip'),
 'checks':{'all453_source_rows_before_after_exact':True,'whole129_private116_canonical126_tests53_scripts':True,'zip140_unique_CRC_payloads_and_terminal_freeze':True,'unchanged_union8_all_test_and_helper_bytes':True,'unchanged_refusal2_entire_test_and_conftest':True,'only_prepared_return_GREEN_hunk_and_private_TEST_fixed_root_changed':True,'ten_operator_helper_ASTs_exact':True,'entire_operator_reverse_exact':True,'expected_cases_exact_union8_plus_refusal2':True,'transport_proposal_only_typo_corrected':True},
 'api_review':'All ten controls import one private129 tree. New conftest retains exact prior refusal epoch/subject authority and original whole source membership. The unchanged connected/range bodies exercise controller/worker/create_mix and four 75-second renders; the two refusal bodies exercise create_mix/from_reports with existing three baseline analyses and no render. Literal True propagation changes only unsupported return; TEST authorizations and unknown policy values remain unchanged.',
 'operator_review':'Fresh fixed TMP source/outputs, exact guard/child argv and original600/3072/256/1536 CPU2 limits. Metadata collector adds only two reached route envelopes and their exact unsupported JSONs; same48member/4MiBleaf/16MiBsum limits, original FD/owner proof, missing-failure omissions, original source reproof after streaming and matching footer. No hidden activation or additional inference beyond original route.',
 'scope':'Source/stdlib only. No tests, cloud, target imports or numerical operations by reviewer. Prior8 and2 passes do not establish this combined10 result. Natural eligibility, canonical activation and customer musical acceptance remain false.',
 'findings':[],'checker_reference':ref(H/'review_source.py')}
target=H/'SOURCE-REVIEW.json'
with target.open('xb') as v:v.write((json.dumps(out,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps(ref(target)))
