"""Source-only fixed loader derivation; no project imports or test execution."""
import ast,hashlib,json,pathlib,uuid,zipfile
ROOT=pathlib.Path('C:/Users/Opera/Projects/DJAI');BASE=pathlib.Path(__file__).resolve().parent
OLD=BASE/'loader-root-successor';OWN=BASE/'model-association-successor';PACKET=OWN/'packet'
OWN.mkdir(exist_ok=False);PACKET.mkdir()
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def funcs(s):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(s).body if isinstance(n,ast.FunctionDef)}
freeze=json.loads((OLD/'packet/SOURCE-FREEZE.json').read_bytes());plan=json.loads((OLD/'packet/CONTROL-MANIFEST.json').read_bytes())
files={r['candidate_path']:(OLD/'packet'/r['candidate_path']).read_bytes() for r in freeze['owned_files']}
for row in freeze['owned_files']:assert (len(files[row['candidate_path']]),sha(files[row['candidate_path']]))==(row['bytes'],row['sha256'])
for row in freeze['external_files']:
 b=(ROOT/row['path']).read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256'])
old_attempt=plan['attempt'];attempt=uuid.uuid4().hex;oldroot=plan['candidate_metadata_root']
newroot='/tmp/djai-natural-variable-clock-association-'+attempt
newself='/tmp/dispatch_natural_variable_clock_association_once_'+attempt+'.py'
newarchive='/tmp/natural-variable-clock-association-source-'+attempt+'.zip'
before=(BASE/'packet/clock/coherent_grid.py').read_bytes();after=files['clock/coherent_grid.py']
loader_old=b"    root = next((p for p in Path(__file__).resolve().parents\n                 if (p / 'src/djai/__init__.py').is_file()), None)\n    if root is None:"
loader_new=b"    from ..authority import ROOT\n    root = ROOT\n    if not (root / 'src/djai/__init__.py').is_file():"
assert after.count(loader_new)==1 and after.replace(loader_new,loader_old)==before
assert (len(before),sha(before))==(20002,'7372cc30026f20df157b879e682aed94cd68980ab221f67af69b90bfb5cd28fc')
assert (len(after),sha(after))==(19956,'1d5fb40c697d226c98dd2b18ea4c7e6cbc7f6433a968d176405e634674e54199')
qpath=ROOT/'.runtime/coherent-grid-model-publications/pair-a174072f74e34d1caa56f5814e9482d3/QUALIFIED.json'
q=json.loads(qpath.read_bytes());assert q['model_module_sha256']==sha(before)
helper='''def _qualified_model_module():
    """Admit only the frozen root-lookup derivation of the qualified producer.

    Whole original bytes are reconstructed and hashed. No model algorithm,
    solver, prediction, or historical qualification record is rewritten.
    """
    path = a.HERE / 'clock/coherent_grid.py'
    proof = a.reference(path)
    if (proof['bytes'] != 19956 or proof['sha256'] !=
            '1d5fb40c697d226c98dd2b18ea4c7e6cbc7f6433a968d176405e634674e54199'):
        raise ValueError('Unreviewed model-loader source derivation.')
    with path.open('rb') as stream:
        first = os.fstat(stream.fileno())
        if (first.st_dev, first.st_ino, first.st_mode, first.st_nlink,
                first.st_size, first.st_mtime_ns, first.st_ctime_ns) != proof['physical'][:7]:
            raise ValueError('Model-loader derivation descriptor changed.')
        raw = stream.read(19957)
        last = os.fstat(stream.fileno())
        if (last.st_dev, last.st_ino, last.st_mode, last.st_nlink,
                last.st_size, last.st_mtime_ns, last.st_ctime_ns) != proof['physical'][:7]:
            raise ValueError('Model-loader derivation changed while reading.')
    a.prove(proof)
    if len(raw) != 19956 or hashlib.sha256(raw).hexdigest() != proof['sha256']:
        raise ValueError('Model-loader derivation bytes changed.')
    old = LOADER_OLD
    new = LOADER_NEW
    if raw.count(new) != 1:
        raise ValueError('Exact reviewed root-lookup hunk is absent.')
    original = raw.replace(new, old)
    original_sha = hashlib.sha256(original).hexdigest()
    if (len(original) != 20002 or original_sha !=
            '7372cc30026f20df157b879e682aed94cd68980ab221f67af69b90bfb5cd28fc'):
        raise ValueError('Historical qualified producer body differs.')
    return original_sha, proof


'''.replace('LOADER_OLD',repr(loader_old)).replace('LOADER_NEW',repr(loader_new))
oldgrid=files['grid_admission.py'].decode();s=oldgrid.replace('import os\n','import os\nimport hashlib\n')
assert s!=oldgrid
s=s.replace('def admit_models():',helper+'def admit_models():')
s=s.replace("    qualification, qualified = a.read(config['qualification_reference'])\n","    qualification, qualified = a.read(config['qualification_reference'])\n    qualified_module_sha, module_proof = _qualified_model_module()\n    held.append(module_proof)\n")
oldcheck="qualification.get('model_module_sha256') != a.reference(\n                a.HERE / 'clock/coherent_grid.py')['sha256']"
assert s.count(oldcheck)==1;s=s.replace(oldcheck,"qualification.get('model_module_sha256') != qualified_module_sha")
files['grid_admission.py']=s.encode();files['authority.py']=files['authority.py'].replace(oldroot.encode(),newroot.encode())
manifest=json.loads(json.dumps(plan).replace(oldroot,newroot).replace(old_attempt,attempt));manifest['status']='source_only_exact_loader_derivation_fresh_actual_required'
files['CONTROL-MANIFEST.json']=enc(manifest)
origin=json.loads(files['SOURCE-ORIGIN.json']);prefix=PACKET.relative_to(ROOT).as_posix()+'/'
newrows={}
for key,row in origin['files'].items():
 if 'candidate_path' in row:
  name=row['candidate_path'];b=files[name];row={**row,'path':prefix+name,'bytes':len(b),'sha256':sha(b)};key=row['path']
 newrows[key]=row
