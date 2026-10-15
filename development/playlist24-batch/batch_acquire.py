"""Bounded cloud orchestration; each provider/acquisition command is guarded.

No DSP, models or automatic replacement of an uncertain submission. This pilot
must keep its original private ledger; a fresh workflow is not a resume.
"""
import argparse,hashlib,json,os,subprocess,time
from pathlib import Path


def save(path,value):
    with path.open('x',encoding='utf8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')


def invoke(command,*,provider):
    env=dict(os.environ)
    env.pop('GITHUB_TOKEN',None)
    if not provider:env.pop('MVSEP_API_KEY',None)
    process=subprocess.run(['python','-B','scripts/run_guarded_check.py',
        '--minimum-launch-mib','1536','--','python','-B',*command],env=env,check=False)
    if process.returncode!=0:
        raise RuntimeError('guarded_provider_or_download_refused_no_replay')


def run(intake,root,*,max_tracks=30,deadline_seconds=7200):
    if type(max_tracks) is not int or not 1<=max_tracks<=30:
        raise ValueError('invalid_track_bound')
    root=Path(root).absolute();root.mkdir(mode=0o700,parents=True,exist_ok=False)
    (root/'stems').mkdir(mode=0o700)
    local=Path(intake)/'PRIVATE-LOCAL-INPUTS.json';result=Path(intake)/'INTAKE-RESULT.json'
    rows=json.loads(local.read_bytes())['files']
    assert [row['order'] for row in rows]==list(range(1,31))
    summary=json.loads(result.read_bytes());assert summary['status']=='all30_original_assets_hash_verified'
    sizes={row['order']:row['bytes'] for row in summary['files']}
    provider_root=root/'provider';started=time.monotonic();completed=[]
    for cycle in range(1,101):
        if time.monotonic()-started>=deadline_seconds:
            status='bounded_wait_checkpoint_GET_resume_required';break
        pending=any(p.with_name('INTENT.json').exists() and not p.with_name('DONE.json').exists()
            for p in provider_root.glob('*/ACCEPTED.json'))
        invoke(['development/playlist24-batch/provider.py','--local-manifest',str(local),
            '--intake-result',str(result),'--work-root',str(provider_root),
            '--max-new-jobs','0' if pending else '1','--max-poll-seconds','240'],provider=True)
        for row in rows[:max_tracks]:
            order=row['order'];case=provider_root/f'{order:02d}'
            if order in completed or not (case/'DONE.json').exists():continue
            output=root/'stems'/f'{order:02d}'
            source=row['source']
            invoke(['development/playlist24-batch/download_stems.py','--done',str(case/'DONE.json'),
                '--original',source['path'],'--original-sha256',source['sha256'],
                '--original-bytes',str(sizes[order]),'--order',str(order),'--work-root',str(output)],provider=False)
            receipt=json.loads((output/'STEMS-RESULT.json').read_bytes())
            assert (receipt['order']==order and receipt['status']=='seven_saved_files_content_verified'
                and receipt['files']['source']['sha256']==source['sha256']
                and receipt['returned_original_matches_authorized_source'] is True)
            completed.append(order)
        progress={'schema':'playlist24-bounded-acquisition-progress-v1','cycle':cycle,
            'completed_orders':completed.copy(),'complete_stem_sets':len(completed),
            'maximum_tracks':max_tracks,'maximum_new_requests_per_cycle':1,
            'source_media_in_git':False,'intro_outro_rendered':False,'musical_acceptance':False}
        save(root/f'PROGRESS-{cycle:03d}.json',progress)
        print(json.dumps({'complete_stem_sets':len(completed),'target':max_tracks}),flush=True)
        if len(completed)==max_tracks:
            status='selected_stem_sets_acquired_native_decoding_pending';break
    else:status='bounded_cycle_checkpoint_GET_resume_required'
    out={**progress,'status':status,'private_ledger_must_be_preserved':True,
        'resubmission_after_unknown_outcome_forbidden':True}
    save(root/'BATCH-RESULT.json',out)
    return out


def main():
    p=argparse.ArgumentParser();p.add_argument('--intake-root',type=Path,required=True)
    p.add_argument('--work-root',type=Path,required=True);p.add_argument('--max-tracks',type=int,default=30)
    a=p.parse_args()
    try:run(a.intake_root,a.work_root,max_tracks=a.max_tracks);return 0
    except Exception as error:
        print(json.dumps({'status':'batch_acquisition_refused_preserve_ledger',
            'exception_type':type(error).__name__,'automatic_replay':False}));return 2


if __name__=='__main__':raise SystemExit(main())
