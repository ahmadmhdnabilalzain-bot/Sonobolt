"""Source-only bounded continuation of retained original prepared waveforms."""
import ast, hashlib, json, uuid, zipfile
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI');OWN=Path(__file__).resolve().parent
OLD=ROOT/'.runtime/natural-variable-clock-successor-preparation/model-association-successor'
PACKET=OWN/'packet';PACKET.mkdir(exist_ok=False)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def functions(b):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}
def source_function(body,name):
 node=next(n for n in ast.parse(body).body if isinstance(n,ast.FunctionDef) and n.name==name)
 return ast.get_source_segment(body,node)+'\n\n\n'
original=(OLD/'packet/test_public_route.py').read_text()
names=('estimated_transient_position','measured_shared_pulses','measured_rate_transition')
test='"""Separate diagnostic on exact surviving prepared assets; no original case promotion."""\nfrom pathlib import Path\nfrom fractions import Fraction\nimport json\nimport time\nimport importlib.util\nSTARTED=time.monotonic()\nHERE=Path(__file__).resolve().parent\n_spec=importlib.util.spec_from_file_location("_prepared_waveform_authority",HERE/"authority.py")\na=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(a)\n\n\n'
test+=''.join(source_function(original,name) for name in names)+(OWN/'test_body.py.txt').read_text()
assert all(functions(test)[name]==functions(original)[name] for name in names)
oldauthority=(OLD/'packet/authority.py').read_text()
authority_names=('encoded','physical','reference','prove','verify','read','publish','remove_owned')
authority='"""Unchanged original private leaf proof/publication helpers only."""\nimport hashlib\nimport json\nimport os\nfrom pathlib import Path\nimport stat\nMAX_JSON=16*1024**2\n\n\n'+''.join(source_function(oldauthority,name) for name in authority_names)
assert functions(authority)=={name:functions(oldauthority)[name] for name in authority_names}
actual=ROOT/'.runtime/natural-variable-clock-association-stream-actual-06d4c78d717e4ff29f00aebe2418ba79/metadata'
relative='case/test_retained_two_originals_sh0/outputs/ui-job-9d8c1ec6406741619d6704111b025005/worker'
transport=actual/relative/'transport-result.json';envelope=json.loads(transport.read_bytes());core=envelope['core_result']
expected=ROOT/'.runtime/variable-completed-worker-current-admission/EXPECTED.json';rows=json.loads(expected.read_bytes())
assert len(rows)==7 and core['asset_references']==rows[2:4] and core['planning_reference']==rows[4]
folder=actual/relative/'local-tempo-ee0ad339af7a4c228815f0d885df6b46'
for i in (0,1):
 body=(folder/('asset-'+str(i)+'.json')).read_bytes();assert (len(body),sha(body))==(rows[i+2]['bytes'],rows[i+2]['sha256'])
 asset=json.loads(body);assert asset['original_publication_owner']==rows[i+5]
body=(folder/'clock.json').read_bytes();assert (len(body),sha(body))==(rows[4]['bytes'],rows[4]['sha256'])
oldplan=json.loads((OLD/'packet/CONTROL-MANIFEST.json').read_bytes());oldroot=oldplan['candidate_metadata_root'];oldattempt=oldplan['attempt']
attempt=uuid.uuid4().hex;newroot='/tmp/djai-prepared-waveform-continuation-'+attempt
newself='/tmp/dispatch_prepared_waveform_continuation_once_'+attempt+'.py'
newarchive='/tmp/prepared-waveform-continuation-source-'+attempt+'.zip'
plan=json.loads(json.dumps(oldplan).replace(oldroot,newroot).replace(oldattempt,attempt))
plan['schema']='prepared-waveform-continuation-one-command-v1';plan['status']='source_only_retained_prepared_asset_waveform_diagnostic'
plan['expected_cases']=[{'classname':'test_continuation','name':'test_original_prepared_assets_shared_phase_ramps_and_pitch'}]
child=plan['child_command'];idx=next(i for i,s in enumerate(child) if '/test_public_route.py::' in s)
child[idx]=newroot+'/test_continuation.py::test_original_prepared_assets_shared_phase_ramps_and_pitch'
plan['command']=plan['command'][:6]+child
for key in list(plan['environment']):
 if key.startswith('DJAI_'):del plan['environment'][key]
