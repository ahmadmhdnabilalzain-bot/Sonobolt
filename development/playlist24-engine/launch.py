"""Analysis-only recovery of saved cloud stems and supervised rhythm launch.

No provider client, upload, download, submission, model installation or render.
Stale absolute paths are data; they are never used as source file authorities.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import time

ROLES=('source','vocals','bass','drums','guitar','piano','other')


class LaunchRefused(Exception):
    pass


def identity(path):
    path=Path(path)
    with path.open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'bytes':path.stat().st_size,'sha256':digest}


def read(path,cap=128*1024):
    path=Path(path)
    if path.is_symlink() or path.stat().st_size>cap:
        raise LaunchRefused('private_metadata_path_or_extent_invalid')
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise LaunchRefused('duplicate_private_metadata_field')
            result[key]=value
        return result
    def nonfinite(_):raise LaunchRefused('nonfinite_private_metadata')
    return json.loads(path.read_bytes(),object_pairs_hook=unique,parse_constant=nonfinite)


def save(path,value):
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w',encoding='utf-8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')


def preserved_copy(source,destination,expected):
    source,destination=Path(source),Path(destination)
    if source.is_symlink() or not source.is_file() or identity(source)!=expected:
        raise LaunchRefused('artifact_file_changed_or_not_expected')
    descriptor=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with source.open('rb') as reader,os.fdopen(descriptor,'wb') as writer:
        shutil.copyfileobj(reader,writer,1024*1024);writer.flush();os.fsync(writer.fileno())
    if identity(source)!=expected or identity(destination)!=expected:
        raise LaunchRefused('recovered_copy_identity_mismatch')


def restore_saved_stems(artifact_root,root,*,order,expected_source_sha256,expected_source_bytes):
    if (type(order) is not int or not 1<=order<=30 or type(expected_source_sha256) is not str
            or re.fullmatch('[0-9a-f]{64}',expected_source_sha256) is None
            or type(expected_source_bytes) is not int or not 0<expected_source_bytes<=20*1024**2):
        raise LaunchRefused('independent_original_identity_required')
    artifact=Path(artifact_root).resolve(strict=True)
    candidates=[]
    for path in artifact.rglob('PRIVATE-LOCAL-STEMS.json'):
        if (path.parent.name==f'{order:02d}' and path.parent.parent.name=='stems'
                and path.parent.parent.parent.name=='playlist24-acquisition'):
            candidates.append(path)
    if len(candidates)!=1:
        raise LaunchRefused('one_structural_saved_stem_manifest_required')
    manifest_path=candidates[0];stem_root=manifest_path.parent
    if manifest_path.is_symlink() or stem_root.resolve().is_relative_to(artifact) is False:
        raise LaunchRefused('artifact_manifest_escaped_owned_tree')
    raw=read(manifest_path);manifest_identity=identity(manifest_path)
    if (type(raw) is not dict or raw.get('schema')!='playlist24-private-saved-stems-v1'
            or type(raw.get('order')) is not int or raw['order']!=order
            or type(raw.get('files')) is not dict or set(raw['files'])!=set(ROLES)
            or type(raw['files'].get('source')) is not dict
            or raw.get('source_bytes_verified_before_stems') is not True
            or raw.get('sample_clock_decoded_alignment_verified') is not False
            or type(raw.get('original_source')) is not dict):
        raise LaunchRefused('saved_stem_manifest_contract_invalid')
    expected={'bytes':expected_source_bytes,'sha256':expected_source_sha256}
    if ({k:raw['files']['source'].get(k) for k in expected}!=expected
            or {k:raw['original_source'].get(k) for k in expected}!=expected):
        raise LaunchRefused('artifact_original_not_independently_bound')
    case=stem_root.parent.parent/'provider'/f'{order:02d}'
    if case.is_symlink() or not case.resolve(strict=True).is_relative_to(artifact):
        raise LaunchRefused('selected_ledger_escaped_owned_artifact')
    done=read(case/'DONE.json')
    if (type(done) is not dict or done.get('status')!='done' or type(done.get('order')) is not int
            or done['order']!=order or done.get('source_sha256')!=expected_source_sha256
            or type(done.get('source_bytes')) is not int or done['source_bytes']!=expected_source_bytes
            or type(done.get('outputs')) is not dict or set(done['outputs'])!=set(ROLES[1:])|{'instrum'}):
        raise LaunchRefused('completed_ledger_source_binding_invalid')
    root=Path(root).resolve(strict=False)
    if root.is_relative_to(artifact):raise LaunchRefused('recovery_must_not_write_inside_original_artifact')
    root.mkdir(parents=True,mode=0o700,exist_ok=False)
    if shutil.disk_usage(root).free<7*20*1024**2+256*1024**2:
        raise LaunchRefused('recovery_disk_headroom_insufficient')
    rebound={**raw,'files':{}};input_identities={}
    for role in ROLES:
        row=raw['files'][role]
        if (type(row) is not dict or type(row.get('sha256')) is not str
                or re.fullmatch('[0-9a-f]{64}',row['sha256']) is None
                or type(row.get('bytes')) is not int or not 0<row['bytes']<=20*1024**2):
            raise LaunchRefused('artifact_stem_identity_invalid')
        current={'bytes':row['bytes'],'sha256':row['sha256']}
        if role!='source' and (type(done['outputs'][role]) is not dict
                or type(done['outputs'][role].get('bytes')) is not int or done['outputs'][role].get('bytes')!=row['bytes']
                or done['outputs'][role].get('format')!='mp3'):
            raise LaunchRefused('ledger_saved_stem_extent_mismatch')
        # Deliberately ignore row['path'] and the old original_source path.
        original=stem_root/(role+'.mp3');destination=root/(role+'.mp3')
        preserved_copy(original,destination,current)
        input_identities[role]=current;rebound['files'][role]={**row,'path':str(destination)}
    rebound['original_source']={**raw['original_source'],'path':str(root/'source.mp3')}
    rebound['recovery_origin']='byte_verified_provider_return_of_independently_identified_original'
    preserved_copy(manifest_path,root/'RAW-PRIVATE-LOCAL-STEMS.json',manifest_identity)
    ledger=root/'RAW-LEDGER';ledger.mkdir(mode=0o700)
    ledger_hashes={}
    for path in sorted(case.iterdir()):
        if not path.is_file() or re.fullmatch(r'[A-Z][A-Z0-9-]{0,63}\.json',path.name) is None:
            raise LaunchRefused('unexpected_private_ledger_entry')
        if path.stat().st_size>128*1024:raise LaunchRefused('private_ledger_extent_invalid')
        expected_ledger=identity(path)
        preserved_copy(path,ledger/path.name,expected_ledger);ledger_hashes[path.name]=expected_ledger
    if not {'INTENT.json','ACCEPTED.json','DONE.json'}<=set(ledger_hashes):
        raise LaunchRefused('complete_original_selected_ledger_required')
    new_manifest=root/'PRIVATE-LOCAL-STEMS.json';save(new_manifest,rebound)
    report={'schema':'playlist24-analysis-recovery-v1','status':'seven_saved_stems_recovered_exactly',
        'order':order,'files':input_identities,'raw_manifest_identity':manifest_identity,
        'rebound_manifest_identity':identity(new_manifest),'preserved_ledger_identities':ledger_hashes,
        'original_reference':'verified_provider_return_copy_same_complete_original_bytes',
        'source_artifact_untouched':True,'stale_absolute_paths_followed':False,
        'provider_resume_authorized_by_this_copy':False,'provider_requests':0,'musical_acceptance':False}
    save(root/'RECOVERY-RESULT.json',report)
    return new_manifest,report


def launch_analysis(manifest_path,root,*,timeout_seconds=600,checkpoint_profile='small0'):
    if checkpoint_profile not in ('small0','final0'):
        raise LaunchRefused('unsupported_explicit_checkpoint_profile')
    if type(timeout_seconds) is not int or not 1<=timeout_seconds<=600:
        raise LaunchRefused('analysis_total_allowance_invalid')
    if any(os.environ.get(name) for name in ('GITHUB_TOKEN','GH_TOKEN','MVSEP_API_KEY')):
        raise LaunchRefused('analysis_credentials_must_not_be_injected')
    from djai.models import installed_model
    from djai.jobs import run_worker
    installed=installed_model() if checkpoint_profile=='small0' else installed_model(profile=checkpoint_profile)
    if installed is None:raise LaunchRefused('verified_local_beat_checkpoint_required_no_download')
    profile_identity=None;manifest_identity=None
    if checkpoint_profile=='final0':
        checkpoint=Path(installed[0]).resolve(strict=True)
        profile_identity=identity(checkpoint);manifest_path_on_disk=checkpoint.parent/'manifest.json'
        manifest_identity=identity(manifest_path_on_disk)
        if (installed[1].get('checkpoint_profile')!='final0'
                or installed[1].get('sha256')!=profile_identity['sha256']
                or installed[1].get('bytes')!=profile_identity['bytes']
                or read(manifest_path_on_disk)!=installed[1]):
            raise LaunchRefused('requested_checkpoint_profile_not_proven')
    started=time.monotonic();root=Path(root).absolute()
    if not root.is_dir():raise LaunchRefused('analysis_recovery_root_required')
    spec=importlib.util.spec_from_file_location('playlist_common_rate',Path(__file__).with_name('normalize.py'))
    normalizer=importlib.util.module_from_spec(spec);spec.loader.exec_module(normalizer)
    normalized=normalizer.normalize(manifest_path,root/'common')
    job=read(root/'common/PRIVATE-RENDER-JOB.json')
    source=Path(job['inputs']['source']['path'])
    source_identity=identity(source)
    if source_identity['sha256']!=job['inputs']['source']['sha256']:
        raise LaunchRefused('normalized_source_identity_changed')
    remaining=timeout_seconds-(time.monotonic()-started)
    if remaining<1:raise LaunchRefused('analysis_allowance_exhausted_before_worker')
    rhythm=run_worker(source,root/'rhythm',module='djai.intro_rhythm_worker',
        result_name='intro-rhythm.json',parameters=({'backend':'beat_this'} if checkpoint_profile=='small0' else
            {'backend':'beat_this','checkpoint_profile':checkpoint_profile}),
        timeout_seconds=min(remaining,480),memory_mib=3072)
    measured=rhythm.get('analysis',{}).get('rhythm',{})
    if (rhythm.get('status')!='complete' or rhythm.get('source_sha256')!=source_identity['sha256']
            or measured.get('status')!='estimated'):
        raise LaunchRefused('complete_source_bound_rhythm_estimate_required')
    path=Path(rhythm['result_path']).resolve(strict=True)
    if not path.is_relative_to(root/'rhythm') or read(path,2*1024**2).get('source_sha256')!=source_identity['sha256']:
        raise LaunchRefused('rhythm_publication_path_or_source_binding_invalid')
    saved=read(path,2*1024**2)
    if checkpoint_profile=='final0':
        expected_profile={'checkpoint_profile':checkpoint_profile,'checkpoint_identity':profile_identity,
            'checkpoint_manifest_identity':manifest_identity,'model':installed[1]}
        if (any(rhythm.get(key)!=value or saved.get(key)!=value for key,value in expected_profile.items())
                or saved.get('status')!='complete' or saved.get('source_sha256')!=source_identity['sha256']
                or saved.get('analysis')!=rhythm.get('analysis')
                or saved.get('source_timeline')!=rhythm.get('source_timeline')
                or measured.get('checkpoint_profile')!=checkpoint_profile
                or measured.get('checkpoint_sha256')!=profile_identity['sha256']
                or measured.get('checkpoint_bytes')!=profile_identity['bytes']
                or measured.get('method')!='Beat This! final0, CPU, no DBN; local checkpoint.'):
            raise LaunchRefused('requested_checkpoint_profile_not_proven')
    timeline=rhythm.get('source_timeline',{})
    if (timeline.get('frames')!=normalized['common_frames'] or timeline.get('sample_rate_hz')!=44100
            or timeline.get('channels')!=2 or timeline.get('method')!='native_decoded_frame_count'):
        raise LaunchRefused('rhythm_does_not_bind_complete_normalized_timeline')
    job['rhythm']={'path':str(path),'sha256':identity(path)['sha256']}
    if identity(source)!=source_identity:raise LaunchRefused('normalized_source_changed_during_rhythm')
    for row in job['inputs'].values():
        if identity(Path(row['path']))['sha256']!=row['sha256']:
            raise LaunchRefused('normalized_render_input_changed')
    if rhythm.get('supervision',{}).get('cleanup_complete') is not True:
        raise LaunchRefused('worker_cleanup_not_verified')
    current=installed_model() if checkpoint_profile=='small0' else installed_model(profile=checkpoint_profile)
    if current!=installed:raise LaunchRefused('checkpoint_manifest_changed_during_analysis')
    if checkpoint_profile=='final0' and (identity(checkpoint)!=profile_identity
            or identity(manifest_path_on_disk)!=manifest_identity
            or read(manifest_path_on_disk)!=installed[1]):
        raise LaunchRefused('checkpoint_manifest_changed_during_analysis')
    if time.monotonic()-started>timeout_seconds:raise LaunchRefused('analysis_total_allowance_exhausted')
    if checkpoint_profile=='final0':
        job['rhythm_profile_provenance']={'checkpoint_profile':checkpoint_profile,
            'checkpoint_identity':profile_identity,'checkpoint_manifest_identity':manifest_identity,
            'rhythm_publication_identity':identity(path),'source_identity':source_identity}
    save(root/'PRIVATE-ANALYZED-RENDER-JOB.json',job)
    report={'schema':'playlist24-normalized-analysis-launch-v1','status':'normalized_source_bound_rhythm_job_ready',
        'normalization_status':normalized['status'],'source_identity':source_identity,
        'sample_rate_hz':normalized['sample_rate_hz'],'common_frames':normalized['common_frames'],
        'rhythm_publication_identity':identity(path),'beat_count':len(measured.get('beats_seconds',[])),
        'downbeat_count':len(measured.get('downbeats_seconds',[])),
        'supervised_worker':'djai.intro_rhythm_worker','checkpoint_identity':identity(installed[0]),
        'worker_cleanup_complete':rhythm.get('supervision',{}).get('cleanup_complete') is True,
        'job_identity':identity(root/'PRIVATE-ANALYZED-RENDER-JOB.json'),
        'elapsed_seconds':time.monotonic()-started,'new_model_download':False,
        'automatic_vocal_cue_or_donor_accepted':False,'intro_outro_rendered':False,'musical_acceptance':False}
    if checkpoint_profile=='final0':
        report.update(checkpoint_profile=checkpoint_profile,checkpoint_profile_verified=True,
            checkpoint_manifest_identity=manifest_identity,
            rhythm_profile_provenance=job['rhythm_profile_provenance'])
    save(root/'ANALYSIS-LAUNCH-RESULT.json',report)
    return report


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--artifact-root',type=Path,required=True);p.add_argument('--work-root',type=Path,required=True)
    p.add_argument('--order',type=int,required=True);p.add_argument('--source-sha256',required=True)
    p.add_argument('--source-bytes',type=int,required=True);p.add_argument('--restore-only',action='store_true')
    p.add_argument('--checkpoint-profile',choices=('small0','final0'),default='small0')
    a=p.parse_args()
    try:
        manifest,_=restore_saved_stems(a.artifact_root,a.work_root,order=a.order,
            expected_source_sha256=a.source_sha256,expected_source_bytes=a.source_bytes)
        if not a.restore_only:
            if a.checkpoint_profile=='small0':launch_analysis(manifest,a.work_root)
            else:launch_analysis(manifest,a.work_root,checkpoint_profile=a.checkpoint_profile)
        print(json.dumps({'status':'saved_stems_restored' if a.restore_only else 'normalized_source_bound_rhythm_job_ready'}));return 0
    except LaunchRefused as error:
        print(json.dumps({'status':'analysis_launch_refused','reason':str(error)}));return 2
    except Exception as error:
        print(json.dumps({'status':'analysis_launch_failed','exception_type':type(error).__name__}));return 2


if __name__=='__main__':raise SystemExit(main())
