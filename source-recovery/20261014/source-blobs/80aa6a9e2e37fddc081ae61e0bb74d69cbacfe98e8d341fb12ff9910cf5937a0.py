"""Assemble a fixed-TMP source proposal only; never import or invoke its payload."""
import ast
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
PREP = ROOT/'.runtime/jamalt-discovery-successor-launch-preparation'
DRAFT = PREP/'current-family-draft'
OUT = PREP/'sealed-family'
PRIOR = ROOT/'development/jamalt-queued-pair-current126-candidate'
WORK = '/workspaces/djai-engine'
FAMILY = '/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd'
ATTEMPT = 'bd28f87b36584fa0ba1bf1b31dfc9965'
LIMITS = {'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}


def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def row(name,body):
    return {'path':name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}


def local_ref(path):
    return row(path.relative_to(ROOT).as_posix(),path.read_bytes())


def pin(body,reference):
    assert {k:row('',body)[k] for k in ('bytes','sha256')} == {k:reference[k] for k in ('bytes','sha256')}


def functions(body):
    return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(body).body if isinstance(n,ast.FunctionDef)}


def predicate(keys,value):
    return {'keys':keys,'value':value}


OUT.mkdir(exist_ok=False)
owned = {}


def put(name,value):
    body = value if isinstance(value,bytes) else encoded(value)
    path=OUT/name;path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(body)
    owned[name] = row(FAMILY+'/'+name,body)
    return owned[name]


state=json.loads((DRAFT/'DRAFT.json').read_bytes())
assert state['fixed_family_root']==FAMILY
for reference in state['files']:
    name=PurePosixPath(reference['path']).name
    body=(DRAFT/name).read_bytes();pin(body,reference);put(name,body)
codes=json.loads((OUT/'CODE-PINS.json').read_bytes())
epoch=json.loads((OUT/'CURRENT-EPOCH.json').read_bytes())
members=codes['production_source_members'];tests=codes['permanent_test_members']
current_files={**codes['files'],**codes['permanent_test_files']}
canonical={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in epoch['rows']}
assert len(members)==116 and len(tests)==126 and len(canonical)==242
assert epoch['production_source_members']==members and epoch['permanent_test_members']==tests
for name in members+tests:
    assert current_files[name]==canonical[name]
    pin((ROOT/name).read_bytes(),canonical[name])
assert canonical['src/djai/automatic_analysis.py']=={'bytes':85159,'sha256':'2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'}

earned=json.loads((DRAFT/'EARNED-ROLE-INPUTS.json').read_bytes())
contracts=earned['contracts'];tmp_refs=earned['exact_tmp_references']
origins=earned['qualification_document_original_local_references']
for r in earned['qualification_document_transfers']:
    name=str(PurePosixPath(r['path']).relative_to(FAMILY))
    body=(DRAFT/name).read_bytes();pin(body,r);put(name,body)

role='canonical_full_suite'
qpath=ROOT/'.runtime/discovery-fullsuite-mirror-actual-independent/QUALIFIED.json'
qbody=qpath.read_bytes();q=json.loads(qbody)
assert (len(qbody),hashlib.sha256(qbody).hexdigest())==(53829,'220610ef829034d143cca451d916b702540f328643e1c581cf3a32e23ea38a04')
assert q['schema']=='discovery-fullsuite-tmp-mirror-qualified-v1'
assert q['status']=='qualified_actual_byte_exact_mirror_full_permanent_suite_software_only'
assert q['outcome']['counts']=={'tests':1634,'passed':1629,'failed':0,'errors':0,'skipped':5}
assert q['counts']==q['outcome']['counts'] and len(q['skips'])==5
assert q['no_new_or_changed_skips'] and q['all_case_identities_equal_original_failed_run_in_original_order']
assert q['case_identity_count']==1634 and q['all_previous_22_failures_and_5_setup_errors_now_passed']
mirror=q['source_audit']['execution_root']
assert mirror=='/tmp/djai-discovery-fullsuite-mirror-5f6d237914344d9384047af9fbe1108f'
assert q['source_audit']['canonical_root']==WORK and q['source_audit']['execution_path_scope']=='byte_exact_mirror'
assert q['source_audit']['production_rows']==[{'path':name,**canonical[name]} for name in members]
assert q['source_audit']['permanent_test_rows']==[{'path':name,**canonical[name]} for name in tests]
assert q['command_manifest_reference']==q['source_epoch_reference']
qref=put('qualifications/'+role+'.json',qbody)
origins[role]=local_ref(qpath)
tmp_refs[qref['path']]=qref
raw={}
for name,reference in q['original_cloud_records'].items():
    body=(ROOT/('.runtime/DISCOVERY-FULLSUITE-MIRROR-'+name)).read_bytes()
    pin(body,reference);raw[name]=body;tmp_refs[reference['path']]=reference
