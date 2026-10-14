"""Stdlib-only one-time seal of the isolated three-case RED source proposal."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OLD=ROOT/'.runtime/prepared-entry-public-integration-successor'
PACKET=HERE/'packet'
ATTEMPT='ef792f027e1b4d49aa0b3ce572f9a685'
REMOTE='/tmp/djai-prepared-whole-bars-red-'+ATTEMPT

def digest(raw):return hashlib.sha256(raw).hexdigest()
def ref(path):
    raw=path.read_bytes()
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':digest(raw)}
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(raw)
    assert path.read_bytes()==raw
def encode(value):return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()

original_freeze=(OLD/'SOURCE-FREEZE.json').read_bytes()
old=json.loads(original_freeze);held={};owned=[]
assert len(old['owned_files'])==42 and len(old['external_files'])==314
for row in old['owned_files']+old['external_files']:
    path=ROOT/row['path'];raw=path.read_bytes()
    assert (len(raw),digest(raw))==(row['bytes'],row['sha256']),str(path)
    held[path]=raw
PACKET.mkdir(exist_ok=False)
for row in old['owned_files']:
    if row['candidate_path']=='COMMAND-MANIFEST.json':continue
    path=PACKET/row['candidate_path'];write(path,held[ROOT/row['path']])
test=HERE/'test_whole_bar_range.py';test_raw=test.read_bytes();ast.parse(test_raw)
write(PACKET/'tests/test_whole_bar_range.py',test_raw)
command=deepcopy(json.loads(held[OLD/'COMMAND-MANIFEST.json']))
child=['/workspaces/djai-engine/.venv/bin/python','-B','-m','pytest','-q','-vv','-c',REMOTE+'/pytest.ini',
       '--rootdir='+REMOTE,REMOTE+'/tests/test_whole_bar_range.py','--import-mode=importlib','-p','no:cacheprovider',
       '--basetemp=/tmp/djai-guarded-temp/whole-bars-'+ATTEMPT,
       '--junitxml=/tmp/djai-guarded-temp/whole-bars-'+ATTEMPT+'.xml']
command.update(schema='prepared-whole-bar-range-red-command-v1',attempt=ATTEMPT,candidate_metadata_root=REMOTE,
    child_argv=child,guard_argv=['/workspaces/djai-engine/.venv/bin/python','-B','/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py',
        '--minimum-launch-mib','1536','--',*child],
    expected_cases=[{'classname':'tests.test_whole_bar_range','name':'test_full_eight_bar_entry_supports_each_interior_whole_bar_blend['+name+']'}
        for name in ('five-bars','six-bars','seven-bars')],expected_count=3,
    status='inactive_RED_source_requires_peer_and_parent_invocation',software_guard_count=0,
    expected_red={'failed':3,'passed':0,'errors':0,'skipped':0,
        'actual_result_status':'failed','actual_result_error_type':'ValueError',
        'actual_result_error_message':'Mix requires four or eight original full bars.',
        'first_test_oracle':"assert out['result']['status']=='complete_TEST_set'",
        'setup_import_timeout_failure_is_intended_red':False},
    positive_renders=0,maximum_potential_renders=3,
    render_scope='Current RED restriction must fail before render; future identical three tests may render one75s set per5/6/7 case.',
    guard_scope='Original guard and genuine create_mix plus controlled internal observations. No connected-controller or natural acceptance.')
write(PACKET/'COMMAND-MANIFEST.json',encode(command))
for path in sorted(PACKET.rglob('*')):
    if not path.is_file():continue
    raw=path.read_bytes()
    if path.suffix=='.py':ast.parse(raw)
    owned.append({**ref(path),'candidate_path':path.relative_to(PACKET).as_posix()})
assert len(owned)==43
freeze={k:deepcopy(old[k]) for k in ('external_files','production_members','permanent_test_members','script_members',
    'prospective_production_files','prospective_production_members','candidate_owned_row_mapping','inventory_scope')}
freeze.update(schema='prepared-whole-bar-range-red-source-freeze-v1',status='held_source_only_not_executed',
    owned_files=owned,row_count=357,original_public_seven_freeze_reference=ref(OLD/'SOURCE-FREEZE.json'),
    source_only_checks={'original41_noncommand_owned_bodies_exact':True,'all314_external_bodies_exact':True,
        'all16_proposed_production_bodies_unchanged':True,'original_public_seven_test_bytes_unchanged':True,
        'new_test_syntax_ast_checked_only':True,'new_case_count':3,'target_imports_or_numerical_execution':False})
write(PACKET/'SOURCE-FREEZE.json',encode(freeze))
for path,raw in held.items():assert path.read_bytes()==raw
assert (OLD/'SOURCE-FREEZE.json').read_bytes()==original_freeze and test.read_bytes()==test_raw
archive=HERE/'SOURCE44.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for path in sorted(PACKET.rglob('*')):
        if path.is_file():z.writestr(path.relative_to(PACKET).as_posix(),path.read_bytes())
with zipfile.ZipFile(archive) as z:
    assert len(z.infolist())==44 and z.testzip() is None
    assert all(z.read(p.relative_to(PACKET).as_posix())==p.read_bytes() for p in PACKET.rglob('*') if p.is_file())
proposal={'schema':'prepared-whole-bar-range-red-source-proposal-v1','status':'source_only_inactive_not_executed',
    'source_archive':ref(archive),'freeze':ref(PACKET/'SOURCE-FREEZE.json'),'command_manifest':ref(PACKET/'COMMAND-MANIFEST.json'),
    'new_test':ref(PACKET/'tests/test_whole_bar_range.py'),'original_public_seven_freeze':ref(OLD/'SOURCE-FREEZE.json'),
    'candidate_metadata_root':REMOTE,'source_rows':357,'own_rows':43,'external_rows':314,'zip_members':44,
    'original_unchanged_scope':'All16 proposed production bodies, original composed fixture and public7 test/oracles; current canonical116/126/53. Connected GREEN package unchanged.',
    'change':'One new test module parameterized5/6/7 plus explicit command selection. No range implementation change.',
    'intended_red':command['expected_red'],'original_caps':command['limits'],'cpu_threads':2,
    'maximum_create_mix_calls':3,'expected_red_renders':0,'future_maximum_75_second_renders':3,
    'assertion_scope':['genuine automatic reports once per source per call','complete_TEST_set status',
        'full three eight-bar entry assets and actual accompaniment PCM unchanged',
        'exact rational5/6/7 bar transition endpoint and beat frames','incoming original begins at blend end',
        'genuine final75s PCM','inherited finalPCM smoothstep bass ratios','one original dry-vocal owner and carrier probes','final voice carrier is audible'],
    'metadata_to_retain':['three WHOLE-BAR-OBSERVED.json before first assertion','original result/request/map metadata as bounded by existing collector',
        'JUnit guard result and original stdout/stderr','WHOLE-BAR-PCM-CHECKS.json and bass-handoff records only if reached'],
    'root_invocation':{'cwd':'/workspaces/djai-engine','environment':command['environment'],'guard_argv':command['guard_argv']},
    'numerical_or_cloud_execution':False,'implementation_fix_prepared':False,'natural_or_product_acceptance':False}
write(HERE/'SOURCE-PROPOSAL.json',encode(proposal))
print(json.dumps({'proposal':ref(HERE/'SOURCE-PROPOSAL.json'),'archive':ref(archive),'freeze':proposal['freeze'],
    'command':proposal['command_manifest'],'test':proposal['new_test']},indent=2))
