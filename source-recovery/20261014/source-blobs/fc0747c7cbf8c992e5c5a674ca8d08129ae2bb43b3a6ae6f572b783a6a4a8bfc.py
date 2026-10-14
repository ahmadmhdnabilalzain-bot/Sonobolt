"""Package exact reviewed saved-entry sources and historical JSON transport."""
import ast,hashlib,json,pathlib,uuid,zipfile
ROOT=pathlib.Path('C:/Users/Opera/Projects/DJAI');OWN=pathlib.Path(__file__).resolve().parent
AUTHOR=ROOT/'.runtime/customer-readiness-next-step/natural-prepared-entry-diagnostic-successor'
OLD=ROOT/'.runtime/natural-entry-provider-preparation/stream-preparation'
PACKET=OWN/'payload'
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
author=json.loads((AUTHOR/'SOURCE-PROPOSAL.json').read_bytes());af=json.loads((AUTHOR/'SOURCE-FREEZE.json').read_bytes())
for row in af['owned_files']+af['external_files']:
 b=(ROOT/row['path']).read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256'])
paths={
 'prepare_saved_entries.py':AUTHOR/'prepare_saved_entries.py',
 'conditional_adapter.py':AUTHOR/'conditional_adapter.py',
 'test_saved_entries.py':AUTHOR/'test_saved_entries.py',
 'residual_voice.py':ROOT/'.runtime/natural-residual-voice-measurement-preparation/residual_voice.py',
 'BRANCH-INPUTS.json':ROOT/'.runtime/natural-residual-voice-measurement-preparation/BRANCH-INPUTS.json',
 'SAVED-OBSERVATIONS.json':ROOT/'.runtime/natural-entry-stream-actual-72ab8e077f6d4928a26783a0658a1e49/metadata/observations/natural-entry-observations.json',
 'OBSERVATION-QUALIFIED.json':ROOT/'.runtime/natural-entry-actual-independent/QUALIFIED.json',
 'AUTHOR-SOURCE-FREEZE.json':AUTHOR/'SOURCE-FREEZE.json',
 'AUTHOR-SOURCE-PROPOSAL.json':AUTHOR/'SOURCE-PROPOSAL.json',
 'run_diagnostic.py':OWN/'run_diagnostic.py',
 'pytest.ini':OLD/'payload/pytest.ini',
}
files={name:path.read_bytes() for name,path in paths.items()}
assert (len(files['prepare_saved_entries.py']),sha(files['prepare_saved_entries.py']))==(15042,'e818e30d483433d4dade2bea476103f85d93a2d3a933e87042830c68a4fe2529')
assert (len(files['test_saved_entries.py']),sha(files['test_saved_entries.py']))==(6321,'e2f2e436d63b80ae848c6488c8a83a1e832735f4a34343d043f43afb72cf9eee')
attempt=uuid.uuid4().hex;remote='/tmp/djai-natural-saved-entry-'+attempt
plan=json.loads((OLD/'payload/COMMAND-MANIFEST.json').read_bytes())
plan=json.loads(json.dumps(plan).replace(plan['candidate_metadata_root'],remote).replace(plan['attempt'],attempt))
plan['schema']='natural-saved-entry-diagnostic-command-v1';plan['expected_software_count']=4
plan['expected_cases']=[{'classname':'test_saved_entries','name':n} for n in author['control_names']]
plan['maximum_model_calls']=plan['maximum_beat_calls']=plan['maximum_voice_calls']=0
plan['maximum_prepared_assets']=2;plan['renders']=0;plan['original_analysis_or_separation_calls']=0
plan['diagnostic_budget']='One600 runner clock before cold imports, four controls, all original input admission and two-entry preparation. Original90 render reserve; terminal full proof included. No new per-phase clock.'
plan['transported_inputs']={name:ref(paths[name]) for name in ('BRANCH-INPUTS.json','SAVED-OBSERVATIONS.json','OBSERVATION-QUALIFIED.json')}
plan['transported_metadata_scope']='New exclusive TMP copies of exact original content; fresh captured owners. Original historical paths/physical identities in documents remain attributed history, not recreated runtime authority.'
plan['natural_result_scope']='Conditional original canonical component assets and unchanged planner abstention; no meter, voice absence, native-boundary, phrase, wet-tail or customer completion authority.'
files['COMMAND-MANIFEST.json']=enc(plan)
for name,b in files.items():
 if name.endswith('.py'):ast.parse(b)
 put(PACKET/name,b)