g=json.loads(raw['result.json'])
assert g['status']=='complete' and g['returncode']==0 and g['limits']==LIMITS
assert g['source_inventory_unchanged'] is True
assert g['source_hashes_at_launch']=={mirror+'/'+n:canonical[n]['sha256'] for n in members}
assert g['command']==q['command']
assert g['stdout_sha256']==hashlib.sha256(raw['stdout.txt']).hexdigest()
assert g['stderr_sha256']==hashlib.sha256(raw['stderr.txt']).hexdigest()
command=g['command'];scratch=[s.split('=',1)[1] for s in command if s.startswith('--basetemp=')]
assert len(scratch)==1 and command[-1]=='tests'
assert '--junitxml='+q['original_cloud_records']['tests.xml']['path'] in command
assert not any(s=='-k' or s.startswith('--deselect') for s in command)
extra=[q['command_manifest_reference'],*q['original_additional_cloud_records'].values()]
pin((ROOT/q['local_intake_reference']['path']).read_bytes(),q['command_manifest_reference'])
for name,reference in q['original_additional_cloud_records'].items():
    body=(ROOT/('.runtime/DISCOVERY-FULLSUITE-MIRROR-'+name)).read_bytes();pin(body,reference)
    json.loads(body)
mirror_rows=[{'path':mirror+'/'+name,**canonical[name]} for name in members+tests]
for reference in [*extra,*mirror_rows]:
    assert reference['path'].startswith('/tmp/');tmp_refs[reference['path']]=reference
requirements=[predicate(['outcome','counts'],q['outcome']['counts']),
    predicate(['skips'],q['skips']),predicate(['no_new_or_changed_skips'],True),
    predicate(['case_identity_count'],1634),
    predicate(['case_identity_sequence_sha256'],q['case_identity_sequence_sha256']),
    predicate(['all_case_identities_equal_original_failed_run_in_original_order'],True),
    predicate(['all_previous_22_failures_and_5_setup_errors_now_passed'],True),
    predicate(['queue_subset'],q['queue_subset']),
    predicate(['source_audit','canonical_root'],WORK),
    predicate(['source_audit','execution_root'],mirror),
    predicate(['source_audit','execution_path_scope'],'byte_exact_mirror'),
    predicate(['source_audit','production_count'],116),
    predicate(['source_audit','permanent_test_count'],126),
    predicate(['source_audit','automatic_analysis_reference'],q['source_audit']['automatic_analysis_reference']),
    predicate(['source_audit','canonical_and_mirror_production_sha_mapping_equal'],True),
    predicate(['source_audit','producer_original_and_mirror_full_bytes_reproved'],True),
    predicate(['source_audit','producer_post_mirror_source_inventory_unchanged'],True),
    predicate(['activation'],False),predicate(['ci_acceptance'],False),predicate(['music_accuracy'],False)]
contracts[role]={'qualification_reference':qref,'schema':q['schema'],'status':q['status'],
    'required_equalities':requirements,'original_cloud_records':q['original_cloud_records'],
    'guard_key':'result.json','stdout_key':'stdout.txt','stderr_key':'stderr.txt','xml_key':'tests.xml',
    'command':command,'scratch':scratch[0],'guard_source_root':mirror,
    'supplementary_json_references':extra,'mirror_source_rows':mirror_rows,
    'historical_only':False,'execution_path_scope':'byte_exact_mirror'}
assert set(contracts)=={'canonical_queue_ten_history','canonical_discovery_ten','canonical_full_suite','canonical_pyin_twenty_eight'}
for contract in contracts.values():
    qlocal=ROOT/origins[next(k for k,v in contracts.items() if v is contract)]['path']
    value=json.loads(qlocal.read_bytes())
    for requirement in contract['required_equalities']:
        found=value
        for key in requirement['keys']:found=found[key]
        assert found==requirement['value']

