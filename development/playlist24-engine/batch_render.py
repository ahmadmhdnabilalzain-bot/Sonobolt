"""Cloud-only serial saved-stem renders; no provider submissions or credentials."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

MINIMUM_SCRATCH_FREE_BYTES=3*1024**3
REPLAYABLE_RELATIVE_PATHS=(
    'analysis/common/source.wav','analysis/common/vocals.wav','analysis/common/bass.wav',
    'analysis/common/drums.wav','analysis/common/guitar.wav','analysis/common/piano.wav',
    'analysis/common/other.wav',
    'render/source-decoded.wav','render/drums-decoded.wav','render/bass-decoded.wav',
    'render/other-decoded.wav','render/vocals-decoded.wav',
    'render/unmastered.wav','render/master/mastered.wav','render/master/mastered.mp3',
)


def identity(path):
    with Path(path).open('rb') as stream:
        return {'bytes':Path(path).stat().st_size,'sha256':hashlib.file_digest(stream,'sha256').hexdigest()}


def save(path,value):
    with path.open('x',encoding='utf8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')


def guarded(arguments):
    return subprocess.run(['python','-B','scripts/run_guarded_check.py',
        '--minimum-launch-mib','1536','--','python','-B',*arguments],check=False).returncode


def cleanup_owned_intermediates(case):
    """Drop replayable decoded buffers, never native MP3s or verified exports."""
    case=Path(case)
    if case.is_symlink():raise ValueError('owned_case_must_not_be_symlink')
    case=case.resolve(strict=True);targets=[]
    # Validate the complete allowlist before deleting even the first buffer.
    for relative in REPLAYABLE_RELATIVE_PATHS:
        path=case/relative
        if path.is_symlink():raise ValueError('owned_buffer_must_not_be_symlink')
        if not path.exists():continue
        if not path.resolve(strict=True).is_relative_to(case):raise ValueError('owned_buffer_escape')
        if not path.is_file():raise ValueError('owned_buffer_not_regular_file')
        targets.append((path,{'relative_path':relative,**identity(path)}))
    if targets:
        save(case/'CLEANUP-PLAN.json',{'schema':'playlist24-owned-replayable-cleanup-plan-v1',
            'status':'planned_owned_replayable_file_removal','files':[row for _,row in targets],
            'native_inputs_reports_exports_or_candidates_in_plan':False})
    removed=[]
    for path,row in targets:
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(case):
            raise ValueError('owned_buffer_boundary_changed_before_cleanup')
        if identity(path)!={key:row[key] for key in ('bytes','sha256')}:
            raise ValueError('owned_buffer_changed_before_cleanup')
        path.unlink();removed.append(row)
    return removed


def verified_final0_analysis(case):
    """Bind actual saved rhythm and analyzed job to the current verified model."""
    from djai.models import installed_model
    reason='requested_checkpoint_profile_not_proven'
    analysis=Path(case)/'analysis'
    report_path=analysis/'ANALYSIS-LAUNCH-RESULT.json'
    job_path=analysis/'PRIVATE-ANALYZED-RENDER-JOB.json'
    report=json.loads(report_path.read_bytes());job=json.loads(job_path.read_bytes())
    installed=installed_model(profile='final0')
    if installed is None:raise ValueError(reason)
    checkpoint=identity(installed[0]);manifest=identity(Path(installed[0]).parent/'manifest.json')
    rhythm_row=job.get('rhythm',{})
    original_path=Path(rhythm_row.get('path',''))
    path=original_path.resolve(strict=True)
    if (original_path.is_symlink() or not path.is_file() or path.stat().st_size>2*1024**2
            or (analysis/'rhythm').is_symlink()
            or not path.is_relative_to((analysis/'rhythm').resolve(strict=True))):
        raise ValueError(reason)
    rhythm_identity=identity(path);raw=json.loads(path.read_bytes())
    source=Path(job['inputs']['source']['path']).resolve(strict=True);source_identity=identity(source)
    expected={'checkpoint_profile':'final0','checkpoint_identity':checkpoint,
        'checkpoint_manifest_identity':manifest,'rhythm_publication_identity':rhythm_identity,
        'source_identity':source_identity}
    measured=raw.get('analysis',{}).get('rhythm',{});timeline=raw.get('source_timeline',{})
    if (report.get('status')!='normalized_source_bound_rhythm_job_ready'
            or report.get('checkpoint_profile')!='final0' or report.get('checkpoint_profile_verified') is not True
            or report.get('checkpoint_identity')!=checkpoint or report.get('checkpoint_manifest_identity')!=manifest
            or report.get('source_identity')!=source_identity or report.get('job_identity')!=identity(job_path)
            or report.get('rhythm_publication_identity')!=rhythm_identity
            or report.get('rhythm_profile_provenance')!=expected or job.get('rhythm_profile_provenance')!=expected
            or installed[1].get('checkpoint_profile')!='final0'
            or installed[1].get('sha256')!=checkpoint['sha256'] or installed[1].get('bytes')!=checkpoint['bytes']
            or json.loads((Path(installed[0]).parent/'manifest.json').read_bytes())!=installed[1]
            or job['inputs']['source']['sha256']!=source_identity['sha256']
            or rhythm_row.get('sha256')!=rhythm_identity['sha256']
            or raw.get('status')!='complete' or raw.get('source_sha256')!=source_identity['sha256']
            or raw.get('checkpoint_profile')!='final0' or raw.get('model')!=installed[1]
            or raw.get('checkpoint_identity')!=checkpoint or raw.get('checkpoint_manifest_identity')!=manifest
            or measured.get('status')!='estimated' or measured.get('checkpoint_profile')!='final0'
            or measured.get('checkpoint_sha256')!=checkpoint['sha256'] or measured.get('checkpoint_bytes')!=checkpoint['bytes']
            or measured.get('method')!='Beat This! final0, CPU, no DBN; local checkpoint.'
            or type(timeline.get('frames')) is not int or timeline['frames']!=report.get('common_frames')
            or type(timeline.get('sample_rate_hz')) is not int or timeline['sample_rate_hz']!=44100
            or type(timeline.get('channels')) is not int or timeline['channels']!=2
            or timeline.get('method')!='native_decoded_frame_count'
            or report.get('worker_cleanup_complete') is not True):
        raise ValueError(reason)
    return dict(expected,analysis_launch_identity=identity(report_path),job_identity=identity(job_path))


def run(artifact_root,expected_path,root,maximum,*,tail_policy='legacy',orders=None,checkpoint_profile='small0',grid_policy='global'):
    if any(os.environ.get(name) for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')):
        raise ValueError('render_credentials_must_not_be_injected')
    if checkpoint_profile not in ('small0','final0'):
        raise ValueError('unsupported_explicit_checkpoint_profile')
    if grid_policy not in ('global','local_observed'):
        raise ValueError('unsupported_explicit_grid_policy')
    if tail_policy not in ('legacy','terminal_transition','terminal_candidates','ending_pulse','terminal_endpoint'):
        raise ValueError('unsupported_explicit_tail_policy')
    rows=json.loads(expected_path.read_bytes())['files']
    if [row['order'] for row in rows]!=list(range(1,31)):
        raise ValueError('all30_independent_source_pins_required')
    for row in rows:
        if (type(row['bytes']) is not int or row['bytes']<1 or type(row['sha256']) is not str
                or re.fullmatch('[0-9a-f]{64}',row['sha256']) is None):
            raise ValueError('invalid_independent_source_pin')
    if type(maximum) is not int or not 1<=maximum<=30:raise ValueError('invalid_render_bound')
    if orders is None:
        selected=rows[:maximum]
    else:
        if (type(orders) not in (list,tuple) or len(orders)!=maximum
                or any(type(n) is not int or not 1<=n<=30 for n in orders)
                or list(orders)!=sorted(set(orders))):
            raise ValueError('invalid_explicit_selected_orders')
        selected=[rows[n-1] for n in orders]
    root=root.absolute();root.mkdir(parents=True,exist_ok=False)
    results=[]
    for row in selected:
        order=row['order'];case=root/f'{order:02d}';case.mkdir()
        result={'order':order,'original_source_identity':{k:row[k] for k in ('bytes','sha256')},
                'status':'not_started','musical_acceptance':False,'professional_qualified':False}
        phase='disk_admission'
        try:
            result['disk_space']={'minimum_free_bytes_required':MINIMUM_SCRATCH_FREE_BYTES,
                'free_bytes_before_case':shutil.disk_usage(root).free}
            if result['disk_space']['free_bytes_before_case']<MINIMUM_SCRATCH_FREE_BYTES:
                raise ValueError('serial_scratch_headroom_insufficient')
            phase='saved_stem_recovery_and_normalized_rhythm'
            code=guarded(['development/playlist24-engine/launch.py','--artifact-root',str(artifact_root),
                '--work-root',str(case/'analysis'),'--order',str(order),
                '--source-sha256',row['sha256'],'--source-bytes',str(row['bytes'])]
                +(['--checkpoint-profile',checkpoint_profile] if checkpoint_profile!='small0' else []))
            result['analysis_guard_exit']=code
            if code:raise ValueError('analysis_did_not_publish_ready_job')
            profile_provenance=None
            if checkpoint_profile=='final0':
                profile_provenance=verified_final0_analysis(case)
                result.update(checkpoint_profile=checkpoint_profile,checkpoint_profile_verified=True,
                    rhythm_profile_provenance=profile_provenance)
            phase='intro_outro_reference_render'
            code=guarded(['development/playlist24-engine/runner.py',
                '--job',str(case/'analysis/PRIVATE-ANALYZED-RENDER-JOB.json'),
                '--work-root',str(case/'render'),'--review-policy','reference_engineering']
                +(['--tail-policy',tail_policy] if tail_policy!='legacy' else [])
                +(['--grid-policy',grid_policy] if grid_policy!='global' else []))
            result['render_guard_exit']=code
            if code:raise ValueError('render_did_not_publish_verified_candidate')
            phase='saved_candidate_identity'
            export=case/'render/export';report=json.loads((export/'RESULT.json').read_bytes())
            if (report['status']!='rendered_engineering_candidate'
                    or report['musical_acceptance'] is not False
                    or report['professional_audio_review_passed'] is not False
                    or report['review_policy']!='reference_engineering'
                    or report['reference_handoff']['accepted'] is not True
                    or report['reference_handoff']['status']!='passed_reference_engineering_contract'):
                raise ValueError('candidate_result_contract_invalid')
            if checkpoint_profile=='final0':
                if verified_final0_analysis(case)!=profile_provenance:
                    raise ValueError('requested_checkpoint_profile_not_proven')
                if report.get('inputs',{}).get('source')!=profile_provenance['source_identity']:
                    raise ValueError('rendered_source_does_not_bind_requested_checkpoint_profile')
            if grid_policy=='local_observed':
                grid_path=case/'render/GRID.json'
                selected_grid=json.loads(grid_path.read_bytes())
                evidence=selected_grid.get('local_observed_evidence')
                if (type(evidence) is not dict
                        or evidence.get('policy')!='unique_local_observed_runs_v1'
                        or type(evidence.get('policy_version')) is not int or evidence['policy_version']!=1
                        or evidence.get('all_raw_events_retained') is not True
                        or type(evidence.get('invented_or_projected_anchors')) is not int
                        or evidence['invented_or_projected_anchors']!=0
                        or evidence.get('musical_phase_independently_verified') is not False
                        or evidence.get('source_sha256')!=report['inputs']['source']['sha256']
                        or evidence.get('sample_rate_hz')!=44100
                        or not evidence.get('qualified_local_runs')
                        or report.get('grid_policy')!=grid_policy
                        or report.get('grid_selection')!=evidence
                        or report.get('grid_publication_identity')!=identity(grid_path)
                        or selected_grid.get('source_sha256')!=report['inputs']['source']['sha256']
                        or selected_grid.get('grid_policy')!=grid_policy):
                    raise ValueError('requested_local_grid_policy_not_proven')
                result.update(grid_policy=grid_policy,grid_publication_identity=identity(grid_path),
                    grid_selection=evidence)
            expected_tail_tag={'terminal_candidates':'terminal_event_two_roles_v2',
                'ending_pulse':'ending_pulse_observed_endpoint_v1',
                'terminal_endpoint':'ending_pulse_terminal_endpoint_v2'}.get(tail_policy,'terminal_transition_event_roles_v1')
            expected_tail_version={'terminal_candidates':2,'ending_pulse':1,'terminal_endpoint':2}.get(tail_policy)
            if tail_policy!='legacy' and (report.get('tail_policy')!=tail_policy
                    or report.get('outro_selection',{}).get('policy')!=expected_tail_tag
                    or expected_tail_version is not None and (
                        type(report.get('outro_selection',{}).get('policy_version')) is not int
                        or report['outro_selection']['policy_version']!=expected_tail_version)):
                raise ValueError('requested_tail_policy_not_proven')
            for name in ('full.wav','full.mp3'):
                if identity(export/name)!={k:report['exports'][name][k] for k in ('bytes','sha256')}:
                    raise ValueError('candidate_export_changed')
            publication_identities={name:identity(export/name) for name in ('full.wav','full.mp3','RESULT.json')}
            pending=case/'verified-export-pending';pending.mkdir()
            for name in ('full.wav','full.mp3','RESULT.json'):
                source=export/name
                if (source.is_symlink() or not source.is_file()
                        or source.resolve(strict=True)!=case.resolve(strict=True)/'render/export'/name):
                    raise ValueError('candidate_export_must_be_owned_regular_file')
                os.link(source,pending/name,follow_symlinks=False)
                if identity(pending/name)!=publication_identities[name] or identity(source)!=publication_identities[name]:
                    raise ValueError('verified_candidate_link_identity_changed')
            published=root/'verified-candidates'/f'{order:02d}';published.parent.mkdir(exist_ok=True)
            pending.rename(published)
            result.update(status='saved_reference_engineering_candidate',
                result_identity=identity(export/'RESULT.json'),exports={name:identity(export/name) for name in ('full.wav','full.mp3')},
                publication_method='same_filesystem_immutable_hardlinks',published_file_identities=publication_identities)
        except Exception as error:
            result.update(status='refused_or_failed',failed_phase=phase,exception_type=type(error).__name__)
        finally:
            # Original downloaded artifact, all recovered native MP3s and every
            # report stay untouched. Only the enumerated disposable PCM buffers
            # are removed; all source material remains available for a replay.
            result.setdefault('disk_space',{'minimum_free_bytes_required':MINIMUM_SCRATCH_FREE_BYTES})
            result['disk_space']['free_bytes_before_cleanup']=shutil.disk_usage(root).free
            result['removed_replayable_intermediates']=cleanup_owned_intermediates(case)
            result['disk_space']['free_bytes_after_cleanup']=shutil.disk_usage(root).free
            result['disk_space']['removed_replayable_file_bytes']=sum(
                item['bytes'] for item in result['removed_replayable_intermediates'])
        save(case/'CASE-RESULT.json',result);results.append(result)
        print(json.dumps({'order':order,'status':result['status'],'target':maximum}),flush=True)
    passed=sum(x['status']=='saved_reference_engineering_candidate' for x in results)
    report={'schema':'playlist24-saved-render-batch-v1','status':'all_selected_engineering_candidates_saved' if passed==maximum else 'selected_tracks_have_refusals',
        'requested_tracks':maximum,'playlist_tracks':30,'selected_orders':[row['order'] for row in selected],
        'engineering_candidates':passed,'refused_tracks':maximum-passed,
        'tail_policy':tail_policy,
        'cases':results,'provider_submissions':0,'musical_acceptance':False,'professional_qualified':False,
        'original_pins_identity':identity(expected_path),'source_artifact_preserved':True}
    if grid_policy!='global':report['grid_policy']=grid_policy
    if checkpoint_profile=='final0':
        report.update(checkpoint_profile=checkpoint_profile,
            checkpoint_profile_verified_for_saved_candidates=passed>0 and all(
                row.get('checkpoint_profile_verified') is True for row in results
                if row['status']=='saved_reference_engineering_candidate'))
    save(root/'BATCH-RENDER-RESULT.json',report)
    return report


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--artifact-root',type=Path,required=True)
    parser.add_argument('--expected-sources',type=Path,required=True);parser.add_argument('--work-root',type=Path,required=True)
    parser.add_argument('--maximum',type=int,default=1)
    parser.add_argument('--tail-policy',choices=('legacy','terminal_transition','terminal_candidates','ending_pulse','terminal_endpoint'),default='legacy')
    parser.add_argument('--orders',type=int,nargs='+')
    parser.add_argument('--checkpoint-profile',choices=('small0','final0'),default='small0')
    parser.add_argument('--grid-policy',choices=('global','local_observed'),default='global')
    args=parser.parse_args()
    kwargs=dict(tail_policy=args.tail_policy,orders=args.orders)
    if args.checkpoint_profile!='small0':kwargs['checkpoint_profile']=args.checkpoint_profile
    if args.grid_policy!='global':kwargs['grid_policy']=args.grid_policy
    report=run(args.artifact_root,args.expected_sources,args.work_root,args.maximum,**kwargs)
    return 0 if report['engineering_candidates']==args.maximum else 2


if __name__=='__main__':raise SystemExit(main())
