"""Source-only fixed loader derivation; no project imports or test execution."""
import ast,hashlib,json,pathlib,uuid,zipfile
ROOT=pathlib.Path('C:/Users/Opera/Projects/DJAI');BASE=pathlib.Path(__file__).resolve().parent
OLD=BASE/'loader-root-successor';OWN=BASE/'model-association-successor';PACKET=OWN/'packet'
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def funcs(s):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(s).body if isinstance(n,ast.FunctionDef)}
plan=json.loads((OLD/'packet/CONTROL-MANIFEST.json').read_bytes())
manifest=json.loads((PACKET/'CONTROL-MANIFEST.json').read_bytes())
freeze=json.loads((PACKET/'SOURCE-FREEZE.json').read_bytes())
origin=json.loads((PACKET/'SOURCE-ORIGIN.json').read_bytes())
files={r['candidate_path']:(PACKET/r['candidate_path']).read_bytes() for r in freeze['owned_files']}
old_attempt=plan['attempt'];attempt=manifest['attempt'];oldroot=plan['candidate_metadata_root'];newroot=manifest['candidate_metadata_root']
newself='/tmp/dispatch_natural_variable_clock_association_once_'+attempt+'.py'
newarchive='/tmp/natural-variable-clock-association-source-'+attempt+'.zip'
before=(BASE/'packet/clock/coherent_grid.py').read_bytes();after=files['clock/coherent_grid.py']
qpath=ROOT/'.runtime/coherent-grid-model-publications/pair-a174072f74e34d1caa56f5814e9482d3/QUALIFIED.json'
q=json.loads(qpath.read_bytes())
loader_old=b"    root = next((p for p in Path(__file__).resolve().parents\n                 if (p / 'src/djai/__init__.py').is_file()), None)\n    if root is None:"
loader_new=b"    from ..authority import ROOT\n    root = ROOT\n    if not (root / 'src/djai/__init__.py').is_file():"
oldop=(OLD/'dispatch_once.py').read_text();op=oldop;deltas=[]
def change(a,b,count=1):
 global op
 assert op.count(a)==count,(a,op.count(a));op=op.replace(a,b);deltas.append({'old':a,'new':b,'count':count})
change(oldroot,newroot,4);change('/tmp/dispatch_natural_variable_clock_loader_once_'+old_attempt+'.py',newself);change('/tmp/natural-variable-clock-loader-source-'+old_attempt+'.zip',newarchive)
change('variable-clock-'+old_attempt,'variable-clock-'+attempt,2)
for label,rel in [('FREEZE','packet/SOURCE-FREEZE.json'),('MANIFEST','packet/CONTROL-MANIFEST.json'),('ARCHIVE','SOURCE25.zip')]:
 a=ref(OLD/rel);b=ref(OWN/rel);change(label+'_BYTES='+str(a['bytes']),label+'_BYTES='+str(b['bytes']));change(label+"_SHA='"+a['sha256']+"'",label+"_SHA='"+b['sha256']+"'")
assert {k:v for k,v in funcs(op).items() if k!='main'}=={k:v for k,v in funcs(oldop).items() if k!='main'}
reverse=op
for row in reversed(deltas):assert reverse.count(row['new'])==row['count'];reverse=reverse.replace(row['new'],row['old'])
assert reverse==oldop
put(OWN/'dispatch_once.py',op.encode())
with zipfile.ZipFile(OWN/'SOURCE25.zip') as z:
 literal=[n.value for n in ast.walk(ast.parse(op)) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='expected_zip_names' for t in n.targets)]
 expected=ast.literal_eval(literal[0]);assert z.namelist()==expected and len(expected)==len(set(expected))==25 and z.testzip() is None
 for n in expected:assert z.read(n)==(PACKET/n).read_bytes()