runtime=put('RUNTIME-QUALIFICATIONS.json',{'schema':'jamalt-discovery-pair-root-qualification-input-v1',
    'status':'root_selected_actual_prerequisites','activation':False,
    'source_admission_subject':FAMILY+'/CURRENT-ADMISSION.json',
    'qualifications':{role:c['qualification_reference'] for role,c in contracts.items()},
    'full_suite_execution_scope':'byte_exact_mirror',
    'historical_queue_role_has_no_current_source_credit':True})
tmp_refs[runtime['path']]=runtime
tmp_refs[owned['CURRENT-EPOCH.json']['path']]=owned['CURRENT-EPOCH.json']
old_admission=json.loads((PRIOR/'CURRENT-ADMISSION.json').read_bytes())
admission=json.loads(encoded(old_admission))
admission.update({'schema':'jamalt-discovery-current116126-source-admission-v1',
    'source_status':'source_only_fixed_tmp_successor_actual_Q_pins_available_natural_unexecuted',
    'current_after_epoch_reference':owned['CURRENT-EPOCH.json'],
    'driver_reference':owned['driver_candidate.py'],
    'historical_queued_code_inventory_reference':local_ref(PRIOR/'CODE-PINS.json'),
    'runtime_qualification_input_reference':runtime,
    'actual_qualification_contract':contracts,'exact_tmp_references':tmp_refs,
    'qualification_scope':'Historical17/14/12/old28/full310 and queued318 remain tied to their original sources. Current canonical discovery10 and strict28 bind automatic85159 with complete116126. The current full permanent suite is qualified at its byte-exact TMP mirror, including the unchanged queue10 subset, and is not canonical-path execution. This single natural diagnostic is unexecuted and earns no natural, CI or merge acceptance.',
    'source_relocation_scope':'Entire reviewed natural family moves to one fixed TMP directory; driver ROOT and supervisor PROJECT_ROOT remain the original canonical workspace. Genuine driver function ASTs, scorer and publisher bodies remain unchanged.'})
admission['files']={name:{k:owned[name][k] for k in ('bytes','sha256')} for name in old_admission['files']}
admission_ref=put('CURRENT-ADMISSION.json',admission)
assert admission_ref['bytes']<512*1024
child=(DRAFT/'child_candidate.UNSEALED.py.txt').read_text(encoding='utf-8')
assert child.count("epoch['production_members']")==1
child=child.replace("epoch['production_members']","epoch['production_source_members']")
unsealed_child_functions=functions(child)
assert child.count('CURRENT_ADMISSION_PIN = None')==1
child=child.replace('CURRENT_ADMISSION_PIN = None','CURRENT_ADMISSION_PIN = '+repr((admission_ref['bytes'],admission_ref['sha256'])))
assert functions(child)==unsealed_child_functions
put('child_candidate.py',child.encode())

argv=[WORK+'/.venv/bin/python',FAMILY+'/supervisor_candidate.py','--jam-alt-launcher']
env={'PYTHONPATH':WORK+'/src','PYTHONDONTWRITEBYTECODE':'1',
    'TMPDIR':'/tmp/djai-jamalt-discovery-temp',
    'DJAI_QUEUE_PAIR_QUALIFICATIONS_PATH':runtime['path'],
    'DJAI_QUEUE_PAIR_QUALIFICATIONS_BYTES':str(runtime['bytes']),
    'DJAI_QUEUE_PAIR_QUALIFICATIONS_SHA256':runtime['sha256']}
put('COMMAND-MANIFEST.json',{'schema':'jamalt-discovery-fixed-tmp-one-use-command-v1',
    'status':'source_proposal_not_invoked','attempt_id':ATTEMPT,'working_directory':WORK,
    'argv':argv,'environment_assignments':env,
    'environment_remove_prefixes':['PYTHON','PYTEST','DJAI_QUEUE_PAIR_QUALIFICATIONS'],
    'environment_remove_exact':['DJAI_PYIN_CANONICAL','DJAI_QUEUE_TEST_MODE','TMPDIR','TMP','TEMP'],
    'supervisor_sets_cpu_threads':{'OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'},
    'limits':LIMITS,'duration_seconds':60,'maximum_renders':2,'maximum_attempts':1,
    'render_reserve_seconds':90,'wait_seconds':0,'retry':False,'additional_outer_guard':False,
    'reservation_path':FAMILY+'/ATTEMPT.json','output_root':'/tmp/djai-jamalt-discovery-verification',
    'temporary_root':'/tmp/djai-jamalt-discovery-temp','original_assets':json.loads((OUT/'FIXED-PROTOCOL.json').read_bytes())['source_rows'],
    'activation':False,'natural_acceptance':False,'merge_clearance':False})

