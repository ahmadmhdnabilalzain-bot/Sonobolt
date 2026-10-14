"""Root-only metadata composition; never invokes a model, decoder or test.

Revalidate all 20339 old rows, preserve their identities and roles, add the
fixed ART8 experiment and actual eight-control/extraction evidence. This separate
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
HERE = ROOT/'development/artbeat-eight-runtime-composition-candidate'
FAMILY = ROOT/'development/artbeat-eight-assessment-candidate'
OLD = ROOT/'.runtime/cloud-reports/b03-final0-dbn-runtime-admission1.json'
OLD_PIN = (7781337, '4d1f71baf527188ea0abb6efc0e3ed261e7279435190c0de46117d566939cdbe')
AUDIT_PIN = (55701, '2d6ce3a851a72c4acdb4a5835450b605684e0222b63568d1815ce08ca638a3d4')
HELPER_PIN = (22832, 'd1a27921206f7ae296a0153b9adbcb73b33c6d0f1e2660b97a7bda8537e921b4')
OLD_COMPOSER_PIN = (9831, 'd8da9034b124bb9f476307b3ee6de09ccf1160cd3eeeb62e0f32696e1d183ea2')
PREDECESSOR_PIN = (21464, 'fda008d8bbd6412ecbb30a2c7f5f22e8291bd6154809c6024b6adbcc46c76305')
CONTROLS = ROOT/'.runtime/cloud-reports/artbeat-eight-runtime-composition-selection.json'
OUTPUT = ROOT/'.runtime/cloud-reports/artbeat-eight-runtime-admission1.json'
TEST_PATH = 'development/artbeat-eight-assessment-candidate/test_assessment_controls.py'
XML_PATH = '.runtime/cloud-reports/artbeat-eight-software-controls.xml'
NAMES = ('test_exact_decimal_bom_and_capacity_without_retiming', 'test_huge_exponents_are_refused_before_fraction_expansion', 'test_duplicates_reversal_and_blank_rows_are_not_repaired', 'test_nonfinite_headers_columns_whitespace_and_outside_capacity_refuse', 'test_representation_and_row_byte_bounds_are_finite', 'test_all_eight_complete_before_first_reference_callback', 'test_source_config_and_failed_outcomes_cannot_be_rebased', 'test_empty_prediction_remains_visible_and_matching_is_fixed_one_to_one')
IDS = ('02','03','04','05','06','15','16','23')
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
    if (selection.get('schema') != 'artbeat-eight-runtime-composition-selection-v1'
            or selection.get('status') != 'root_selected_actual_controls_and_extraction'
            or selection.get('assessment_source_freeze') != dict(path=str(FAMILY/'SOURCE-SUCCESSOR-FREEZE.json'),bytes=AUDIT_PIN[0],sha256=AUDIT_PIN[1])
            or set(selection.get('records',{})) != {'guard','stdout','stderr','junit'}):
        raise ValueError('Exact actual eight-control/extraction source selection required')
    refs = selection['records']
    for row in refs.values():
        if (not isinstance(row,dict) or set(row) != {'path','bytes','sha256'}
                or type(row['bytes']) is not int or not 0 <= row['bytes'] <= 2*1024**2
                or not Path(row['path']).is_relative_to(ROOT)):
            raise ValueError('Bounded actual control metadata inside original workspace required')
        h['retain'](row['path'],retained,row)
    guard = h['read_json'](refs['guard'],retained)
    command = ['.venv/bin/python','-B','-m','pytest','-q',TEST_PATH,'--junitxml='+XML_PATH]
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
    tree = ET.fromstring(xml);cases=list(tree.iter('testcase'))
    expected_ids={(TEST_PATH[:-3].replace('/','.'),name) for name in NAMES}
    actual_ids=[(x.get('classname'),x.get('name')) for x in cases]
    suites=list(tree.iter('testsuite'))
    if (len(cases)!=8 or len(set(actual_ids))!=8 or set(actual_ids)!=expected_ids
            or any(list(x) for x in cases) or not suites
            or sum(int(x.get('tests','0')) for x in suites)!=8
            or any(int(x.get(k,'0'))!=0 for x in suites for k in ('errors','failures','skipped'))):
        raise ValueError('All exact eight controls must pass without failure/error/skip')
    return dict(status='eight_actual_software_controls_reproved',records=deepcopy(refs),
                case_ids=[TEST_PATH+'::'+name for name in NAMES],
                musical_or_provider_qualification=False)


def verify_extraction(selection, protocol, retained, h):
    refs=selection.get('extraction')
    if (not isinstance(refs,dict) or set(refs)!={'receipt','stdout','stderr','completed_returncode','command'}
            or type(refs['completed_returncode']) is not int or refs['completed_returncode']!=0
            or refs['command']!=['.venv/bin/python','-I','-B',str(FAMILY/'extract_sources.py')]):
        raise ValueError('Root actual completed fixed extraction command must be witnessed')
    for role in ('receipt','stdout','stderr'):
        row=refs[role]
        if (not isinstance(row,dict) or set(row)!={'path','bytes','sha256'}
                or type(row['bytes']) is not int or not 0 <= row['bytes'] <= 128*1024
                or not Path(row['path']).is_relative_to(ROOT)):
            raise ValueError('Exact bounded extraction metadata required')
        h['retain'](row['path'],retained,row)
    expected_receipt=ROOT/'.runtime/artbeat-eight-sources/source-admission.json'
    if refs['receipt']['path']!=str(expected_receipt) or refs['stderr']['bytes']!=0:
        raise ValueError('Original extraction receipt or clean terminal stderr differs')
    footer=h['read_json'](refs['stdout'],retained);record=h['read_json'](refs['receipt'],retained)
    elapsed=footer.get('elapsed_seconds')
    if (footer.get('terminal_source_extraction_complete') is not True
            or footer.get('receipt_reference')!=refs['receipt'] or footer.get('source_count')!=8
            or footer.get('labels_read') is not False or footer.get('audio_decoded') is not False
            or type(elapsed) not in (int,float) or not math.isfinite(elapsed) or not 0<=elapsed<=120
            or record.get('schema')!='artbeat-eight-source-admission-v1'
            or record.get('status')!='original_eight_wavs_extracted_not_decoded'
            or record.get('annotation_or_midi_bodies_read') is not False or record.get('audio_decoded') is not False
            or record.get('archive_reference')!=protocol['archive_reference']
            or [x.get('id') for x in record.get('sources',[])]!=list(IDS)):
        raise ValueError('Actual original source-only extraction/footer proof required')
    archive={k:protocol['archive_reference'][k] for k in ('path','bytes','sha256')}
    h['retain'](archive['path'],retained,archive)
    if h['physical'](archive['path'])[0]!=tuple(protocol['archive_reference']['physical']):
        raise ValueError('Original acquired archive physical identity changed')
    for case,member in zip(record['sources'],protocol['selected_members']):
        row=case['source_reference'];expected=member['original_audio_member']
        if (case['original_member']!=expected
                or row['path']!=str(expected_receipt.parent/('source-'+case['id']+'.wav'))
                or (row['bytes'],row['sha256'])!=(expected['bytes'],expected['sha256'])
                or set(row)!={'path','bytes','sha256'}):
            raise ValueError('Fixed original WAV member/reference relation changed')
        h['retain'](row['path'],retained,row)
        if h['physical'](row['path'])[0]!=tuple(case['physical']):
            raise ValueError('Original extracted source physical observation changed')
    return refs['receipt'],dict(status='eight_original_wav_extraction_reproved_no_decode',
        records=deepcopy(refs),source_count=8,no_annotation_numeric_or_audio_decode=True)


def main():
    global START
    parser = argparse.ArgumentParser()
    parser.add_argument('--compose',action='store_true',required=True)
    parser.add_argument('--freeze-bytes',type=int,required=True)
    parser.add_argument('--freeze-sha256',required=True)
    parser.add_argument('--selection-bytes',type=int,required=True)
    parser.add_argument('--selection-sha256',required=True)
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
        predecessor_raw,predecessor_stamp=early_read(HERE/'originals/compose_pareto_runtime.py.txt',PREDECESSOR_PIN)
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
               (HERE/'originals/compose_pareto_runtime.py.txt',predecessor_raw,predecessor_stamp),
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
        audit_ref=retain(FAMILY/'SOURCE-SUCCESSOR-FREEZE.json',retained,dict(path=str(FAMILY/'SOURCE-SUCCESSOR-FREEZE.json'),bytes=AUDIT_PIN[0],sha256=AUDIT_PIN[1]))
        audit=read(audit_ref,retained)
        if (audit.get('schema')!='artbeat-eight-assessment-source-successor-freeze-v1'
                or audit.get('owned_members')!=36 or audit.get('external_members')!=275
                or audit.get('total_members')!=311 or audit.get('predecessor291_preserved') is not True
                or audit.get('software_control_cases')!=list(NAMES)
                or audit.get('software_guard_command')!=['.venv/bin/python','-B','-m','pytest','-q',TEST_PATH,'--junitxml='+XML_PATH]):
            raise ValueError('Exact prospective reviewed ART311 source epoch required')
        for row in audit['files']+audit['external_files']:
            deadline();expected=relative_row(row);retain(expected['path'],retained,expected)
        source_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
        test_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
        if (source_members != old['source_members'] or len(source_members) != 114
                or test_members != old['test_members'] or len(test_members) != 125):
            raise ValueError('Original complete production/test membership changed')
        verify_membership(old,retained)
        if not 0 < args.selection_bytes <= 64*1024:
            raise ValueError('Bounded actual-control selection required')
        selection_ref=retain(CONTROLS,retained,dict(path=str(CONTROLS),bytes=args.selection_bytes,sha256=args.selection_sha256))
        selection=read(selection_ref,retained);selection_buffer=encode(selection)
        control_proof=verify_controls(selection,retained,h,{str(ROOT/n):retained[str(ROOT/n)][0]['sha256'] for n in source_members})
        protocol_ref=retained[str(FAMILY/'PROTOCOL.json')][0]
        protocol=read(protocol_ref,retained);protocol_buffer=encode(protocol)
        requirements_ref=retained[str(FAMILY/'ADMISSION-REQUIREMENTS.json')][0]
        requirements=read(requirements_ref,retained)
        configuration=dict(model='final0',device='cpu',float16=False,torch_threads=4,decoder='dbn',fps=50)
        if (protocol.get('schema')!='artbeat-fixed-eight-assessment-protocol-v1'
                or [x['id'] for x in protocol['selected_members']]!=list(IDS)
                or protocol['prediction_configuration']!=configuration
                or requirements.get('schema')!='artbeat-fixed-eight-admission-requirements-v1'
                or requirements.get('cases')!=list(IDS) or requirements.get('prediction_configuration')!=configuration
                or requirements.get('fresh_forward_passes_per_source')!=1
                or requirements.get('fresh_forward_passes_total')!=8
                or requirements.get('typed_execution_context_sources_per_phase')!=8
                or requirements.get('all_eight_predictions_freeze_before_numeric_CSV') is not True
                or requirements.get('original_forty_versions')!=old['original_forty_versions']):
            raise ValueError('Original ART fixed8/one configuration/dependency semantics differ')
        extraction_ref,extraction_proof=verify_extraction(selection,protocol,retained,h)
        checkpoint=old['checkpoint_reference'];acquisition=read(old['model_manifest_reference'],retained)
        if (checkpoint != dict(path=str(ROOT/'.runtime/beat-this-final0-acquisition/final0.ckpt'),bytes=81058141,sha256='8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331')
                or h['physical'](checkpoint['path'])[0] != tuple(acquisition['checkpoint_reference']['physical'])):
            raise ValueError('Original acquired final0 physical identity changed')
        fresh=deepcopy(old)
        fresh.update(schema='artbeat-fixed-eight-runtime-admission-v1',
            status='metadata_composed_after_eight_controls_and_extraction_not_inference_or_quality',
            baseline_runtime_reference=old_ref,
            baseline_composition_inputs_reference=old['composition_inputs_reference'],
            baseline_composition_source_reference=old['composition_source_reference'],
            baseline_source_selection_reference=old['source_selection_reference'],
            composition_inputs_reference=selection_ref,
            composition_source_reference=retained[str(HERE/'compose_runtime.py')][0],
            source_selection_reference=audit_ref,
            composition_source_freeze_reference=retained[str(HERE/'SOURCE-FREEZE.json')][0],
            assessment_protocol_reference=protocol_ref,
            artbeat_source_admission_reference=extraction_ref,
            actual_controls=control_proof,
            actual_source_extraction=extraction_proof,
            declared_prediction_configuration=configuration,
            target_imports=False,model_loaded=False,numeric_evaluation=False,
            composition_scope='Original20339 rows/45 distributions/18 fingerprint states preserved; exact ART311 plus actual8 controls and original8 extracted WAV authority. No CSV numeric labels, decode, model or prediction bodies read.')
        fresh['new_experiment_authorities']={name:deepcopy(retained[str(FAMILY/name)][0]) for name in
            ('run_artbeat.py','measure_artbeat.py','assessment_core.py','authority.py',
             'original-measure_b03.py.txt','PROTOCOL.json','ADMISSION-REQUIREMENTS.json',
             'SOURCE-ORIGIN.json','SOURCE-SUCCESSOR-FREEZE.json')}
        proof(retained);deadline()
        if encode(old) != original_buffer or encode(selection) != selection_buffer or encode(protocol) != protocol_buffer:
            raise ValueError('Original input buffers changed during composition')
        for key in ('distribution_closure','fingerprint_metadata','import_roots','checkpoint_reference',
                    'model_manifest_reference','original_forty_versions','source_members','test_members',
                    'build_provenance_reference','build_action_reference','wheel_inspection_reference',
                    'compiled_import_receipt','previous_composition_inputs_reference',
                    'previous_composition_source_reference','previous_source_selection_reference'):
            if fresh[key]!=old[key]:
                raise ValueError('An original model/runtime/physical-observation role changed')
        fresh['files']=[deepcopy(retained[name][0]) for name in sorted(retained)]
        by_path={row['path']:row for row in fresh['files']}
        if any(by_path.get(row['path']) != row for row in old['files']):
            raise ValueError('An original runtime row was replaced')
        payload=encode(fresh)
        if not 0 < len(payload) <= 16*1024**2:
            raise ValueError('Bounded runtime metadata required')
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
            if encode(old) != original_buffer or encode(selection) != selection_buffer or encode(protocol) != protocol_buffer:
                raise ValueError('Original final metadata buffers changed')
            stamp=h['physical'](OUTPUT)
            if stamp[0][:3] != owner or stamp[1] != parents:
                raise ValueError('Original output owner or ancestors changed')
            elapsed=deadline()
            print(encode(dict(metadata_only_artbeat_eight_runtime_composition_complete=True,
                runtime_reference=result,files=len(fresh['files']),distribution_count=45,
                fingerprint_states=18,original_rows_preserved=20339,
                actual_control_cases=8,original_source_count=8,elapsed_seconds=elapsed,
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
