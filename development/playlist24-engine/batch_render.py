"""Cloud-only serial saved-stem renders; no provider submissions or credentials."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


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
    case=case.resolve(strict=True);targets=[]
    for role in ('source','vocals','bass','drums','guitar','piano','other'):
        targets.append(case/'analysis/common'/(role+'.wav'))
    targets.append(case/'render/unmastered.wav')
    for name in ('mastered.wav','mastered.mp3'):
        targets.append(case/'render/master'/name)
    removed=[]
    for path in targets:
        if path.is_symlink():raise ValueError('owned_buffer_must_not_be_symlink')
        if not path.exists():continue
        if not path.resolve(strict=True).is_relative_to(case):raise ValueError('owned_buffer_escape')
        row={'relative_path':path.relative_to(case).as_posix(),**identity(path)}
        path.unlink();removed.append(row)
    return removed


def run(artifact_root,expected_path,root,maximum):
    if any(os.environ.get(name) for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')):
        raise ValueError('render_credentials_must_not_be_injected')
    rows=json.loads(expected_path.read_bytes())['files']
    if [row['order'] for row in rows]!=list(range(1,31)):
        raise ValueError('all30_independent_source_pins_required')
    for row in rows:
        if (type(row['bytes']) is not int or row['bytes']<1 or type(row['sha256']) is not str
                or re.fullmatch('[0-9a-f]{64}',row['sha256']) is None):
            raise ValueError('invalid_independent_source_pin')
    if type(maximum) is not int or not 1<=maximum<=30:raise ValueError('invalid_render_bound')
    root=root.absolute();root.mkdir(parents=True,exist_ok=False)
    results=[]
    for row in rows[:maximum]:
        order=row['order'];case=root/f'{order:02d}';case.mkdir()
        result={'order':order,'original_source_identity':{k:row[k] for k in ('bytes','sha256')},
                'status':'not_started','musical_acceptance':False,'professional_qualified':False}
        phase='disk_admission'
        try:
            if shutil.disk_usage(root).free<3*1024**3:raise ValueError('serial_scratch_headroom_insufficient')
            phase='saved_stem_recovery_and_normalized_rhythm'
            code=guarded(['development/playlist24-engine/launch.py','--artifact-root',str(artifact_root),
                '--work-root',str(case/'analysis'),'--order',str(order),
                '--source-sha256',row['sha256'],'--source-bytes',str(row['bytes'])])
            result['analysis_guard_exit']=code
            if code:raise ValueError('analysis_did_not_publish_ready_job')
            phase='intro_outro_reference_render'
            code=guarded(['development/playlist24-engine/runner.py',
                '--job',str(case/'analysis/PRIVATE-ANALYZED-RENDER-JOB.json'),
                '--work-root',str(case/'render'),'--review-policy','reference_engineering'])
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
            for name in ('full.wav','full.mp3'):
                if identity(export/name)!={k:report['exports'][name][k] for k in ('bytes','sha256')}:
                    raise ValueError('candidate_export_changed')
            pending=case/'verified-export-pending';pending.mkdir()
            for name in ('full.wav','full.mp3','RESULT.json'):
                shutil.copyfile(export/name,pending/name)
                if identity(pending/name)!=identity(export/name):raise ValueError('verified_candidate_copy_changed')
            published=root/'verified-candidates'/f'{order:02d}';published.parent.mkdir(exist_ok=True)
            pending.rename(published)
            result.update(status='saved_reference_engineering_candidate',
                result_identity=identity(export/'RESULT.json'),exports={name:identity(export/name) for name in ('full.wav','full.mp3')})
        except Exception as error:
            result.update(status='refused_or_failed',failed_phase=phase,exception_type=type(error).__name__)
        finally:
            # Original downloaded artifact, all recovered native MP3s and every
            # report stay untouched. Only the enumerated disposable PCM buffers
            # are removed; all source material remains available for a replay.
            result['removed_replayable_intermediates']=cleanup_owned_intermediates(case)
        save(case/'CASE-RESULT.json',result);results.append(result)
        print(json.dumps({'order':order,'status':result['status'],'target':maximum}),flush=True)
    passed=sum(x['status']=='saved_reference_engineering_candidate' for x in results)
    report={'schema':'playlist24-saved-render-batch-v1','status':'all_selected_engineering_candidates_saved' if passed==maximum else 'selected_tracks_have_refusals',
        'requested_tracks':maximum,'engineering_candidates':passed,'refused_tracks':maximum-passed,
        'cases':results,'provider_submissions':0,'musical_acceptance':False,'professional_qualified':False,
        'original_pins_identity':identity(expected_path),'source_artifact_preserved':True}
    save(root/'BATCH-RENDER-RESULT.json',report)
    return report


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--artifact-root',type=Path,required=True)
    parser.add_argument('--expected-sources',type=Path,required=True);parser.add_argument('--work-root',type=Path,required=True)
    parser.add_argument('--maximum',type=int,default=1);args=parser.parse_args()
    report=run(args.artifact_root,args.expected_sources,args.work_root,args.maximum)
    return 0 if report['engineering_candidates']==args.maximum else 2


if __name__=='__main__':raise SystemExit(main())
