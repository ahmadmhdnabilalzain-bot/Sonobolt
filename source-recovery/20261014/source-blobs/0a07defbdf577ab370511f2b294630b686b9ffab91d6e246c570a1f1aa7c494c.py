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
PACK = PREP / 'fresh-prerequisites-family'
OLD = PREP / 'sealed-family'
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
    association_path=PREP/'FRESH-PREREQUISITES-SOURCE-ASSOCIATION.json'
    association=json.loads(read(association_path))
    assert local_ref(association_path)['sha256']=='cca07802a000f4d1073baa97c947e58923f3caf4935b922c4610b10768ef8ca4'
    for key in ('predecessor_association_reference','predecessor_unreserved_actual_failure_reference','prerequisite_loss_inventory_reference','historical_queued318_immutable_reference'):
        r=association[key];assert local_ref(ROOT/r['path'])==r
    oldassociation=json.loads(read(PREP/'SEALED-SOURCE-ASSOCIATION.json'))
    assert local_ref(ROOT/oldassociation['archive_reference']['path'])==oldassociation['archive_reference']
    for r in oldassociation['transfer_allowlist']:
        assert ref(r['destination']['path'],read(ROOT/r['local']))==r['destination']
    family=association['family_root'];oldfamily=oldassociation['family_root']
    cloud=PurePosixPath('/workspaces/djai-engine')
    assert family=='/tmp/djai-jamalt-discovery-family-768024a08a574d5297ea3adfdc80a6ae'
    assert association['attempt_id']=='ed519618f8f648c79dba39b06dfc69d3'
    transfers={r['destination']['path']:r for r in association['transfer_allowlist']}
    assert len(transfers)==association['transfer_files']==20
    archive=read(ROOT/association['archive_reference']['path'])
    assert ref(association['archive_reference']['path'],archive)==association['archive_reference']
    packets={}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        names=[str(PurePosixPath(n).relative_to(family)) for n in transfers]
        assert len(z.namelist())==len(set(z.namelist()))==20 and sorted(z.namelist())==sorted(names)
        assert z.testzip() is None
        for path,t in transfers.items():
            raw=read(ROOT/t['local']);name=str(PurePosixPath(path).relative_to(family));info=z.getinfo(name)
            assert not info.is_dir() and not stat.S_ISLNK(info.external_attr>>16)
            assert z.read(name)==raw and info.file_size==len(raw) and ref(path,raw)==t['destination']
            packets[name]=raw
    assert sum(map(len,packets.values()))==association['transfer_bytes']==825183
    unchanged=['driver_candidate.py','supervisor_candidate.py','publisher_reference.py','scorer_candidate.py','FIXED-PROTOCOL.json','PAIR-PINS.json','SOURCE-PINS.json','HISTORICAL-QUEUED-BASELINE.json']
    for n in unchanged:assert packets[n]==read(OLD/n)
    allowed={'child_candidate.py':{'LAUNCHER_RELATIVE','LAUNCHER_PIN','CURRENT_ADMISSION_PIN'},
             'launcher_candidate.py':{'CODE_PINS_PIN','FIXED_TMP_SOURCE_PATHS','DRIVER_RELATIVE'},
             'dispatch_once.py':{'FAMILY','FREEZE_BYTES','FREEZE_SHA','ATTEMPT'}}
    for name in [n for n in packets if n.endswith('.py')]:
        old=read(OLD/name);new=packets[name]
        assert funcs(old)==funcs(new),name
        def stripped(raw):
            tree=ast.parse(raw)
            tree.body=[n for n in tree.body if not (isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in allowed.get(name,set()))]
            return ast.dump(tree,include_attributes=False)
        assert stripped(old)==stripped(new),name
    freeze=json.loads(packets['SOURCE-FREEZE.json']);rows=freeze['owned_files']+freeze['external_files'];by_path={r['path']:r for r in rows}
    assert len(rows)==len(by_path)==freeze['row_count']==association['source_freeze_rows']==594
    assert len(freeze['owned_files'])==18 and len(freeze['external_files'])==576
    assert ref(family+'/SOURCE-FREEZE.json',packets['SOURCE-FREEZE.json'])==association['freeze_reference']
    assert set(r['path'] for r in freeze['owned_files'])==set(transfers)-{family+'/SOURCE-FREEZE.json',family+'/dispatch_once.py'}
    for row in freeze['owned_files']:assert row==transfers[row['path']]['destination']
    relative=[];absolute=[]
    for row in freeze['external_files']:
        if PurePosixPath(row['path']).is_absolute():absolute.append(row)
        else:assert local_ref(ROOT/row['path'])==row;relative.append(row)
    assert len(relative)==308 and len(absolute)==268
    a=json.loads(packets['CURRENT-ADMISSION.json']);oa=json.loads(read(OLD/'CURRENT-ADMISSION.json'))
    codes=json.loads(packets['CODE-PINS.json']);epoch=json.loads(packets['CURRENT-EPOCH.json'])
    runtime=json.loads(packets['RUNTIME-QUALIFICATIONS.json']);command=json.loads(packets['COMMAND-MANIFEST.json'])
    protocol=json.loads(packets['FIXED-PROTOCOL.json'])
    limits={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert command['limits']==a['pair_scope']['original_limits']==limits
    assert command['argv']==association['supervisor_argv']==[str(cloud/'.venv/bin/python'),family+'/supervisor_candidate.py','--jam-alt-launcher']
    assert command['duration_seconds']==60 and command['maximum_renders']==2 and command['maximum_attempts']==1
    assert command['render_reserve_seconds']==90 and command['additional_outer_guard'] is False and command['retry'] is False
    assert command['supervisor_sets_cpu_threads']==dict(OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
    assert command['original_assets']==protocol['source_rows'] and len(protocol['source_rows'])==2
    assert command['reservation_path']==family+'/ATTEMPT.json' and command['attempt_id']==association['attempt_id']
    opconst=constants(packets['dispatch_once.py']);childconst=constants(packets['child_candidate.py']);lc=constants(packets['launcher_candidate.py'])
    assert opconst['FAMILY']==family and opconst['ATTEMPT']==command['attempt_id']
    assert (opconst['FREEZE_BYTES'],opconst['FREEZE_SHA'])==tuple(association['freeze_reference'][k] for k in ('bytes','sha256'))
    assert association['operator_reference']==ref(family+'/dispatch_once.py',packets['dispatch_once.py'])
    assert association['one_use_operator_argv']==[str(cloud/'.venv/bin/python'),'-I','-B',family+'/dispatch_once.py','--operator-bytes','9165','--operator-sha256',association['operator_reference']['sha256']]
    assert childconst['LAUNCHER_RELATIVE']==family+'/launcher_candidate.py'
    for constant,n in [('LAUNCHER_PIN','launcher_candidate.py'),('CURRENT_ADMISSION_PIN','CURRENT-ADMISSION.json'),('ALIAS_CONTROLLER_PIN','supervisor_candidate.py')]:
        assert childconst[constant]==tuple(transfers[family+'/'+n]['destination'][k] for k in ('bytes','sha256'))
    assert lc['CODE_PINS_PIN']==tuple(transfers[family+'/CODE-PINS.json']['destination'][k] for k in ('bytes','sha256'))
    assert set(lc['FIXED_TMP_SOURCE_PATHS'])=={family+'/'+n for n in ('driver_candidate.py','publisher_reference.py','scorer_candidate.py')}
    assert lc['DRIVER_RELATIVE']==family+'/driver_candidate.py'
    assert a['driver_reference']==transfers[family+'/driver_candidate.py']['destination']
    assert a['runtime_qualification_input_reference']==freeze['runtime_qualification_input_reference']==transfers[family+'/RUNTIME-QUALIFICATIONS.json']['destination']
    assert runtime['source_admission_subject']==family+'/CURRENT-ADMISSION.json'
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
    assert a['actual_qualification_contract']['canonical_queue_ten_history']==oa['actual_qualification_contract']['canonical_queue_ten_history']
    oldfreeze=json.loads(read(OLD/'SOURCE-FREEZE.json'))
    oldabsolute={r['path']:r for r in oldfreeze['external_files'] if PurePosixPath(r['path']).is_absolute()}
    for p,row in a['exact_tmp_references'].items():assert p==row['path'] and p.startswith('/tmp/') and by_path[p]==row
    assert len(a['exact_tmp_references'])==269
    raw_associations={}
    for item in association['original_records_local_reproof']:
        local=item['retained_local'];original=item['original'];raw=read(ROOT/local['path'])
        assert ref(local['path'],raw)==local and ref(original['path'],raw)==original
        raw_associations[original['path']]=raw
    roles={};mirrors={}
    expected_q_sha={'canonical_discovery_ten':'175596414f1acb2bb18cfdbac29724aab952ff6f0c3a5709ac5b9ab836687b2f',
                   'canonical_full_suite':'c55a07dc5817f1ef1d815f689a1a03b784ebb640a4b29f1d6baaafcf8bbfbf5c',
                   'canonical_pyin_twenty_eight':'a889a466eeaf5a04be970be8de5646e5130403b4be4e8ed257ae1dbde73649d8',
                   'canonical_queue_ten_history':'f50e527f81ea600322889f827e42319b0b831e7338f6f0cd225d1c51ba8305e5'}
    for role,c in a['actual_qualification_contract'].items():
        qr=association['qualification_original_local_references'][role];raw=read(ROOT/qr['path'])
        assert local_ref(ROOT/qr['path'])==qr and qr['sha256']==expected_q_sha[role]
        assert ref(c['qualification_reference']['path'],raw)==c['qualification_reference']==runtime['qualifications'][role]
        q=json.loads(raw);assert (q['schema'],q['status'])==(c['schema'],c['status'])
        for requirement in c['required_equalities']:
            value=q
            for k in requirement['keys']:value=value[k]
            assert value==requirement['value'],(role,requirement['keys'])
        assert q['original_cloud_records']==c['original_cloud_records']
        for row in [c['qualification_reference'],*c['original_cloud_records'].values(),*c['supplementary_json_references'],*c.get('mirror_source_rows',[])]:
            assert by_path[row['path']]==row
        if role=='canonical_queue_ten_history':
            assert c['historical_only'] is True
            # Unchanged original guard associations were independently qualified previously.
            continue
        assert c['historical_only'] is False
        raw_records={key:raw_associations[row['path']] for key,row in c['original_cloud_records'].items()}
        g=json.loads(raw_records[c['guard_key']])
        assert g['status']=='complete' and g['returncode']==0 and g['limits']==limits and g['source_inventory_unchanged'] is True
        assert g['source_hashes_at_launch']=={str(PurePosixPath(c['guard_source_root'])/n):codes['files'][n]['sha256'] for n in members}
        assert g['command']==c['command'] and '--basetemp='+c['scratch'] in g['command']
        assert '--junitxml='+c['original_cloud_records'][c['xml_key']]['path'] in g['command']
        for key in ('stdout','stderr'):assert g[key+'_sha256']==hashlib.sha256(raw_records[c[key+'_key']]).hexdigest()
        for row in c['supplementary_json_references']:assert ref(row['path'],raw_associations[row['path']])==row
        roles[role]={'qualification_reference':c['qualification_reference'],'guard_reference':c['original_cloud_records'][c['guard_key']],'required_equalities':len(c['required_equalities']),'original_raw_and_supplementary_records_locally_exact':True}
        if role=='canonical_full_suite':
            assert c['mirror_source_rows']==[dict(current[n],path=str(PurePosixPath(c['guard_source_root'])/n)) for n in members+tests]
            mirrors={r['path']:r for r in c['mirror_source_rows']}
        else:assert q['fresh_execution_requires_historical_installer_receipt'] is False and q['new_installation_performed'] is False
    assert len(roles)==3 and len(mirrors)==242
    newabsolute={r['path']:r for r in absolute if r['path'] not in oldabsolute}
    gone=set(oldabsolute)-set(r['path'] for r in absolute)
    assert len(gone)==260 and len(newabsolute)==264
    assert all(path in raw_associations or path in mirrors for path in newabsolute)
    assert not any(path in by_path for path in gone)
    assert set(a['exact_tmp_references'])=={p for p in by_path if PurePosixPath(p).is_absolute() and not PurePosixPath(p).is_relative_to(cloud) and (p in newabsolute or '/qualifications/' in p or p.endswith('/CURRENT-EPOCH.json') or p==family+'/RUNTIME-QUALIFICATIONS.json')}
    for path in list(held):read(path)
    assert members==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
    assert tests==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    result={'schema':'jamalt-discovery-fresh-prerequisites-independent-source-review-v1','status':'CLEAR_SOURCE_SETUP_ONLY_ONE_ROOT_NATURAL_DISPATCH_UNEXECUTED','findings':[],
      'association_reference':local_ref(association_path),'archive_reference':association['archive_reference'],'freeze_reference':association['freeze_reference'],'operator_reference':association['operator_reference'],'admission_reference':association['admission_reference'],
      'predecessor_association_reference':association['predecessor_association_reference'],'predecessor_unreserved_failure_reference':association['predecessor_unreserved_actual_failure_reference'],
      'checks':{'packet_members':20,'packet_payload_bytes':825183,'all_zip_paths_crc_payloads_exact':True,'freeze_rows':594,'owned_rows':18,'external_rows':576,'local_external_rows_exact':308,'absolute_external_rows':268,'old_missing_external_rows_removed':260,'fresh_native_external_rows':264,'fresh_mirror_rows_equal_current_source':242,'current_production_members':116,'permanent_python_members':126,'whole242_local_bytes_and_membership_reproved':True,'all_payload_function_ASTs_and_nonallowed_top_level_ASTs_exact':True,'unchanged_whole_payloads':unchanged,'four_qualification_roles':list(a['actual_qualification_contract']),'fresh_qualification_associations':roles,'old_queue_77008_history_contract_literal_unchanged':True,'current_source_85159_separately_admitted':True,'no_historical_installation_in_fresh_prerequisites':True,'exact_TMP_reference_allowlist_count':269,'no_generic_TMP_admission':True,'fixed_assets_duration_renders_and_limits_unchanged':True,'one_use_reservation_original_FD_and_terminal_reproof_unchanged':True,'preserved_old590_payloads_association_and_archive_exact':True},
      'limits':limits,'duration_seconds':60,'render_reserve_seconds':90,'maximum_renders':2,'maximum_attempts':1,'cpu_threads':2,
      'review_scope':'Independent stdlib source, AST, ZIP, JSON and local original-byte/physical/ancestor inspection only. Fresh raw qualifications are independently earned. No cloud existence/physical proof asserted locally; the root one-use operator must re-prove every native cloud row before reservation and exec. No original missing path was recreated. Old failed preflight remains failed and unreserved.',
      'no_target_imports':True,'no_tests_or_numerics':True,'no_cloud_calls':True,'natural_acceptance':False,'activation':False,'merge_clearance':False}
    out=HERE/'FRESH-PREREQUISITES-SOURCE-REVIEW.json'
    body=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
    with out.open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
    assert read(out)==body
    for path in list(held):read(path)
    print(json.dumps(ref(out.relative_to(ROOT).as_posix(),body)))


if __name__=='__main__':main()
