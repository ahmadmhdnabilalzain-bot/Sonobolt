"""Source-only union of two independently qualified private TEST candidates."""
import ast, hashlib, json, pathlib, uuid, zipfile
ROOT=pathlib.Path('C:/Users/Opera/Projects/DJAI')
OWN=pathlib.Path(__file__).resolve().parent
CONNECTED=ROOT/'.runtime/prepared-public-controller-integration-preparation/green'
RANGE=ROOT/'.runtime/prepared-whole-bar-range-preparation/green'
PACKET=OWN/'packet'
def digest(b):return hashlib.sha256(b).hexdigest()
def encoded(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':digest(b)}
def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
def methods(b):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
assert not PACKET.exists()
old=json.loads((CONNECTED/'SOURCE-FREEZE.json').read_bytes())
rangefreeze=json.loads((RANGE/'SOURCE-FREEZE.json').read_bytes())
for row in old['candidate_files']:
    b=(CONNECTED/row['path']).read_bytes();assert (len(b),digest(b))==(row['bytes'],row['sha256'])
for row in old['canonical_external_files']:
    b=(ROOT/row['path']).read_bytes();assert (len(b),digest(b))==(row['bytes'],row['sha256'])
attempt=uuid.uuid4().hex
remote='/tmp/djai-connected-range-'+attempt
changes={};files={}
for row in old['candidate_files']:
    if row['path'] in ('COMMAND-MANIFEST.json','pytest.ini'):continue
    files[row['path']]=(CONNECTED/row['path']).read_bytes()
clock='src/djai/prepared_set/set_clock.py'
files[clock]=(RANGE/'proposed'/clock).read_bytes()
assert (len(files[clock]),digest(files[clock]))==(16974,'9f9096a49cf8e6788dae27cef0034de3066822a64e3f3561cb2b4b14ce3fef95')
changes[clock]={'source':ref(RANGE/'proposed'/clock),'scope':'Exact independently qualified five/six/seven whole-bar GREEN body; prepared asset still eight bars.'}
private='src/djai/private_prepared_control.py'
b=files[private];t=b.decode();first=t.index('ALLOWED_ROOTS=');last=t.index('\nRATE=',first)
oldliteral=t[first:last];newliteral='ALLOWED_ROOTS=(Path('+repr(remote)+'),)'
t=t[:first]+newliteral+t[last:]
t=t.replace('two fixed private roots only','one fixed private root only').replace('the two fixed private roots.','the fixed private root.')
assert t.replace(newliteral,oldliteral).replace('one fixed private root only','two fixed private roots only').replace('the fixed private root.','the two fixed private roots.').encode()==b
files[private]=t.encode();changes[private]={'source':ref(CONNECTED/private),'scope':'Only singleton literal fixed TEST root and associated human wording; receipt bodies and ordinary completion unchanged.'}
assert set(methods(b))==set(methods(t))
assert all(v==methods(t)[k] for k,v in methods(b).items() if k!='capture')
support=(RANGE/'tests/test_prepared_public_route.py').read_bytes();s=support.decode()
node=next(n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name=='subjects')
lines=s.splitlines(keepends=True);before=''.join(lines[node.lineno-1:node.end_lineno])
after='''def subjects(epoch):
    # All eight controls use this one private implementation tree.
    job=importlib.import_module('djai.mix_job')
    prepared=importlib.import_module('djai.prepared_set')
    assert Path(job.__file__).resolve()==CANDIDATE/'src/djai/mix_job.py'
    assert Path(prepared.__file__).resolve()==CANDIDATE/'src/djai/prepared_set/__init__.py'
    spec=importlib.util.spec_from_file_location('_prepared_public_composition',HERE/'controlled_sources.py')
    fixture=importlib.util.module_from_spec(spec);sys.modules[spec.name]=fixture;spec.loader.exec_module(fixture)
    try:yield job,prepared,fixture
    finally:sys.modules.pop(spec.name,None)
'''
assert s.count(before)==1;s=s.replace(before,after)
assert all(v==methods(s)[k] for k,v in methods(support).items() if k!='subjects')
assert s.replace(after,before).encode()==support
files['tests/test_prepared_public_route.py']=s.encode()
files['tests/test_whole_bar_range.py']=(RANGE/'tests/test_whole_bar_range.py').read_bytes()
assert files['tests/controlled_sources.py']==(RANGE/'tests/controlled_sources.py').read_bytes()
changes['tests/test_prepared_public_route.py']={'source':ref(RANGE/'tests/test_prepared_public_route.py'),'scope':'Only subjects fixture imports the same private djai tree; all existing oracle and epoch functions unchanged.'}
preserved={}
for name,size,sha in [('test_connected_prepared_controller.py',8043,'9479fd0e104161a25aaebeed2d39a1b962d63637b178fe6ce8a1be8cdf459b76'),('test_private_test_status_contract.py',1609,'5e009c73de4ba07db5e8e2257b00d93917a9c7d0524f4eeca5eddef765de481d'),('test_whole_bar_range.py',7910,'b0ba24427b3d8c539868b046b6dfdc6b6c7ecba81f300377c229afc22d8422ed')]:
    body=files['tests/'+name];assert (len(body),digest(body))==(size,sha)
    preserved[name]={'bytes':size,'sha256':sha}
files['pytest.ini']=(CONNECTED/'pytest.ini').read_bytes()
manifest=json.loads((CONNECTED/'COMMAND-MANIFEST.json').read_bytes())
manifest=json.loads(json.dumps(manifest).replace(old['candidate_root'],remote))
manifest['schema']='prepared-connected-range-eight-command-v1'
manifest['status']='source_only_actual_integrated_eight_controls_required'
manifest['expected_count']=8
manifest['expected_cases'] += [{'classname':'tests.test_whole_bar_range','name':'test_full_eight_bar_entry_supports_each_interior_whole_bar_blend['+x+']'} for x in ('five-bars','six-bars','seven-bars')]
for key in ('maximum_renders_RED_and_GREEN_combined','maximum_renders_this_color','RED_qualification_reference'):manifest.pop(key,None)
manifest['maximum_final_renders']=4
manifest['scope']='One connected eight-bar render and original four receipt refusals, then three original five/six/seven-bar renders using exactly the same private djai implementation. TEST qualification only.'
manifest['attempt']=attempt
for key in ('child_argv','guard_argv'):
    argv=manifest[key];at=argv.index('--import-mode=importlib');argv.insert(at,remote+'/tests/test_whole_bar_range.py')
manifest['historical_qualified_sources']=[ref(ROOT/'.runtime/connected-prepared-green-actual-independent/QUALIFIED.json'),ref(ROOT/'.runtime/prepared-whole-bars-green-actual-independent/QUALIFIED.json')]
files['COMMAND-MANIFEST.json']=encoded(manifest)
for path,b in files.items():
    if path.endswith('.py'):ast.parse(b)
    put(PACKET/path,b)
candidate=[{'path':p,'bytes':len(b),'sha256':digest(b)} for p,b in sorted(files.items())]
assert len(candidate)==137
production=sorted(p for p in files if p.startswith('src/djai/') and p.endswith('.py'))
assert production==old['candidate_production_members'] and len(production)==129
prefix=OWN.relative_to(ROOT).as_posix()+'/packet/'
owned=[{**r,'path':prefix+r['path'],'candidate_path':r['path']} for r in candidate]
freeze={'schema':'prepared-connected-range-eight-source-freeze-v1','candidate_root':remote,'candidate_files':candidate,'candidate_production_members':production,
    'canonical_external_files':old['canonical_external_files'],'canonical_production_members':old['canonical_production_members'],
    'canonical_permanent_test_members':old['canonical_permanent_test_members'],'canonical_script_members':old['canonical_script_members'],
    'owned_files':owned,'external_files':old['canonical_external_files'],'production_members':old['canonical_production_members'],'permanent_test_members':old['canonical_permanent_test_members'],
    'row_count':451,'scope':'Two existing source-check fixture schemas describe the SAME137 owned and314 external rows; no duplicate authority or second implementation tree.',
    'predecessor_qualified_sources':manifest['historical_qualified_sources']}
assert len(owned)+len(freeze['external_files'])==451 and len({r['path'] for r in owned+freeze['external_files']})==451
put(PACKET/'SOURCE-FREEZE.json',encoded(freeze))
archive=OWN/'SOURCE138.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p,b in sorted(files.items()):z.writestr(p,b)
    z.writestr('SOURCE-FREEZE.json',(PACKET/'SOURCE-FREEZE.json').read_bytes())
with zipfile.ZipFile(archive) as z:
    assert len(z.namelist())==138 and len(set(z.namelist()))==138 and z.testzip() is None
    for n in z.namelist():assert z.read(n)==(PACKET/n).read_bytes()
proposal={'schema':'prepared-connected-range-eight-source-union-v1','status':'inactive_source_peer_and_actual_integrated_run_required','candidate_root':remote,'attempt':attempt,
    'candidate_production_members':129,'owned_rows':137,'canonical_external_rows':314,'source_rows':451,'zip_members':138,
    'prepared_source_union':'Connected129 tree including prepared16, worker and private scope helper; replace only set_clock with exact qualified range GREEN. Retain connected prepared_set observer and receipt boundaries.',
    'changes':changes,'unchanged_selected_test_bytes':preserved,'support_oracles_all_AST_unchanged':True,
    'limits':manifest['limits'],'CPU_threads':2,'expected_controls':8,'maximum_final75_second_renders':4,
    'canonical_activation':False,'natural_acceptance':False,'numerical_cloud_target_imports_by_author':False,
    'source_packet_reference':ref(archive),'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),'command_manifest_reference':ref(PACKET/'COMMAND-MANIFEST.json'),
    'original_connected_freeze_reference':ref(CONNECTED/'SOURCE-FREEZE.json'),'original_range_freeze_reference':ref(RANGE/'SOURCE-FREEZE.json'),
    'historical_actual_qualifications':manifest['historical_qualified_sources'],
    'natural_interface':'Natural SavedEntryPreparation diagnostic outputs remain separate conditional evidence; no conversion to private TEST authority or eligibility. No natural hook added in this union.'}
put(OWN/'SOURCE-PROPOSAL.json',encoded(proposal))
for row in candidate:assert ref(PACKET/row['path'])['sha256']==row['sha256']
for row in old['canonical_external_files']:
    b=(ROOT/row['path']).read_bytes();assert (len(b),digest(b))==(row['bytes'],row['sha256'])
print(json.dumps({'proposal':ref(OWN/'SOURCE-PROPOSAL.json'),'packet':ref(archive),'freeze':ref(PACKET/'SOURCE-FREEZE.json'),'manifest':ref(PACKET/'COMMAND-MANIFEST.json'),'root':remote}))
