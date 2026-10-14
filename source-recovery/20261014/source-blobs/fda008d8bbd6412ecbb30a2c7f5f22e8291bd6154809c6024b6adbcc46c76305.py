"""Root-only metadata composition; never invokes a model, decoder or test.

Revalidate all 20339 old rows, preserve their identities and roles, add the
fixed saved-logit experiment and actual sixteen-control evidence. This separate
300-second metadata allowance cannot create/reset the later 600-second grant.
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
HERE = ROOT/'development/beat-unit-pareto-runtime-composition-candidate'
FAMILY = ROOT/'development/beat-unit-pareto-audit-candidate'
OLD = ROOT/'.runtime/cloud-reports/b03-final0-dbn-runtime-admission1.json'
OLD_PIN = (7781337, '4d1f71baf527188ea0abb6efc0e3ed261e7279435190c0de46117d566939cdbe')
AUDIT_PIN = (48476, 'c4b39141f2434f534ac1a87b87144a2e7206b445f88faaa19ea84640320afeb8')
HELPER_PIN = (22832, 'd1a27921206f7ae296a0153b9adbcb73b33c6d0f1e2660b97a7bda8537e921b4')
OLD_COMPOSER_PIN = (9831, 'd8da9034b124bb9f476307b3ee6de09ccf1160cd3eeeb62e0f32696e1d183ea2')
PREDECESSOR_PIN = (20035, '1d8214c662b82f4e5dd97da66c79106bde13aac8c4193a949b0cdeba23cfc040')
CONTROLS = ROOT/'.runtime/cloud-reports/beat-unit-pareto-audit-controls-selection.json'
OUTPUT = ROOT/'.runtime/cloud-reports/beat-unit-pareto-runtime-admission1.json'
TEST_PATH = 'development/beat-unit-pareto-audit-candidate/test_audit_controls.py'
RELATION_PATH = 'development/beat-unit-pareto-audit-candidate/test_pareto_relation.py'
XML_PATH = '.runtime/cloud-reports/beat-unit-pareto-audit-controls-tests.xml'
NAMES = (
    'test_c1_notation_invariance_and_reached_bar_agreement',
    'test_c2_midpoint_support_is_observed_not_inserted',
    'test_c3_loud_offbeat_is_not_a_downbeat_rule',
    'test_c4_group_ambiguity_and_out_of_family_are_blind',
    'test_c5_pickup_and_meter_change_do_not_become_one_clock',
    'test_c6_missing_endpoint_and_silence_remain_insufficient',
    'test_c7_original_authority_and_reference_order',
    'test_c8_tempo_caps_cannot_select_a_metrical_alias',
)
RELATION_NAMES = (
    'test_one_coordinate_improvement_with_other_ties_dominates',
    'test_exact_ties_remain_distinct',
    'test_genuine_tradeoff_is_not_outvoted_by_other_gains',
    'test_relation_is_irreflexive_asymmetric_and_transitive',
    'test_candidate_and_coordinate_permutation_preserves_membership',
    'test_partially_unknown_support_is_not_zero_or_eliminated',
    'test_unknown_common_domain_retains_every_candidate',
    'test_nonfinite_and_boolean_coordinates_refuse',
)
LIMITS = dict(process_tree_mib=3072, available_floor_mib=256,
              deadline_seconds=600, minimum_launch_mib=1536)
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


def verify_controls(selection, retained, h, admitted_sources):
    if (selection.get('schema') != 'saved-logit-pareto-audit-controls-selection-v1'
            or selection.get('status') != 'root_selected_actual_controls_for_independent_reproof'
            or selection.get('audit_source_freeze') != dict(path=str(FAMILY/'SOURCE-FREEZE.json'),bytes=AUDIT_PIN[0],sha256=AUDIT_PIN[1])
            or set(selection.get('records',{})) != {'guard','stdout','stderr','junit'}):
        raise ValueError('Exact root-selected actual sixteen-control epoch required')
    refs = selection['records']
    for row in refs.values():
        if (set(row) != {'path','bytes','sha256'} or not 0 <= row['bytes'] <= 2*1024**2
                or not Path(row['path']).is_relative_to(ROOT)):
            raise ValueError('Bounded actual control metadata inside original workspace required')
        h['retain'](row['path'],retained,row)
    guard = h['read_json'](refs['guard'],retained)
    command = ['.venv/bin/python','-B','-m','pytest',TEST_PATH,RELATION_PATH,'-q','--junitxml='+XML_PATH]
    if (guard.get('status') != 'complete' or guard.get('returncode') != 0
            or guard.get('source_inventory_unchanged') is not True
            or guard.get('command') != command or guard.get('limits') != LIMITS
            or guard.get('source_hashes_at_launch') != admitted_sources
            or guard.get('stdout_sha256') != refs['stdout']['sha256']
            or guard.get('stderr_sha256') != refs['stderr']['sha256']):
        raise ValueError('Actual complete control guard/source/command/streams differ')
    for key,limit,upper in [('elapsed_seconds',600,True),('peak_process_tree_rss_mib',3072,True),('minimum_sampled_available_memory_mib',256,False)]:
        value=guard[key]
        if type(value) not in (int,float) or not math.isfinite(value) or value < 0 or (value>limit if upper else value<limit):
            raise ValueError('Actual guarded control resource observation differs')
    xml,_ = early_read(Path(refs['junit']['path']),(refs['junit']['bytes'],refs['junit']['sha256']))
    tree = ET.fromstring(xml)
    cases = list(tree.iter('testcase'))
    expected_ids = {(path[:-3].replace('/','.'),name)
                    for path,names in ((TEST_PATH,NAMES),(RELATION_PATH,RELATION_NAMES))
                    for name in names}
    actual_ids = [(x.get('classname'),x.get('name')) for x in cases]
    if (len(cases) != 16 or len(set(actual_ids)) != 16
            or set(actual_ids) != expected_ids or any(list(x) for x in cases)):
        raise ValueError('All exact eight original and eight relation controls must pass without failure/error/skip')
    suites = list(tree.iter('testsuite'))
    if (not suites or sum(int(x.get('tests','0')) for x in suites) != 16
            or any(int(x.get(k,'0')) != 0 for x in suites for k in ('errors','failures','skipped'))):
        raise ValueError('Original XML totals are not sixteen unskipped passes')
    return dict(status='sixteen_actual_controls_reproved',records=deepcopy(refs),
                case_ids=[path+'::'+name for path,names in
                          ((TEST_PATH,NAMES),(RELATION_PATH,RELATION_NAMES)) for name in names],
                musical_or_provider_qualification=False)


def main():
    global START
    parser = argparse.ArgumentParser()
    parser.add_argument('--compose',action='store_true',required=True)
    parser.add_argument('--freeze-bytes',type=int,required=True)
    parser.add_argument('--freeze-sha256',required=True)
    parser.add_argument('--controls-bytes',type=int,required=True)
    parser.add_argument('--controls-sha256',required=True)
    args = parser.parse_args()
    if os.name != 'posix' or Path.cwd() != ROOT or Path(__file__).resolve() != HERE/'compose_runtime.py':
        raise ValueError('Exact cloud-only root composer required')
    if OUTPUT.exists() or OUTPUT.is_symlink():
        raise ValueError('Fresh exclusive output required')
    START=CLOCK(); signal.signal(signal.SIGALRM,expired);signal.alarm(300)
    try:
        freeze_raw,freeze_stamp=early_read(HERE/'SOURCE-FREEZE.json',(args.freeze_bytes,args.freeze_sha256))
        freeze=json.loads(freeze_raw)
        raw,helper_stamp=early_read(HERE/'originals/original-measure_b03.py.txt',HELPER_PIN)
        old_composer_raw,old_composer_stamp=early_read(HERE/'originals/compose_final0_runtime.py.txt',OLD_COMPOSER_PIN)
        predecessor_raw,predecessor_stamp=early_read(HERE/'originals/compose_strict_all_runtime.py.txt',PREDECESSOR_PIN)
        own={row['path']:row for row in freeze['files']}
        own_relative=(HERE/'compose_runtime.py').relative_to(ROOT).as_posix()
        own_row=own[own_relative]
        composer_raw,composer_stamp=early_read(HERE/'compose_runtime.py',(own_row['bytes'],own_row['sha256']))
        h={'__name__':'_bar_audit_metadata_helpers','__file__':str(HERE/'originals/original-measure_b03.py.txt')}
        exec(compile(raw,h['__file__'],'exec'),h)
        retain,read,proof,encode=(h[k] for k in ('retain','read_json','proof','encode'))
        retained={}
        early=[(HERE/'SOURCE-FREEZE.json',freeze_raw,freeze_stamp),
               (HERE/'originals/original-measure_b03.py.txt',raw,helper_stamp),
               (HERE/'originals/compose_final0_runtime.py.txt',old_composer_raw,old_composer_stamp),
               (HERE/'originals/compose_strict_all_runtime.py.txt',predecessor_raw,predecessor_stamp),
               (HERE/'compose_runtime.py',composer_raw,composer_stamp)]
        for path,buffer,stamp in early:
            retain(path,retained,dict(path=str(path),bytes=len(buffer),sha256=hashlib.sha256(buffer).hexdigest()))
            if retained[str(path)][1] != stamp:
                raise ValueError('Early original source physical authority was rebased')
        for row in freeze['files']+freeze['external_files']:
            deadline();expected=relative_row(row);retain(expected['path'],retained,expected)
        old_ref=retain(OLD,retained,dict(path=str(OLD),bytes=OLD_PIN[0],sha256=OLD_PIN[1]))
        old=read(old_ref,retained);original_buffer=encode(old)
        if (old.get('schema') != 'b03-final0-dbn-runtime-admission-v1'
                or len(old['files']) != 20339 or len(old['distribution_closure']) != 45
                or len(old['fingerprint_metadata']) != 18
                or len({row['path'] for row in old['files']}) != 20339):
            raise ValueError('Original complete final0 runtime required')
        for row in old['files']:
            deadline();retain(row['path'],retained,row)
        audit_ref=retain(FAMILY/'SOURCE-FREEZE.json',retained,dict(path=str(FAMILY/'SOURCE-FREEZE.json'),bytes=AUDIT_PIN[0],sha256=AUDIT_PIN[1]))
        audit=read(audit_ref,retained)
        if (audit['runtime_schema'] != 'beat-unit-pareto-runtime-admission-v1'
                or audit['owned_members'] != 31 or audit['external_members'] != 221
                or audit['control_cases'] != 16 or audit['runtime_admission_reference'] is not None
                or audit['original_control_cases_byte_exact'] != 8 or audit['new_abstract_relation_cases'] != 8):
            raise ValueError('Original frozen252 prospective Pareto audit required')
        for row in audit['files']+audit['external_files']:
            deadline();expected=relative_row(row);retain(expected['path'],retained,expected)
        source_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
        test_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
        if (source_members != old['source_members'] or len(source_members) != 114
                or test_members != old['test_members'] or len(test_members) != 125):
            raise ValueError('Original complete production/test membership changed')
        verify_membership(old,retained)
        if not 0 < args.controls_bytes <= 64*1024:
            raise ValueError('Bounded actual-control selection required')
        selection_ref=retain(CONTROLS,retained,dict(path=str(CONTROLS),bytes=args.controls_bytes,sha256=args.controls_sha256))
        selection=read(selection_ref,retained);selection_buffer=encode(selection)
        control_proof=verify_controls(selection,retained,h,{str(ROOT/n):retained[str(ROOT/n)][0]['sha256'] for n in source_members})
        saved_ref=retain(FAMILY/'SAVED-INPUTS.json',retained)
        saved=read(saved_ref,retained);saved_buffer=encode(saved)
        if saved.get('schema') != 'fixed-saved-final0-inputs-v1' or len(saved['cases']) != 2:
            raise ValueError('Original saved input selection required')
        saved_rows=[saved['original_result_reference']]
        for case in saved['cases']:
            saved_rows.extend([case['original_logits_reference'],*case['baseline_references'].values()])
        if len(saved_rows) != 7 or len({row['path'] for row in saved_rows}) != 7:
            raise ValueError('Exactly original2 logits/4 predictions/closed result required')
        # Full bytes only: no logit, prediction, annotation or old-score bodies parsed.
        for row in saved_rows:
            deadline();retain(row['path'],retained,row)
        checkpoint=old['checkpoint_reference'];acquisition=read(old['model_manifest_reference'],retained)
        if (checkpoint != dict(path=str(ROOT/'.runtime/beat-this-final0-acquisition/final0.ckpt'),bytes=81058141,sha256='8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331')
                or h['physical'](checkpoint['path'])[0] != tuple(acquisition['checkpoint_reference']['physical'])):
            raise ValueError('Original acquired final0 physical identity changed')
        fresh=deepcopy(old)
        fresh.update(schema='beat-unit-pareto-runtime-admission-v1',
            status='metadata_composed_after_sixteen_controls_not_measurement_or_quality',
            original_runtime_reference=old_ref,
            previous_composition_inputs_reference=old['composition_inputs_reference'],
            previous_composition_source_reference=old['composition_source_reference'],
            previous_source_selection_reference=old['source_selection_reference'],
            composition_inputs_reference=selection_ref,
            composition_source_reference=retained[str(HERE/'compose_runtime.py')][0],
            source_selection_reference=audit_ref,
            composition_source_freeze_reference=retained[str(HERE/'SOURCE-FREEZE.json')][0],
            saved_input_selection_reference=saved_ref,
            original_saved_output_references=deepcopy(saved_rows),
            actual_controls=control_proof,
            new_network_forward_passes=0,
            composition_scope='Preserved20339 original rows plus frozen252 prospective Pareto audit/source roles and actual16 controls; no target imports or numerical evaluation')
        new_roles={name:retained[str(FAMILY/name)][0] for name in
            ('run_audit.py','audit_saved.py','bar_audit.py','authority.py','original-measure_b03.py.txt',
             'B03-PROTOCOL.json','SAVED-INPUTS.json','METHOD.json','METHOD-DETAILS.json',
             'REVIEWED-HANDOFF.json','ADMISSION-REQUIREMENTS.json','RUNTIME-REQUIREMENTS.json',
             'METHOD-REVISION.json')}
        fresh['new_experiment_authorities']=deepcopy(new_roles)
        proof(retained);deadline()
        if encode(old) != original_buffer or encode(selection) != selection_buffer or encode(saved) != saved_buffer:
            raise ValueError('Original input buffers changed during composition')
        fresh['files']=[deepcopy(retained[name][0]) for name in sorted(retained)]
        by_path={row['path']:row for row in fresh['files']}
        if any(by_path.get(row['path']) != row for row in old['files']):
            raise ValueError('An original runtime row was replaced')
        payload=encode(fresh)
        if not 0 < len(payload) <= 16*1024**2:
            raise ValueError('Bounded runtime metadata required')
        owner=None;parents=None
        try:
            with OUTPUT.open('xb') as stream:
                item=os.fstat(stream.fileno());owner=(item.st_dev,item.st_ino,item.st_mode)
                parents=h['physical'](OUTPUT)[1]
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
            if encode(old) != original_buffer or encode(selection) != selection_buffer or encode(saved) != saved_buffer:
                raise ValueError('Original final metadata buffers changed')
            stamp=h['physical'](OUTPUT)
            if stamp[0][:3] != owner or stamp[1] != parents:
                raise ValueError('Original output owner or ancestors changed')
            elapsed=deadline()
            print(encode(dict(metadata_only_beat_unit_pareto_runtime_composition_complete=True,
                runtime_reference=result,files=len(fresh['files']),distribution_count=45,
                fingerprint_states=18,original_rows_preserved=20339,
                actual_control_cases=16,elapsed_seconds=elapsed,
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
