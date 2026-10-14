"""Current-epoch private source successor; no project imports or execution."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parents[2]
OWN=Path(__file__).resolve().parent
OLD=ROOT/'development/constrained-coherent-anchor-cli-public-candidate'
PACKET=OWN/'packet'
ATTEMPT='ae7af5d98c9445db8d6c319c34e721fb'
REMOTE='/tmp/djai-natural-variable-clock-'+ATTEMPT

def digest(raw):return hashlib.sha256(raw).hexdigest()
def ref(path):
    raw=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':digest(raw)}
def encode(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw)
    assert path.read_bytes()==raw

oldf=json.loads((OLD/'SOURCE-FREEZE.json').read_bytes())
oldo=json.loads((OLD/'SOURCE-ORIGIN.json').read_bytes())
assert len(oldf['owned_files'])==23 and len(oldf['external_files'])==446
held={};old_owned={}
for row in oldf['owned_files']:
    path=ROOT/row['path'];raw=path.read_bytes()
    assert (len(raw),digest(raw))==(row['bytes'],row['sha256'])
    name=path.relative_to(OLD).as_posix();old_owned[name]=raw;held[path]=raw
external_paths={r['path'] for r in oldf['external_files']}
external_paths.update(p.relative_to(ROOT).as_posix() for folder in ('src/djai','tests') for p in (ROOT/folder).rglob('*.py'))
external_paths.add('.runtime/run_guarded_check_tmp.py')
external=[]
for name in sorted(external_paths):
    path=ROOT/name;held[path]=path.read_bytes();external.append(ref(path))
assert len(external)==450
sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
assert len(sources)==116 and len(tests)==126
PACKET.mkdir(exist_ok=False)
for name,raw in old_owned.items():
    if name not in ('SOURCE-ORIGIN.json','CONTROL-MANIFEST.json'):write(PACKET/name,raw)

authority=old_owned['authority.py'].decode()
oldroot="ROOT = next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())"
newroot="ROOT = Path('/workspaces/djai-engine')\nFIXED_HERE = Path('"+REMOTE+"')"
assert authority.count(oldroot)==1;authority=authority.replace(oldroot,newroot)
authority=authority.replace("('production_source_members','src/djai',114),('permanent_test_members','tests',125)",
    "('production_source_members','src/djai',116),('permanent_test_members','tests',126)")
oldreturn="    return [original]+[prove({**row,'path':str(ROOT/row['path'])}) for row in origin['files'].values()]"
newreturn="""    if HERE != FIXED_HERE:
        raise ValueError('Private successor source root differs from its fixed admission.')
    private = sorted(p.relative_to(HERE).as_posix() for p in HERE.rglob('*.py'))
    if private != origin['private_python_members']:
        raise ValueError('Original complete private source membership changed.')
    owned = origin['private_owned_members']
    if (len(owned) != 22 or len(set(owned)) != 22
            or {row['candidate_path'] for row in origin['files'].values() if 'candidate_path' in row} != set(owned)):
        raise ValueError('Exact private source mapping differs.')
    proofs = [original]
    for row in origin['files'].values():
        if 'candidate_path' in row:
            name = row['candidate_path']
            if (name not in owned or Path(name).is_absolute() or '..' in Path(name).parts
                    or Path(name).as_posix() != name or '\\\\' in name):
                raise ValueError('Private source mapping escaped its declared relative leaf.')
            path = HERE / name
        else:
            path = ROOT / row['path']
        proofs.append(prove({**row, 'path': str(path)}))
    return proofs"""
assert authority.count(oldreturn)==1;authority=authority.replace(oldreturn,newreturn)
(PACKET/'authority.py').write_bytes(authority.encode())
controller=old_owned['controller.py'].decode()
assert controller.count("execution['production_source_count']!=114")==1
controller=controller.replace("execution['production_source_count']!=114","execution['production_source_count']!=116")
(PACKET/'controller.py').write_bytes(controller.encode())
test=old_owned['test_public_route.py'].decode()
assert test.count("ROOT=next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())")==1
test=test.replace("ROOT=next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())","ROOT=Path('/workspaces/djai-engine')")
assert test.count("execution['production_source_count']==114")==1
test=test.replace("execution['production_source_count']==114","execution['production_source_count']==116")
assert test.count("execution['deadline_monotonic']-execution['started_monotonic']==600")==1
test=test.replace("execution['deadline_monotonic']-execution['started_monotonic']==600","execution['deadline_monotonic']==execution['started_monotonic']+600")
(PACKET/'test_public_route.py').write_bytes(test.encode())
func=lambda raw:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
before=func(old_owned['test_public_route.py']);after=func(test)
assert [n for n in before if before[n]!=after[n]]==['check_processes']
protected=['owned_sources','estimated_transient_position','native_original_oracle','measured_shared_pulses',
    'measured_rate_transition','test_retained_two_originals_shared_tempo_return_and_exact_audio']
assert all(before[n]==after[n] for n in protected)
for name in ('backend.py','native_admission.py','pipeline.py','worker.py','clock_authority.py','scheduled_backend.py',
             'clock/coherent_grid.py','clock/local_clock.py','clock/word_projection.py'):
    assert (PACKET/name).read_bytes()==old_owned[name]
manifest=deepcopy(json.loads(old_owned['CONTROL-MANIFEST.json']))
child=['/workspaces/djai-engine/.venv/bin/python','-B','-m','pytest','-q','-vv','-c',REMOTE+'/pytest.ini',
    '--rootdir='+REMOTE,REMOTE+'/test_public_route.py::test_retained_two_originals_shared_tempo_return_and_exact_audio',
    '--import-mode=importlib','-p','no:cacheprovider','--basetemp=/tmp/djai-guarded-temp/variable-clock-'+ATTEMPT,
    '--junitxml=/tmp/djai-guarded-temp/variable-clock-'+ATTEMPT+'.xml']
# The standalone config is a metadata-only extra leaf, excluding repository
# addopts without changing the selected original test or adding collection.
write(PACKET/'pytest.ini',b'[pytest]\n')
manifest.update(schema='current-variable-clock-original-case-command-v1',status='source_only_inactive_peer_required',
    attempt=ATTEMPT,candidate_metadata_root=REMOTE,expected_cases=[{'classname':'test_public_route',
        'name':'test_retained_two_originals_shared_tempo_return_and_exact_audio'}],command=[
        '/workspaces/djai-engine/.venv/bin/python','-B','/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py',
        '--minimum-launch-mib','1536','--',*child],child_command=child,
    scratch={'basetemp':'/tmp/djai-guarded-temp/variable-clock-'+ATTEMPT,
        'junit':'/tmp/djai-guarded-temp/variable-clock-'+ATTEMPT+'.xml','one_use':True,
        'root_must_prove_absent_and_direct_before_dispatch':True,'no_delete_or_reuse':True})
manifest['environment'].update(PYTHONUTF8='1',TMPDIR='/tmp/djai-guarded-temp',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
manifest['retained_original_test']=ref(OLD/'test_public_route.py')
write(PACKET/'CONTROL-MANIFEST.json',encode(manifest))
own_without_origin=[]
for path in sorted(PACKET.rglob('*')):
    if path.is_file():own_without_origin.append({**ref(path),'candidate_path':path.relative_to(PACKET).as_posix()})
#23 previous owned leaves plus pytest.ini; SOURCE-ORIGIN is not self-recursive.
assert len(own_without_origin)==23
authority=(PACKET/'authority.py').read_bytes().replace(b'len(owned) != 22 or len(set(owned)) != 22',b'len(owned) != 23 or len(set(owned)) != 23')
(PACKET/'authority.py').write_bytes(authority)
own_without_origin=[{**ref(PACKET/r['candidate_path']),'candidate_path':r['candidate_path']} for r in own_without_origin]
rows=[r for r in external if r['bytes']>0]+own_without_origin
origin={'schema':'current-variable-clock-private-source-origin-v1','status':'held_source_only_not_executed',
    'files':{r['path']:r for r in rows},'production_source_members':sources,'permanent_test_members':tests,
    'private_owned_members':[r['candidate_path'] for r in own_without_origin],
    'private_python_members':sorted(r['candidate_path'] for r in own_without_origin if r['candidate_path'].endswith('.py')),
    'previous_source_origin':ref(OLD/'SOURCE-ORIGIN.json'),'previous_source_freeze_reference':ref(OLD/'SOURCE-FREEZE.json'),
    'source116_count':116,'permanent_test126_count':126,'production_activation':False,
    'scope':'One fixedTMP private epoch; canonicalROOT unchanged. Historical qualification endpoints keep their original roles. Old physical continuity is not claimed.',
    'all_waveform_oracles_and_positive_body_unchanged':True}
write(PACKET/'SOURCE-ORIGIN.json',encode(origin))
owned=own_without_origin+[{**ref(PACKET/'SOURCE-ORIGIN.json'),'candidate_path':'SOURCE-ORIGIN.json'}]
owned.sort(key=lambda row:row['candidate_path'])
assert len(owned)==24
for row in owned:
    if row['candidate_path'].endswith('.py'):ast.parse((PACKET/row['candidate_path']).read_bytes())
freeze={'schema':'current-variable-clock-private-source-freeze-v1','status':'source_only_inactive_peer_required',
    'row_count':len(owned)+len(external),'owned_files':owned,'external_files':external,
    'production_members':sources,'permanent_test_members':tests,
    'scope':'Existing anchorCLI candidate with only fixedROOT/ownpath/current116126/deadline setup changes. No altered waveform/clock/model/backend algorithm.',
    'previous_source_freeze_reference':ref(OLD/'SOURCE-FREEZE.json')}
write(PACKET/'SOURCE-FREEZE.json',encode(freeze))
for path,raw in held.items():assert path.read_bytes()==raw
archive=OWN/'SOURCE25.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for path in sorted(PACKET.rglob('*')):
        if path.is_file():z.writestr(path.relative_to(PACKET).as_posix(),path.read_bytes())
with zipfile.ZipFile(archive) as z:
    assert len(z.infolist())==25 and z.testzip() is None
    assert all(z.read(path.relative_to(PACKET).as_posix())==path.read_bytes() for path in PACKET.rglob('*') if path.is_file())
proposal={'schema':'current-variable-clock-source-successor-v1','status':'source_only_inactive_peer_required',
    'source_plan':ref(OWN/'SOURCE-PLAN.json'),'source_packet_reference':ref(archive),'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),
    'source_origin_reference':ref(PACKET/'SOURCE-ORIGIN.json'),'command_manifest_reference':ref(PACKET/'CONTROL-MANIFEST.json'),
    'candidate_metadata_root':REMOTE,'source_rows':len(owned)+len(external),'owned_rows':24,'external_rows':450,'zip_members':25,
    'source_deltas':{'authority.py':'fixed canonicalROOT and one exactTMP ownsource mapping;116/126 complete membership; original proof helpers unchanged',
        'controller.py':'only114→116 production count at result boundary','test_public_route.py':'only fixedROOT and check_processes116/forward600 deadline; positive test and six oracle/source helpers AST exact'},
    'metadata_deltas':['current source origin/freeze/command with declared14 changed external rows and3 new canonical members',
        'one added9-byte pytest.ini for isolated original single-case collection','TMP guard reference included alongside original guard script'],
    'current_external_source_delta_reference':ref(OWN/'CURRENT-SOURCE-DELTA.json'),
    'unchanged_private_algorithm_files':['backend.py','native_admission.py','pipeline.py','worker.py','clock_authority.py','scheduled_backend.py',
        'clock/coherent_grid.py','clock/local_clock.py','clock/word_projection.py','grid_admission.py','reuse.py'],
    'protected_oracle_AST_sha256':{n:digest(before[n].encode()) for n in protected},
    'limits':manifest['limits'],'CPU_threads':2,'maximum_final30_second_renders':1,'expected_cases':manifest['expected_cases'],
    'historical_failures_preserved':['97.612frames exceeds88 incoming-return failure','later voice timeout before native admission/render'],
    'native_binary_and_raw_endpoints':'Original exact descriptor/admission preserved; root must establish current endpoint availability before invocation. No substitute/restore old path or physical continuity claim.',
    'invoked':False,'canonical_activation':False,'natural_or_product_acceptance':False}
write(OWN/'SOURCE-PROPOSAL.json',encode(proposal))
print(json.dumps({'proposal':ref(OWN/'SOURCE-PROPOSAL.json'),'archive':ref(archive),'freeze':proposal['source_freeze_reference'],
    'origin':proposal['source_origin_reference'],'command':proposal['command_manifest_reference'],'rows':freeze['row_count']},indent=2))