plan['oracle_scope']='Three unchanged waveform helper bodies and unchanged tolerance values on exact original prepared WAVs. Original controller positive remains failed, final master missing and not recreated.'
plan['maximum_model_calls']=plan['maximum_renders']=0
files={'test_continuation.py':test.encode(),'authority.py':authority.encode(),'EXPECTED.json':expected.read_bytes(),
       'WORKER-TRANSPORT.json':transport.read_bytes(),'ORIGINAL-ORACLE.py.txt':original.encode(),
       'CONTROL-MANIFEST.json':enc(plan),'pytest.ini':(OLD/'packet/pytest.ini').read_bytes()}
for name,body in files.items():
 if name.endswith('.py'):ast.parse(body)
 put(PACKET/name,body)
basefreeze=json.loads((ROOT/'.runtime/natural-native-canonical-map-preparation/payload/SOURCE-FREEZE.json').read_bytes())
external=basefreeze['external_files'];assert len(external)==296
owned=[{'path':(PACKET/name).relative_to(ROOT).as_posix(),'candidate_path':name,'bytes':len(body),'sha256':sha(body)} for name,body in sorted(files.items())]
freeze={'schema':'current-variable-clock-private-source-freeze-v1','candidate_root':newroot,'owned_files':owned,
        'external_files':external,'row_count':303,'production_members':basefreeze['production_members'],
        'permanent_test_members':basefreeze['permanent_test_members'],'script_members':basefreeze['script_members'],
        'scope':plan['oracle_scope']}
put(PACKET/'SOURCE-FREEZE.json',enc(freeze))
zipnames=sorted(files)+['SOURCE-FREEZE.json']
with zipfile.ZipFile(OWN/'SOURCE8.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for name in zipnames:z.writestr(name,(PACKET/name).read_bytes())
oldop=(OLD/'dispatch_once.py').read_text();op=oldop;delta=[]
def change(before,after,count=None):
 global op
 n=op.count(before);assert n and (count is None or n==count),(before,n)
 op=op.replace(before,after);delta.append({'old':before,'new':after,'count':n})
change(oldroot,newroot,4)
change('/tmp/dispatch_natural_variable_clock_association_once_'+oldattempt+'.py',newself,1)
change('/tmp/natural-variable-clock-association-source-'+oldattempt+'.zip',newarchive,1)
change('variable-clock-'+oldattempt,'variable-clock-'+attempt,2)
for label,oldrel,newrel in [('FREEZE','packet/SOURCE-FREEZE.json','packet/SOURCE-FREEZE.json'),('MANIFEST','packet/CONTROL-MANIFEST.json','packet/CONTROL-MANIFEST.json'),('ARCHIVE','SOURCE25.zip','SOURCE8.zip')]:
 a=ref(OLD/oldrel);b=ref(OWN/newrel)
 change(label+'_BYTES='+str(a['bytes']),label+'_BYTES='+str(b['bytes']),1)
 change(label+"_SHA='"+a['sha256']+"'",label+"_SHA='"+b['sha256']+"'",1)
change("freeze['row_count']==474 and len(freeze['owned_files'])==24 and len(freeze['external_files'])==450", "freeze['row_count']==303 and len(freeze['owned_files'])==7 and len(freeze['external_files'])==296",1)
change('len(rows)==25 and len({row[\'path\'] for row in rows})==25','len(rows)==8 and len({row[\'path\'] for row in rows})==8',1)
assignment=next(n for n in ast.walk(ast.parse(op)) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='expected_zip_names' for t in n.targets))
change(ast.get_source_segment(op,assignment),'expected_zip_names='+repr(zipnames),1)
change('len(expected_zip_names)==25','len(expected_zip_names)==8',1);change('len(z.infolist())==25','len(z.infolist())==8',1)
change("plan['schema']=='current-variable-clock-original-case-command-v1'","plan['schema']=='prepared-waveform-continuation-one-command-v1'",1)
change("assert plan['expected_cases']=="+repr(oldplan['expected_cases']),"assert plan['expected_cases']=="+repr(plan['expected_cases']),1)
oldchild=json.loads(json.dumps(oldplan['child_command']).replace(oldroot,newroot).replace(oldattempt,attempt))
change('assert child=='+repr(oldchild),'assert child=='+repr(child),1)
change("'rows':474","'rows':303",2)
change("'exact_guard_script_references':2","'exact_guard_script_references':1",2)
assert {k:v for k,v in functions(op).items() if k!='main'}=={k:v for k,v in functions(oldop).items() if k!='main'}
reverse=op
for item in reversed(delta):
 assert reverse.count(item['new'])==item['count'],item
 reverse=reverse.replace(item['new'],item['old'])
