"""One bounded case17 opening measurement; no grid, cue, model or renderer."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import os
import shutil
import time
RATE=44100
ROLES=('source','vocals','drums','bass','piano','guitar','other')

def identity(path):
    with Path(path).open('rb')as f:return {'bytes':Path(path).stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}

def read(path):
    value=json.loads(Path(path).read_bytes())
    if type(value)is not dict:raise ValueError('entry_metadata_object_required')
    return value

def save(path,value):
    with Path(path).open('x',encoding='utf8',newline='\n')as f:json.dump(value,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')

def require(value):
    if not value:raise ValueError('entry_measurement_binding_invalid')

def local(name):
    path=Path(__file__).with_name(name+'.py');spec=importlib.util.spec_from_file_location('entry_probe_'+name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def measure_bins(path,frames,remaining):
    """Stream complete native PCM; report first90s100ms RMS/peak without padding."""
    import numpy as np
    import soundfile as sf
    digest=hashlib.sha256();cursor=0;end=min(frames,90*RATE);bins=[];hop=RATE//10
    with sf.SoundFile(path)as stream:
        require((stream.frames,stream.samplerate,stream.channels,stream.subtype)==(frames,RATE,2,'FLOAT'))
        while cursor<frames:
            remaining();block=stream.read(min(hop,frames-cursor),dtype='float32',always_2d=True)
            require(len(block)>0 and np.isfinite(block).all());digest.update(np.asarray(block,dtype='<f4').tobytes(order='C'))
            if cursor<end:
                part=block[:end-cursor];rms=float(np.sqrt(np.mean(np.square(part,dtype=np.float64))));peak=float(np.max(np.abs(part)))
                bins.append({'start_frame':cursor,'end_frame':cursor+len(part),'frames':len(part),'rms':rms,'sample_peak':peak,
                    'rms_dbfs':20*math.log10(rms)if rms>0 else None,'sample_peak_dbfs':20*math.log10(peak)if peak>0 else None})
            cursor+=len(block)
        require(cursor==frames and not len(stream.read(1,dtype='float32',always_2d=True)))
    return {'whole_PCM_sha256':digest.hexdigest(),'whole_native_frames_read':cursor,'analysis_window_end_frame':end,'bins':bins}

def measure_entry(artifact_root,expected_sources,work_root,*,order=17):
    started=time.monotonic();root=Path(work_root).absolute()
    require(type(order)is int and order==17)
    require(not any(os.environ.get(k)for k in('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    require(not root.exists()and not root.is_symlink()and not root.resolve().is_relative_to(Path(artifact_root).resolve(strict=True)))
    pins=read(expected_sources);rows=pins.get('files',[])
    require(pins.get('schema')=='playlist24-original-source-pins-v1'and len(rows)==30 and[x.get('order')for x in rows]==list(range(1,31)))
    original={k:rows[order-1][k]for k in('bytes','sha256')};pin_before=identity(expected_sources)
    root.mkdir(parents=True,mode=0o700);L,N,D,B=(local(n)for n in('launch','normalize','diagnose_dbn','batch_render'))
    modules=dict(launch=L,normalize=N,diagnose_dbn=D,batch_render=B);code={n:identity(m.__file__)for n,m in modules.items()};self_pin=identity(__file__)
    phase='restore';failure=None;success=None
    def remaining():
        if time.monotonic()-started>=600:raise ValueError('entry_measurement_shared_deadline')
    try:
        remaining();require(shutil.disk_usage(root).free>=3*1024**3)
        manifest,recovery=L.restore_saved_stems(artifact_root,root/'analysis',order=order,expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
        saved=read(manifest);require(set(saved.get('files',{}))==set(ROLES))
        native={role:Path(row['path'])for role,row in saved['files'].items()};native_pins={}
        for role,path in native.items():
            require(path.is_file()and not path.is_symlink()and path.resolve().is_relative_to(root.resolve()))
            native_pins[role]=identity(path);require(native_pins[role]=={k:saved['files'][role][k]for k in('bytes','sha256')})
        require(native_pins['source']==original);manifest_pin=identity(manifest)
        phase='normalize';normalized=N.normalize(manifest,root/'analysis/common');common=root/'analysis/common';data=read(common/'PRIVATE-COMMON-STEMS.json')
        frames=normalized.get('common_frames');require(type(frames)is int and 20*RATE<=frames<=600*RATE)
        require(normalized.get('status')=='seven_common_rate_files_equal_length'and normalized.get('order')==order and normalized.get('sample_rate_hz')==RATE and normalized.get('channels')==2)
        require(data.get('schema')=='playlist24-private-common-stems-v1'and data.get('order')==order and set(data.get('files',{}))==set(ROLES)and set(normalized['files'])==set(ROLES))
        common_files={};common_pins={}
        for role,row in data['files'].items():
            path=common/(role+'.wav');geo=normalized['files'][role]['common_geometry']
            require(path.is_file()and not path.is_symlink()and Path(row['path']).resolve(strict=True)==path.resolve(strict=True))
            common_files[role]=path;common_pins[role]=identity(path)
            require(common_pins[role]=={k:row[k]for k in('bytes','sha256')}==normalized['files'][role]['output_identity'])
            require(normalized['files'][role]['input_identity']==native_pins[role])
            require((geo['frames'],geo['sample_rate_hz'],geo['channels'],geo['subtype'])==(frames,RATE,2,'FLOAT'))
        report_pin=identity(common/'NORMALIZATION-RESULT.json');phase='opening_bins'
        measured={role:measure_bins(common_files[role],frames,remaining)for role in('source','drums','vocals')}
        for role,row in measured.items():require(row['whole_native_frames_read']==frames and row['whole_PCM_sha256']==normalized['files'][role]['common_geometry']['PCM_sha256'])
        save(root/'ENTRY-BINS.json',{'schema':'native_opening_bins_v1','order':order,'source_native_frames':frames,'sample_rate_hz':RATE,'roles':measured,'grid_or_bar_claims':False,'main_entry_selected':False,'musical_acceptance':False})
        phase='drum_attack_observations';remaining();attacks=D.drum_attacks(common_files['drums'],frames,RATE);remaining()
        times=[float(t)for t in attacks];require(all(math.isfinite(t)and 0<=t<frames/RATE for t in times)and all(a<b for a,b in zip(times,times[1:])))
        observation={'schema':'native_opening_entry_observations_v1','order':order,'source_native_frames':frames,'sample_rate_hz':RATE,
            'window_start_frame':0,'window_end_frame':min(frames,90*RATE),'bin_frames':RATE//10,'bins_identity':identity(root/'ENTRY-BINS.json'),
            'drum_attack_seconds_in_window':[t for t in times if t<90.],'whole_track_attack_count':len(times),
            'drum_attack_method':'existing10ms_drums_RMS_positive_rise_local_maximum_plus_minus2cells',
            'drum_attack_detector_is_not_kick_or_downbeat_truth':True,'grid_or_bar_claims':False,'main_entry_selected':False,'musical_acceptance':False}
        save(root/'ENTRY-OBSERVATIONS.json',observation);phase='readback'
        require(identity(expected_sources)==pin_before and identity(manifest)==manifest_pin and identity(common/'NORMALIZATION-RESULT.json')==report_pin)
        require(all(identity(p)==native_pins[r]for r,p in native.items())and all(identity(p)==common_pins[r]for r,p in common_files.items()))
        require(all(identity(m.__file__)==code[n]for n,m in modules.items())and identity(__file__)==self_pin);remaining()
        success={'schema':'bounded_native_entry_measurement_v1','status':'entry_measurement_complete','order':order,'source_native_frames':frames,'sample_rate_hz':RATE,
            'observations_identity':identity(root/'ENTRY-OBSERVATIONS.json'),'bins_identity':identity(root/'ENTRY-BINS.json'),'normalization_identity':report_pin,'original_source_identity':original,
            'seven_native_file_identities':native_pins,'seven_common_file_identities':common_pins,'seven_native_common_geometries':normalized['files'],
            'code':code,'grid_or_bar_claims':False,'main_entry_selected':False,'vocal_start_selected':False,'musical_acceptance':False,
            'audio_exported':False,'model_or_provider_requests':0,'elapsed_seconds_before_cleanup':time.monotonic()-started}
    except Exception as error:
        failure={'status':'entry_measurement_refused','order':order,'phase':phase,'exception_type':type(error).__name__,'private_exception_content_copied':False,'musical_acceptance':False}
    finally:
        try:cleanup=B.cleanup_owned_intermediates(root)
        except Exception:cleanup=[];failure={'status':'entry_measurement_refused','order':order,'phase':'cleanup','exception_type':'CleanupFailure','private_exception_content_copied':False,'musical_acceptance':False}
    if time.monotonic()-started>=600:failure={'status':'entry_measurement_refused','order':order,'phase':'shared_deadline','exception_type':'DeadlineExceeded','private_exception_content_copied':False,'musical_acceptance':False}
    result=failure if failure is not None else success;result['cleanup_removed_replayable_PCM']=cleanup
    save(root/('ENTRY-MEASUREMENT-FAILED.json'if failure is not None else'ENTRY-MEASUREMENT-RESULT.json'),result)
    return result

def main():
    p=argparse.ArgumentParser()
    for name in('artifact-root','expected-sources','work-root'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--order',type=int,default=17,choices=(17,));a=p.parse_args()
    try:r=measure_entry(a.artifact_root,a.expected_sources,a.work_root,order=a.order)
    except Exception as error:r={'status':'entry_measurement_refused','phase':'admission','exception_type':type(error).__name__,'private_exception_content_copied':False}
    print(json.dumps(r,sort_keys=True,allow_nan=False));return 0 if r['status']=='entry_measurement_complete'else 1

if __name__=='__main__':raise SystemExit(main())
