"""Static byte/JSON/AST checks only. Never import or invoke a family payload."""
import ast
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

ROOT=Path('C:/Users/Opera/Projects/DJAI')
PREP=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation'
PACKET=PREP/'sealed-family'
PRIOR=ROOT/'development/jamalt-queued-pair-current126-candidate'

def row(name,body):return {'path':name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def ref(path):return row(path.relative_to(ROOT).as_posix(),path.read_bytes())
def functions(body):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(body).body if isinstance(n,ast.FunctionDef)}
def constants(body):
    values={}
    for n in ast.parse(body).body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            try:values[n.targets[0].id]=ast.literal_eval(n.value)
            except (ValueError,TypeError):pass
    return values

association_path=PREP/'SEALED-SOURCE-ASSOCIATION.json'
a=json.loads(association_path.read_bytes());family=a['family_root'];work=PurePosixPath(a['canonical_workspace_root'])
transfers={r['destination']['path']:r for r in a['transfer_allowlist']}
assert len(transfers)==20 and a['transfer_files']==20
with zipfile.ZipFile(ROOT/a['archive_reference']['path']) as z:
    assert ref(ROOT/a['archive_reference']['path'])==a['archive_reference']
    assert sorted(z.namelist())==sorted(str(PurePosixPath(n).relative_to(family)) for n in transfers)
    for name,t in transfers.items():
        body=(ROOT/t['local']).read_bytes()
        assert row(name,body)==t['destination']
        assert z.read(str(PurePosixPath(name).relative_to(family)))==body
        if name.endswith('.py'):ast.parse(body);compile(body,name,'exec')

f=json.loads((PACKET/'SOURCE-FREEZE.json').read_bytes())
rows=f['owned_files']+f['external_files'];by_path={r['path']:r for r in rows}
assert len(rows)==len(by_path)==590
assert len(f['owned_files'])==18
assert row(a['freeze_reference']['path'],(PACKET/'SOURCE-FREEZE.json').read_bytes())==a['freeze_reference']
outside={r['path'] for r in rows if PurePosixPath(r['path']).is_absolute() and not PurePosixPath(r['path']).is_relative_to(work)}
assert all(p.startswith('/tmp/') for p in outside)
for t in transfers.values():
    if not t['destination']['path'].endswith(('/SOURCE-FREEZE.json','/dispatch_once.py')):
        assert by_path[t['destination']['path']]==t['destination']
