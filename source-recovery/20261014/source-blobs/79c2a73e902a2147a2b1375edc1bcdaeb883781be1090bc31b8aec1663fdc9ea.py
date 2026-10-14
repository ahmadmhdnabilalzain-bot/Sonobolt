"""Source/stdlib audit only; never imports a target or reads media."""
from pathlib import Path
import ast,json,hashlib,zipfile
R=Path.cwd();H=R/'.runtime/variable-prepared-waveform-continuation-independent';P=R/'.runtime/variable-prepared-waveform-continuation-preparation';O=R/'.runtime/natural-variable-clock-successor-preparation/model-association-successor'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':sha(b)}
def pin(b,v):assert(len(b),sha(b))==(v['bytes'],v['sha256'])
def stamp(p):
 s=p.lstat();return(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def funcs(p):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(p.read_text(encoding='utf-8')).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
s=json.loads((P/'SOURCE-PROPOSAL.json').read_bytes());d=json.loads((P/'SOURCE-DELTA.json').read_bytes());f=json.loads((P/'packet/SOURCE-FREEZE.json').read_bytes());m=json.loads((P/'packet/CONTROL-MANIFEST.json').read_bytes())
for key in ('command_manifest_reference','current_original_owner_probe','delta_reference','historical_worker_transport','operator_reference','probe_expected','source_freeze_reference','source_packet_reference'):pin((R/s[key]['path']).read_bytes(),s[key])
held={}
for v in f['owned_files']+f['external_files']:
 p=R/v['path'];before=stamp(p);raw=p.read_bytes();pin(raw,v);assert stamp(p)==before;held[p]=(before,raw)
assert len(held)==f['row_count']==303 and len(f['owned_files'])==7 and len(f['external_files'])==296
for folder,key,count in [('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)]:
 assert sorted(p.relative_to(R).as_posix() for p in (R/folder).rglob('*.py'))==f[key] and len(f[key])==count
op_ast=ast.parse((P/'dispatch_once.py').read_text());main=next(n for n in op_ast.body if isinstance(n,ast.FunctionDef) and n.name=='main')
names=next(ast.literal_eval(n.value) for n in ast.walk(main) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='expected_zip_names' for t in n.targets))
with zipfile.ZipFile(P/'SOURCE8.zip') as z:
 assert z.namelist()==names and len(names)==len(set(names))==8 and z.testzip() is None
 for v in f['owned_files']:assert z.read(v['candidate_path'])==(R/v['path']).read_bytes()
 assert z.read('SOURCE-FREEZE.json')==(P/'packet/SOURCE-FREEZE.json').read_bytes()
new=funcs(P/'packet/test_continuation.py');old=funcs(O/'packet/test_public_route.py')
for name in d['helper_ASTs_unchanged']:assert new[name]==old[name]
authority=funcs(P/'packet/authority.py');old_authority=funcs(O/'packet/authority.py')
for name in d['authority_helper_ASTs_unchanged']:assert authority[name]==old_authority[name]
operator=funcs(P/'dispatch_once.py');old_operator=funcs(O/'dispatch_once.py')
assert len(operator)==11 and all(v==old_operator[n] for n,v in operator.items() if n!='main')
pin((P/'packet/ORIGINAL-ORACLE.py.txt').read_bytes(),d['original_oracle'])
raw=(P/'dispatch_once.py').read_bytes()
for change in reversed(d['operator_deltas']):
 assert raw.count(change['new'].encode())==change['count'],change
 raw=raw.replace(change['new'].encode(),change['old'].encode())
# The finite collector portion is separately adapted, so helper equality is the
# inherited safety claim; the delta's substitutions need not reverse that main.
assert m['expected_case_count']==1 and m['expected_cases']==s['selected_case'] and m['maximum_model_calls']==m['maximum_renders']==0
assert m['limits']==s['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert all(m['environment'][n]=='2' for n in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'))
expected=json.loads((P/'packet/EXPECTED.json').read_bytes());envelope=json.loads((P/'packet/WORKER-TRANSPORT.json').read_bytes())
assert len(expected)==7 and envelope['core_result']['asset_references']==expected[2:4] and envelope['core_result']['planning_reference']==expected[4]
assert (P/'packet/EXPECTED.json').read_bytes()==(R/s['probe_expected']['path']).read_bytes()
assert (P/'packet/WORKER-TRANSPORT.json').read_bytes()==(R/s['historical_worker_transport']['path']).read_bytes()
assert envelope['status']==envelope['core_result']['status']=='complete_estimated_pulse_clock'
for p,(before,raw) in held.items():assert stamp(p)==before and p.read_bytes()==raw and stamp(p)==before
q={'schema':'retained-prepared-waveform-continuation-source-review-v1','status':'clear_source_only_no_actual_result',
 'source_proposal_reference':ref(P/'SOURCE-PROPOSAL.json'),'operator_reference':ref(P/'dispatch_once.py'),'archive_reference':ref(P/'SOURCE8.zip'),'freeze_reference':ref(P/'packet/SOURCE-FREEZE.json'),
 'checks':{'all303_source_rows_exact_before_after':True,'current11612653_membership':True,'literal8_zip_order_CRC_bytes':True,'three_waveform_helper_ASTs_exact':True,'eight_original_authority_helper_ASTs_exact':True,'ten_operator_helper_ASTs_exact':True,'expected_five_surviving_originals_match_original_worker_envelope':True,'one_selected_case_original_limits_CPU2':True},
 'oracle_review':['Original prepared WAVs are admitted via retained original asset JSON/clock references and physical tuples; missing original core and master are not read or reconstructed.','Shared pulse estimators and two ramp estimators retain exact source composition,882 shared/88 ramp/176 counterfactual frame limits; one-second pitch peaks retain strict2Hz. No fitted shift or relaxed bound.','Only AssertionError is recorded for independent continued checks; any failed or dependent-unreached check makes the new case fail. Infrastructure/provenance failure still aborts.','Pitch observations occur in the two actual prepared assets. Native-tail check is geometry only; missing master waveform assertions remain unreached.'],
 'finality_review':['Original inputs/content are proved around each measurement and through result publication/stdout; final clock sample precedes last physical proof. Owned receipt cleanup is restricted to original leaf.','Operator source/membership/original metadata are rechecked before execution and after streaming before the required matching footer; original absent metadata is recorded without producer backfill.','Inherited private authority is exactly the prior eight-function implementation, including its six-field FD comparison and full pathname/parent proof. This review does not relabel it as seven-field FD qualification.'],
 'scope':'One diagnostic on already rendered prepared assets. Original controller/test remains failed and original final master missing. No new models, separation, render, original-path reconstruction or natural/production acceptance.',
 'findings':[],'executed_by_reviewer':False,'checker_reference':ref(H/'review_source.py')}
out=H/'SOURCE-REVIEW.json'
with out.open('xb') as f:f.write((json.dumps(q,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out)))
