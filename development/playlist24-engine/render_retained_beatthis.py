"""Explicit retained Beat This! hypotheses; no estimator or model installation."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
import time

RATE = 44100
STEMS = ('source', 'vocals', 'drums', 'bass', 'piano', 'guitar', 'other')
POLICY = 'retained_beatthis_two_local_clocks_v1'
LIMITS = {'process_tree_mib':3072,'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536}
CHECKPOINTS = {'small0': {'bytes':8451101,'sha256':'6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b'},
 'final0': {'bytes':81058141,'sha256':'8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331'}}

def identity(path):
    h=hashlib.sha256(); size=0
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block); size+=len(block)
    return {'bytes':size,'sha256':h.hexdigest()}

def read(path):
    raw=Path(path).read_bytes()
    if len(raw)>4*1024**2: raise ValueError('retained_metadata_too_large')
    value=json.loads(raw)
    if type(value) is not dict: raise ValueError('retained_metadata_object_required')
    return value

def save(path,value):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf8') as f: json.dump(value,f,sort_keys=True,indent=2,allow_nan=False); f.write('\n')

def owned(root,member):
    if type(member) is not str or '\\' in member or ':' in member: raise ValueError('retained_member_invalid')
    rel=PurePosixPath(member)
    if rel.is_absolute() or any(p in ('','.','..') for p in member.split('/')): raise ValueError('retained_member_invalid')
    root=Path(root).resolve(strict=True); path=root.joinpath(*rel.parts)
    if any(p.is_symlink() for p in (path,*path.parents) if p!=root.parent):
        raise ValueError('retained_member_symlink')
    if not path.resolve(strict=True).is_relative_to(root) or not path.is_file(): raise ValueError('retained_member_escape')
    return path

def local(name):
    path=Path(__file__).with_name(name+'.py')
    spec=importlib.util.spec_from_file_location('retained_beatthis_'+name,path)
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module

def hex_digest(value,length=64):
    return type(value) is str and len(value)==length and all(c in '0123456789abcdef' for c in value)

def committed_authority(path,repo):
    path=Path(path).absolute(); repo=Path(repo).resolve(strict=True)
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to(repo): raise ValueError('retained_authority_not_committed')
    relative=path.resolve().relative_to(repo).as_posix()
    blob=subprocess.run(['git','-C',str(repo),'show','HEAD:'+relative],check=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=15).stdout
    if blob!=path.read_bytes(): raise ValueError('retained_authority_not_current')
    doc=read(path)
    if (doc.get('schema')!='retained_beatthis_render_authority_v1' or doc.get('status')!='independently_reviewed_retained_analysis'
        or doc.get('musical_acceptance') is not False or doc.get('professional_audio_review_passed') is not False
        or type(doc.get('cases')) is not dict): raise ValueError('retained_authority_schema_invalid')
    return doc

def canonical_inventory(repo,head):
    if not hex_digest(head,40): raise ValueError('retained_origin_head_invalid')
    data=subprocess.run(['git','-C',str(repo),'archive',head,'src/djai'],check=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=30).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        return {m.name:hashlib.sha256(tar.extractfile(m).read()).hexdigest() for m in tar.getmembers() if m.isfile() and m.name.endswith('.py')}

def guard_inventory(rows):
    if type(rows) is not dict: raise ValueError('retained_original_source_inventory_invalid')
    result={}
    for name,sha in rows.items():
        if type(name) is not str or name.count('/src/djai/')!=1 or not hex_digest(sha): raise ValueError('retained_original_source_inventory_invalid')
        rel='src/djai/'+name.split('/src/djai/',1)[1]
        if rel in result or any(x in ('','.','..') for x in rel.split('/')): raise ValueError('retained_original_source_inventory_invalid')
        result[rel]=sha
    return result

def stage_evidence(root,stage,authority_identity,repo,order,original):
    if type(stage) is not dict or stage.get('profile') not in CHECKPOINTS or stage.get('source_role')!='source': raise ValueError('retained_stage_invalid')
    origin=stage.get('origin',{}); prefix=origin.get('evidence_prefix')
    if (type(prefix) is not str or not prefix or not prefix.replace('-','').replace('_','').isalnum()
        or origin.get('run_status')!='completed' or origin.get('run_conclusion') not in ('success','failure')
        or not hex_digest(origin.get('head_sha'),40) or not hex_digest(origin.get('artifact_sha256'))
        or type(origin.get('artifact_name')) is not str or not origin['artifact_name']
        or any(type(origin.get(k)) is not int or origin[k]<=0 for k in ('run_id','run_attempt','artifact_id','artifact_bytes'))):
        raise ValueError('retained_origin_invalid')
    admission_path=owned(root,prefix+'/ADMISSION.json'); admission=read(admission_path)
    fields={'run':origin['run_id'],'head':origin['head_sha'],'attempt':origin['run_attempt'],'artifact_id':origin['artifact_id'],
        'artifact_name':origin['artifact_name'],'archive_bytes':origin['artifact_bytes'],'archive_sha256':origin['artifact_sha256']}
    if (admission.get('schema')!='playlist24-retained-beatthis-metadata-admission-v1'
        or any(admission.get(k)!=v for k,v in fields.items()) or admission.get('authority_identity')!=authority_identity
        or any(admission.get(k) is not True for k in ('all_members_CRC_verified','all_paths_verified','metadata_only'))):
        raise ValueError('retained_artifact_admission_mismatch')
    rows=stage.get('files',{})
    if set(rows)!= {'rhythm','normalization','launch','guard','stdout','stderr'}: raise ValueError('retained_stage_files_invalid')
    paths={'admission':admission_path}; docs={}
    for name,row in rows.items():
        if type(row) is not dict or set(row)!= {'member','bytes','sha256'}: raise ValueError('retained_stage_file_pin_invalid')
        path=owned(root,prefix+'/extracted/'+row['member'])
        if identity(path)!={k:row[k] for k in ('bytes','sha256')}: raise ValueError('retained_stage_file_changed')
        paths[name]=path
        if name not in ('stdout','stderr'): docs[name]=read(path)
    g=docs['guard']; command=g.get('command',[])
    if (g.get('status')!='complete' or type(g.get('returncode')) is not int or g['returncode']!=0
        or g.get('error') is not None or g.get('source_inventory_unchanged') is not True or g.get('limits')!=LIMITS
        or type(command) is not list or command[:3]!=['python','-B','development/playlist24-engine/launch.py']
        or command.count('--order')!=1 or command[command.index('--order')+1:command.index('--order')+2]!=[str(order)]
        or command.count('--source-sha256')!=1 or command[command.index('--source-sha256')+1:command.index('--source-sha256')+2]!=[original['sha256']]
        or command.count('--source-bytes')!=1 or command[command.index('--source-bytes')+1:command.index('--source-bytes')+2]!=[str(original['bytes'])]):
        raise ValueError('retained_original_analysis_guard_invalid')
    profile=stage['profile']
    if ((profile=='final0' and (command.count('--checkpoint-profile')!=1 or command[command.index('--checkpoint-profile')+1:command.index('--checkpoint-profile')+2]!=['final0']))
        or (profile=='small0' and '--checkpoint-profile' in command and command[command.index('--checkpoint-profile')+1:command.index('--checkpoint-profile')+2]!=['small0'])):
        raise ValueError('retained_original_guard_profile_invalid')
    values=[g.get(k) for k in ('elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib')]
    if (any(type(v) not in (int,float) or not math.isfinite(v) for v in values)
        or not 0<values[0]<=600 or not 0<values[1]<=3072 or values[2]<256): raise ValueError('retained_original_resource_evidence_invalid')
    historical=canonical_inventory(repo,origin['head_sha'])
    if (not historical or guard_inventory(g.get('source_hashes_at_launch'))!=historical
        or guard_inventory(docs['rhythm'].get('supervision',{}).get('implementation_hashes'))!=historical): raise ValueError('retained_original_source_epoch_mismatch')
    if 'source_hashes_after' in g and guard_inventory(g['source_hashes_after'])!=historical: raise ValueError('retained_original_source_epoch_changed')
    for name in ('stdout','stderr'):
        if identity(paths[name])['sha256']!=g.get(name+'_sha256'): raise ValueError('retained_original_guard_stream_changed')
    return paths,docs

def measure_pcm(path,frames,remaining):
    import numpy as np
    import soundfile as sf
    h=hashlib.sha256(); count=0
    with sf.SoundFile(path) as f:
        if f.samplerate!=RATE or f.channels!=2 or f.frames!=frames or f.subtype!='FLOAT': raise ValueError('retained_native_PCM_invalid')
        while True:
            remaining(); block=f.read(65536,dtype='float32',always_2d=True)
            if not len(block): break
            if not np.isfinite(block).all(): raise ValueError('retained_nonfinite_PCM')
            count+=len(block); h.update(np.asarray(block,dtype='<f4').tobytes(order='C'))
    if count!=frames: raise ValueError('retained_incomplete_PCM')
    return {'frames':count,'sample_rate_hz':RATE,'channels':2,'PCM_sha256':h.hexdigest()}

def rhythm_report(stage,docs,source_identity,frames,R):
    raw=docs['rhythm']; launch=docs['launch']; profile=stage['profile']; cp=CHECKPOINTS[profile]
    rh=raw.get('analysis',{}).get('rhythm',{}); timeline=raw.get('source_timeline',{}); model=raw.get('model',{})
    if (raw.get('status')!='complete' or raw.get('backend')!='beat_this' or raw.get('producer_module')!='djai.intro_rhythm_worker'
        or raw.get('source_sha256')!=source_identity['sha256'] or raw.get('supervision',{}).get('cleanup_complete') is not True
        or type(timeline.get('frames')) is not int or timeline['frames']!=frames or type(timeline.get('sample_rate_hz')) is not int
        or timeline['sample_rate_hz']!=RATE or type(timeline.get('channels')) is not int or timeline['channels']!=2
        or timeline.get('method')!='native_decoded_frame_count' or rh.get('status')!='estimated'
        or {k:model.get(k) for k in ('bytes','sha256')}!=cp or model.get('code_version')!='1.1.0'
        or rh.get('checkpoint_sha256')!=cp['sha256'] or rh.get('method')!=f'Beat This! {profile}, CPU, no DBN; local checkpoint.'
        or raw.get('checkpoint_profile',profile)!=profile or rh.get('checkpoint_profile',profile)!=profile
        or launch.get('schema')!='playlist24-normalized-analysis-launch-v1' or launch.get('status')!='normalized_source_bound_rhythm_job_ready'
        or launch.get('source_identity')!=source_identity or launch.get('common_frames')!=frames or launch.get('sample_rate_hz')!=RATE
        or launch.get('checkpoint_identity')!=cp or launch.get('worker_cleanup_complete') is not True
        or launch.get('supervised_worker')!='djai.intro_rhythm_worker' or launch.get('rhythm_publication_identity')!=identity_from_row(stage['files']['rhythm'])
        or launch.get('beat_count')!=len(rh.get('beats_seconds',[])) or launch.get('downbeat_count')!=len(rh.get('downbeats_seconds',[]))):
        raise ValueError('retained_raw_rhythm_source_profile_binding_invalid')
    if profile=='final0' and (raw.get('checkpoint_profile')!='final0' or raw.get('checkpoint_identity')!=cp
        or rh.get('checkpoint_profile')!='final0' or rh.get('checkpoint_bytes')!=cp['bytes']
        or launch.get('checkpoint_profile')!='final0' or launch.get('checkpoint_profile_verified') is not True
        or raw.get('checkpoint_manifest_identity')!=launch.get('checkpoint_manifest_identity')
        or type(raw.get('checkpoint_manifest_identity')) is not dict
        or set(raw['checkpoint_manifest_identity'])!={'bytes','sha256'}
        or type(raw['checkpoint_manifest_identity']['bytes']) is not int or raw['checkpoint_manifest_identity']['bytes']<=0
        or not hex_digest(raw['checkpoint_manifest_identity']['sha256'])):
        raise ValueError('retained_final0_manifest_binding_invalid')
    report={'status':'complete','source_sha256':source_identity['sha256'],'source_frames':frames,'sample_rate_hz':RATE,
        'analysis':{'rhythm':rh},'candidate_analysis':{'policy':POLICY,'historical_profile':profile,'historical_checkpoint':cp,
            'origin':stage['origin'],'original_rhythm_identity':identity_from_row(stage['files']['rhythm']),
            'original_supervised_estimate_reused':True,'currently_installed_model_claimed':False,'local_grid_recomputed':True,
            'events_composited_or_projected':False,'musical_acceptance':False,'professional_qualified':False}}
    grid=R.grid_from_rhythm(report,source_identity['sha256'],frames,grid_policy='local_observed')
    report['native_grid']=grid
    return report,grid

def identity_from_row(row):
    return {k:row[k] for k in ('bytes','sha256')}

def render_retained_beatthis(artifact_root,expected_sources,evidence_root,evidence_authority,work_root,*,order):
    started=time.monotonic(); root=Path(work_root).absolute(); repo=Path(__file__).resolve().parents[2]
    if type(order) is not int or not 1<=order<=30: raise ValueError('retained_order_invalid')
    if any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')): raise ValueError('retained_credentials_forbidden')
    if root.is_symlink() or any(root.resolve().is_relative_to(Path(p).resolve(strict=True)) for p in (artifact_root,evidence_root)):
        raise ValueError('retained_output_inside_input')
    authority=committed_authority(evidence_authority,repo); authority_pin=identity(evidence_authority)
    case=authority['cases'].get(str(order),{}); stages=case.get('stages',{})
    pins=read(expected_sources); rows=pins.get('files',[])
    if (pins.get('schema')!='playlist24-original-source-pins-v1' or len(rows)!=30
        or [x.get('order') for x in rows]!=list(range(1,31)) or set(stages)!= {'intro','outro'}): raise ValueError('retained_source_or_stage_authority_invalid')
    original=identity_from_row(rows[order-1])
    if original!=case.get('original'): raise ValueError('retained_original_source_mismatch')
    before={str(Path(expected_sources)):identity(expected_sources),str(Path(evidence_authority)):authority_pin}; evidence_docs={}
    for key,stage in stages.items():
        paths,docs=stage_evidence(evidence_root,stage,authority_pin,repo,order,original); evidence_docs[key]=docs
        before.update({str(p):identity(p) for p in paths.values()})
    root.mkdir(parents=True,exist_ok=False,mode=0o700)
    L,N,R,B=(local(n) for n in ('launch','normalize','runner','batch_render'))
    modules=dict(launch=L,normalize=N,runner=R,batch_render=B)
    code={name:identity(m.__file__) for name,m in modules.items()}; code['render_retained_beatthis']=identity(__file__)
    phase='restore'; failure=None; success=None
    def remaining():
        if time.monotonic()-started>=600: raise ValueError('retained_shared_deadline_exhausted')
    try:
        remaining()
        if shutil.disk_usage(root).free<3*1024**3: raise ValueError('retained_disk_headroom_insufficient')
        manifest,recovery=L.restore_saved_stems(artifact_root,root/'analysis',order=order,
            expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
        normalized=N.normalize(manifest,root/'analysis/common'); common=root/'analysis/common'
        data=read(common/'PRIVATE-COMMON-STEMS.json'); frames=normalized.get('common_frames')
        if (normalized.get('status')!='seven_common_rate_files_equal_length' or type(frames) is not int or not 20*RATE<=frames<=600*RATE
            or normalized.get('sample_rate_hz')!=RATE or normalized.get('channels')!=2 or data.get('order')!=order
            or data.get('schema')!='playlist24-private-common-stems-v1' or set(data.get('files',{}))!=set(STEMS)):
            raise ValueError('retained_fresh_seven_native_clock_invalid')
        files={}; pcm={}; phase='seven_complete_PCM'
        for role in STEMS:
            path=common/(role+'.wav'); row=data['files'][role]
            if Path(row['path']).resolve(strict=True)!=path.resolve(strict=True) or identity(path)!=identity_from_row(row): raise ValueError('retained_common_path_binding_invalid')
            for docs in evidence_docs.values():
                prior=docs['normalization']
                if (prior.get('status')!='seven_common_rate_files_equal_length' or prior.get('order')!=order
                    or prior.get('common_frames')!=frames or prior.get('sample_rate_hz')!=RATE or prior.get('channels')!=2
                    or set(prior.get('files',{}))!=set(STEMS) or normalized['files'][role]!=prior['files'][role]
                    or identity(path)!=prior['files'][role]['output_identity']): raise ValueError('retained_original_seven_native_binding_invalid')
            files[role]=path; pcm[role]=measure_pcm(path,frames,remaining)
            geo=normalized['files'][role]['common_geometry']
            if pcm[role]!={k:geo[k] for k in ('frames','sample_rate_hz','channels','PCM_sha256')}: raise ValueError('retained_whole_PCM_mismatch')
        seven={k:identity(v) for k,v in files.items()}; phase='retained_clocks'
        reports={}; grids={}; report_pins={}
        for key in ('intro','outro'):
            reports[key],grids[key]=rhythm_report(stages[key],evidence_docs[key],seven['source'],frames,R)
            filename='RHYTHM.json' if key=='intro' else 'OUTRO-RHYTHM.json'
            save(root/filename,reports[key]); report_pins[filename]=identity(root/filename)
        job=read(common/'PRIVATE-RENDER-JOB.json')
        if (set(job)!= {'inputs'} or set(job['inputs'])!= {'source','drums','bass','other','vocals'}
            or any(job['inputs'][r]!={'path':str(files[r]),'sha256':seven[r]['sha256']} for r in job['inputs'])):
            raise ValueError('retained_five_role_job_binding_invalid')
        job['rhythm']={'path':str(root/'RHYTHM.json'),'sha256':report_pins['RHYTHM.json']['sha256']}
        job['outro_rhythm']={'path':str(root/'OUTRO-RHYTHM.json'),'sha256':report_pins['OUTRO-RHYTHM.json']['sha256'],'grid_policy':'local_observed'}
        save(root/'PRIVATE-RETAINED-BEATTHIS-JOB.json',job); job_pin=identity(root/'PRIVATE-RETAINED-BEATTHIS-JOB.json')
        binding={'policy':POLICY,'authority_identity':authority_pin,'stages':stages,'seven_files':seven,'seven_whole_PCM':pcm,
            'normalized_result_identity':identity(common/'NORMALIZATION-RESULT.json'),'rhythm_reports':report_pins,'private_job_identity':job_pin,
            'editing_code':code,'original_source':original,'historical_model_installation_not_required':True,'local_grids_recomputed':True,
            'earliest_vocal_guard_unchanged':True,'inference_calls':0,'provider_requests':0,'musical_acceptance':False,'professional_qualified':False}
        save(root/'RETAINED-BEATTHIS-BINDING.json',binding); phase='unchanged_renderer'; remaining()
        result=R.render_saved(job,root/'render',review_policy='reference_engineering',tail_policy='terminal_endpoint',grid_policy='local_observed')
        remaining(); phase='final_bindings'
        if (any(identity(p)!=pin for p,pin in before.items()) or any(identity(p)!=seven[r] for r,p in files.items())
            or any(identity(root/name)!=pin for name,pin in report_pins.items())
            or identity(root/'PRIVATE-RETAINED-BEATTHIS-JOB.json')!=job_pin
            or any(identity(m.__file__)!=code[n] for n,m in modules.items()) or identity(__file__)!=code['render_retained_beatthis']):
            raise ValueError('retained_input_evidence_code_changed')
        if (read(root/'render/GRID.json')!=grids['intro'] or read(root/'render/OUTRO-GRID.json')!=grids['outro']
            or result!=read(root/'render/export/RESULT.json') or result.get('status')!='rendered_engineering_candidate'
            or result.get('review_policy')!='reference_engineering' or result.get('tail_policy')!='terminal_endpoint' or result.get('grid_policy')!='local_observed'
            or result.get('grid_selection')!=grids['intro'].get('local_observed_evidence')
            or result.get('grid_publication_identity')!=identity(root/'render/GRID.json')
            or result.get('outro_clock',{}).get('rhythm_identity')!=report_pins['OUTRO-RHYTHM.json']
            or result.get('outro_clock',{}).get('grid_identity')!=identity(root/'render/OUTRO-GRID.json')
            or result.get('reference_handoff',{}).get('accepted') is not True
            or result.get('reference_handoff',{}).get('status')!='passed_reference_engineering_contract'
            or result.get('inputs')!={r:seven[r] for r in job['inputs']} or result.get('source_frames')!=frames or result.get('sample_rate_hz')!=RATE
            or result.get('single_uniform_gain_no_compression') is not True
            or any(result.get(k) is not False for k in ('musical_acceptance','professional_audio_review_passed','vocal_absence_established'))):
            raise ValueError('retained_renderer_result_binding_invalid')
        exports={}
        for name in ('full.wav','full.mp3'):
            row=result.get('exports',{}).get(name,{}); peak=row.get('meter',{}).get('true_peak_dbfs')
            if (identity(root/'render/export'/name)!=identity_from_row(row) or type(peak) not in (int,float)
                or not math.isfinite(peak) or peak>-3.): raise ValueError('retained_export_or_peak_invalid')
            exports[name]=identity(root/'render/export'/name)
        success={'schema':'playlist24-retained-beatthis-render-v1','status':'rendered_retained_beatthis_engineering_candidate','order':order,
            'binding_identity':identity(root/'RETAINED-BEATTHIS-BINDING.json'),'result_identity':identity(root/'render/export/RESULT.json'),
            'grid_identity':identity(root/'render/GRID.json'),'outro_grid_identity':identity(root/'render/OUTRO-GRID.json'),
            'exports':exports,'inference_calls':0,'provider_requests':0,'musical_acceptance':False,'professional_qualified':False}
    except Exception as error:
        failure={'schema':'playlist24-retained-beatthis-render-v1','status':'retained_beatthis_render_refused','order':order,'phase':phase,
            'exception_type':type(error).__name__,'private_exception_content_copied':False,'musical_acceptance':False}
        if phase=='unchanged_renderer':
            try: failure['renderer_failure']=R.failure_details(error)
            except Exception: failure['renderer_failure']={'reason_code':None,'location':None}
    finally:
        try: cleanup=B.cleanup_owned_intermediates(root)
        except Exception:
            cleanup=[]; failure={'schema':'playlist24-retained-beatthis-render-v1','status':'retained_beatthis_render_refused','order':order,
                'phase':'cleanup','exception_type':'CleanupFailure','private_exception_content_copied':False,'musical_acceptance':False}
    if time.monotonic()-started>=600:
        failure={'schema':'playlist24-retained-beatthis-render-v1','status':'retained_beatthis_render_refused','order':order,'phase':'shared_deadline',
            'exception_type':'DeadlineExceeded','private_exception_content_copied':False,'musical_acceptance':False}
    outcome=failure if failure is not None else success; outcome['cleanup_removed_replayable_PCM']=cleanup
    save(root/'RETAINED-BEATTHIS-RESULT.json',outcome)
    return outcome

def main():
    parser=argparse.ArgumentParser()
    for flag in ('artifact-root','expected-sources','evidence-root','evidence-authority','work-root'): parser.add_argument('--'+flag,required=True,type=Path)
    parser.add_argument('--order',required=True,type=int); args=parser.parse_args()
    try: result=render_retained_beatthis(args.artifact_root,args.expected_sources,args.evidence_root,args.evidence_authority,args.work_root,order=args.order)
    except Exception as error:
        result={'status':'retained_beatthis_render_refused','phase':'admission','exception_type':type(error).__name__,'private_exception_content_copied':False}
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    return 0 if result['status']=='rendered_retained_beatthis_engineering_candidate' else 1

if __name__=='__main__': raise SystemExit(main())
