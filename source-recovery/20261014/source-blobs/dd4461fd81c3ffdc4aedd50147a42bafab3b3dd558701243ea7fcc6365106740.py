"""Bounded independent source/metadata review. No payload imports or execution."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PREP = ROOT / '.runtime/jamalt-discovery-successor-launch-preparation'
PACK = PREP / 'sealed-family'
PRIOR = ROOT / 'development/jamalt-queued-pair-current126-candidate'
held = {}


def stamp(p):
    s=p.lstat()
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def ancestry(p):
    rows=[]
    for a in reversed(p.parents):
        s=a.lstat()
        assert stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode)
        assert not getattr(s,'st_file_attributes',0)&0x400
        rows.append((str(a),s.st_dev,s.st_ino,s.st_mode))
    return tuple(rows)


def read(p):
    p=Path(p);before=stamp(p);parents=ancestry(p)
    assert p.resolve()==p and stat.S_ISREG(before[2]) and before[3]==1
    assert 0<=before[4]<=16*1024**2
    with p.open('rb') as f:
        first=os.fstat(f.fileno());fd=(first.st_dev,first.st_ino,first.st_mode,first.st_nlink,first.st_size,first.st_mtime_ns,first.st_ctime_ns)
        assert fd[:6]==before[:6]
        raw=f.read(before[4]+1)
        last=os.fstat(f.fileno())
        assert fd==(last.st_dev,last.st_ino,last.st_mode,last.st_nlink,last.st_size,last.st_mtime_ns,last.st_ctime_ns)
    assert len(raw)==before[4] and stamp(p)==before and ancestry(p)==parents
    captured=(before,parents,raw)
    if p in held:assert held[p]==captured
    else:held[p]=captured
    return raw


def ref(name,raw):
    return {'path':str(name),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def local_ref(p):
    return ref(p.relative_to(ROOT).as_posix(),read(p))


def funcs(raw):
    return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}


def constants(raw):
    result={}
    for n in ast.parse(raw).body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            try:result[n.targets[0].id]=ast.literal_eval(n.value)
            except (ValueError,TypeError):pass
    return result


def main():
    association= json.loads(read(PREP/'SEALED-SOURCE-ASSOCIATION.json'))
    assert local_ref(PREP/'SEALED-SOURCE-ASSOCIATION.json')['sha256']=='c8fea65f340b1489c7ede69cd9a47d644506bb85fb6a595c5a73496f3ff9286f'
    family=association['family_root'];cloud=PurePosixPath('/workspaces/djai-engine')
    transfers={r['destination']['path']:r for r in association['transfer_allowlist']}
    assert len(transfers)==20
    rawzip=read(ROOT/association['archive_reference']['path'])
    assert ref(association['archive_reference']['path'],rawzip)==association['archive_reference']
    packets={}
    with zipfile.ZipFile(io.BytesIO(rawzip)) as z:
        names=[str(PurePosixPath(n).relative_to(family)) for n in transfers]
        assert len(z.namelist())==len(set(z.namelist()))==20 and sorted(z.namelist())==sorted(names)
        assert z.testzip() is None
        for n,t in transfers.items():
            raw=read(ROOT/t['local']);name=str(PurePosixPath(n).relative_to(family));info=z.getinfo(name)
            assert not info.is_dir() and not stat.S_ISLNK(info.external_attr>>16)
            assert z.read(name)==raw and info.file_size==len(raw)
            assert ref(n,raw)==t['destination']
            packets[name]=raw
            if name.endswith('.py'):ast.parse(raw)
    assert sum(map(len,packets.values()))==666307
    freeze=json.loads(packets['SOURCE-FREEZE.json']);rows=freeze['owned_files']+freeze['external_files']
    by_path={r['path']:r for r in rows}
    assert len(rows)==len(by_path)==590 and len(freeze['owned_files'])==18 and len(freeze['external_files'])==572
    assert ref(family+'/SOURCE-FREEZE.json',packets['SOURCE-FREEZE.json'])==association['freeze_reference']
    assert set(r['path'] for r in freeze['owned_files'])==set(transfers)-{family+'/SOURCE-FREEZE.json',family+'/dispatch_once.py'}
    for row in freeze['owned_files']:assert row==transfers[row['path']]['destination']
    pending=[];relative_count=0;absolute_count=0
    for row in freeze['external_files']:
        if PurePosixPath(row['path']).is_absolute():
            absolute_count+=1
            continue
        actual=local_ref(ROOT/row['path'])
        if actual!=row:
            assert row['path']=='development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json'
            assert row['sha256']=='ee93fd8b1d4c7311e4d3e651bb2d6e919accce1795388a83820e3e492c4e537a'
            assert actual['sha256']=='3542479e67c2f701d85ac9b50ff2f30ada9bf44ee3b4bf8188eb021d79edbec0'
            projected=ROOT/'.runtime/discovery-current-ci-integration-preparation/proposed'/row['path']
            assert ref(row['path'],read(projected))==row
            pending.append({'expected_cloud_and_proposed_reference':row,'observed_local_reference':actual,
                            'projected_source_reference':local_ref(projected)})
        else:relative_count+=1

    a=json.loads(packets['CURRENT-ADMISSION.json']);codes=json.loads(packets['CODE-PINS.json'])
    epoch=json.loads(packets['CURRENT-EPOCH.json']);runtime=json.loads(packets['RUNTIME-QUALIFICATIONS.json'])
    command=json.loads(packets['COMMAND-MANIFEST.json']);protocol=json.loads(packets['FIXED-PROTOCOL.json'])
    limits={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert command['limits']==a['pair_scope']['original_limits']==limits
    assert command['argv']==association['supervisor_argv']==[str(cloud/'.venv/bin/python'),family+'/supervisor_candidate.py','--jam-alt-launcher']
    assert command['duration_seconds']==60 and command['maximum_renders']==2 and command['maximum_attempts']==1
    assert command['render_reserve_seconds']==90 and command['additional_outer_guard'] is False and command['retry'] is False
    assert command['supervisor_sets_cpu_threads']==dict(OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
    assert command['original_assets']==protocol['source_rows']
    assert len(protocol['source_rows'])==2
    assert command['reservation_path']==family+'/ATTEMPT.json'
    for name in ('publisher_reference.py','scorer_candidate.py','FIXED-PROTOCOL.json','PAIR-PINS.json'):
        assert packets[name]==read(PRIOR/name)
    driver=packets['driver_candidate.py'];prior_driver=read(PRIOR/'driver_candidate.py')
    assert driver.replace(b"ROOT = Path('/workspaces/djai-engine')",b'ROOT = HERE.parents[1]',1)==prior_driver
    supervisor=packets['supervisor_candidate.py'];prior_supervisor=read(PRIOR/'supervisor_candidate.py')
    normalized=supervisor.replace(b"PROJECT_ROOT = Path('/workspaces/djai-engine')",b'PROJECT_ROOT = Path(__file__).resolve().parents[2]',1)
    normalized=normalized.replace(b"Path('/tmp/djai-jamalt-discovery-verification')",b"root/'.runtime/verification'")
    normalized=normalized.replace(b"Path('/tmp/djai-jamalt-discovery-temp')",b"root/'.runtime/temp'")
    assert normalized==prior_supervisor
    changes={}
    for name in ('child_candidate.py','launcher_candidate.py'):
        old=read(PREP/'proposed'/name) if name=='child_candidate.py' else read(PRIOR/name)
        before,after=funcs(old),funcs(packets[name]);assert set(before)==set(after)
        changes[name]=[n for n in before if before[n]!=after[n]]
    assert changes=={'child_candidate.py':['_admit_default_release'],'launcher_candidate.py':['_confined','_driver']}
    before,after=funcs(read(PREP/'proposed/supervisor_candidate.py')),funcs(supervisor)
    assert before==after
    operator=packets['dispatch_once.py'];opconst=constants(operator)
    prior_operator=read(ROOT/association['immutable_original_operator_reference']['path'])
    for name in ('parents','fields','read','interpreter_alias'):
        assert funcs(operator)[name]==funcs(prior_operator)[name]
    assert opconst['FAMILY']==family and opconst['ATTEMPT']==command['attempt_id']
    assert (opconst['FREEZE_BYTES'],opconst['FREEZE_SHA'])==tuple(association['freeze_reference'][k] for k in ('bytes','sha256'))
    childconst=constants(packets['child_candidate.py']);launcherconst=constants(packets['launcher_candidate.py'])
    for const,name in [('LAUNCHER_PIN','launcher_candidate.py'),('CURRENT_ADMISSION_PIN','CURRENT-ADMISSION.json'),('ALIAS_CONTROLLER_PIN','supervisor_candidate.py')]:
        assert childconst[const]==tuple(transfers[family+'/'+name]['destination'][k] for k in ('bytes','sha256'))
    assert launcherconst['CODE_PINS_PIN']==tuple(transfers[family+'/CODE-PINS.json']['destination'][k] for k in ('bytes','sha256'))
    assert set(launcherconst['FIXED_TMP_SOURCE_PATHS'])=={family+'/'+n for n in ('driver_candidate.py','publisher_reference.py','scorer_candidate.py')}
    assert a['driver_reference']==transfers[family+'/driver_candidate.py']['destination']
    assert a['runtime_qualification_input_reference']==freeze['runtime_qualification_input_reference']==transfers[family+'/RUNTIME-QUALIFICATIONS.json']['destination']
    assert runtime['source_admission_subject']==family+'/CURRENT-ADMISSION.json'
    assert all(by_path[n]==r and n==r['path'] and n.startswith('/tmp/') for n,r in a['exact_tmp_references'].items())
    assert len(a['exact_tmp_references'])==265
    members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
    tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    assert len(members)==116 and len(tests)==126
    assert members==freeze['production_members']==codes['production_source_members']==epoch['production_source_members']
    assert tests==freeze['permanent_test_members']==codes['permanent_test_members']==epoch['permanent_test_members']
    current={r['path']:r for r in epoch['rows']};assert len(current)==242
    for n in members+tests:
        assert current[n]==by_path[n]==local_ref(ROOT/n)
        assert codes['files' if n in members else 'permanent_test_files'][n]=={k:current[n][k] for k in ('bytes','sha256')}
    queued=json.loads(read(ROOT/a['historical_queued_code_inventory_reference']['path']))
    assert queued['files']['src/djai/automatic_analysis.py']=={'bytes':77008,'sha256':'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb'}
    assert codes['files']['src/djai/automatic_analysis.py']=={'bytes':85159,'sha256':'2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'}
    assert local_ref(PRIOR/'SOURCE-FREEZE.json')==association['historical_queued318_immutable_reference']
    roles={};guard_rows=[]
    for role,contract in a['actual_qualification_contract'].items():
        qsource=ROOT/association['qualification_original_local_references'][role]['path']
        qraw=read(qsource);assert local_ref(qsource)==association['qualification_original_local_references'][role]
        assert ref(contract['qualification_reference']['path'],qraw)==contract['qualification_reference']==runtime['qualifications'][role]
        q=json.loads(qraw)
        assert (q['schema'],q['status'])==(contract['schema'],contract['status'])
        for requirement in contract['required_equalities']:
            value=q
            for k in requirement['keys']:value=value[k]
            assert value==requirement['value'],(role,requirement['keys'])
        assert q['original_cloud_records']==contract['original_cloud_records']
        refs=[contract['qualification_reference'],*contract['original_cloud_records'].values(),*contract['supplementary_json_references'],*contract.get('mirror_source_rows',[])]
        for row in refs:
            assert by_path[row['path']]==row
            if PurePosixPath(row['path']).is_absolute() and not PurePosixPath(row['path']).is_relative_to(cloud):
                assert a['exact_tmp_references'][row['path']]==row
        raw_records={}
        if role=='canonical_queue_ten_history':
            archive=read(ROOT/q['archive']['path']);assert ref(q['archive']['path'],archive)==q['archive']
            with zipfile.ZipFile(io.BytesIO(archive)) as z:
                assert z.testzip() is None
                for key,row in q['original_cloud_records'].items():
                    matches=[z.read(n) for n in z.namelist() if z.getinfo(n).file_size==row['bytes'] and hashlib.sha256(z.read(n)).hexdigest()==row['sha256']]
                    assert matches and all(x==matches[0] for x in matches)
                    raw_records[key]=matches[0]
        else:
            transports=q['local_transport_records']
            lookup={'guard':'result.json','junit':'tests.xml','stdout':'stdout.txt','stderr':'stderr.txt'}
            for key,row in q['original_cloud_records'].items():
                local=transports[lookup.get(key,key)];raw=read(ROOT/local['path'])
                assert ref(local['path'],raw)==local and ref(row['path'],raw)==row
                raw_records[key]=raw
        g=json.loads(raw_records[contract['guard_key']])
        assert g['status']=='complete' and g['returncode']==0 and g['limits']==limits and g['source_inventory_unchanged'] is True
        source_codes=queued if role=='canonical_queue_ten_history' else codes
        expected_hashes={str(PurePosixPath(contract['guard_source_root'])/n):source_codes['files'][n]['sha256'] for n in members}
        assert g['source_hashes_at_launch']==expected_hashes
        assert g['command']==contract['command']
        assert '--basetemp='+contract['scratch'] in g['command']
        assert '--junitxml='+contract['original_cloud_records'][contract['xml_key']]['path'] in g['command']
        for key in ('stdout','stderr'):
            assert g[key+'_sha256']==hashlib.sha256(raw_records[contract[key+'_key']]).hexdigest()
        roles[role]={'qualification_reference':contract['qualification_reference'],
                     'required_predicates_checked':len(contract['required_equalities']),
                     'original_raw_roles_checked':sorted(raw_records),
                     'launch_source_mapping_exact':True,'historical_only':contract['historical_only'],
                     'execution_root':contract['guard_source_root']}
        guard_rows.append(contract['original_cloud_records'][contract['guard_key']])
        if role=='canonical_full_suite':
            mirror=PurePosixPath(contract['guard_source_root'])
            assert contract['mirror_source_rows']==[dict(current[n],path=str(mirror/n)) for n in members+tests]
        if role=='canonical_pyin_twenty_eight':
            setup=q['source_association_reference'];assert codes['strict_pyin_setup_files'][setup['path']]=={k:setup[k] for k in ('bytes','sha256')}
            proposed=ROOT/'.runtime/discovery-current-ci-integration-preparation/proposed'/setup['path']
            parsed=json.loads(read(proposed));assert ref(setup['path'],read(proposed))==setup
            associated={**parsed['production_epochs']['integrated']['files'],**parsed['permanent_test_epochs']['integrated']['files']}
            assert all(associated[n]==current[n] for n in members+tests)
    assert set(roles)=={'canonical_queue_ten_history','canonical_discovery_ten','canonical_full_suite','canonical_pyin_twenty_eight'}
    for path in list(held):read(path)
    assert members==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
    assert tests==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    result={'schema':'jamalt-discovery-natural-family-independent-source-review-v1',
      'status':'CLEAR_SOURCE_SETUP_ONLY_SINGLE_ROOT_DISPATCH_REMAINS_UNEXECUTED',
      'findings':[], 'association_reference':local_ref(PREP/'SEALED-SOURCE-ASSOCIATION.json'),
      'archive_reference':association['archive_reference'],'freeze_reference':association['freeze_reference'],
      'operator_reference':association['operator_reference'],'admission_reference':association['admission_reference'],
      'checks':{'packet_members':20,'packet_payload_bytes':666307,'zip_names_crc_full_payloads_exact':True,
       'freeze_rows':590,'owned':18,'external':572,'local_relative_external_exact':relative_count,
       'absolute_cloud_rows_not_locally_rehashed':absolute_count,'original_local_files_held_before_after':len(held),
       'whole_canonical_sources':116,'whole_permanent_tests':126,'full_current_epoch':242,
       'strict_local_setup_pending_root_install':pending,'exact_tmp_metadata_and_source_refs':265,
       'all_four_actual_qualification_roles':roles,'all_four_original_guards':guard_rows,
       'operator_original_four_read_owner_helpers_ast_exact':True,
       'driver_only_root_assignment_diff_entire_original_reconstructs':True,
       'supervisor_only_fixed_root_output_temp_literal_diffs_entire_original_reconstructs':True,
       'changed_functions_vs_retained_TMP_and_original_loader':changes,
       'publisher_scorer_protocol_pair_full_original_bytes_exact':True},
      'source_assessment':[
       'The original queued driver processing, analysis/planning/selection/render/oracles and prediction-before-reference order are unchanged.',
       'The single original supervisor issues600 seconds once, preserves90-second analysis render reserve through unchanged driver/canonical budget,3072MiB/256MiB/1536MiB and CPU2.',
       'The launcher accepts only the three literal relocated source paths; child and operator admit other TMP records only by exact frozen path/size/hash.',
       'Current discovery10, strict28 and full116126 mirror evidence are explicit; old queued318 source77008 and queue10 remain historical with unchanged selected test only.',
       'Fullsuite mirror source242 is compared against current canonical242, retaining actual mirror path semantics and no canonical-path relabel.',
       'Before exec, operator holds every frozen source/metadata original, exact interpreter alias and one-use xb reservation through final stdout/readback/FD/source/member reproof.',
       'Source-resolved packet and qualification joins have no additional concrete API or setup blocker in this review.'],
      'root_runtime_obligations':[
       'Install only exact20 family leaves at declared TMP paths; do not overwrite a prior family/reservation.',
       'Root operator must establish fresh real cloud leaf/ancestor/interpreter proofs; this local review does not establish current cloud continuity.',
       'Required cloud strict pYIN association must match ee93; local3542 predecessor is explicitly pending root23 installation, never treated as actual current.',
       'Invoke only declared original supervisor argv once; retain complete or honest unsupported/failed records without retries.'],
      'limits':limits,'source_only':True,'target_imports':False,'numerical_execution':False,'cloud_actions':False,
      'natural_acceptance':False,'ci_acceptance':False,'merge_clearance':False,
      'review_script_reference':local_ref(Path(__file__).resolve())}
    raw=(json.dumps(result,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    dest=HERE/'SOURCE-REVIEW.json'
    with dest.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    assert dest.read_bytes()==raw
    print(json.dumps(ref(dest.relative_to(ROOT).as_posix(),raw)))


if __name__=='__main__':main()