assert reverse==oldop
ast.parse(op);put(OWN/'dispatch_once.py',op.encode())
with zipfile.ZipFile(OWN/'SOURCE8.zip') as z:
 assert z.namelist()==zipnames and len(zipnames)==len(set(zipnames))==8 and z.testzip() is None
 assert all(z.read(name)==(PACKET/name).read_bytes() for name in zipnames)
for row in owned+external:
 p=PACKET/row['candidate_path'] if 'candidate_path' in row else ROOT/row['path']
 b=p.read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256'])
put(OWN/'SOURCE-DELTA.json',enc({'original_oracle':ref(OLD/'packet/test_public_route.py'),'helper_ASTs_unchanged':list(names),
    'authority_helper_ASTs_unchanged':list(authority_names),'operator_helper_ASTs_unchanged':10,'operator_deltas':delta,
    'continuation_differences':'No controller or input regeneration. Catch each original waveform AssertionError to retain truthful outcomes and continue remaining independent probes; overall test fails if any failure/unreached. Same 882/88 frame and2Hz bounds, no fitted offsets.'}))
opref=ref(OWN/'dispatch_once.py')
proposal={'schema':'retained-prepared-waveform-continuation-source-v1','status':'source_only_needs_peer_and_root_dispatch',
 'attempt':attempt,'candidate_root':newroot,'source_rows':303,'owned':7,'external':296,'zip_members':8,
 'source_packet_reference':ref(OWN/'SOURCE8.zip'),'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),
 'command_manifest_reference':ref(PACKET/'CONTROL-MANIFEST.json'),'operator_reference':opref,'delta_reference':ref(OWN/'SOURCE-DELTA.json'),
 'historical_worker_transport':ref(transport),'current_original_owner_probe':ref(ROOT/'.runtime/variable-completed-worker-current-admission/SSH.stdout.txt'),
 'probe_expected':ref(expected),'surviving_originals':{'asset_JSONs':2,'clock_JSON':1,'prepared_WAVs':2},
 'missing_not_reconstructed':['original core result.json','original final mix.wav'],
 'selected_case':plan['expected_cases'],'limits':plan['limits'],'CPU_threads':2,'maximum_model_calls':0,'maximum_renders':0,
 'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-B',newself,'--no-jobs-asserted','--archive',newarchive,'--operator-bytes',str(opref['bytes']),'--operator-sha256',opref['sha256']],
 'transport':{'operator_remote':newself,'archive_remote':newarchive,'cwd':'/workspaces/djai-engine','frame':'NATURAL_VARIABLE_CLOCK_METADATA_BEGIN/END bytes sha256'},
 'scope':plan['oracle_scope'],'original_case_or_controller_qualification_claimed':False,
 'static_preflight':'All303 body pins and8 literal ZIP order/CRC/bodies; original3 waveform/8 authority/10 operator helper ASTs exact. Local stdlib only; no candidate imports/audio/tests.'}
put(OWN/'SOURCE-PROPOSAL.json',enc(proposal))
print(json.dumps({name:ref(OWN/name) for name in ('SOURCE-PROPOSAL.json','SOURCE8.zip','dispatch_once.py')}))