oldfreeze=json.loads((PRIOR/'SOURCE-FREEZE.json').read_bytes())
external={r['path']:dict(r) for r in oldfreeze['external_files']}
assert len(external)==303
overrides={name:{'path':name,**canonical[name]} for name in ['src/djai/automatic_analysis.py']}
overrides.update({name:{'path':name,**pin} for name,pin in codes['strict_pyin_setup_files'].items()})
for name,reference in overrides.items():assert name in external;external[name]=reference


def add_external(reference):
    name=reference['path']
    if name in external:assert external[name]==reference
    else:external[name]=reference


for name in ('SOURCE-FREEZE.json','CODE-PINS.json','SOURCE-PINS.json'):
    add_external(local_ref(PRIOR/name))
for contract in contracts.values():
    for reference in [contract['qualification_reference'],*contract['original_cloud_records'].values(),
                      *contract['supplementary_json_references'],*contract.get('mirror_source_rows',[])]:
        if reference['path'] not in {r['path'] for r in owned.values()}:add_external(reference)
owned_paths={r['path'] for r in owned.values()}
assert not (owned_paths & set(external))
freeze={'schema':'jamalt-discovery-fixed-tmp-source-freeze-v1',
    'status':'held_source_only_actual_prerequisites_pinned_natural_unexecuted',
    'canonical_workspace_root':WORK,'fixed_family_root':FAMILY,
    'owned_files':list(owned.values()),'external_files':list(external.values()),
    'row_count':len(owned)+len(external),'production_members':members,'permanent_test_members':tests,
    'strict_setup_files':codes['strict_pyin_setup_files'],'current_epoch_reference':owned['CURRENT-EPOCH.json'],
    'immutable_queued318_history_reference':local_ref(PRIOR/'SOURCE-FREEZE.json'),
    'runtime_qualification_input_reference':runtime,
    'fullsuite_scope':'byte_exact_mirror; original cloud path, raw guard and 242 mirror bodies retained',
    'source_scopes':['Current116+126 canonical and original mirror116+126 held independently.',
        'Historical queued318 source freeze stays literal; only its direct303 dependency rows are current-proposed with automatic85159 and strict132606/ee93 overrides.',
        'New family and three qualification document copies transfer only to exact TMP endpoints; original raw records remain at original paths.',
        'No audio, labels, models, runtime binaries or installed system libraries are copied by this packet.'],
    'activation':False,'natural_acceptance':False,'merge_clearance':False}
freeze_ref=put('SOURCE-FREEZE.json',freeze)

original_operator_path=ROOT/'.runtime/jamalt-queued-pair-current126-operator-preparation/dispatch_once.py'
operator=original_operator_path.read_text(encoding='utf-8')
operator=operator.replace('Root-only one-use queued fixed pair; metadata admission, no second job grant.',
    'Root-only one-use discovery fixed pair at one exact TMP family; no second job grant.')
for name,value in [('FAMILY',FAMILY),('FREEZE_BYTES',freeze_ref['bytes']),('FREEZE_SHA',freeze_ref['sha256']),('ATTEMPT',ATTEMPT)]:
    operator,count=re.subn(r'^'+name+r'=.*$',name+'='+repr(value),operator,flags=re.MULTILINE);assert count==1
start=operator.index('def reference(');end=operator.index('\ndef interpreter_alias',start)
operator=operator[:start]+'''def reference(row):
    assert isinstance(row,dict) and set(row)=={'path','bytes','sha256'}
    spelling=Path(row['path'])
    assert '..' not in spelling.parts and '.' not in spelling.parts
    assert by_path.get(row['path'])==row, 'Leaf is not an exact frozen source record'
    path=spelling if spelling.is_absolute() else ROOT/spelling
    if not path.is_relative_to(ROOT):
        assert spelling.is_absolute() and row['path'] in exact_external_paths
    return read(path,row['bytes'],row['sha256'])


'''+operator[end:]
for name in ('qualification-input-path','qualification-input-bytes','qualification-input-sha256'):
    operator,count=re.subn(r'^parser.add_argument\(\'--'+name+r"'.*\n",'',operator,flags=re.MULTILINE);assert count==1