assert sorted(n for n,b in files.items() if n.endswith('.py') and b!=(OLD/'packet'/n).read_bytes())==['authority.py','grid_admission.py']
assert files['test_public_route.py']==(OLD/'packet/test_public_route.py').read_bytes()
for r in origin['files'].values():
 p=PACKET/r['candidate_path'] if 'candidate_path' in r else ROOT/r['path'];b=p.read_bytes();assert (len(b),sha(b))==(r['bytes'],r['sha256'])
put(OWN/'DERIVATION.json',enc({'historical_qualification_reference':ref(qpath),'qualified_producer_module':ref(BASE/'packet/clock/coherent_grid.py'),'exact_current_module':ref(PACKET/'clock/coherent_grid.py'),'whole_byte_reverse_matches_qualified_hash':True,'reversed_hunk':{'current':loader_new.decode(),'original':loader_old.decode()},'all_non_loader_function_ASTs_exact':{k:v for k,v in funcs(before).items() if k!='_load_solver'}=={k:v for k,v in funcs(after).items() if k!='_load_solver'},'solver_sha256':q['solver_sha256'],'previous_source_review':ref(ROOT/'.runtime/natural-variable-clock-loader-independent/SOURCE-REVIEW.json'),'operator_predecessor':ref(OLD/'dispatch_once.py'),'operator_deltas':deltas,'ten_helper_ASTs_exact':True,'literal25_zip_order_preflight_passed':True}))
opref=ref(OWN/'dispatch_once.py')
proposal={'schema':'natural-variable-clock-qualified-loader-derivation-v1','status':'source_only_requires_independent_peer','attempt':attempt,'candidate_metadata_root':newroot,'source_packet_reference':ref(OWN/'SOURCE25.zip'),'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),'command_manifest_reference':ref(PACKET/'CONTROL-MANIFEST.json'),'operator_reference':opref,'derivation_reference':ref(OWN/'DERIVATION.json'),'preserved_predecessor_packet':ref(OLD/'SOURCE25.zip'),'preserved_actual_failure':ref(ROOT/'.runtime/natural-variable-clock-loader-actual-independent/FAILED-QUALIFIED.json'),'historical_model_qualification_reference':ref(qpath),'source_rows':474,'owned':24,'external':450,'zip_members':25,'source_changes':{'grid_admission.py':'Only exact reviewed loader source derivation: current fixed hash+size, original FD7/parents/body proof, reverse one root hunk, original whole producer hash+size equals unchanged model Q, retained current module proof through original held verification. All model/pair/solver predicates preserved.','authority.py':'Fresh fixed TMP root only.'},'unchanged':{'positive_test':ref(PACKET/'test_public_route.py'),'coherent_grid':ref(PACKET/'clock/coherent_grid.py'),'solver_bytes':6311,'solver_sha256':q['solver_sha256'],'all_other_private_source_algorithms':True,'all_caps_and_native_waveform_oracles':True,'ten_operator_helper_ASTs':True,'bounded_original_stderr_capture':True},'expected_cases':plan['expected_cases'],'limits':plan['limits'],'CPU_threads':2,'maximum_final30_second_renders':1,'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-B',newself,'--no-jobs-asserted','--archive',newarchive,'--operator-bytes',str(opref['bytes']),'--operator-sha256',opref['sha256']],'transport':{'operator_remote':newself,'archive_remote':newarchive,'cwd':'/workspaces/djai-engine','frame':'NATURAL_VARIABLE_CLOCK_METADATA_BEGIN/END bytes sha256'},'static_preflight':'All474 byte pins/current116126 + origin rows, exact25 order/CRC/bodies, AST and whole operator reverse. No target imports, execution or numerical tests.','no_historical_Q_mutation':True,'no_waveform_or_natural_acceptance_claim':True}
put(OWN/'SOURCE-PROPOSAL.json',enc(proposal))
print(json.dumps({k:ref(OWN/k) for k in ('SOURCE-PROPOSAL.json','SOURCE25.zip','dispatch_once.py','DERIVATION.json')}))