origin['files']=newrows;origin['scope']='Same current116/126 and private algorithms; exact whole-byte loader-only derivation to immutable qualified producer; fresh fixed TMP epoch.'
files['SOURCE-ORIGIN.json']=enc(origin)
for name,b in files.items():
 if name.endswith('.py'):ast.parse(b)
 put(PACKET/name,b)
owned=[{'path':prefix+n,'candidate_path':n,'bytes':len(b),'sha256':sha(b)} for n,b in sorted(files.items())]
assert len(owned)==24
freeze={**freeze,'owned_files':owned,'scope':'Original474 closure; explicit exact qualified-producer derivation for the reviewed canonical-root loader only; old model Q unchanged.','previous_source_freeze_reference':ref(OLD/'packet/SOURCE-FREEZE.json')}
put(PACKET/'SOURCE-FREEZE.json',enc(freeze))
with zipfile.ZipFile(OWN/'SOURCE25.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for name,b in sorted(files.items()):z.writestr(name,b)
 z.writestr('SOURCE-FREEZE.json',(PACKET/'SOURCE-FREEZE.json').read_bytes())
oldop=(OLD/'dispatch_once.py').read_text();op=oldop;deltas=[]
def change(a,b,count=1):
 global op
 assert op.count(a)==count,(a,op.count(a));op=op.replace(a,b);deltas.append({'old':a,'new':b,'count':count})
change(oldroot,newroot);change('/tmp/dispatch_natural_variable_clock_loader_once_'+old_attempt+'.py',newself);change('/tmp/natural-variable-clock-loader-source-'+old_attempt+'.zip',newarchive)
change('variable-clock-'+old_attempt,'variable-clock-'+attempt)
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
