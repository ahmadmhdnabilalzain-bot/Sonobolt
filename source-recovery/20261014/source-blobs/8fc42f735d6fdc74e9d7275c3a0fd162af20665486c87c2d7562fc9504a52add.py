"""Source-only exact strict28 admission/launch preparation; no target execution."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path('C:/Users/Opera/Projects/DJAI')
OUT=ROOT/'.runtime/discovery-current-pyin28-preparation'
PACKET=OUT/'packet'
ATTEMPT='b2b46fb39d8b49dcab1d35664d8c15bb'
WORK='/workspaces/djai-engine'
TMP='/tmp/djai-discovery-pyin28-'+ATTEMPT
TARGET='development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json'
PREVIOUS=ROOT/'.runtime/queue-current-pyin-canonical28-preparation'
files=[]

def encoded(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def row(path,body):return {'path':path,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def ref(path):return row(path,(ROOT/path).read_bytes())
def put(path,body):
    if not isinstance(body,bytes):body=encoded(body)
    p=PACKET/path;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as stream:stream.write(body)
    files.append(path);return row(path,body)
def parsed(path):return json.loads(path.read_bytes())
def functions(body):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(body).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}

assert not PACKET.exists(),'Preserve frozen source packets'
projection_path='.runtime/discovery-current-consumer-migration-preparation/PROJECTION.json'
projection=parsed(ROOT/projection_path)
selected=next(r for r in projection['allowed_metadata_targets'] if r['target']==TARGET)
before=(ROOT/TARGET).read_bytes();after=(ROOT/selected['proposed_path']).read_bytes()
assert row(TARGET,before)==selected['before'] and row(TARGET,after)==selected['projected']
original=json.loads(before);projected=json.loads(after);expected=copy.deepcopy(original)
changed=expected['production_epochs']['integrated']['files']['src/djai/automatic_analysis.py']
changed['bytes']=85159;changed['sha256']='2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'
assert expected==projected and len(selected['changed_values'])==2
epoch_path='.runtime/DISCOVERY-TMP-CLOUD-CURRENT-EPOCH.json'
epoch=parsed(ROOT/epoch_path)
assert ref(epoch_path)=={'path':epoch_path,'bytes':48792,'sha256':'41be87c0313f48178f4980dd41acf241b84c66cc316bc227912f6feb7e61057c'}
canonical={**projected['production_epochs']['integrated']['files'],**projected['permanent_test_epochs']['integrated']['files']}
assert canonical=={r['path']:r for r in epoch['rows']} and len(canonical)==242
qual_rel='.runtime/queue-current-pyin-canonical28-preparation/QUALIFIED.json'
assert ref(qual_rel)=={'path':qual_rel,'bytes':8936,'sha256':'151e2154a094418264d35d1767af8572259883707430173d9823906810c58155'}
old_manifest=parsed(PREVIOUS/'CONTROL-MANIFEST.json');old_freeze=parsed(PREVIOUS/'SOURCE-FREEZE.json')
old_refs={r['path']:r for r in old_freeze['owned']+old_freeze['external']}
selected_tests=list(dict.fromkeys(c['path'] for c in old_manifest['expected_cases']))
assert len(selected_tests)==3 and len(old_manifest['expected_cases'])==28
test_ast={}
for path in selected_tests+['development/pyin-production-integration-candidate/tests/conftest.py']:
    assert ref(path)==old_refs[path]
    test_ast[path]=functions((ROOT/path).read_bytes())
case_names={path:[name for name in functions((ROOT/path).read_bytes()) if name.startswith('test_')] for path in selected_tests}
assert sum(map(len,case_names.values()))==28
expected_cases=[{'junit_classname':c['junit_classname'],'name':c['name'],'path':c['path']} for c in old_manifest['expected_cases']]
scripts=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'scripts').rglob('*.py'))
assert len(scripts)==53
source_rows={**projected['files'],**canonical}
for path in scripts+['pyproject.toml','.runtime/run_guarded_check_tmp.py',TARGET]:source_rows[path]=ref(path)
for path,item in source_rows.items():assert ref(path)==item
source_inventory={'schema':'discovery-pyin28-current-source-admission-input-v1','status':'prospective_before_metadata_only_install',
    'rows':[source_rows[k] for k in sorted(source_rows)],'row_count':len(source_rows),
    'production_members':epoch['production_source_members'],'permanent_test_members':epoch['permanent_test_members'],
    'script_members':scripts,'private_source_members':sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'development/pyin-production-integration-candidate/src/djai').glob('*.py')),
    'private_test_members':sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'development/pyin-production-integration-candidate/tests').glob('*.py'))}
inputs={
    'inputs/ORIGINAL-ASSOCIATION.json':before,'inputs/PROPOSED-ASSOCIATION.json':after,
    'inputs/CLOUD-CURRENT-EPOCH.json':(ROOT/epoch_path).read_bytes(),
    'inputs/ORIGINAL-QUALIFIED.json':(ROOT/qual_rel).read_bytes(),
    'inputs/ORIGINAL-CONTROL-MANIFEST.json':(PREVIOUS/'CONTROL-MANIFEST.json').read_bytes(),
    'inputs/ORIGINAL-DISPATCHER.py.txt':(PREVIOUS/'dispatch_once.py').read_bytes(),
    'inputs/ADMISSION-PROJECTION.json':encoded({'source_projection_reference':ref(projection_path),'entry':selected}),
    'inputs/BEFORE-SOURCE.json':encoded(source_inventory)}
pins={name:put(name,body) for name,body in inputs.items()}
basetemp=TMP+'/pytest-workspace'
junit=TMP+'/strict-canonical28.xml'
child=[WORK+'/.venv/bin/python','-B','-m','pytest','-q',*selected_tests,'--import-mode=importlib','-p','no:cacheprovider','--basetemp='+basetemp,'--junitxml='+junit]
command=[WORK+'/.venv/bin/python','-B',WORK+'/.runtime/run_guarded_check_tmp.py','--minimum-launch-mib','1536','--',*child]
environment={'DJAI_PYIN_CANONICAL':'1','PYTHONDONTWRITEBYTECODE':'1','PYTHONPATH':WORK+'/src',
             'OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'}
limits=old_manifest['limits']
assert limits=={'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536,'process_tree_mib':3072}
manifest={'schema':'discovery-current-strict-pyin28-launch-v1','status':'source_only_unexecuted',
    'attempt':ATTEMPT,'workspace_root':WORK,'metadata_root':TMP,'parent_argv':command,'child_argv':child,
    'environment':environment,'limits':limits,'expected_count':28,'expected_cases':expected_cases,
    'mandatory_flag':{'DJAI_PYIN_CANONICAL':'1'},'accepted_outcome':{'passed':28,'failed':0,'errors':0,'skipped':0},
    'basetemp':basetemp,'junit':junit,'guard_output_root':'/tmp/djai-guarded-verification',
    'metadata_inputs':list(pins.values()),'guard_reference':ref('.runtime/run_guarded_check_tmp.py'),
    'admission_before':selected['before'],'admission_after':selected['projected'],
    'actual_cloud_epoch_reference':ref(epoch_path),'prior_qualification_reference':ref(qual_rel),
    'activation':False,'merge_clearance':False,'permanent_python_files':126,
    'scope':'Fresh actual canonical strict28 pending; original28 controls and real-worker/native observer source unchanged. No pYIN/natural-quality/speedup/CI acceptance is inferred.'}
manifest_ref=put('CONTROL-MANIFEST.json',manifest)
pins[manifest_ref['path']]=manifest_ref
basis=(ROOT/'.runtime/discovery-retention-tmp-installation-successor/packet/install_once.py').read_text()
helpers=basis[basis.index('def require('):basis.index('def main():')]
header='"""Inactive metadata-only strict28 admission operator; no test/target imports."""\nimport argparse\nimport hashlib\nimport json\nimport os\nfrom pathlib import Path, PurePosixPath\nimport re\nimport stat\nimport sys\n'
header+='ROOT=Path('+repr(WORK)+')\nTMP_ROOT=Path('+repr(TMP)+')\nATTEMPT='+repr(ATTEMPT)+'\nMAX_LEAF=16*1024**2\nTARGET='+repr(TARGET)+'\nPINS='+repr(pins)+'\n'
common='''
def load_inputs(self_name,self_bytes,self_sha256):
    require(sys.platform=='linux' and sys.version_info[:2]==(3,11),'Exact Linux Python3.11 required.')
    require(Path.cwd()==ROOT and ROOT.resolve(strict=True)==ROOT and TMP_ROOT.resolve(strict=True)==TMP_ROOT,'Exact roots/cwd required.')
    own=Path(__file__).absolute();require(own==TMP_ROOT/self_name,'Exact operator path required.')
    held={own:hold(own,(self_bytes,self_sha256))}
    for row in PINS.values():
        row_shape(row);path=relative(TMP_ROOT,row['path']);held[path]=hold(path,(row['bytes'],row['sha256']))
    manifest=decode(held[TMP_ROOT/'CONTROL-MANIFEST.json'][0])
    inventory=decode(held[TMP_ROOT/'inputs/BEFORE-SOURCE.json'][0])
    old=decode(held[TMP_ROOT/'inputs/ORIGINAL-ASSOCIATION.json'][0]);new=decode(held[TMP_ROOT/'inputs/PROPOSED-ASSOCIATION.json'][0])
    cloud=decode(held[TMP_ROOT/'inputs/CLOUD-CURRENT-EPOCH.json'][0])
    require(manifest['schema']=='discovery-current-strict-pyin28-launch-v1' and manifest['attempt']==ATTEMPT and manifest['metadata_root']==str(TMP_ROOT),'Exact reviewed manifest required.')
    require(manifest['mandatory_flag']=={'DJAI_PYIN_CANONICAL':'1'} and manifest['environment']['DJAI_PYIN_CANONICAL']=='1','Strict canonical flag is mandatory.')
    require(manifest['accepted_outcome']=={'passed':28,'failed':0,'errors':0,'skipped':0} and len(manifest['expected_cases'])==manifest['expected_count']==28,'No count/skip weakening.')
    require(manifest['limits']=={'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536,'process_tree_mib':3072},'Original resource caps required.')
    require(len(inventory['rows'])==inventory['row_count']==len({r['path'] for r in inventory['rows']}),'Unique current source inventory required.')
    expected=decode(encoded(old));entry=expected['production_epochs']['integrated']['files']['src/djai/automatic_analysis.py']
    entry.update(bytes=85159,sha256='2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114')
    require(expected==new,'Only reviewed integrated analysis row may change.')
    canonical={**new['production_epochs']['integrated']['files'],**new['permanent_test_epochs']['integrated']['files']}
    require(len(canonical)==242 and canonical=={r['path']:r for r in cloud['rows']},'Admission does not join actual full242 cloud epoch.')
    def membership():
        for directory,key,count in [('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)]:
            require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).rglob('*.py'))==inventory[key] and len(inventory[key])==count,'Whole canonical/script membership changed.')
        for directory,key in [('development/pyin-production-integration-candidate/src/djai','private_source_members'),('development/pyin-production-integration-candidate/tests','private_test_members')]:
            require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).glob('*.py'))==inventory[key],'Whole selected private membership changed.')
    membership()
    return held,manifest,inventory,membership
'''
installer_main='''
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--self-bytes',required=True,type=int);parser.add_argument('--self-sha256',required=True);args=parser.parse_args()
    held,m,inventory,membership=load_inputs('install_admission_once.py',args.self_bytes,args.self_sha256)
    for row in inventory['rows']:
        row_shape(row);path=relative(ROOT,row['path']);held[path]=hold(path,(row['bytes'],row['sha256']))
    target=ROOT/TARGET;before=held[target];proposed=held[TMP_ROOT/'inputs/PROPOSED-ASSOCIATION.json']
    require(before[0]==held[TMP_ROOT/'inputs/ORIGINAL-ASSOCIATION.json'][0] and identity(before[0])==(m['admission_before']['bytes'],m['admission_before']['sha256']),'Original admission differs.')
    require(identity(proposed[0])==(m['admission_after']['bytes'],m['admission_after']['sha256']),'Proposed admission differs.')
    reprove(held,{});membership()
    folder=TMP_ROOT/'admission-installation';parents=ancestry(folder);require(not os.path.lexists(folder),'One-use admission attempt exists.');folder.mkdir()
    owner=fields(folder.lstat())[:3];backup=None;stage=None;receipt=None;published={}
    def final():
        require(fields(folder.lstat())[:3]==owner and ancestry(folder)==parents,'Original admission directory changed.')
        reprove(held,published);membership()
        if backup is not None:require(hold(backup[0])==backup[1],'Original backup changed.')
    try:
        final();path=folder/'ORIGINAL-ASSOCIATION.json';backup=(path,owned_write(path,before[0],ancestry(path)))
        temp=target.with_name(target.name+'.discovery-pyin28-'+ATTEMPT+'.tmp')
        require(not os.path.lexists(temp),'Stage collision.');stage=(temp,owned_write(temp,proposed[0],before[2]))
        final();require(hold(temp)==stage[1] and hold(target)==before,'Original stage/target changed.')
        require(stage[1][1][0]==before[1][0],'Same-filesystem stage required.')
        os.replace(temp,target);installed=hold(target,identity(proposed[0]))
        require(installed[1][:6]==stage[1][1][:6] and installed[2]==before[2],'Published admission lost stage ownership.')
        published[target]=installed;final()
        value={'schema':'discovery-pyin28-one-json-admission-installed-v1','status':'metadata_installed_strict28_pending','attempt':ATTEMPT,
               'manifest':PINS['CONTROL-MANIFEST.json'],'installed':m['admission_after'],
               'original':{'physical':before[1],'parents':before[2]},
               'backup':{'path':str(backup[0]),'physical':backup[1][1],'parents':backup[1][2],'bytes':len(before[0]),'sha256':identity(before[0])[1]},
               'published':{'path':str(target),'physical':installed[1],'parents':installed[2]},
               'full_source_rows':inventory['row_count'],'production':116,'permanent':126,'scripts':53,
               'tests_executed':False,'production_or_test_source_changed':False,'CI_acceptance':False,'merge_clearance':False}
        out=folder/'INSTALLED.json';receipt=(out,owned_write(out,encoded(value),ancestry(out)));final()
        require(hold(out)==receipt[1],'Original receipt changed.');print(json.dumps({'receipt':str(out),'bytes':len(receipt[1][0]),'sha256':identity(receipt[1][0])[1]}),flush=True)
        final();require(hold(out)==receipt[1],'Original receipt changed after footer.')
    except BaseException:
        if receipt is not None:remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        if stage is not None:remove_owned(stage[0],stage[1][1][:4],stage[1][2])
        raise
if __name__=='__main__':main()
'''
installer_ref=put('install_admission_once.py',(header+helpers+common+installer_main).encode())
dispatcher_header=header+'EXPECTED='+repr(command)+'\nENVIRONMENT='+repr(environment)+'\n'
dispatcher_main='''
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--self-bytes',required=True,type=int);parser.add_argument('--self-sha256',required=True)
    parser.add_argument('--installation-bytes',required=True,type=int);parser.add_argument('--installation-sha256',required=True);args=parser.parse_args()
    held,m,inventory,membership=load_inputs('dispatch_once.py',args.self_bytes,args.self_sha256)
    require(m['parent_argv']==EXPECTED and m['environment']==ENVIRONMENT,'Exact command/environment required.')
    require(not any(x in EXPECTED for x in ['-k','-m','--deselect']) or EXPECTED.count('-m')==1 and EXPECTED[EXPECTED.index('-m')+1]=='pytest','No selection weakening.')
    for original in inventory['rows']:
        row=m['admission_after'] if original['path']==TARGET else original
        row_shape(row);path=relative(ROOT,row['path']);held[path]=hold(path,(row['bytes'],row['sha256']))
    receipt_path=TMP_ROOT/'admission-installation/INSTALLED.json';proof=hold(receipt_path,(args.installation_bytes,args.installation_sha256));held[receipt_path]=proof
    receipt=decode(proof[0]);require(receipt['schema']=='discovery-pyin28-one-json-admission-installed-v1' and receipt['status']=='metadata_installed_strict28_pending' and receipt['attempt']==ATTEMPT,'Exact actual metadata installation receipt required.')
    require(receipt['manifest']==PINS['CONTROL-MANIFEST.json'] and receipt['installed']==m['admission_after'],'Receipt/admission association differs.')
    target=ROOT/TARGET;require(receipt['published']['path']==str(target) and receipt['published']['physical']==list(held[target][1]) and receipt['published']['parents']==[list(x) for x in held[target][2]],'Original installed admission owner changed.')
    backup=receipt['backup'];backup_path=TMP_ROOT/'admission-installation/ORIGINAL-ASSOCIATION.json';require(backup['path']==str(backup_path),'Exact backup path required.')
    backup_proof=hold(backup_path,(m['admission_before']['bytes'],m['admission_before']['sha256']));held[backup_path]=backup_proof
    require(backup['physical']==list(backup_proof[1]) and backup['parents']==[list(x) for x in backup_proof[2]],'Original backup owner changed.')
    basetemp=TMP_ROOT/'pytest-workspace';junit=TMP_ROOT/'strict-canonical28.xml';reservation=TMP_ROOT/'DISPATCH.json'
    require(m['basetemp']==str(basetemp) and m['junit']==str(junit),'Exact fresh TMP outputs required.')
    require(not any(os.path.lexists(p) for p in (basetemp,junit,reservation)),'One-use dispatch/output already exists.')
    output_parents=ancestry(reservation);membership();reprove(held,{})
    env=dict(os.environ)
    for key in list(env):
        if key.startswith(('PYTHON','PYTEST','DJAI_','NUMBA_')):env.pop(key)
    for key in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT'):env.pop(key,None)
    env.update(ENVIRONMENT)
    record={'status':'reserved_before_guard_dispatch','attempt':ATTEMPT,'argv':EXPECTED,'environment':ENVIRONMENT,
            'manifest':PINS['CONTROL-MANIFEST.json'],'installation_receipt':{'path':str(receipt_path),'bytes':len(proof[0]),'sha256':identity(proof[0])[1]},
            'expected_count':28,'skips_allowed':0,'activation':False,'result_earned':False}
    reserved=owned_write(reservation,encoded(record),output_parents);held[reservation]=reserved
    print(json.dumps({'argv':EXPECTED,'environment':ENVIRONMENT,'expected_count':28,'skips_allowed':0,'source_admission':m['admission_after']}),flush=True)
    membership();reprove(held,{})
    require(ancestry(reservation)==output_parents and not os.path.lexists(basetemp) and not os.path.lexists(junit),'Fresh output authority changed.')
    os.execvpe(EXPECTED[0],EXPECTED,env)
if __name__=='__main__':main()
'''
dispatcher_ref=put('dispatch_once.py',(dispatcher_header+helpers+common+dispatcher_main).encode())
for name in ('install_admission_once.py','dispatch_once.py'):
    source=(PACKET/name).read_bytes();ast.parse(source);compile(source,name,'exec')
    original_helpers=functions(helpers);actual=functions(source)
    assert len(original_helpers)==12 and all(actual[k]==v for k,v in original_helpers.items())
source_freeze={'schema':'discovery-current-pyin28-inactive-transfer-freeze-v1','status':'source_only_unexecuted',
    'metadata_root':TMP,'files':[row(name,(PACKET/name).read_bytes()) for name in sorted(files)],
    'source_activation':False,'tests_executed':False,'final_gate_associations_mutated':False}
freeze_ref=put('SOURCE-FREEZE.json',source_freeze)
transfer=[row(name,(PACKET/name).read_bytes()) for name in sorted(files)]
association={'schema':'discovery-current-pyin28-source-preparation-v1','status':'source_only_ready_for_independent_review',
    'metadata_root':TMP,'source_freeze':freeze_ref,'manifest':manifest_ref,'installer':installer_ref,'dispatcher':dispatcher_ref,
    'transfer_allowlist':transfer,'admission_before':selected['before'],'admission_after':selected['projected'],
    'original28_qualification':ref(qual_rel),'downloaded_current_cloud_epoch':ref(epoch_path),
    'test_selection_unchanged':selected_tests,'expected_cases_unchanged':expected_cases,
    'all_test_and_fixture_bytes_match_original_qualified_freeze':True,'original12_helper_ASTs_preserved_in_both_operators':True,
    'source_inventory':{'all_rows':len(source_rows),'canonical':242,'production':116,'permanent':126,'scripts':53},
    'only_admission_change':'Integrated automatic_analysis bytes/hash77008/ae089 to85159/2837. Both baseline epochs, historical origins, selected tests, fixtures, flags and tolerances stay literal.',
    'strict_mandatory_environment':environment,'accepted_outcome':manifest['accepted_outcome'],'limits':limits,
    'future_install_argv':[WORK+'/.venv/bin/python','-I','-B',TMP+'/install_admission_once.py','--self-bytes',str(installer_ref['bytes']),'--self-sha256',installer_ref['sha256']],
    'future_dispatch_argv':[WORK+'/.venv/bin/python','-I','-B',TMP+'/dispatch_once.py','--self-bytes',str(dispatcher_ref['bytes']),'--self-sha256',dispatcher_ref['sha256'],'--installation-bytes','ROOT_SUPPLIES_ACTUAL_RECEIPT_LENGTH','--installation-sha256','ROOT_SUPPLIES_ACTUAL_RECEIPT_SHA256'],
    'actual_guard_argv':command,'guard_outputs':'/tmp/djai-guarded-verification/guarded-<actual-guard-id>/{result.json,stdout.txt,stderr.txt}',
    'junit':junit,'disk_prerequisite':{'workspace_stage_payload_bytes':132606,'workspace_stage_allocation_at_4KiB':135168,'actual_cloud_disk_checked':False},
    'remaining_root_gates':['Wait for the currently running full suite to close before any numerical launch.','Independently review exact metadata source and verify available same-filesystem stage capacity.','Invoke the sole JSON admission installation and qualify actual receipt.','Launch exact strict28 once with mandatory flag; independently require exact28PASS,0FAIL,0ERROR,0SKIP and source postflight.','No historical28 or canonical10 outcome substitutes for this fresh strict28 result.'],
    'scope_holds':{'cloud':False,'target_imports':False,'numerical_jobs':False,'tests':False,'installer_invoked':False,'active_final_gate_mutations':False,'CI_acceptance':False,'merge_clearance':False}}
(OUT/'SOURCE-ASSOCIATION.json').write_bytes(encoded(association))
(OUT/'README.md').write_text('# Inactive discovery-current strict pYIN28 preparation\n\nThe fixed command preserves the original three test files, all28 cases, mandatory DJAI_PYIN_CANONICAL=1, full real-worker/native-implementation observer source and existing tolerance/rate grids. Only pytest cache is disabled and scratch/JUnit/guard metadata move to TMP.\n\nThe existing fixtures hardcode CURRENT-SOURCE-ASSOCIATION.json, so the prospective installer changes only its integrated automatic-analysis length/hash. No fixture bypass or source fallback is introduced. This script was not invoked; active CI/final-gate consumers are untouched.\n\nThe downloaded48792/41be87 cloud epoch exactly matches projected integrated116/126 membership and bytes. The admission install holds the complete current source snapshot, saves its original JSON backup under fixed TMP, writes one same-filesystem132606-byte stage, publishes it with original owner checks, then repeats full source/membership proof before and after the receipt.135168 bytes at4KiB plus filesystem overhead must be available in the workspace.\n\nThe dispatcher requires the exact actual installation receipt and original installed/backup owners, checks current source membership/bytes, removes inherited mode/pytest environment overrides, sets strict1 explicitly, reserves fresh output paths and invokes the existing TMP guard at600seconds/3072MiB/256MiB floor/min1536 withCPU2. The command remains inactive and must not run while the current full suite is active.\n\nQualification must inspect raw guard/JUnit/stdout/stderr and require exactly the original28 unique PASS cases, no skips/errors/failures, launch source hashes matching the current116 source epoch and fresh full-source postflight. Historical qualification remains historical. No musical/natural/CI/merge result is inferred.\n',encoding='utf-8')
with zipfile.ZipFile(OUT/'source-packet.zip','x',compression=zipfile.ZIP_DEFLATED) as archive:
    for item in transfer:archive.writestr(item['path'],(PACKET/item['path']).read_bytes())
with zipfile.ZipFile(OUT/'source-packet.zip') as archive:
    assert archive.testzip() is None and sorted(archive.namelist())==[r['path'] for r in transfer]
    for item in transfer:assert row(item['path'],archive.read(item['path']))==item
assert (ROOT/TARGET).read_bytes()==before
for path,item in source_rows.items():assert ref(path)==item
for name in ('SOURCE-ASSOCIATION.json','source-packet.zip'):print(json.dumps(row((OUT/name).relative_to(ROOT).as_posix(),(OUT/name).read_bytes())))
print(json.dumps({'installer':installer_ref,'dispatcher':dispatcher_ref,'manifest':manifest_ref,'freeze':freeze_ref,'rows':len(source_rows),'tests':28,'tmp':TMP}))
