"""Root-only timing metadata composition; no decoder, model, test or annotation evaluation.
Preserve original timing20609 rows and old ART roles; new extent411/control evidence pending.
Separate300 metadata allowance never resets a later original600 numerical grant.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib.machinery
import importlib.metadata
import json
import math
import os
from pathlib import Path
import signal
import stat
import time
import xml.etree.ElementTree as ET

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT/'development/artbeat-timing-extent-runtime-composition-candidate'
FAMILY = ROOT/'development/artbeat-timing-diagnostic-extent-candidate/implementation'
OLD = ROOT/'.runtime/cloud-reports/artbeat-timing-diagnostic-runtime-admission.json'
OLD_PIN = (7850636,'557f1438393e29cf2cc2d711f5d678de852d790e74644c35cb3c6880f5842831')
ART_REF = dict(path=str(ROOT/'.runtime/cloud-reports/artbeat-eight-runtime-admission1.json'),bytes=7807134,sha256='086e4776d680dce0ec763de4543f24c36b46fa2652589881fe248ba774f96e67')
AUDIT_PIN = (79561,'d87ca6dc9e5467142e617250f85288d19668d6bb474029134099e2cd689202d7')
HELPER_PIN = (22832,'d1a27921206f7ae296a0153b9adbcb73b33c6d0f1e2660b97a7bda8537e921b4')
CONTROLS = ROOT/'.runtime/cloud-reports/artbeat-timing-extent-runtime-composition-selection.json'
# Bind only the newly qualified extent8; predecessor timing8 stays history.
QUALIFICATION = ROOT/'.runtime/timing-extent411-controls-actual/QUALIFIED.json'
QUALIFICATION_PIN = (7897,'adb8b701cdb0abda916e6c8922c9d06563729d8b897c73c2f94bb9250dd47e06')
QUALIFICATION_SCHEMA = 'artbeat-timing-diagnostic-eight-controls-actual-qualification-v1'
OUTPUT = ROOT/'.runtime/cloud-reports/artbeat-timing-diagnostic-extent-runtime-admission.json'
LIMITS = dict(process_tree_mib=3072,available_floor_mib=256,deadline_seconds=600,minimum_launch_mib=1536)
START = None
CLOCK = time.monotonic

def deadline():
    elapsed = CLOCK()-START
    if not math.isfinite(elapsed) or not 0 <= elapsed < 300:
        raise TimeoutError('Separate metadata300s allowance expired')
    return elapsed


def expired(*unused):
    raise TimeoutError('Separate metadata300s allowance expired')


def early_stamp(path):
    value = path.lstat()
    if (not path.is_absolute() or path.resolve() != path or path.is_symlink()
            or not stat.S_ISREG(value.st_mode) or value.st_nlink != 1):
        raise ValueError('Original physical single-link source required')
    parents = []
    for parent in path.parents:
        item = parent.lstat()
        if parent.resolve() != parent or parent.is_symlink() or not stat.S_ISDIR(item.st_mode):
            raise ValueError('Original physical source ancestry required')
        parents.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return ((value.st_dev,value.st_ino,value.st_mode,value.st_nlink,value.st_size,
             value.st_mtime_ns,value.st_ctime_ns),tuple(parents))


def early_read(path, expected):
    deadline()
    original = early_stamp(path)
    if not 0 <= expected[0] <= 16*1024**2 or original[0][4] != expected[0]:
        raise ValueError('Bounded exact source size required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        before = os.fstat(stream.fileno())
        stamp = lambda v:(v.st_dev,v.st_ino,v.st_mode,v.st_nlink,v.st_size,v.st_mtime_ns,v.st_ctime_ns)
        if stamp(before) != original[0]:
            raise ValueError('Opened source is not original pathname identity')
        raw = stream.read(expected[0]+1)
        if stamp(os.fstat(stream.fileno())) != original[0]:
            raise ValueError('Original opened source changed')
    if early_stamp(path) != original or (len(raw),hashlib.sha256(raw).hexdigest()) != expected:
        raise ValueError('Original source bytes or physical identity changed')
    deadline()
    return raw,original


def relative_row(row):
    path = Path(row['path'])
    if path.is_absolute() or '..' in path.parts or '\\' in row['path']:
        raise ValueError('Finite repository-relative source authority required')
    return dict(path=str(ROOT/path),bytes=row['bytes'],sha256=row['sha256'])


def verify_membership(old, retained):
    for name,original in old['distribution_closure'].items():
        deadline()
        actual = importlib.metadata.distribution(name)
        rows = sorted((str(p),str(Path(actual.locate_file(p)).resolve()))
            for p in actual.files or ()
            if not str(p).endswith(('.pyc','.pyo')) and '__pycache__' not in str(p))
        expected = sorted((r['record_member'],r['resolved_path']) for r in original['members'])
        if actual.version != original['version'] or rows != expected or any(p not in retained for _,p in rows):
            raise ValueError('Original complete RECORD membership changed: '+name)
    for name,original in old['fingerprint_metadata'].items():
        try:
            actual = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            if original['status'] != 'missing':
                raise ValueError('Original metadata state changed: '+name)
            continue
        paths = [p for p in actual.files or () if str(p).endswith('.dist-info/METADATA')]
        if (original['status'] != 'present' or actual.version != original['version']
                or len(paths) != 1
                or str(Path(actual.locate_file(paths[0])).resolve()) != original['metadata_path']
                or original['metadata_path'] not in retained):
            raise ValueError('Original fingerprint metadata changed: '+name)
    for name,origin in old['import_roots'].items():
        spec = importlib.machinery.PathFinder.find_spec(name)
        if (spec is None or spec.origin is None
                or str(Path(spec.origin).resolve()) != origin or origin not in retained):
            raise ValueError('Original import origin changed: '+name)


def verify_controls(selection, retained, h, admitted_sources, manifest):
    if (selection.get('schema') != 'artbeat-timing-extent-runtime-composition-selection-v1'
            or selection.get('status') != 'root_selected_actual_eight_extent_controls'
            or selection.get('diagnostic_source_freeze') != dict(path=str(FAMILY/'SOURCE-EXTENT-FREEZE.json'),bytes=AUDIT_PIN[0],sha256=AUDIT_PIN[1])
            or set(selection.get('records',{})) != {'guard','stdout','stderr','junit'}
            or selection.get('qualification_reference') != dict(path=str(QUALIFICATION),bytes=QUALIFICATION_PIN[0],sha256=QUALIFICATION_PIN[1])):
        raise ValueError('Exact actual timing8/source/independent qualification required')
    refs = selection['records']
    for row in [*refs.values(),selection['qualification_reference']]:
        if (not isinstance(row,dict) or set(row) != {'path','bytes','sha256'}
                or type(row['bytes']) is not int or not 0 <= row['bytes'] <= 2*1024**2
                or not Path(row['path']).is_relative_to(ROOT)):
            raise ValueError('Bounded original actual control metadata required')
        h['retain'](row['path'],retained,row)
    guard = h['read_json'](refs['guard'],retained)
    command = manifest['argv'][manifest['argv'].index('--')+1:]
    if (guard.get('status') != 'complete' or guard.get('returncode') != 0
            or guard.get('source_inventory_unchanged') is not True
            or guard.get('command') != command or guard.get('limits') != LIMITS
            or guard.get('source_hashes_at_launch') != admitted_sources
            or guard.get('stdout_sha256') != refs['stdout']['sha256']
            or guard.get('stderr_sha256') != refs['stderr']['sha256']):
        raise ValueError('Actual complete timing control guard/source/command/streams differ')
    for key,limit,upper in [('elapsed_seconds',600,True),('peak_process_tree_rss_mib',3072,True),('minimum_sampled_available_memory_mib',256,False)]:
        value=guard[key]
        if type(value) not in (int,float) or not math.isfinite(value) or value < 0 or (value>limit if upper else value<limit):
            raise ValueError('Actual guarded resource observation differs')
    xml,_ = early_read(Path(refs['junit']['path']),(refs['junit']['bytes'],refs['junit']['sha256']))
    tree=ET.fromstring(xml);cases=list(tree.iter('testcase'));suites=list(tree.iter('testsuite'))
    actual_ids=[dict(classname=x.get('classname'),name=x.get('name')) for x in cases]
    if (len(cases)!=8 or actual_ids!=manifest['junit_identities']
            or any(list(x) for x in cases) or not suites
            or sum(int(x.get('tests','0')) for x in suites)!=8
            or any(int(x.get(k,'0'))!=0 for x in suites for k in ('errors','failures','skipped'))):
        raise ValueError('All exact timing8 must pass without failure/error/skip')
    q=h['read_json'](selection['qualification_reference'],retained)
    translated={k+'_reference':v for k,v in refs.items()}
    if (q.get('schema')!=QUALIFICATION_SCHEMA
            or q.get('status')!='qualified_actual_eight_software_controls'
            or q.get('original_cloud_records')!=translated
            or q.get('source_freeze')!={'path':str((FAMILY/'SOURCE-EXTENT-FREEZE.json').relative_to(ROOT)), 'bytes':AUDIT_PIN[0], 'sha256':AUDIT_PIN[1]}
            or q.get('exact_cases')!=actual_ids or q.get('exact_child_argv')!=command
            or q.get('limits')!=LIMITS
            or q.get('outcomes')!=dict(passed=8,failed=0,errors=0,skipped=0)):
        raise ValueError('Pinned independent qualification association differs')
    return dict(status='eight_actual_timing_software_controls_reproved',records=deepcopy(refs),
                qualification_reference=deepcopy(selection['qualification_reference']),
                case_ids=deepcopy(manifest['case_ids']),musical_or_provider_qualification=False)


def main():
    global START
    parser=argparse.ArgumentParser()
    parser.add_argument('--compose',action='store_true',required=True)
    parser.add_argument('--freeze-bytes',type=int,required=True)
    parser.add_argument('--freeze-sha256',required=True)
    parser.add_argument('--selection-bytes',type=int,required=True)
    parser.add_argument('--selection-sha256',required=True)
    args=parser.parse_args()
    if QUALIFICATION is None or QUALIFICATION_PIN is None or QUALIFICATION_SCHEMA is None:
        raise ValueError('Inactive source draft: new actual extent control qualification not bound')
    if os.name!='posix' or Path.cwd()!=ROOT or Path(__file__).resolve()!=HERE/'compose_runtime.py':
        raise ValueError('Exact existing cloud-only root composer required')
    if OUTPUT.exists() or OUTPUT.is_symlink():
        raise ValueError('Fresh exclusive output required')
    START=CLOCK();signal.signal(signal.SIGALRM,expired);signal.alarm(300)
    try:
        freeze_raw,freeze_stamp=early_read(HERE/'SOURCE-FREEZE.json',(args.freeze_bytes,args.freeze_sha256))
        freeze=json.loads(freeze_raw)
        own={row['path']:row for row in freeze['files']}
        own_row=own[(HERE/'compose_runtime.py').relative_to(ROOT).as_posix()]
        composer_raw,composer_stamp=early_read(HERE/'compose_runtime.py',(own_row['bytes'],own_row['sha256']))
        helper_raw,helper_stamp=early_read(HERE/'originals/original-measure_b03.py.txt',HELPER_PIN)
        h={'__name__':'_timing_metadata_helpers','__file__':str(HERE/'originals/original-measure_b03.py.txt')}
        exec(compile(helper_raw,h['__file__'],'exec'),h)
        retain,read,proof,encode=(h[k] for k in ('retain','read_json','proof','encode'))
        retained={}
        for path,buffer,stamp in [(HERE/'SOURCE-FREEZE.json',freeze_raw,freeze_stamp),
                                  (HERE/'compose_runtime.py',composer_raw,composer_stamp),
                                  (HERE/'originals/original-measure_b03.py.txt',helper_raw,helper_stamp)]:
            retain(path,retained,dict(path=str(path),bytes=len(buffer),sha256=hashlib.sha256(buffer).hexdigest()))
            if retained[str(path)][1]!=stamp:
                raise ValueError('Early original source physical authority was rebased')
        for row in freeze['files']+freeze['external_files']:
            deadline();expected=relative_row(row);retain(expected['path'],retained,expected)
        old_ref=retain(OLD,retained,dict(path=str(OLD),bytes=OLD_PIN[0],sha256=OLD_PIN[1]))
        old=read(old_ref,retained);original_buffer=encode(old)
        if (old.get('schema')!='artbeat-timing-diagnostic-runtime-admission-v1'
                or old.get('previous_artbeat_runtime_reference')!=ART_REF
                or len(old['files'])!=20609 or len({row['path'] for row in old['files']})!=20609
                or len(old['distribution_closure'])!=45 or len(old['fingerprint_metadata'])!=18):
            raise ValueError('Exact original complete timing20609/45/18 runtime required')
        for row in old['files']:
            deadline();retain(row['path'],retained,row)
        audit_ref=retain(FAMILY/'SOURCE-EXTENT-FREEZE.json',retained,dict(path=str(FAMILY/'SOURCE-EXTENT-FREEZE.json'),bytes=AUDIT_PIN[0],sha256=AUDIT_PIN[1]))
        audit=read(audit_ref,retained)
        if (audit.get('schema')!='artbeat-timing-diagnostic-extent-source-freeze-v1'
                or audit.get('owned_members')!=71 or audit.get('external_members')!=340
                or audit.get('total_members')!=411 or audit.get('control_cases')!=8):
            raise ValueError('Exact reviewed extent411 source epoch required')
        for row in audit['owned']+audit['external']:
            deadline();expected=relative_row(row);retain(expected['path'],retained,expected)
        source_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
        test_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
        if (source_members!=old['source_members'] or len(source_members)!=114
                or test_members!=old['test_members'] or len(test_members)!=125):
            raise ValueError('Original complete production114/test125 membership changed')
        verify_membership(old,retained)
        if not 0<args.selection_bytes<=64*1024:
            raise ValueError('Bounded actual selection required')
        selection_ref=retain(CONTROLS,retained,dict(path=str(CONTROLS),bytes=args.selection_bytes,sha256=args.selection_sha256))
        selection=read(selection_ref,retained);selection_buffer=encode(selection)
        manifest=read(retained[str(FAMILY/'CONTROL-MANIFEST.json')][0],retained)
        if manifest['count']!=8 or manifest['limits']!=LIMITS or manifest['environment']!={'PYTHONPATH':'src','PYTHONDONTWRITEBYTECODE':'1'}:
            raise ValueError('Original exact controls manifest differs')
        control_proof=verify_controls(selection,retained,h,{str(ROOT/n):retained[str(ROOT/n)][0]['sha256'] for n in source_members},manifest)
        requirements=read(retained[str(FAMILY/'RUNTIME-REQUIREMENTS.json')][0],retained)
        if (requirements['output_schema']!='artbeat-timing-diagnostic-runtime-admission-v1'
                or requirements['old_runtime']!={**ART_REF,'path':str(Path(ART_REF['path']).relative_to(ROOT))}
                or requirements['previous_diagnostic_runtime_reference']!=old_ref):
            raise ValueError('Reviewed diagnostic runtime requirements differ')
        # These are original result metadata only; saved logits/prediction and CSV bodies are never parsed.
        outcomes=read(retained[str(FAMILY/'SELECTION-TEMPLATE.json')][0],retained)
        for descriptor in [outcomes['capacity_outcome'],*outcomes['prediction_outcomes'],outcomes['assessment_outcome']]:
            if set(descriptor)!={'guard_reference','stdout_reference','stderr_reference','result_reference'}:
                raise ValueError('Exact original closed four-reference outcome required')
            for row in descriptor.values():
                retain(row['path'],retained,row)
            result=read(descriptor['result_reference'],retained)
            # Retain every original phase selection identity without interpreting its body.
            original_selection=result['selection_reference']
            if (not isinstance(original_selection,dict) or set(original_selection)!={'path','bytes','sha256'}
                    or type(original_selection['bytes']) is not int or not 0<original_selection['bytes']<=64*1024
                    or not Path(original_selection['path']).is_relative_to(ROOT)):
                raise ValueError('Exact bounded original phase selection identity required')
            retain(original_selection['path'],retained,original_selection)
            for case in result['cases']:
                for role in ('logits_reference','prediction_reference'):
                    if role in case:
                        row=case[role];retain(row['path'],retained,row)
        checkpoint=old['checkpoint_reference'];acquisition=read(old['model_manifest_reference'],retained)
        if (checkpoint!=dict(path=str(ROOT/'.runtime/beat-this-final0-acquisition/final0.ckpt'),bytes=81058141,sha256='8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331')
                or h['physical'](checkpoint['path'])[0]!=tuple(acquisition['checkpoint_reference']['physical'])):
            raise ValueError('Original acquired final0 physical identity changed')
        roles={'bootstrap':FAMILY/'run_diagnostic.py','component':FAMILY/'measure_diagnostic.py',
            'core':FAMILY/'diagnostic_core.py','assessment_core':FAMILY/'assessment_core.py',
            'bar_audit':FAMILY/'bar_audit.py','authority':FAMILY/'authority.py',
            'helper':FAMILY/'original-measure_b03.py.txt','original_phase':FAMILY/'original-phase.py.txt',
            'original_bootstrap':FAMILY/'original-run_artbeat.py.txt','protocol_copy':FAMILY/'PROTOCOL.json',
            'admission_requirements':FAMILY/'ADMISSION-REQUIREMENTS.json',
            'method':FAMILY.parent/'DIAGNOSTIC-PROTOCOL.json','method_proposal':FAMILY.parent/'SOURCE-PROPOSAL.json'}
        fresh=deepcopy(old)
        changed_roles=('diagnostic_roles','diagnostic_protocol_reference','actual_diagnostic_controls',
            'diagnostic_composition_inputs_reference','diagnostic_composition_source_reference',
            'diagnostic_composition_source_freeze_reference','diagnostic_source_freeze_reference',
            'diagnostic_composition_scope')
        previous_timing_epoch={key:deepcopy(old[key]) for key in changed_roles}
        fresh.update(schema='artbeat-timing-diagnostic-runtime-admission-v1',
            status='metadata_composed_after_actual_eight_timing_controls_not_corpus_diagnosis',
            predecessor_timing_runtime_reference=old_ref,
            previous_diagnostic_runtime_reference=old_ref,
            previous_timing_epoch=previous_timing_epoch,
            diagnostic_roles={role:deepcopy(retained[str(path)][0]) for role,path in roles.items()},
            diagnostic_protocol_reference=deepcopy(retained[str(roles['method'])][0]),
            actual_diagnostic_controls=control_proof,
            diagnostic_composition_inputs_reference=selection_ref,
            diagnostic_composition_source_reference=retained[str(HERE/'compose_runtime.py')][0],
            diagnostic_composition_source_freeze_reference=retained[str(HERE/'SOURCE-FREEZE.json')][0],
            diagnostic_source_freeze_reference=audit_ref,
            diagnostic_composition_scope='Original20609 timing rows/physical declarations plus extent411/new actual8/13roles; old active timing fields retained as history and saved outcomes. No forward/decode/CSV/logit body parsing; original70ms score unchanged.')
        proof(retained);deadline()
        if encode(old)!=original_buffer or encode(selection)!=selection_buffer:
            raise ValueError('Original metadata buffers changed')
        for key,value in old.items():
            if key not in ('schema','status','files',*changed_roles) and fresh[key]!=value:
                raise ValueError('Original ART role or physical observation was replaced: '+key)
        if fresh['previous_artbeat_runtime_reference']!=ART_REF or any(fresh['previous_timing_epoch'][key]!=old[key] for key in changed_roles):
            raise ValueError('Previous timing/ART authority was changed')
        fresh['files']=[deepcopy(retained[name][0]) for name in sorted(retained)]
        by_path={row['path']:row for row in fresh['files']}
        if any(by_path.get(row['path'])!=row for row in old['files']):
            raise ValueError('An original runtime row was replaced')
        payload=encode(fresh)
        if not 0<len(payload)<=16*1024**2:
            raise ValueError('Bounded new runtime metadata required')
        owner=None;parents=retained[str(OLD)][1][1]
        try:
            with OUTPUT.open('xb') as stream:
                item=os.fstat(stream.fileno());owner=(item.st_dev,item.st_ino,item.st_mode)
                if h['physical'](OUTPUT)[1]!=parents:
                    raise ValueError('Original cloud-report output ancestry changed')
                stream.write(payload);stream.flush();os.fsync(stream.fileno())
                item=os.fstat(stream.fileno())
                if (item.st_dev,item.st_ino,item.st_mode) != owner or item.st_nlink != 1:
                    raise ValueError('Original output descriptor changed')
            result=retain(OUTPUT,retained,dict(path=str(OUTPUT),bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest()))
            if read(result,retained) != fresh:
                raise ValueError('Published runtime differs from original composed bytes')
            # Recheck membership, then full original bytes after all metadata observers.
            verify_membership(old,retained)
            if (source_members != sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
                    or test_members != sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))):
                raise ValueError('Original source/test membership changed')
            proof(retained)
            if encode(old) != original_buffer or encode(selection) != selection_buffer:
                raise ValueError('Original final metadata buffers changed')
            stamp=h['physical'](OUTPUT)
            if stamp[0][:3] != owner or stamp[1] != parents:
                raise ValueError('Original output owner or ancestors changed')
            elapsed=deadline()
            print(encode(dict(metadata_only_artbeat_timing_extent_runtime_composition_complete=True,
                runtime_reference=result,files=len(fresh['files']),distribution_count=45,
                fingerprint_states=18,original_rows_preserved=20609,
                actual_control_cases=8,diagnostic_role_count=13,elapsed_seconds=elapsed,
                target_imports=False,numeric_evaluation=False,model_loaded=False)).decode('utf-8'))
        except BaseException as error:
            if owner is not None:
                try:
                    stamp=h['physical'](OUTPUT)
                    if stamp[0][:3] == owner and stamp[1] == parents:
                        OUTPUT.unlink()
                except FileNotFoundError:
                    pass
                except BaseException as cleanup_error:
                    error.add_note('Secondary owned metadata retraction: '+type(cleanup_error).__name__+': '+str(cleanup_error))
            raise
    finally:
        signal.alarm(0)


if __name__ == '__main__':
    main()
