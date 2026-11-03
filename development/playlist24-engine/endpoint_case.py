"""One fixed saved-stem endpoint diagnostic; outer supervisor owns600s budget."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil

ALLOWED_ORDERS=(4,6,14,15,20,21,22,28,30)
BASELINE_SHA256='853ce87b529506f239d1295a40b1ee05c01884a2259fa58e82ede176b617793d'
BASELINE_BYTES=279583
REFERENCE_NAMES=('GRID.json','TAIL-MEASUREMENTS.json','DONOR.json')


def load_adapter(name):
    if name not in ('launch','normalize','tail_endpoint_probe','batch_render'):
        raise ValueError('endpoint_unknown_owned_adapter')
    path=Path(__file__).with_name(name+'.py')
    spec=importlib.util.spec_from_file_location('endpoint_case_'+name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def endpoint_case(artifact_root,expected_sources_path,baseline_path,order,work_root):
    if type(order) is not int or order not in ALLOWED_ORDERS:
        raise ValueError('endpoint_case_outside_fixed_nine')
    if any(os.environ.get(name) for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')):
        raise ValueError('endpoint_case_credentials_must_not_be_injected')
    P=load_adapter('tail_endpoint_probe');B=load_adapter('batch_render')
    pins,pins_identity=P.read(expected_sources_path,64*1024)
    rows=pins.get('files') if type(pins) is dict else None
    if (type(rows) is not list or len(rows)!=30 or any(type(row) is not dict for row in rows)
            or any(type(row.get('order')) is not int or row['order']!=i
                or type(row.get('bytes')) is not int or not 0<row['bytes']<=20*1024**2
                or type(row.get('sha256')) is not str
                or re.fullmatch('[0-9a-f]{64}',row['sha256']) is None
                for i,row in enumerate(rows,1))):
        raise ValueError('endpoint_all30_independent_original_pins_required')
    baseline,baseline_identity=P.read(baseline_path)
    if baseline_identity!={'bytes':BASELINE_BYTES,'sha256':BASELINE_SHA256}:
        raise ValueError('endpoint_original_baseline_identity_mismatch')
    if (type(baseline) is not dict or baseline.get('schema')!='playlist24-tail-endpoint-baseline-v1'
            or baseline.get('run_id')!=38787814013
            or baseline.get('head')!='73e9122b121ad2419eb5d2483e351d96724edf77'
            or baseline.get('not_audio_or_musical_acceptance') is not True
            or type(baseline.get('cases')) is not dict
            or set(baseline['cases'])!={f'{n:02d}' for n in ALLOWED_ORDERS}):
        raise ValueError('endpoint_original_baseline_contract_invalid')
    reports=baseline['cases'][f'{order:02d}']
    if type(reports) is not dict or set(reports)!=set(REFERENCE_NAMES):
        raise ValueError('endpoint_exact_three_retained_reports_required')
    row=rows[order-1];case=Path(work_root).absolute()
    artifact=Path(artifact_root).resolve(strict=True)
    if case.is_symlink() or case.resolve(strict=False).is_relative_to(artifact):
        raise ValueError('endpoint_case_must_not_write_inside_saved_artifact')
    case.mkdir(parents=True,mode=0o700,exist_ok=False)
    result={'schema':'playlist24-tail-endpoint-case-v1','order':order,'status':'not_started',
        'original_source_identity':{key:row[key] for key in ('bytes','sha256')},
        'independent_sources_identity':pins_identity,'baseline_identity':baseline_identity,
        'audio_exports':0,'model_calls':0,'provider_requests':0,
        'selection_or_trim_applied':False,'musical_acceptance':False,'professional_qualified':False,
        'supervision':'caller_required_one_outer600s3072MiB_guard_for_whole_case'}
    phase='disk_admission'
    try:
        result['minimum_free_bytes_required']=B.MINIMUM_SCRATCH_FREE_BYTES
        result['free_bytes_before_case']=shutil.disk_usage(case).free
        if result['free_bytes_before_case']<B.MINIMUM_SCRATCH_FREE_BYTES:
            raise ValueError('endpoint_case_scratch_headroom_insufficient')
        reference_root=case/'baseline';reference_root.mkdir()
        for name in REFERENCE_NAMES:P.save(reference_root/name,reports[name])
        phase='byte_verified_saved_stem_recovery'
        L=load_adapter('launch')
        manifest,recovery=L.restore_saved_stems(artifact_root,case/'analysis',order=order,
            expected_source_sha256=row['sha256'],expected_source_bytes=row['bytes'])
        result['recovery_status']=recovery['status']
        phase='whole_file_normalization_no_crop_or_pad'
        N=load_adapter('normalize');normalized=N.normalize(manifest,case/'analysis/common')
        if (normalized.get('status')!='seven_common_rate_files_equal_length'
                or normalized.get('whole_file_decode_no_crop_padding_or_timewarp') is not True
                or normalized.get('gain_compression_limiting_applied') is not False):
            raise ValueError('endpoint_whole_file_normalization_contract_invalid')
        result['normalization_status']=normalized['status']
        phase='read_only_endpoint_measurements'
        measured=P.probe(case/'analysis/common/PRIVATE-RENDER-JOB.json',reference_root/'GRID.json',
            reference_root/'TAIL-MEASUREMENTS.json',reference_root/'DONOR.json',case/'endpoint')
        if measured.get('status')!='endpoint_measurements_complete':
            raise ValueError('endpoint_measurements_not_complete')
        result['measurement_identity']=P.identity(case/'endpoint/ENDPOINT-MEASUREMENTS.json')
        result['status']='endpoint_diagnostic_complete'
    except Exception as error:
        result.update(status='endpoint_case_failed',failed_phase=phase,exception_type=type(error).__name__)
    finally:
        result['free_bytes_before_cleanup']=shutil.disk_usage(case).free
        try:
            removed=B.cleanup_owned_intermediates(case)
            result['cleanup']={'status':'owned_replayable_buffers_cleaned','removed_files':removed}
        except Exception as error:
            result['cleanup']={'status':'owned_cleanup_failed','exception_type':type(error).__name__}
            result['status']='endpoint_case_failed'
        result['free_bytes_after_cleanup']=shutil.disk_usage(case).free
        P.save(case/'CASE-RESULT.json',result)
    return result


def main():
    parser=argparse.ArgumentParser()
    for name in ('artifact-root','expected-sources','baseline','work-root'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--order',type=int,required=True);args=parser.parse_args()
    try:
        result=endpoint_case(args.artifact_root,args.expected_sources,args.baseline,args.order,args.work_root)
        print(json.dumps({'order':args.order,'status':result['status']}))
        return 0 if result['status']=='endpoint_diagnostic_complete' else 2
    except Exception as error:
        print(json.dumps({'status':'endpoint_case_failed','exception_type':type(error).__name__}));return 2


if __name__=='__main__':raise SystemExit(main())