external=[r for r in af['external_files'] if r['path'].startswith(('src/','tests/','scripts/'))]
assert len(external)==295
guard=ROOT/'.runtime/run_guarded_check_tmp.py';external.append(ref(guard));assert len(external)==296
owned=[{'path':name,'bytes':len(b),'sha256':sha(b)} for name,b in sorted(files.items())]
assert len(owned)==12
freeze={'schema':'natural-saved-entry-diagnostic-source-freeze-v1','candidate_root':remote,'row_count':308,
 'owned_files':owned,'external_files':external,'production_members':af['production_members'],
 'permanent_test_members':af['permanent_test_members'],'script_members':af['script_members'],
 'source_author_reference':ref(AUTHOR/'SOURCE-FREEZE.json'),'source_author_proposal_reference':ref(AUTHOR/'SOURCE-PROPOSAL.json'),
 'transported_originals':{name:ref(path) for name,path in paths.items()},
 'scope':'Fresh runtime308 closure (12owned +296canonical/guard), distinct from historical author308 closure. Historical metadata bodies transported unchanged; no old-native-owner continuity claim.'}
put(PACKET/'SOURCE-FREEZE.json',enc(freeze))
with zipfile.ZipFile(OWN/'SOURCE13.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for row in owned:z.writestr(row['path'],files[row['path']])
 z.writestr('SOURCE-FREEZE.json',(PACKET/'SOURCE-FREEZE.json').read_bytes())
with zipfile.ZipFile(OWN/'SOURCE13.zip') as z:
 assert z.namelist()==[r['path'] for r in owned]+['SOURCE-FREEZE.json'] and len(z.namelist())==len(set(z.namelist()))==13 and z.testzip() is None
 for name in z.namelist():assert z.read(name)==(PACKET/name).read_bytes()
proposal={'schema':'natural-saved-entry-root-dispatch-source-v1','status':'source_only_peer_required','attempt':attempt,'candidate_root':remote,
 'source_packet_reference':ref(OWN/'SOURCE13.zip'),'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),'command_manifest_reference':ref(PACKET/'COMMAND-MANIFEST.json'),'runner_reference':ref(PACKET/'run_diagnostic.py'),
 'original_author_proposal_reference':ref(AUTHOR/'SOURCE-PROPOSAL.json'),'original_author_freeze_reference':ref(AUTHOR/'SOURCE-FREEZE.json'),
 'unchanged_implementation_and_controls':{name:ref(PACKET/name) for name in ('prepare_saved_entries.py','conditional_adapter.py','residual_voice.py','test_saved_entries.py')},
 'original_runner_predecessor':ref(OLD/'payload/run_diagnostic.py'),'transported_inputs':plan['transported_inputs'],
 'source_rows':308,'owned_rows':12,'canonical_external_rows':296,'zip_members':13,'current_production':116,'permanent_tests':126,'scripts':53,
 'caps':plan['limits'],'CPU_threads':2,'expected_software_controls':4,'maximum_source_entries':2,'new_model_calls':0,'new_separation_calls':0,'renders':0,
 'branch_inputs_runtime_requirement':'Original media/cache/branch/journal/historical implementation paths remain unchanged and are admitted by the original ResidualVoiceSession. No incomplete report is rewritten as complete; no old owner is reconstructed.',
 'metadata_restoration':'Saved observations and Q are included as new exclusive TMP content-identical copies. No restoration of historical path ownership or original physical continuity is claimed.',
 'unchanged_selected_test_bytes':True,'natural_acceptance':False,'canonical_activation':False,'render_authorized':False,
 'static_checks':'AST parse; exact original body hashes; complete current code/test/script membership and all row hashes; exact13 ZIP row order/unique membership/CRC/bodies. No target imports/models/tests/cloud execution.'}
put(OWN/'SOURCE-PROPOSAL.json',enc(proposal))
for row in external:
 b=(ROOT/row['path']).read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256'])
for key,prefix,count in [('production_members','src/djai',116),('permanent_test_members','tests',126),('script_members','scripts',53)]:
 assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py'))==freeze[key] and len(freeze[key])==count
print(json.dumps({k:ref(OWN/k) for k in ('SOURCE-PROPOSAL.json','SOURCE13.zip')}));print(json.dumps({'freeze':ref(PACKET/'SOURCE-FREEZE.json'),'command':ref(PACKET/'COMMAND-MANIFEST.json'),'runner':ref(PACKET/'run_diagnostic.py')}))
