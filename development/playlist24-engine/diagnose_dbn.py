"""Full-source posterior/decoder diagnostic, never a renderer or model installer."""
import argparse
from contextlib import contextmanager
import gc
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import socket
import time

ORDERS=(12,27)
FPS=50
DEPENDENCY_COMMIT='bffead9be61857fd44b2e0d3a2510d9d94c8f2d2'
CODE_PINS={
    'beat_this/inference.py':(12781,'ccccff4665399b931ebf181b73d264a6ad64fc1fe8acb4d3b950df825c47ce2d'),
    'beat_this/model/postprocessor.py':(8406,'431d6aeef41a8e9e9e63ee2577e895a5e214e0dbbcd2d505458cdfec02a611ee'),
    'madmom_infer/features/downbeats.py':(44178,'7df0825c51cb20c701dfa223f411e0c6ee14fa3c8bd7e4c8460092c207cfe647'),
    'madmom_infer/features/beats_hmm.py':(34219,'86dc1a5fdc0565c6e90f6d6df858208a6fe86003f22740fdb93437c89751c954'),
    'madmom_infer/ml/hmm.py':(25078,'1ecd83f16b54d35dc401eee353a745f8281c43e98b1f0d9c032476aa38dd12b9'),
    'madmom_infer/ml/_numba_hmm.py':(2940,'581c1217a8c14ae9f5864f348e4efdba2003e666c2947e92e31dfc6866540a5a'),
}


def identity(path):
    with Path(path).open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'bytes':Path(path).stat().st_size,'sha256':digest}


def save(path,value):
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w',encoding='utf8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')


