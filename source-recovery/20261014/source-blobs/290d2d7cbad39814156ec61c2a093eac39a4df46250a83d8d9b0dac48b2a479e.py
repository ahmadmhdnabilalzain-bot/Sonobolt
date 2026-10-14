"""Source-only fresh original connected case plus exact seven transport controls."""
import ast, hashlib, json, uuid, zipfile
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI');BASE=Path(__file__).resolve().parent
OLD=BASE/'transport-schema-successor';OWN=BASE/'connected-schema-successor';PACKET=OWN/'packet'
OWN.mkdir(exist_ok=False);PACKET.mkdir()
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def funcs(b):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}
freeze=json.loads((OLD/'packet/SOURCE-FREEZE.json').read_bytes());oldplan=json.loads((OLD/'packet/CONTROL-MANIFEST.json').read_bytes())
files={r['candidate_path']:(OLD/'packet'/r['candidate_path']).read_bytes() for r in freeze['owned_files']}
for r in freeze['owned_files']:
 b=files[r['candidate_path']];assert (len(b),sha(b))==(r['bytes'],r['sha256'])
for r in freeze['external_files']:
 b=(ROOT/r['path']).read_bytes();assert (len(b),sha(b))==(r['bytes'],r['sha256'])
attempt=uuid.uuid4().hex;oldroot=oldplan['candidate_metadata_root'];oldattempt=oldplan['attempt']
newroot='/tmp/djai-variable-connected-schema-'+attempt
newself='/tmp/dispatch_variable_connected_schema_once_'+attempt+'.py';newarchive='/tmp/variable-connected-schema-source-'+attempt+'.zip'
assert files['authority.py'].count(oldroot.encode())==1
files['authority.py']=files['authority.py'].replace(oldroot.encode(),newroot.encode())
plan=json.loads(json.dumps(oldplan).replace(oldroot,newroot).replace(oldattempt,attempt))
plan['schema']='variable-connected-schema-eight-command-v1';plan['status']='source_only_original_full_case_plus_seven_transport_controls'
original_case={'classname':'test_public_route','name':'test_retained_two_originals_shared_tempo_return_and_exact_audio'}
plan['expected_cases']=[original_case]+plan['expected_cases'];plan['expected_case_count']=8
child=plan['child_command'];index=next(i for i,arg in enumerate(child) if '/test_automatic_transport.py::' in arg)
child.insert(index,newroot+'/test_public_route.py::'+original_case['name']);plan['command']=plan['command'][:6]+child
plan.pop('maximum_model_calls');plan.pop('maximum_renders')
plan['execution_scope']={'input_count':2,'original_input_duration_seconds':48,'original_final_mix_seconds':30,
 'maximum_final_renders':1,'native_prepared_assets':2,'automatic_analysis_calls':2,
 'expected_optional_branch_workers':14,'expected_learned_model_branches':12,'expected_pyin_workers':2,
 'existing_prepublished_grid_models_reused':2,'model_calls_not_relabelled_as_four':True,
 'branch_selection':'Unchanged seven branches per source; original shared deadline/resource budget applies.',
 'new_downloads_or_paid_services':False,'saved_asset_reuse_API_added':False}
plan['oracle_scope']='Exact original composed48s pair/full connected30s case with unchanged phase/ramp/pitch/master assertions plus seven exact transport regressions. No musical/natural acceptance.'
files['CONTROL-MANIFEST.json']=enc(plan)
origin=json.loads(files['SOURCE-ORIGIN.json']);prefix=PACKET.relative_to(ROOT).as_posix()+'/'
mapped={}
for key,r in origin['files'].items():
 if 'candidate_path' in r:
  name=r['candidate_path'];b=files[name];r={**r,'path':prefix+name,'bytes':len(b),'sha256':sha(b)};key=r['path']
 mapped[key]=r
origin['files']=mapped;origin['scope']='Same tested native authority adapter and unchanged original waveform route; fresh fixed root and combined eight-case selection only.'
files['SOURCE-ORIGIN.json']=enc(origin)
for name,b in files.items():
 if name.endswith('.py'):ast.parse(b)
 put(PACKET/name,b)
