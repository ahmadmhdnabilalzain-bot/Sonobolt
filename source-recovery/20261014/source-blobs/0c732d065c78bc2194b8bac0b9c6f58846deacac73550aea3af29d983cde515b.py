"""Finite independent source/AST/byte review; no target execution."""
from pathlib import Path
import ast, hashlib, io, json, stat, zipfile
R=Path.cwd(); H=R/'.runtime/customer-readiness-next-step/natural-contract-pair-fixture-successor'; P=H/'packet'; O=Path(__file__).resolve().parent
OLD=R/'.runtime/customer-readiness-next-step/natural-contract-successor'
held={}
def read(p):
    def st():
        q=p.lstat();assert stat.S_ISREG(q.st_mode)
        return q.st_dev,q.st_ino,q.st_mode,q.st_nlink,q.st_size,q.st_mtime_ns,q.st_ctime_ns
    first=st();b=p.read_bytes();assert st()==first
    if p in held:assert held[p]==(first,b)
    else:held[p]=(first,b)
    return b
def ref(p):
    b=read(p);return dict(path=p.relative_to(R).as_posix(),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def check(r):assert ref(R/r['path'])=={k:r[k] for k in ('path','bytes','sha256')}
def functions(raw):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
s=json.loads(read(H/'SOURCE-PROPOSAL.json'));old=json.loads(read(OLD/'SOURCE-PROPOSAL.json'))
for v in list(s.values())+list(old.values()):
    if isinstance(v,dict) and {'path','bytes','sha256'}<=set(v):check(v)
for r in old['new_module_references']+old['actual_observation_references']:check(r)
freeze=json.loads(read(P/'SOURCE-FREEZE.json'));oldfreeze=json.loads(read(OLD/'packet/SOURCE-FREEZE.json'))
assert len(freeze['owned_files'])==138 and len(freeze['external_files'])==314 and freeze['row_count']==452
assert freeze['external_files']==oldfreeze['external_files']
for row in freeze['owned_files']+freeze['external_files']:check(row)
members=sorted(p.relative_to(P).as_posix() for p in (P/'src/djai').rglob('*.py'))
assert len(members)==130 and members==freeze['prospective_production_members']
for prefix,key,count in [('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)]:
    assert sorted(p.relative_to(R).as_posix() for p in (R/prefix).rglob('*.py'))==freeze[key] and len(freeze[key])==count
for member in members:assert read(P/member)==read(OLD/'packet'/member)
with zipfile.ZipFile(io.BytesIO(read(H/'SOURCE139.zip'))) as z:
    expected=[r['candidate_path'] for r in freeze['owned_files']]+['SOURCE-FREEZE.json']
    assert z.namelist()==expected and len(expected)==len(set(expected))==139 and z.testzip() is None
    assert all(z.read(n)==read(P/n) for n in expected)
test=read(P/'tests/test_natural_contract.py');before=read(H/'original/test_natural_contract.py.txt')
assert before==read(OLD/'packet/tests/test_natural_contract.py')
fa,fb=functions(before),functions(test)
assert set(fa)==set(fb)
assert [k for k in fa if fa[k]!=fb[k]]==['test_genuine_create_mix_natural_branch_refuses_without_ordinary_fallback']
assert [ast.dump(n,include_attributes=False) for n in ast.walk(ast.parse(before)) if isinstance(n,ast.Assert)]==[ast.dump(n,include_attributes=False) for n in ast.walk(ast.parse(test)) if isinstance(n,ast.Assert)]
m=json.loads(read(P/'COMMAND-MANIFEST.json'));names=[n.name for n in ast.parse(test).body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
assert names==m['case_names'] and len(names)==m['expected_cases']==5
assert m['maximum_optional_model_workers']==m['maximum_renders']==0 and m['maximum_create_mix_calls']==1
assert "return original_pair_analysis(paths, **kwargs, adapters=Unavailable())" in test.decode()
assert "job.analyze_automatic_pair = original_pair_analysis" in test.decode()
init=read(P/'src/djai/prepared_set/__init__.py').decode()
original=read(R/old['original_branch_reference']['path']).decode()
assert init.count(old['exact_branch_delta'])==1
assert init.replace(old['exact_branch_delta'],'').replace('\r\n','\n')==original.replace('\r\n','\n')
clock=read(P/'src/djai/prepared_set/natural_clock.py').decode();compiler=read(P/'src/djai/prepared_set/natural_contract.py').decode()
assert 'from .tempo_clock import _ramp' in clock
assert "ADMITTED_NATURAL_POLICY_REFERENCE = None" in compiler and "'refuse_playable_output': True" in compiler
assert "raise ValueError('Natural positive policy validators are not installed.')" in compiler
result={'schema':'natural-contract-pair-fixture-independent-source-review-v1','status':'clear_source_only_for_five_bounded_controls',
 'proposal_reference':ref(H/'SOURCE-PROPOSAL.json'),'predecessor_reference':ref(OLD/'SOURCE-PROPOSAL.json'),'freeze_reference':ref(P/'SOURCE-FREEZE.json'),'archive_reference':ref(H/'SOURCE139.zip'),
 'checks':{'full_source_rows':452,'owned_rows':138,'external_rows':314,'zip_literal_order_CRC_bytes':139,'prospective_modules':130,'canonical_membership':[116,126,53],'case_names':names,'all_assertion_ASTs_exact_predecessor':True,'other_four_case_ASTs_exact':True,'all130_sources_exact_predecessor':True,'single_branch_reverse_exact_normalized_newlines':True,'two_source_pair_adapter_now_genuinely_bound':True},
 'source_conclusion':[
 'New natural compiler is reached inside genuine from_reports after original report/source/closure/context proofs. It only compiles source bindings and preserved observational coordinates; no preparation, learned call or render occurs in the compiler.',
 'Exact source path/hash/optional byte and supplied report semantic binding checks precede diagnostics. Saved-pair control uses explicitly labelled semantic-only reports, not a reconstructed historical automatic report or closure.',
 'Nine observed endpoints produce exact prefixes4..8 with physical_bars_qualified false, beat_unit/meter unknown and render_authorized false. Rational ramp delegates unchanged midpoint integration and preserves narrow19/20..21/20 ratios.',
 'Caller qualified flags and TEST-purpose labels cannot enable a natural positive result. None policy remains hard refusal; even changing that constant alone raises because positive validators are absent.',
 'Corrected connected test now wraps genuine two-input analyze_automatic_pair with LocalAdapters subclass whose discover returns None. Baseline analyses still run, optional workers are unavailable, original context/caps remain, ordinary planner sentinel must not run.',
 'Every original control assertion remains exact. Candidate tests now may run under the root guard; this peer did not import modules or execute them.' ],
 'remaining_product_gaps':['Actual meter/unit/physical-bar coverage and rhythmic ambiguity qualification.','Independent residual/accompaniment quality plus complete dry-vocal and wet-tail occupancy.','Word/phrase/duration feasibility and an admitted positive policy with renderer/controller completion contract.'],
 'limitations':['No operator peer included here; source139 only.','No actual pass, natural eligibility, musical quality or canonical activation.','Inherited fixture and prepared-set proof helpers retain their existing implementation; this review does not assert stronger original FD semantics than those bodies.'],
 'production_activation':False,'target_imports_tests_cloud_numerics':False}
for path in list(held):read(path)
raw=(json.dumps(result,indent=2,allow_nan=False)+'\n').encode();out=O/'SOURCE-REVIEW.json'
with out.open('xb') as f:f.write(raw)
print(json.dumps(dict(path=str(out),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())))