def local(name):
    path=Path(__file__).with_name(name+'.py')
    spec=importlib.util.spec_from_file_location('dbn_diagnostic_'+name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


@contextmanager
def offline():
    """No IPv4/IPv6 connection may begin during diagnostic dependency use."""
    connect,connect_ex=socket.socket.connect,socket.socket.connect_ex
    def guarded(method):
        def call(sock,*args,**kwargs):
            if sock.family in (socket.AF_INET,socket.AF_INET6):
                raise ValueError('diagnostic_network_forbidden')
            return method(sock,*args,**kwargs)
        return call
    socket.socket.connect=guarded(connect);socket.socket.connect_ex=guarded(connect_ex)
    try:yield
    finally:socket.socket.connect=connect;socket.socket.connect_ex=connect_ex


def dependency_evidence():
    import beat_this
    import madmom_infer
    if importlib.metadata.version('beat-this')!='1.1.0' or madmom_infer.__version__!='0.3.0':
        raise ValueError('diagnostic_dependency_version_invalid')
    distribution=importlib.metadata.distribution('madmom-infer')
    direct=json.loads(distribution.read_text('direct_url.json') or '{}')
    vcs=direct.get('vcs_info',{})
    if (direct.get('url')!='https://github.com/openmirlab/madmom-infer.git'
            or vcs.get('vcs')!='git' or vcs.get('commit_id')!=DEPENDENCY_COMMIT):
        raise ValueError('diagnostic_dependency_commit_invalid')
    roots={'beat_this':Path(beat_this.__file__).resolve().parent,
           'madmom_infer':Path(madmom_infer.__file__).resolve().parent}
    result={}
    for name,(size,digest) in CODE_PINS.items():
        package,relative=name.split('/',1);path=roots[package]/relative
        actual=identity(path)
        if actual!={'bytes':size,'sha256':digest}:raise ValueError('diagnostic_dependency_source_invalid')
        result[name]=actual
    return {'packages':{name:importlib.metadata.version(name) for name in
        ('beat-this','madmom-infer','numpy','scipy','numba','llvmlite','torch','torchaudio','soxr')},
        'madmom_infer_commit':DEPENDENCY_COMMIT,'pinned_code':result,
        'source_licenses':['BeatThis MIT','madmom-infer BSD-2-Clause'],
        'madmom_pretrained_weights_used':False}


def joint_activations(raw):
    """Official BeatThis mathematical DBN input conversion, preserving raw data."""
    import numpy as np
    import torch
    value=np.asarray(raw)
    if (value.dtype!=np.float32 or value.ndim!=2 or value.shape[0]!=2
            or not 2<=value.shape[1]<=30002 or not np.isfinite(value).all()):
        raise ValueError('diagnostic_raw_logits_invalid')
    p=torch.from_numpy(value.copy()).double().sigmoid().numpy()
    p=p*(1-1e-5)+.5e-5
    return np.column_stack((np.maximum(p[0]-p[1],.5e-5),p[1]))


def summarize(values):
    import numpy as np
    values=np.asarray(values,dtype=float)
    return None if not len(values) else {'count':len(values),'minimum':float(values.min()),
        'median':float(np.median(values)),'p95':float(np.percentile(values,95)),
        'maximum':float(values.max())}


def event_support(times,raw,*,channel):
    """Uncalibrated posterior support and raw-positive-peak residual; no gate."""
    import numpy as np
    import torch
    logits=np.asarray(raw[channel],dtype=np.float32);prob=torch.from_numpy(logits.copy()).double().sigmoid().numpy()
    frames=np.rint(np.asarray(times)*FPS).astype(int)
    if np.any(frames<0) or np.any(frames>=len(logits)):raise ValueError('diagnostic_event_clock_invalid')
    peaks=np.flatnonzero(logits>0)
    # Match the official minimal peak neighborhood, while keeping ties visible.
    peaks=np.asarray([i for i in peaks if logits[i]>=np.max(logits[max(0,i-3):i+4])],dtype=int)
    residual=[float(np.min(np.abs(peaks-i))/FPS) for i in frames] if len(peaks) else []
    local=[float(np.max(prob[max(0,i-3):i+4])) for i in frames]
    return {'event_probability':summarize(prob[frames]),'maximum_probability_in_seven_frame_neighborhood':summarize(local),
        'nearest_positive_raw_peak_seconds':summarize(residual),'raw_positive_peak_count':len(peaks),
        'probabilities_calibrated':False,'musical_phase_or_accuracy_established':False}


def drum_attacks(path,frames,rate):
    import numpy as np
    import soundfile as sf
    rms=[];decoded=0;hop=rate//100
    with sf.SoundFile(path) as stream:
        if (stream.frames,stream.samplerate,stream.channels)!=(frames,rate,2):
            raise ValueError('diagnostic_drums_native_clock_invalid')
        while decoded<frames:
            chunk=stream.read(min(hop,frames-decoded),dtype='float32',always_2d=True)
            if not len(chunk) or not np.isfinite(chunk).all():raise ValueError('diagnostic_drums_values_invalid')
            rms.append(float(np.sqrt(np.mean(np.square(chunk,dtype=np.float64)))));decoded+=len(chunk)
    values=np.asarray(rms);rise=np.maximum(0,np.diff(values,prepend=values[0]))
    peaks=[i for i in range(len(rise)) if rise[i]>0 and rise[i]>=np.max(rise[max(0,i-2):i+3])]
    return np.asarray(peaks,dtype=float)*hop/rate


def attack_support(times,attacks):
    import numpy as np
    residual=[float(np.min(np.abs(attacks-t))) for t in times] if len(attacks) else []
    return {'nearest_positive_drum_RMS_rise_seconds':summarize(residual),
        'method':'10ms native stereo RMS; positive local rise maxima within20ms; no amplitude threshold',
        'independent_neural_model':False,'downbeat_or_word_truth_established':False}


def hypothesis(name,beats,downbeats,raw,*,frames,rate,attacks,positions=None):
    import numpy as np
    duration=frames/rate
    arrays=[];discarded=[]
    for original in (beats,downbeats):
        values=np.asarray(original,dtype=float)
        if values.ndim!=1 or not np.isfinite(values).all() or np.any(np.diff(values)<=0):
            raise ValueError('diagnostic_decoded_events_invalid')
        keep=(values>=0)&(values<=duration);arrays.append(values[keep]);discarded.append(int(np.count_nonzero(~keep)))
    beats,downbeats=arrays
    return {'kind':'model_peak_hypothesis' if name=='minimal' else 'meter_and_tempo_constrained_hypothesis',
        'decoder':name,'beats_seconds':beats.tolist(),'downbeats_seconds':downbeats.tolist(),
        'native_out_of_range_events_discarded':discarded,
        'beat_interval_seconds':summarize(np.diff(beats)),
        'observed_beats_between_decoded_downbeats':{str(int(k)):int(v) for k,v in zip(*np.unique(
            np.diff(np.searchsorted(beats,downbeats)),return_counts=True))},
        'beat_support':event_support(beats,raw,channel=0),
        'downbeat_support':event_support(downbeats,raw,channel=1),
        'drum_attack_timing':attack_support(beats,attacks),
        'downbeat_drum_attack_timing':attack_support(downbeats,attacks),
        'meter_prior':[3,4] if name=='dbn' else None,'decoded_bar_positions':positions,
        'musical_acceptance':False,'professional_qualified':False,'renderer_grid_published':False,
        'regularity_is_not_independent_accuracy':True}


def disagreement(minimal,dbn):
    """Descriptive event disagreement, deliberately without a passing cutoff."""
    import numpy as np
    result={}
    for field in ('beats_seconds','downbeats_seconds'):
        a,b=(np.asarray(report[field],dtype=float) for report in (minimal,dbn))
        def directed(source,target):
            residual=[float(np.min(np.abs(target-t))) for t in source] if len(target) else []
            return {'source_event_count':len(source),'target_event_count':len(target),
                'nearest_event_seconds':summarize(residual),
                'events_within_70ms':sum(value<=.07 for value in residual),
                'one_to_one_matching_established':False}
        result[field]={'minimal_to_dbn':directed(a,b),'dbn_to_minimal':directed(b,a)}
    return {'method':'bidirectional nearest decoded event distances; no one-to-one matching or truth reference',
        'events':result,'accuracy_or_musical_acceptance_established':False}


def diagnose_case(artifact_root,expected_sources,work_root,*,order):
    started=time.monotonic();root=Path(work_root).absolute()
    if any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')):
        raise ValueError('diagnostic_credentials_must_not_be_injected')
    if type(order) is not int or order not in ORDERS:raise ValueError('diagnostic_order_invalid')
    if root.is_symlink() or root.resolve().is_relative_to(Path(artifact_root).resolve(strict=True)):
        raise ValueError('diagnostic_output_inside_artifact')
    pins=json.loads(Path(expected_sources).read_bytes());rows=pins.get('files',[])
    if (pins.get('schema')!='playlist24-original-source-pins-v1' or len(rows)!=30
            or [x.get('order') for x in rows]!=list(range(1,31))):raise ValueError('diagnostic_original_pins_invalid')
    original={k:rows[order-1][k] for k in ('bytes','sha256')}
    root.mkdir(parents=True,mode=0o700,exist_ok=False)
    L,N,B=(local(name) for name in ('launch','normalize','batch_render'))
    result=None;failure=None;phase='recovery';removed=[]
    def remaining():
        if time.monotonic()-started>=600:raise ValueError('diagnostic_shared_allowance_exhausted')
    try:
        import shutil
        if shutil.disk_usage(root).free<3*1024**3:raise ValueError('diagnostic_disk_headroom_insufficient')
        with offline():
            deps=dependency_evidence();remaining()
            manifest,recovery=L.restore_saved_stems(artifact_root,root/'analysis',order=order,
                expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
            normalized=N.normalize(manifest,root/'analysis/common');remaining();phase='native_source'
            job=json.loads((root/'analysis/common/PRIVATE-RENDER-JOB.json').read_bytes())
            files=json.loads((root/'analysis/common/PRIVATE-COMMON-STEMS.json').read_bytes())['files']
            before={role:identity(row['path']) for role,row in files.items()}
            if any(before[role]!={key:row[key] for key in ('bytes','sha256')} for role,row in files.items()):
                raise ValueError('diagnostic_normalized_input_identity_invalid')
            source=Path(job['inputs']['source']['path']);source_identity=identity(source)
            if source_identity['sha256']!=job['inputs']['source']['sha256']:raise ValueError('diagnostic_source_changed')
            from djai.audio import load_audio,ANALYSIS_RATE,native_decoded_timeline
            from djai.models import installed_model
            from djai import audio as audio_module,models as models_module
            code_paths={'canonical/audio.py':Path(audio_module.__file__),
                'canonical/models.py':Path(models_module.__file__),'development/diagnose_dbn.py':Path(__file__),
                **{'development/'+name+'.py':Path(module.__file__) for name,module in
                    (('launch',L),('normalize',N),('batch_render',B))}}
            source_provenance={name:identity(path) for name,path in code_paths.items()}
            native=native_decoded_timeline(source,expected_sha256=source_identity['sha256'])['source_timeline']
            frames=native['frames'];rate=native['sample_rate_hz']
            if (rate!=44100 or native['channels']!=2 or frames!=normalized['common_frames']
                    or not 2<=frames/rate<=600):raise ValueError('diagnostic_native_source_invalid')
            installed=installed_model(profile='final0')
            if installed is None:raise ValueError('diagnostic_installed_final0_required')
            checkpoint=Path(installed[0]).resolve(strict=True);checkpoint_id=identity(checkpoint)
            manifest_path=checkpoint.parent/'manifest.json';model_manifest_id=identity(manifest_path)
            metadata,technical,signal,warnings=load_audio(source);remaining()
            if metadata['sha256']!=source_identity['sha256'] or ANALYSIS_RATE!=22050:raise ValueError('diagnostic_source_changed')
            import numpy as np
            import torch
            from beat_this.inference import Audio2Frames
            from beat_this.model.postprocessor import Postprocessor
            if signal.ndim!=1 or not np.isfinite(signal).all():raise ValueError('diagnostic_analysis_waveform_invalid')
            waveform={'frames':len(signal),'sample_rate_hz':ANALYSIS_RATE,'channels':1,
                'float32_PCM_sha256':hashlib.sha256(np.asarray(signal,dtype='<f4').tobytes()).hexdigest(),
                'method':'same canonical djai.audio.load_audio full FFmpeg mono22050 path as intro_rhythm_worker'}
            phase='one_final0_posterior';torch.set_num_threads(4)
            estimator=Audio2Frames(checkpoint_path=str(checkpoint),device='cpu',float16=False)
            beat,downbeat=estimator(signal,ANALYSIS_RATE)
            raw=np.stack((beat.cpu().numpy(),downbeat.cpu().numpy())).astype(np.float32,copy=False)
            joint=joint_activations(raw);remaining()
            raw_path=root/'RAW-LOGITS.npy'
            with raw_path.open('xb') as stream:np.save(stream,raw,allow_pickle=False)
            readback=np.load(raw_path,allow_pickle=False)
            if readback.dtype!=raw.dtype or readback.shape!=raw.shape or not np.array_equal(readback,raw):
                raise ValueError('diagnostic_saved_raw_logits_not_exact')
            del readback
            raw_id=identity(raw_path)
            save(root/'POSTERIOR.json',{'schema':'source_bound_beat_this_logits_v1','status':'posterior_retained',
                'order':order,'source_identity':source_identity,'original_track_identity':original,
                'native_timeline':native,'analysis_waveform':waveform,'checkpoint_identity':checkpoint_id,
                'checkpoint_manifest_identity':model_manifest_id,'dependency_evidence':deps,
                'source_provenance':source_provenance,
                'raw_logits_identity':raw_id,'shape':list(raw.shape),'dtype':'float32','fps':FPS,'time_origin_seconds':0,
                'raw_float32_logits_sha256':hashlib.sha256(np.asarray(raw,dtype='<f4').tobytes()).hexdigest(),
                'saved_raw_logits_readback_exact':True,
                'new_inference_not_prior_exact_posterior':True,'inference_calls':1,
                'nominal_frames_after_native_EOF':int(np.count_nonzero(np.arange(raw.shape[1])/FPS>frames/rate)),
                'probabilities_calibrated':False,'professional_qualified':False})
            minimal=Postprocessor(type='minimal',fps=FPS)
            mbeat,mdown=minimal(torch.from_numpy(raw[0]),torch.from_numpy(raw[1]))
            del estimator,beat,downbeat,signal,technical;gc.collect();remaining()
            if __import__('sys').platform=='linux':
                import ctypes
                ctypes.CDLL(None).malloc_trim(0)
            phase='drum_attack_measurement';attacks=drum_attacks(files['drums']['path'],frames,rate);remaining()
            minimal_report=hypothesis('minimal',mbeat,mdown,raw,frames=frames,rate=rate,attacks=attacks)
            save(root/'MINIMAL-HYPOTHESIS.json',minimal_report)
            phase='dbn_decoding'
            from madmom_infer.features.downbeats import DBNDownBeatTrackingProcessor
            import madmom_infer.ml.hmm as hmm
            decoder=DBNDownBeatTrackingProcessor(beats_per_bar=[3,4],min_bpm=55.,max_bpm=215.,fps=FPS,
                transition_lambda=100,observation_lambda=16,threshold=.05,correct=True,num_threads=1,fast_viterbi=True)
            output=decoder(joint);remaining()
            if (output.ndim!=2 or output.shape[1]!=2 or not np.isfinite(output).all()
                    or not np.isin(output[:,1],[1,2,3,4]).all()):raise ValueError('diagnostic_DBN_output_invalid')
            positions=output[(output[:,0]>=0)&(output[:,0]<=frames/rate),1].astype(int).tolist()
            dbn_report=hypothesis('dbn',output[:,0],output[output[:,1]==1,0],raw,
                frames=frames,rate=rate,attacks=attacks,positions=positions)
            compiled=getattr(hmm,'_NUMBA_VITERBI',None)
            dbn_report['implementation']={'dependency_commit':DEPENDENCY_COMMIT,'numba_requested':True,
                'numba_unavailable_flag':bool(getattr(hmm,'_NUMBA_VITERBI_UNAVAILABLE',True)),
                'loaded_numba_nopython_signature_count':len(getattr(compiled,'nopython_signatures',[])),
                'backend_telemetry_is_not_accuracy_or_speed_qualification':True}
            dbn_report['parameters']={'beats_per_bar':[3,4],'min_bpm':55.,'max_bpm':215.,'fps':FPS,
                'transition_lambda':100,'observation_lambda':16,'threshold':.05,'correct':True,
                'num_threads':1,'fast_viterbi':True}
            save(root/'DBN-HYPOTHESIS.json',dbn_report)
            save(root/'DECODER-DISAGREEMENT.json',disagreement(minimal_report,dbn_report))
            phase='final_identities'
            if (installed_model(profile='final0')!=installed or identity(checkpoint)!=checkpoint_id
                    or identity(manifest_path)!=model_manifest_id or identity(raw_path)!=raw_id
                    or dependency_evidence()!=deps or any(identity(row['path'])!=before[role] for role,row in files.items())
                    or any(identity(path)!=source_provenance[name] for name,path in code_paths.items())):
                raise ValueError('diagnostic_dependency_or_input_changed')
            remaining()
            result={'schema':'playlist24_paired_decoder_diagnostic_v1','status':'paired_decoder_diagnostic_complete',
                'order':order,'raw_logits_identity':raw_id,'source_identity':source_identity,'native_timeline':native,
                'hypotheses':{'minimal':identity(root/'MINIMAL-HYPOTHESIS.json'),'dbn':identity(root/'DBN-HYPOTHESIS.json')},
                'disagreement_identity':identity(root/'DECODER-DISAGREEMENT.json'),
                'inference_calls':1,'shared_case_allowance_seconds':600,'memory_mib':3072,
                'model_downloads':0,'provider_requests':0,'renderer_grid_published':False,'audio_exports':0,
                'musical_acceptance':False,'professional_qualified':False,
                'limitations':['DBN3/4 spacing is a constraint, not independent evidence of correct meter or phase.',
                    'Posterior and drum-attack support are uncalibrated; hats, snares, syncopation and leakage can mislead.',
                    'Case27 raw3/6 ambiguity is unresolved by forcing a3/4 meter set.',
                    'No result is substituted into a prior raw report or activated in a renderer.']}
    except Exception as error:
        failure={'schema':'playlist24_paired_decoder_diagnostic_v1','status':'paired_decoder_diagnostic_failed',
            'order':order,'failed_phase':phase,'exception_type':type(error).__name__,
            'private_exception_content_copied':False,'musical_acceptance':False,'professional_qualified':False}
    finally:
        try:removed=B.cleanup_owned_intermediates(root)
        except Exception:
            failure={'schema':'playlist24_paired_decoder_diagnostic_v1','status':'paired_decoder_diagnostic_failed',
                'order':order,'failed_phase':'cleanup','exception_type':'CleanupFailure',
                'private_exception_content_copied':False,'musical_acceptance':False,'professional_qualified':False}
    if time.monotonic()-started>=600:
        failure={'schema':'playlist24_paired_decoder_diagnostic_v1','status':'paired_decoder_diagnostic_failed',
            'order':order,'failed_phase':'shared_deadline','exception_type':'DeadlineExceeded',
            'private_exception_content_copied':False,'musical_acceptance':False,'professional_qualified':False}
    result=result if failure is None else failure
    result.update(elapsed_seconds=time.monotonic()-started,removed_replayable_intermediates=removed)
    save(root/'DIAGNOSTIC-RESULT.json',result)
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--artifact-root',type=Path,required=True)
    parser.add_argument('--expected-sources',type=Path,required=True)
    parser.add_argument('--work-root',type=Path,required=True)
    parser.add_argument('--order',type=int,choices=ORDERS,required=True)
    args=parser.parse_args()
    try:
        report=diagnose_case(args.artifact_root,args.expected_sources,args.work_root,order=args.order)
        print(json.dumps({'status':report['status'],'order':args.order}));return 0 if report['status']=='paired_decoder_diagnostic_complete' else 2
    except Exception as error:
        print(json.dumps({'status':'paired_decoder_diagnostic_failed','exception_type':type(error).__name__}));return 2


if __name__=='__main__':raise SystemExit(main())
