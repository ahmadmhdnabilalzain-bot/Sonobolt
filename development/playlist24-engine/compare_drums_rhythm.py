"""One bounded paired small0 diagnostic; no renderer or grid-policy activation."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import time

ORDERS=(1,8,12,27)
GRID_REASONS=frozenset({
    'rhythm_source_binding_invalid','rhythm_unavailable','rhythm_events_invalid',
    'rhythm_native_event_collision','downbeat_not_observed_on_beat',
    'downbeat_indices_invalid','unsupported_or_inconsistent_observed_meter',
})
OWN_REASONS=frozenset({'comparison_credentials_must_not_be_injected',
    'comparison_case_outside_authorized_set','comparison_disk_headroom_insufficient',
    'comparison_expected_source_pins_invalid','comparison_local_checkpoint_required',
    'comparison_shared_allowance_exhausted','comparison_input_identity_changed',
    'comparison_worker_source_or_clock_mismatch','comparison_worker_cleanup_not_verified',
    'comparison_worker_publication_mismatch','comparison_checkpoint_identity_changed',
    'comparison_unknown_grid_failure','comparison_source_geometry_mismatch',
    'comparison_must_not_write_inside_artifact','comparison_cleanup_failed'})


def identity(path):
    with Path(path).open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'bytes':Path(path).stat().st_size,'sha256':digest}


def save(path,value):
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w',encoding='utf8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')


def local(name):
    path=Path(__file__).with_name(name+'.py')
    spec=importlib.util.spec_from_file_location('drums_comparison_'+name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def event_metrics(report,frames,rate):
    rhythm=report.get('analysis',{}).get('rhythm',{})
    arrays=[rhythm.get(k) for k in ('beats_seconds','downbeats_seconds')]
    if any(not isinstance(values,list) or not 2<=len(values)<=100000
        or any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=frames/rate for x in values)
        or any(b<=a for a,b in zip(values,values[1:])) for values in arrays):
        return {'valid_event_arrays':False}
    beats,downbeats=([round(x*rate) for x in values] for values in arrays)
    import bisect
    indices=[];residuals=[]
    for event in downbeats:
        right=bisect.bisect_left(beats,event)
        index=min((i for i in (right-1,right) if 0<=i<len(beats)),key=lambda i:(abs(beats[i]-event),i))
        indices.append(index);residuals.append(abs(beats[index]-event))
    hist=Counter(b-a for a,b in zip(indices,indices[1:]))
    return {'valid_event_arrays':True,'beat_count':len(beats),'downbeat_count':len(downbeats),
        'spacing_histogram':dict(sorted(hist.items())),
        'tied_modes':sorted(k for k,v in hist.items() if v==max(hist.values())),
        'mode_fraction':max(hist.values())/(len(indices)-1),
        'nearest_beat_maximum_residual_frames':max(residuals),
        'last_beat_to_native_EOF_seconds':(frames-beats[-1])/rate,
        'last_downbeat_to_native_EOF_seconds':(frames-downbeats[-1])/rate,
        'time_signature_or_accuracy_established':False}


def compare_case(artifact_root,expected_path,case,*,order,checkpoint_profile='small0'):
    """Caller must also use existing3072MiB/600s outer process-tree guard."""
    if checkpoint_profile not in ('small0','final0'):
        raise ValueError('Unsupported beat checkpoint profile.')
    started=time.monotonic();case=Path(case).absolute()
    if any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')):
        raise ValueError('comparison_credentials_must_not_be_injected')
    if type(order) is not int or order not in ORDERS:
        raise ValueError('comparison_case_outside_authorized_set')
    if case.is_symlink() or case.resolve().is_relative_to(Path(artifact_root).resolve(strict=True)):
        raise ValueError('comparison_must_not_write_inside_artifact')
    expected=json.loads(Path(expected_path).read_bytes())
    rows=expected.get('files',[])
    if (expected.get('schema')!='playlist24-original-source-pins-v1' or len(rows)!=30
            or [row.get('order') for row in rows]!=list(range(1,31))):
        raise ValueError('comparison_expected_source_pins_invalid')
    original={k:rows[order-1][k] for k in ('bytes','sha256')}
    from djai.models import installed_model
    from djai.jobs import run_worker
    installed=installed_model() if checkpoint_profile=='small0' else installed_model(profile=checkpoint_profile)
    if installed is None:raise ValueError('comparison_local_checkpoint_required')
    checkpoint=identity(installed[0])
    L,N,D,B=(local(name) for name in ('launch','normalize','runner','batch_render'))
    provenance={name:identity(Path(module.__file__)) for name,module in
                (('launch',L),('normalize',N),('runner',D),('batch_render',B))}
    case.mkdir(parents=True,mode=0o700,exist_ok=False)
    result=None;failure=None;removed=[]
    phase='recovery'

    def remaining():
        value=600-(time.monotonic()-started)
        if value<1:raise ValueError('comparison_shared_allowance_exhausted')
        return value

    try:
        if shutil.disk_usage(case).free<3*1024**3:
            raise ValueError('comparison_disk_headroom_insufficient')
        manifest,recovery=L.restore_saved_stems(artifact_root,case/'analysis',order=order,
            expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
        remaining();phase='normalization'
        normalized=N.normalize(manifest,case/'analysis/common')
        remaining()
        if (normalized['sample_rate_hz']!=44100 or normalized['channels']!=2
                or normalized['equal_frame_geometry_verified'] is not True):
            raise ValueError('comparison_source_geometry_mismatch')
        frames=normalized['common_frames'];rate=normalized['sample_rate_hz']
        files=json.loads((case/'analysis/common/PRIVATE-COMMON-STEMS.json').read_bytes())['files']
        native=json.loads(Path(manifest).read_bytes())['files']
        before={role:identity(row['path']) for role,row in files.items()}
        if any(before[role]!={k:row[k] for k in ('bytes','sha256')} for role,row in files.items()):
            raise ValueError('comparison_input_identity_changed')
        observations=[]
        for role in ('source','drums'):
            phase='rhythm_'+role
            path=Path(files[role]['path']);input_identity=before[role]
            report=run_worker(path,case/('rhythm-'+role),module='djai.intro_rhythm_worker',
                result_name='intro-rhythm.json',parameters=({'backend':'beat_this'} if checkpoint_profile=='small0'
                    else {'backend':'beat_this','checkpoint_profile':checkpoint_profile}),
                timeout_seconds=min(480,remaining()),memory_mib=3072)
            remaining()
            timeline=report.get('source_timeline',{})
            if (report.get('status')!='complete' or report.get('source_sha256')!=input_identity['sha256']
                    or any(type(timeline.get(k)) is not int or timeline[k]!=v
                        for k,v in (('frames',frames),('sample_rate_hz',rate),('channels',2)))
                    or timeline.get('method')!='native_decoded_frame_count'
                    or report.get('analysis',{}).get('rhythm',{}).get('checkpoint_sha256')!=checkpoint['sha256']):
                raise ValueError('comparison_worker_source_or_clock_mismatch')
            if checkpoint_profile=='final0' and (report.get('checkpoint_profile')!=checkpoint_profile
                    or report.get('model')!=installed[1]
                    or report.get('analysis',{}).get('rhythm',{}).get('checkpoint_profile')!=checkpoint_profile
                    or report.get('checkpoint_identity')!=checkpoint):
                raise ValueError('comparison_worker_source_or_clock_mismatch')
            if report.get('supervision',{}).get('cleanup_complete') is not True:
                raise ValueError('comparison_worker_cleanup_not_verified')
            publication=Path(report['result_path']).resolve(strict=True)
            if not publication.is_relative_to((case/('rhythm-'+role)).resolve(strict=True)):
                raise ValueError('comparison_worker_publication_mismatch')
            saved=json.loads(publication.read_bytes())
            if (saved.get('status')!='complete' or saved.get('source_sha256')!=input_identity['sha256']
                    or saved.get('source_timeline')!=report.get('source_timeline')
                    or saved.get('analysis')!=report.get('analysis')):
                raise ValueError('comparison_worker_publication_mismatch')
            if checkpoint_profile=='final0' and any(saved.get(key)!=report.get(key) for key in
                    ('model','checkpoint_profile','checkpoint_identity','checkpoint_manifest_identity')):
                raise ValueError('comparison_worker_publication_mismatch')
            reason=None;grid=None
            try:
                grid=D.grid_from_rhythm(saved,input_identity['sha256'],frames,rate)
            except ValueError as error:
                if type(error) is not ValueError or len(error.args)!=1 or type(error.args[0]) is not str or error.args[0] not in GRID_REASONS:
                    raise ValueError('comparison_unknown_grid_failure') from None
                reason=error.args[0]
            if grid is not None:save(case/('GRID-'+role+'.json'),grid)
            observations.append({'rhythm_input_role':role,'rhythm_input_identity':input_identity,
                'original_track_identity':original,'normalized_full_mix_identity':before['source'],
                'common_geometry':{'frames':frames,'sample_rate_hz':rate,'channels':2},
                'raw_report_identity':identity(publication),'raw_source_sha256':saved['source_sha256'],
                'grid_predicate_passed':grid is not None,'grid_refusal_reason':reason,
                'event_diagnostics':event_metrics(saved,frames,rate),'checkpoint_identity':checkpoint,
                'native_clock_equal_verified':True,'sample_alignment_established':False,
                'grid_applied_to_renderer':False,'musical_acceptance':False})
            if checkpoint_profile=='final0':observations[-1]['checkpoint_profile']=checkpoint_profile
            save(case/('OBSERVATION-'+role+'.json'),observations[-1])
        phase='final_identity'
        current=installed_model() if checkpoint_profile=='small0' else installed_model(profile=checkpoint_profile)
        if current!=installed:raise ValueError('comparison_checkpoint_identity_changed')
        if any(identity(files[role]['path'])!=pin for role,pin in before.items()) or any(
                identity(row['path'])!={k:row[k] for k in ('bytes','sha256')} for row in native.values()):
            raise ValueError('comparison_input_identity_changed')
        remaining()
        result={'schema':'playlist24-paired-drums-rhythm-diagnostic-v1','status':'paired_comparison_complete',
            'order':order,'original_track_identity':original,'observations':observations,
            'elapsed_seconds_before_cleanup':time.monotonic()-started,'shared_case_allowance_seconds':600,
            'worker_memory_mib':3072,'same_verified_checkpoint_for_both_inputs':True,
            'original_native_and_common_inputs_rehashed_unchanged':True,'source_provenance':provenance,
            'comparison_source_identity':identity(Path(__file__)),'automatic_fallback_activated':False,
            'renderer_or_grid_policy_changed':False,'provider_requests':0,'model_downloads':0,
            'musical_acceptance':False,'professional_qualified':False}
    except Exception as error:
        code=error.args[0] if type(error) is ValueError and len(error.args)==1 and type(error.args[0]) is str and error.args[0] in OWN_REASONS else None
        failure={'schema':'playlist24-paired-drums-rhythm-diagnostic-v1','status':'paired_comparison_failed',
            'order':order,'failed_phase':phase,'reason_code':code,'private_exception_content_copied':False,
            'musical_acceptance':False,'professional_qualified':False}
    finally:
        # Existing complete explicit allowlist; preserves nativeMP3, artifact,
        # ledger, normalization/rhythm/observationJSON and all unlisted files.
        try:
            removed=B.cleanup_owned_intermediates(case)
        except Exception:
            failure={'schema':'playlist24-paired-drums-rhythm-diagnostic-v1','status':'paired_comparison_failed',
                'order':order,'failed_phase':'cleanup','reason_code':'comparison_cleanup_failed',
                'private_exception_content_copied':False,'musical_acceptance':False,'professional_qualified':False}
    if time.monotonic()-started>=600:
        failure={'schema':'playlist24-paired-drums-rhythm-diagnostic-v1','status':'paired_comparison_failed',
            'order':order,'failed_phase':'shared_deadline','reason_code':'comparison_shared_allowance_exhausted',
            'private_exception_content_copied':False,'musical_acceptance':False,'professional_qualified':False}
    result=result if failure is None else failure
    if checkpoint_profile=='final0':result['checkpoint_profile']=checkpoint_profile
    result.update(removed_replayable_intermediates=removed,total_elapsed_seconds=time.monotonic()-started)
    save(case/'COMPARISON-RESULT.json',result)
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--artifact-root',type=Path,required=True)
    parser.add_argument('--expected-sources',type=Path,required=True)
    parser.add_argument('--work-root',type=Path,required=True)
    parser.add_argument('--order',type=int,choices=ORDERS,required=True)
    parser.add_argument('--checkpoint-profile',choices=('small0','final0'),default='small0')
    args=parser.parse_args()
    try:
        if args.checkpoint_profile=='small0':
            result=compare_case(args.artifact_root,args.expected_sources,args.work_root,order=args.order)
        else:
            result=compare_case(args.artifact_root,args.expected_sources,args.work_root,order=args.order,
                checkpoint_profile=args.checkpoint_profile)
        print(json.dumps({'order':args.order,'status':result['status']}))
        return 0 if result['status']=='paired_comparison_complete' else 2
    except Exception:
        print(json.dumps({'order':args.order,'status':'paired_comparison_failed','private_exception_content_copied':False}))
        return 2


if __name__=='__main__':raise SystemExit(main())