owned=[{'path':prefix+n,'candidate_path':n,'bytes':len(b),'sha256':sha(b)} for n,b in sorted(files.items())]
assert len(owned)==25
freeze={**freeze,'owned_files':owned,'scope':origin['scope'],'previous_source_freeze_reference':ref(OLD/'packet/SOURCE-FREEZE.json')}
put(PACKET/'SOURCE-FREEZE.json',enc(freeze))
zipnames=sorted(files)+['SOURCE-FREEZE.json']
with zipfile.ZipFile(OWN/'SOURCE26.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for name in zipnames:z.writestr(name,(PACKET/name).read_bytes())
oldop=(OLD/'dispatch_once.py').read_text();op=oldop;delta=[]
def change(before,after,count=None):
 global op
 n=op.count(before);assert n and (count is None or n==count),(before,n)
 op=op.replace(before,after);delta.append({'old':before,'new':after,'count':n})
change(oldroot,newroot)
change('/tmp/dispatch_variable_transport_schema_once_'+oldattempt+'.py',newself,1)
change('/tmp/variable-transport-schema-source-'+oldattempt+'.zip',newarchive,1)
change('variable-clock-'+oldattempt,'variable-clock-'+attempt,2)
for label,rel in [('FREEZE','packet/SOURCE-FREEZE.json'),('MANIFEST','packet/CONTROL-MANIFEST.json'),('ARCHIVE','SOURCE26.zip')]:
 before=ref(OLD/rel);after=ref(OWN/rel)
 change(label+'_BYTES='+str(before['bytes']),label+'_BYTES='+str(after['bytes']),1)
 change(label+"_SHA='"+before['sha256']+"'",label+"_SHA='"+after['sha256']+"'",1)
change("plan['schema']=='variable-native-transport-seven-command-v1' and plan['expected_case_count']==7", "plan['schema']=='variable-connected-schema-eight-command-v1' and plan['expected_case_count']==8",1)
change("assert plan['expected_cases']=="+repr(oldplan['expected_cases']),"assert plan['expected_cases']=="+repr(plan['expected_cases']),1)
oldchild=json.loads(json.dumps(oldplan['child_command']).replace(oldroot,newroot).replace(oldattempt,attempt))
change('assert child=='+repr(oldchild),'assert child=='+repr(child),1)
assert {k:v for k,v in funcs(op).items() if k!='main'}=={k:v for k,v in funcs(oldop).items() if k!='main'}
reverse=op
for row in reversed(delta):
 assert reverse.count(row['new'])==row['count'],row
 reverse=reverse.replace(row['new'],row['old'])
assert reverse==oldop
ast.parse(op);put(OWN/'dispatch_once.py',op.encode())
with zipfile.ZipFile(OWN/'SOURCE26.zip') as z:
 assert z.namelist()==zipnames and len(zipnames)==len(set(zipnames))==26 and z.testzip() is None
 assert all(z.read(name)==(PACKET/name).read_bytes() for name in zipnames)
 assignment=next(n for n in ast.walk(ast.parse(op)) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='expected_zip_names' for t in n.targets))
 assert ast.literal_eval(assignment.value)==zipnames
for r in owned+freeze['external_files']:
 p=PACKET/r['candidate_path'] if 'candidate_path' in r else ROOT/r['path'];b=p.read_bytes();assert (len(b),sha(b))==(r['bytes'],r['sha256'])
for name,b in files.items():
 if name.endswith('.py'):
  if name=='authority.py':assert b.replace(newroot.encode(),oldroot.encode())==(OLD/'packet'/name).read_bytes()
  else:assert b==(OLD/'packet'/name).read_bytes()
put(OWN/'SOURCE-DELTA.json',enc({'predecessor':ref(OLD/'SOURCE26.zip'),'operator_deltas':delta,'ten_operator_helper_ASTs_exact':True,
 'all_private_algorithm_and_test_bodies_exact':True,'sole_Python_change':'authority fixed TMP root literal only',
 'selection':'Original full connected case added before the same seven schema controls; original resource caps unchanged.',
 'model_count_correction':plan['execution_scope']}))
opref=ref(OWN/'dispatch_once.py')
proposal={'schema':'variable-connected-schema-eight-source-v1','status':'source_only_peer_required_root_accepted_original_fourteen_branch_bound',
 'attempt':attempt,'candidate_root':newroot,'source_rows':475,'owned':25,'external':450,'zip_members':26,
 'source_packet_reference':ref(OWN/'SOURCE26.zip'),'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),
 'command_manifest_reference':ref(PACKET/'CONTROL-MANIFEST.json'),'operator_reference':opref,'delta_reference':ref(OWN/'SOURCE-DELTA.json'),
 'selected_cases':plan['expected_cases'],'limits':plan['limits'],'CPU_threads':2,'execution_scope':plan['execution_scope'],
 'actual_schema_seven_qualification':ref(ROOT/'.runtime/natural-variable-clock-transport-schema-actual-independent/QUALIFIED.json'),
 'actual_prepared_waveform_qualification':ref(ROOT/'.runtime/variable-prepared-waveform-continuation-actual-review/QUALIFIED.json'),
 'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-B',newself,'--no-jobs-asserted','--archive',newarchive,'--operator-bytes',str(opref['bytes']),'--operator-sha256',opref['sha256']],
 'transport':{'operator_remote':newself,'archive_remote':newarchive,'cwd':'/workspaces/djai-engine','frame':'NATURAL_VARIABLE_CLOCK_METADATA_BEGIN/END bytes sha256'},
 'original_positive_test':ref(PACKET/'test_public_route.py'),'seven_schema_test':ref(PACKET/'test_automatic_transport.py'),
 'scope':plan['oracle_scope'],'existing_failures_preserved':True,'original_render_not_reconstructed':True,
 'static_preflight':'475 current pins/full26ZIP literal order/CRC/bodies; exact unchanged algorithms/test bodies and ten operator helper ASTs; no imports, tests, models, cloud or canonical edits.'}
put(OWN/'SOURCE-PROPOSAL.json',enc(proposal))
print(json.dumps({name:ref(OWN/name) for name in ('SOURCE-PROPOSAL.json','SOURCE26.zip','dispatch_once.py')}))