operator=operator.replace("self_path=ROOT/'.runtime/jamalt-queued-pair-current126-operator-preparation/dispatch_once.py'","self_path=Path(FAMILY)/'dispatch_once.py'\nassert Path(__file__).absolute()==self_path")
operator=operator.replace("assert freeze['schema']=='jamalt-queued-pair-current126-source-freeze-v1'","assert freeze['schema']=='jamalt-discovery-fixed-tmp-source-freeze-v1'")
operator=operator.replace("assert freeze['status']=='held_source_only_actual_prerequisites_required'","assert freeze['status']=='held_source_only_actual_prerequisites_pinned_natural_unexecuted'\nassert freeze['canonical_workspace_root']==str(ROOT) and freeze['fixed_family_root']==FAMILY")
operator=operator.replace("by_path={r['path']:r for r in rows}","by_path={r['path']:r for r in rows}\nexact_external_paths={r['path'] for r in rows if Path(r['path']).is_absolute() and not Path(r['path']).is_relative_to(ROOT)}\nassert all(name.startswith('/tmp/') for name in exact_external_paths)")
operator=operator.replace("'jamalt-queued-current116126-source-admission-v1'","'jamalt-discovery-current116126-source-admission-v1'")
start=operator.index("qinput={'path':args.qualification_input_path")
end=operator.index('argv=[',start)
operator=operator[:start]+'''qinput=freeze['runtime_qualification_input_reference']
assert qinput==admission['runtime_qualification_input_reference']
selected=json.loads(reference(qinput))
assert selected['schema']=='jamalt-discovery-pair-root-qualification-input-v1'
assert selected['status']=='root_selected_actual_prerequisites'
assert selected['source_admission_subject']==admission_ref['path']
assert selected['activation'] is False
assert set(selected['qualifications'])=={'canonical_queue_ten_history','canonical_discovery_ten','canonical_full_suite','canonical_pyin_twenty_eight'}
for role,row in selected['qualifications'].items():
    qualified=json.loads(reference(row))
    contract=admission['actual_qualification_contract'][role]
    assert row==contract['qualification_reference']
    assert qualified['schema']==contract['schema'] and qualified['status']==contract['status']
    for requirement in contract['required_equalities']:
        value=qualified
        for key in requirement['keys']:value=value[key]
        assert value==requirement['value']
    assert qualified['original_cloud_records']==contract['original_cloud_records']
    for original in qualified['original_cloud_records'].values():reference(original)
    for original in contract['supplementary_json_references']:reference(original)
    for original in contract.get('mirror_source_rows',[]):reference(original)
'''+operator[end:]
operator=operator.replace("reservation=ROOT/('.runtime/jamalt-queued-pair-'+ATTEMPT+'-ATTEMPT.json')","reservation=Path(FAMILY)/'ATTEMPT.json'")
operator=operator.replace("'root-queued-fixed-pair-attempt-reservation-v1'","'root-discovery-fixed-tmp-pair-attempt-reservation-v1'")
operator=operator.replace("('DJAI_PYIN_CANONICAL','DJAI_QUEUE_TEST_MODE')","('DJAI_PYIN_CANONICAL','DJAI_QUEUE_TEST_MODE','TMPDIR','TMP','TEMP')")
operator=operator.replace("'PYTHONDONTWRITEBYTECODE':'1',","'PYTHONDONTWRITEBYTECODE':'1','TMPDIR':'/tmp/djai-jamalt-discovery-temp',")
operator=operator.replace("'one queued fixed natural-pair diagnostic'","'one discovery fixed natural-pair diagnostic; fullsuite prerequisite executed at byte-exact mirror'")
assert 'args.qualification_input' not in operator and 'absolute=True' not in operator
for helper in ('parents','fields','read','interpreter_alias'):
    assert functions(operator)[helper]==functions(original_operator_path.read_bytes())[helper]
operator_ref=put('dispatch_once.py',operator.encode())

for name in ('driver_candidate.py','publisher_reference.py','scorer_candidate.py'):
    assert functions((OUT/name).read_bytes())==functions((PRIOR/name).read_bytes())
for name in ('publisher_reference.py','scorer_candidate.py','FIXED-PROTOCOL.json','PAIR-PINS.json'):
    assert (OUT/name).read_bytes()==(PRIOR/name).read_bytes()
for name in owned:
    body=(OUT/name).read_bytes();pin(body,owned[name])
    if name.endswith('.py'):ast.parse(body,filename=name);compile(body,name,'exec')