admission=json.loads((PACKET/'CURRENT-ADMISSION.json').read_bytes())
runtime=json.loads((PACKET/'RUNTIME-QUALIFICATIONS.json').read_bytes())
codes=json.loads((PACKET/'CODE-PINS.json').read_bytes())
epoch=json.loads((PACKET/'CURRENT-EPOCH.json').read_bytes())
command=json.loads((PACKET/'COMMAND-MANIFEST.json').read_bytes())
assert len((PACKET/'CURRENT-ADMISSION.json').read_bytes())<512*1024
assert f['runtime_qualification_input_reference']==admission['runtime_qualification_input_reference']==by_path[family+'/RUNTIME-QUALIFICATIONS.json']
assert runtime['source_admission_subject']==family+'/CURRENT-ADMISSION.json'
assert command['argv']==a['supervisor_argv'] and command['maximum_attempts']==1
assert command['duration_seconds']==60 and command['maximum_renders']==2 and command['render_reserve_seconds']==90
assert command['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert command['environment_assignments']['TMPDIR']=='/tmp/djai-jamalt-discovery-temp'
for role,contract in admission['actual_qualification_contract'].items():
    assert contract['qualification_reference']==runtime['qualifications'][role]
    refs=[contract['qualification_reference'],*contract['original_cloud_records'].values(),*contract['supplementary_json_references'],*contract.get('mirror_source_rows',[])]
    for r in refs:
        assert by_path[r['path']]==r
        if r['path'] in outside:assert admission['exact_tmp_references'][r['path']]==r
for name,reference in admission['exact_tmp_references'].items():
    assert name==reference['path'] and by_path[name]==reference
for key in ['current_after_epoch_reference','historical_queued_code_inventory_reference','runtime_qualification_input_reference']:
    assert by_path[admission[key]['path']]==admission[key]
current={r['path']:r for r in epoch['rows']}
assert len(current)==242 and f['production_members']==epoch['production_source_members']
assert f['permanent_test_members']==epoch['permanent_test_members']
for name,reference in current.items():
    assert by_path[name]==reference
    assert ref(ROOT/name)==reference

op=constants((PACKET/'dispatch_once.py').read_bytes())
assert op['FREEZE_BYTES']==a['freeze_reference']['bytes'] and op['FREEZE_SHA']==a['freeze_reference']['sha256']
assert a['one_use_operator_argv']==[str(work/'.venv/bin/python'),'-I','-B',family+'/dispatch_once.py','--operator-bytes',str(a['operator_reference']['bytes']),'--operator-sha256',a['operator_reference']['sha256']]
child=constants((PACKET/'child_candidate.py').read_bytes())
assert child['CURRENT_ADMISSION_PIN']==(a['admission_reference']['bytes'],a['admission_reference']['sha256'])
assert child['LAUNCHER_PIN']==tuple(transfers[family+'/launcher_candidate.py']['destination'][k] for k in ('bytes','sha256'))
assert child['ALIAS_CONTROLLER_PIN']==tuple(transfers[family+'/supervisor_candidate.py']['destination'][k] for k in ('bytes','sha256'))
assert child['LAUNCHER_RELATIVE']==family+'/launcher_candidate.py'
launcher=constants((PACKET/'launcher_candidate.py').read_bytes())
assert launcher['CODE_PINS_PIN']==tuple(transfers[family+'/CODE-PINS.json']['destination'][k] for k in ('bytes','sha256'))
assert set(launcher['FIXED_TMP_SOURCE_PATHS'])=={family+'/'+n for n in ('driver_candidate.py','publisher_reference.py','scorer_candidate.py')}
assert "epoch['production_members']" not in (PACKET/'child_candidate.py').read_text()
assert "epoch['production_source_members']" in (PACKET/'child_candidate.py').read_text()

changes={}
for name in ('driver_candidate.py','launcher_candidate.py','child_candidate.py','supervisor_candidate.py'):
    previous=PREP/'proposed'/name if name in ('child_candidate.py','supervisor_candidate.py') else PRIOR/name
    before=functions(previous.read_bytes());after=functions((PACKET/name).read_bytes())
    assert set(before)==set(after)
    changes[name]=[n for n in before if before[n]!=after[n]]
assert changes=={'driver_candidate.py':[],'launcher_candidate.py':['_confined','_driver'],'child_candidate.py':['_admit_default_release'],'supervisor_candidate.py':[]}
for name in ('publisher_reference.py','scorer_candidate.py','FIXED-PROTOCOL.json','PAIR-PINS.json'):
    assert (PACKET/name).read_bytes()==(PRIOR/name).read_bytes()
for n in ('parents','fields','read','interpreter_alias'):
    assert functions((PACKET/'dispatch_once.py').read_bytes())[n]==functions((ROOT/a['immutable_original_operator_reference']['path']).read_bytes())[n]
assert ref(PRIOR/'SOURCE-FREEZE.json')==a['historical_queued318_immutable_reference']
local_checks=0;deferred=[]
for r in f['external_files']:
    if not PurePosixPath(r['path']).is_absolute():
        actual=ref(ROOT/r['path'])
        if actual!=r:deferred.append({'expected':r,'actual':actual})
        else:local_checks+=1
assert all(r['expected']['path']=='development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json' for r in deferred)
report={'schema':'jamalt-discovery-fixed-tmp-family-static-self-check-v1',
    'status':'source_checks_passed_independent_review_and_root_dispatch_unearned',
    'association_reference':ref(association_path),'source_freeze_rows':590,'canonical_rows_reproved':242,
    'transfer_files_checked':20,'transfer_archive_checked':True,'literal_dependency_joins_checked':True,
    'function_AST_changes':changes,'original_operator_four_owner_helpers_unchanged':True,
    'historical_queued318_literal_bytes_unchanged':True,
    'source_epoch_member_key_uses_original_production_source_members':True,
    'outside_ROOT_admission_exact_frozen_paths_only':True,
    'local_external_rows_reproved':local_checks,'local_external_pending_root_install':deferred,
    'source_only':True,'project_imports':False,'payload_invoked':False,'tests_executed':False,'cloud_calls':False,
    'activation':False,'natural_acceptance':False,'ci_acceptance':False,'merge_clearance':False}
path=PREP/'SEALED-STATIC-CHECK.json'
with path.open('xb') as stream:stream.write((json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(path)))
print(json.dumps({'local_external_rows':local_checks,'pending_local_install':deferred,'changes':changes}))
