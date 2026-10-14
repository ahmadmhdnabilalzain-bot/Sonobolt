"""Finite source-only two original PCM comparisons; no imports of target code."""
import ast,hashlib,json,pathlib,uuid,zipfile
ROOT=pathlib.Path('C:/Users/Opera/Projects/DJAI');OWN=pathlib.Path(__file__).resolve().parent;P=OWN/'payload'
OLD=ROOT/'.runtime/natural-saved-entry-dispatch-preparation'
ACT=ROOT/'.runtime/natural-saved-entry-stream-actual-c6a00a7979ea4a86afc032b0dbab7a70/metadata'
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
oldf=json.loads((OLD/'payload/SOURCE-FREEZE.json').read_bytes());oldplan=json.loads((OLD/'payload/COMMAND-MANIFEST.json').read_bytes())
branchpath=ROOT/'.runtime/natural-residual-voice-measurement-preparation/BRANCH-INPUTS.json';entrypath=ACT/'entries/prepared-natural-diagnostic.json'
branch=json.loads(branchpath.read_bytes());entries=json.loads(entrypath.read_bytes());collection=json.loads((ACT/'COLLECTION.json').read_bytes())
entryref=next(r['original_reference'] for r in collection['original_records'] if r['archive_member']=='entries/prepared-natural-diagnostic.json')
assert (len(entrypath.read_bytes()),sha(entrypath.read_bytes()))==(entryref['bytes'],entryref['sha256'])
assert entries['status']=='conditional_prepared_entries_and_planner_abstention' and len(entries['source_entries'])==2
attempt=uuid.uuid4().hex;remote='/tmp/djai-native-canonical-map-'+attempt
script=(OLD/'dispatch_once.py').read_text();helpers=script[script.index('def parents('):script.index('\ndef main():')]
authority='"""Exact ten reviewed stream authority helpers, used without invoking its operator."""\nimport hashlib,json,os,stat\nfrom pathlib import Path\n\n'+helpers
original_funcs={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(script).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert original_funcs=={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(authority).body if isinstance(n,ast.FunctionDef)}
protocol={'schema':'natural-native-canonical-pcm-protocol-v1','attempt':attempt,'candidate_root':remote,
 'branch_inputs_transport':ref(branchpath),'entry_result_transport':ref(entrypath),'original_saved_entry_reference':entryref,
 'original_saved_entry_collection_reference':ref(ACT/'COLLECTION.json'),
 'existing_fine_phase_basis':[ref(ROOT/'development/original-source-fine-phase-measurement-candidate/README.md'),ref(ROOT/'development/original-source-fine-phase-observation-design-candidate/DESIGN.md'),ref(ROOT/'.runtime/fine-phase-original-observation22-actual/QUALIFIED.json')],
 'prior_mapping_evidence':'No qualified mapping found for these two natural MP3 sources. Existing fine-phase22 Q is constructed WAV-only and explicitly precision-unqualified; not reused as mapping authority.',
 'measurement':'Complete unchanged native FFmpeg float32 stream compared sample-for-sample and SHA256 to retained canonical FLOAT WAV. No resampling/downmix/gain/offset correction or beat inputs.',
 'exact_result_scope':'Only complete bit equality and equal native/canonical44100 stereo frame counts admit scale1 and origin0 in this exact decoder PCM coordinate. MP3 container/packet timestamps and musical phase remain unqualified.',
 'nonexact_scope':'All mismatch counts/errors retained. At each predeclared boundary with full support, all2049 normalized channel-joint correlations for lags-1024..1024 over1024 reference frames are observations only. All exact maximum ties retained; no threshold, lag choice, offset application or mapping authority.',
 'new_audio_files':0,'model_calls':0,'separation_calls':0,'renders':0,'no_new_media_downloads':True,
 'tracks':[{'source_index':i,'source_reference':pair['source_reference'],'canonical_reference':pair['separation_canonical_reference'],'canonical_boundary_frames':entries['source_entries'][i]['prepared_entry']['geometry']['canonical_boundary_frames'],'native_timeline':entries['source_entries'][i]['prepared_entry']['original_native_timeline']} for i,pair in enumerate(branch['pair'])],
 'input_lifetime':'Exactly four original media files, two original separation JSONs and the already installed decoder executables; current owners captured before decode. New identical metadata copies do not restore past owners.',
 'whole_file_source_proof':'One full original content/FD/ancestor admission and final full original byte proof; per-block original field/ancestry continuity; unchanged operator full source before/post.',
 'caps':oldplan['limits'],'CPU_threads':2,'single_guard':True,'deadline_includes_cold_imports_proofs_decode_correlation_publication':True}
plan=json.loads(json.dumps(oldplan).replace(oldplan['candidate_metadata_root'],remote).replace(oldplan['attempt'],attempt))
plan['schema']='natural-native-canonical-map-command-v1';plan['expected_software_count']=0;plan['expected_cases']=[]
plan['maximum_prepared_assets']=0;plan['maximum_source_comparisons']=2
plan['child_argv']=['/workspaces/djai-engine/.venv/bin/python','-B',remote+'/run_measurement.py']
plan['guard_argv']=['/workspaces/djai-engine/.venv/bin/python','-B','/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py','--minimum-launch-mib','1536','--',*plan['child_argv']]
plan['diagnostic_budget']='Single600s original guard/510s analysis includes original proofs, two native decodes180s each, complete comparison and fixed optional correlation, final proof. No new per-phase clock.'
plan['transported_inputs']={k:protocol[v] for k,v in [('BRANCH-INPUTS.json','branch_inputs_transport'),('ENTRY-RESULT.json','entry_result_transport')]}
plan['natural_result_scope']='Technical decoded PCM coordinates only; beat/meter/musical phase, voice absence, natural eligibility and container time remain unqualified.'
files={'run_measurement.py':(OWN/'run_measurement.py').read_bytes(),'wave_authority.py':authority.encode(),'BRANCH-INPUTS.json':branchpath.read_bytes(),'ENTRY-RESULT.json':entrypath.read_bytes(),'PROTOCOL.json':enc(protocol),'COMMAND-MANIFEST.json':enc(plan)}
for name,b in files.items():
 if name.endswith('.py'):ast.parse(b)
 put(P/name,b)
external=oldf['external_files'];assert len(external)==296
for r in external:
 b=(ROOT/r['path']).read_bytes();assert (len(b),sha(b))==(r['bytes'],r['sha256'])
owned=[{'path':n,'bytes':len(b),'sha256':sha(b)} for n,b in sorted(files.items())]
freeze={'schema':'natural-native-canonical-map-source-freeze-v1','candidate_root':remote,'row_count':302,'owned_files':owned,'external_files':external,**{k:oldf[k] for k in ('production_members','permanent_test_members','script_members')},'scope':'Six owned source/input metadata leaves plus current296 source/test/script/guard rows. Media/model bodies excluded.'}
put(P/'SOURCE-FREEZE.json',enc(freeze))
with zipfile.ZipFile(OWN/'SOURCE7.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for row in owned:z.writestr(row['path'],files[row['path']])
 z.writestr('SOURCE-FREEZE.json',(P/'SOURCE-FREEZE.json').read_bytes())
with zipfile.ZipFile(OWN/'SOURCE7.zip') as z:
 assert z.namelist()==[r['path'] for r in owned]+['SOURCE-FREEZE.json'] and z.testzip() is None and len(set(z.namelist()))==7
 for n in z.namelist():assert z.read(n)==(P/n).read_bytes()
for key,prefix,count in [('production_members','src/djai',116),('permanent_test_members','tests',126),('script_members','scripts',53)]:
 assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py'))==freeze[key] and len(freeze[key])==count
proposal={'schema':'natural-native-canonical-map-source-proposal-v1','status':'source_only_peer_required','attempt':attempt,'candidate_root':remote,'source_packet_reference':ref(OWN/'SOURCE7.zip'),'source_freeze_reference':ref(P/'SOURCE-FREEZE.json'),'command_manifest_reference':ref(P/'COMMAND-MANIFEST.json'),'protocol_reference':ref(P/'PROTOCOL.json'),'runner_reference':ref(P/'run_measurement.py'),'authority_helpers_predecessor':ref(OLD/'dispatch_once.py'),'ten_authority_helpers_AST_exact':True,'source_rows':302,'owned':6,'external':296,'archive_members':7,'planned_source_comparisons':2,'models':0,'separation':0,'renders':0,'new_audio_files':0,'caps':plan['limits'],'CPU_threads':2,'scope':protocol['exact_result_scope'],'nonexact_scope':protocol['nonexact_scope'],'source_only_no_numeric_cloud_target_imports':True,'basis':protocol['existing_fine_phase_basis']}
put(OWN/'SOURCE-PROPOSAL.json',enc(proposal))
print(json.dumps({k:ref(OWN/k) for k in ('SOURCE-PROPOSAL.json','SOURCE7.zip')}))