for name in members+tests:pin((ROOT/name).read_bytes(),canonical[name])
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))==members
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==tests

local_external=[];local_deferred=[]
for reference in external.values():
    if not reference['path'].startswith('/'):
        body=(ROOT/reference['path']).read_bytes()
        try:pin(body,reference)
        except AssertionError:
            assert reference['path']=='development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json'
            assert reference['sha256']=='ee93fd8b1d4c7311e4d3e651bb2d6e919accce1795388a83820e3e492c4e537a'
            local_deferred.append({'expected':reference,'observed':row(reference['path'],body),
                'basis':'Exact cloud actual strict28 qualification and original cloud installation; root local CI installation pending.'})
        else:local_external.append(reference)

archive=PREP/'NATURAL-FIXED-TMP-PACKET.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for name in sorted(owned):z.writestr(name,(OUT/name).read_bytes())
with zipfile.ZipFile(archive) as z:
    assert sorted(z.namelist())==sorted(owned)
    for name in z.namelist():pin(z.read(name),owned[name])

association={'schema':'jamalt-discovery-fixed-tmp-family-source-association-v1',
    'status':'sealed_source_proposal_root_review_and_single_dispatch_required',
    'source_only':True,'source_activation':False,'operator_invoked':False,'cloud_calls':False,
    'target_imports':False,'tests_executed':False,'numerical_execution':False,
    'family_root':FAMILY,'canonical_workspace_root':WORK,'attempt_id':ATTEMPT,
    'freeze_reference':freeze_ref,'operator_reference':operator_ref,
    'admission_reference':admission_ref,'runtime_qualification_input_reference':runtime,
    'local_packet_directory':OUT.relative_to(ROOT).as_posix(),'archive_reference':local_ref(archive),
    'transfer_allowlist':[{'local':(OUT/name).relative_to(ROOT).as_posix(),'destination':owned[name]} for name in sorted(owned)],
    'qualification_original_local_references':origins,
    'original_raw_record_paths_are_not_rewritten':True,'existing_external_records_are_not_transferred':True,
    'one_use_operator_argv':[WORK+'/.venv/bin/python','-I','-B',operator_ref['path'],
        '--operator-bytes',str(operator_ref['bytes']),'--operator-sha256',operator_ref['sha256']],
    'operator_working_directory':WORK,'supervisor_argv':argv,
    'no_extra_guard_or_retry':True,'limits':LIMITS,'duration_seconds':60,'maximum_renders':2,
    'maximum_attempts':1,'cpu_threads':2,'render_reserve_seconds':90,
    'source_freeze_rows':freeze['row_count'],'source_owned_rows':len(freeze['owned_files']),
    'source_external_rows':len(external),'transfer_files':len(owned),
    'transfer_bytes':sum(r['bytes'] for r in owned.values()),
    'workspace_family_write_bytes':0,'runtime_outputs_location':'Exact TMP roots in COMMAND-MANIFEST; no workspace duplicate family.',
    'genuine_driver_function_ASTs_unchanged':True,'publisher_and_scorer_bytes_unchanged':True,
    'launcher_changed_function_ASTs':['\u005fconfined','\u005fdriver'],
    'child_changed_function_ASTs_vs_prior_TMP_output_draft':['\u005fadmit_default_release'],
    'supervisor_functions_unchanged_vs_prior_TMP_output_draft':True,
    'broader_family_relocation_than_initial_path_only_draft':True,
    'historical_queued318_immutable_reference':local_ref(PRIOR/'SOURCE-FREEZE.json'),
    'historical_automatic_analysis_bytes':77008,'current_automatic_analysis_reference':{'path':'src/djai/automatic_analysis.py',**canonical['src/djai/automatic_analysis.py']},
    'local_external_rows_reproved':len(local_external),'local_external_rows_cloud_qualified_pending_local_install':local_deferred,
    'immutable_original_operator_reference':local_ref(original_operator_path),
    'activation':False,'natural_acceptance':False,'ci_acceptance':False,'merge_clearance':False}
path=PREP/'SEALED-SOURCE-ASSOCIATION.json'
with path.open('xb') as stream:stream.write(encoded(association))
print(json.dumps(local_ref(path)))
print(json.dumps({'operator':operator_ref,'freeze':freeze_ref,'admission':admission_ref,'archive':local_ref(archive),'rows':freeze['row_count'],'files':len(owned),'bytes':association['transfer_bytes']}))
