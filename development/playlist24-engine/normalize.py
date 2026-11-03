"""Cloud-only whole-file sample-rate admission; no gain or musical edits."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np
import soundfile as sf

RATE=44100
ROLES=('source','vocals','bass','drums','guitar','piano','other')
INPUT_ROLES=('source','drums','bass','other','vocals')


class NormalizationRefused(Exception):
    pass


def identity(path):
    path=Path(path)
    with path.open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'bytes':path.stat().st_size,'sha256':digest}


def save(path,value):
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w',encoding='utf-8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')


def admit(manifest_path):
    path=Path(manifest_path).resolve(strict=True)
    if path.stat().st_size>128*1024:
        raise NormalizationRefused('saved_stem_manifest_byte_limit')
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise NormalizationRefused('duplicate_manifest_field')
            result[key]=value
        return result
    value=json.loads(path.read_bytes(),object_pairs_hook=unique)
    if (type(value) is not dict or value.get('schema')!='playlist24-private-saved-stems-v1'
            or type(value.get('order')) is not int or not 1<=value['order']<=30
            or type(value.get('files')) is not dict or set(value['files'])!=set(ROLES)
            or value.get('source_bytes_verified_before_stems') is not True
            or value.get('sample_clock_decoded_alignment_verified') is not False):
        raise NormalizationRefused('saved_stem_manifest_contract_invalid')
    files={};seen=set()
    for role,row in value['files'].items():
        if (type(row) is not dict or type(row.get('path')) is not str
                or type(row.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}',row['sha256']) is None
                or type(row.get('bytes')) is not int or not 0<row['bytes']<=20*1024**2):
            raise NormalizationRefused('saved_stem_identity_invalid')
        item=Path(row['path'])
        if (item.is_symlink() or not item.is_absolute() or item.resolve(strict=True).parent!=path.parent
                or item.name!=role+'.mp3' or item.resolve() in seen
                or identity(item)!={'bytes':row['bytes'],'sha256':row['sha256']}):
            raise NormalizationRefused('saved_stem_path_or_content_changed')
        seen.add(item.resolve());files[role]=item
    original=value.get('original_source')
    source=value['files']['source']
    if (type(original) is not dict or original.get('bytes')!=source['bytes']
            or original.get('sha256')!=source['sha256'] or type(original.get('path')) is not str):
        raise NormalizationRefused('preserved_original_binding_invalid')
    original_path=Path(original['path']).resolve(strict=True)
    if identity(original_path)!={'bytes':source['bytes'],'sha256':source['sha256']}:
        raise NormalizationRefused('preserved_original_changed')
    return value,files,original_path


def whole_decode(path,destination):
    from djai.audio import executable,_hidden
    # No -t, atrim, apad, async, loudnorm, compressor, limiter, tempo or seek.
    subprocess.run([executable('ffmpeg'),'-nostdin','-hide_banner','-v','error','-xerror','-n',
        '-protocol_whitelist','file,pipe','-i',str(path),'-map','0:a:0','-vn',
        '-map_metadata','-1','-ac','2','-ar',str(RATE),'-c:a','pcm_f32le',str(destination)],
        capture_output=True,timeout=180,check=True,umask=0o077,**_hidden())
    info=sf.info(destination)
    if info.samplerate!=RATE or info.channels!=2 or info.subtype!='FLOAT' or not 0<info.frames<=600*RATE:
        raise NormalizationRefused('common_rate_output_geometry_invalid')
    digest=hashlib.sha256();peak=0.
    with sf.SoundFile(destination) as reader:
        for block in reader.blocks(blocksize=65536,dtype='float32',always_2d=True):
            if not np.isfinite(block).all() or np.max(np.abs(block))>1e6:
                raise NormalizationRefused('common_rate_output_PCM_invalid')
            digest.update(np.asarray(block,dtype='<f4').tobytes())
            peak=max(peak,float(np.max(np.abs(block))))
    return {'frames':info.frames,'sample_rate_hz':RATE,'channels':2,'subtype':'FLOAT',
        'PCM_sha256':digest.hexdigest(),'sample_peak':peak}


def offset_diagnostics(paths,frames,rate=RATE):
    """Report-only bounded cross-correlation; never shift, repair or certify."""
    from scipy.signal import correlate,correlation_lags
    width=min(frames,30*rate)
    if width<4:
        raise NormalizationRefused('diagnostic_window_too_short')
    starts=sorted({0,max(0,(frames-width)//2),max(0,frames-width)})
    maximum=min(round(.25*rate),width//4)
    observations=[]
    for start in starts:
        def read(role):
            with sf.SoundFile(paths[role]) as stream:
                stream.seek(start)
                value=stream.read(width,dtype='float64',always_2d=True)
            if value.shape!=(width,2) or not np.isfinite(value).all():
                raise NormalizationRefused('diagnostic_PCM_window_invalid')
            return np.mean(value,axis=1)
        original=read('source')
        combined=sum((read(role) for role in ROLES if role!='source'),np.zeros(width))
        original-=np.mean(original);combined-=np.mean(combined)
        denominator=float(np.linalg.norm(original)*np.linalg.norm(combined))
        row={'start_frame':start,'frames':width,'lag_search_frames':[-maximum,maximum]}
        if denominator<=1e-12 or not math.isfinite(denominator):
            row.update(status='unavailable_low_or_cancelled_mono_energy',best_lag_frames=None,
                best_correlation=None,zero_lag_correlation=None)
        else:
            scores=correlate(combined,original,mode='full',method='fft')
            lags=correlation_lags(width,width,mode='full')
            eligible=np.flatnonzero(np.abs(lags)<=maximum)
            index=int(eligible[np.argmax(scores[eligible])])
            row.update(status='measured_heuristic',best_lag_frames=int(lags[index]),
                best_correlation=float(scores[index]/denominator),
                zero_lag_correlation=float(np.dot(combined,original)/denominator))
        observations.append(row)
    return {'method':'scipy_FFT_cross_correlation_of_mono_sum_six_stems_vs_common_source',
        'windows':observations,'maximum_window_seconds':30,'maximum_windows':3,
        'positive_lag_means':'summed_stems_later_than_source',
        'score_kind':'uncalibrated_normalized_correlation','automatic_shift_applied':False,
        'alignment_established':False,'limitations':['Separated stems need not sum exactly to the source.',
            'Mono cancellation, periodic music and separation artifacts can bias lag estimates.',
            'Best lag is a diagnostic hypothesis, not a verified sync offset or accuracy score.']}


def normalize(manifest_path,root):
    from djai import audio as audio_backend
    from djai.audio import native_decoded_timeline
    value,files,original=admit(manifest_path)
    root=Path(root).absolute();root.mkdir(mode=0o700,parents=True,exist_ok=False)
    # Seven complete600s FLOAT stereo files plus safety room; no cleanup of inputs.
    if shutil.disk_usage(root).free<7*600*RATE*8+256*1024**2:
        raise NormalizationRefused('normalization_disk_headroom_insufficient')
    outputs={};rows={};frames=None
    for role in ROLES:
        source_row=value['files'][role]
        native=native_decoded_timeline(files[role],expected_sha256=source_row['sha256'])['source_timeline']
        if native['channels']!=2 or not 0<native['frames']<=native['sample_rate_hz']*600:
            raise NormalizationRefused('native_source_geometry_unsupported')
        destination=root/(role+'.wav')
        common=whole_decode(files[role],destination)
        numerator=native['frames']*RATE
        error=common['frames']-numerator/native['sample_rate_hz']
        if abs(error)>1.:
            raise NormalizationRefused('whole_file_resampled_duration_not_preserved')
        rows[role]={'input_identity':{'bytes':source_row['bytes'],'sha256':source_row['sha256']},
            'native_geometry':native,'common_geometry':common,'output_identity':identity(destination),
            'rational_expected_common_frames':{'numerator':numerator,'denominator':native['sample_rate_hz']},
            'rounding_error_common_frames':error,'resampling_applied':native['sample_rate_hz']!=RATE}
        outputs[role]=destination
        # Preserve actual results, including any refusal-causing unequal lengths.
        save(root/(role+'-GEOMETRY.json'),rows[role])
        if frames is None:frames=common['frames']
        elif common['frames']!=frames:
            raise NormalizationRefused('unequal_decoded_common_lengths_no_crop_or_padding')
        if identity(files[role])!=rows[role]['input_identity']:
            raise NormalizationRefused('saved_native_input_changed')
    diagnostics=offset_diagnostics(outputs,frames)
    if identity(original)!={k:value['original_source'][k] for k in ('bytes','sha256')}:
        raise NormalizationRefused('original_changed_during_normalization')
    for role,path in files.items():
        if identity(path)!=rows[role]['input_identity']:
            raise NormalizationRefused('saved_native_input_changed')
    job={'inputs':{role:{'path':str(outputs[role]),'sha256':rows[role]['output_identity']['sha256']}
        for role in INPUT_ROLES}}
    save(root/'PRIVATE-RENDER-JOB.json',job)
    save(root/'PRIVATE-COMMON-STEMS.json',{'schema':'playlist24-private-common-stems-v1',
        'order':value['order'],'files':{role:{'path':str(path),**rows[role]['output_identity']}
        for role,path in outputs.items()},'sample_alignment_established':False})
    report={'schema':'playlist24-common-rate-admission-v1','status':'seven_common_rate_files_equal_length',
        'order':value['order'],'sample_rate_hz':RATE,'channels':2,'common_frames':frames,'files':rows,
        'diagnostics':diagnostics,'native_saved_inputs_preserved':True,'original_preserved':True,
        'whole_file_decode_no_crop_padding_or_timewarp':True,'gain_compression_limiting_applied':False,
        'provenance':{'normalizer_source':identity(Path(__file__)),
            'reused_audio_module':identity(Path(audio_backend.__file__)),
            'FFmpeg_executable':identity(Path(audio_backend.executable('ffmpeg'))),
            'ffprobe_executable':identity(Path(audio_backend.executable('ffprobe'))),
            'conversion':'FFmpeg_whole_file_first_audio_FLOAT_stereo_ar44100_default_synchronous_resampler',
            'duration_limit_argument_sent_to_common_decode':False},
        'equal_frame_geometry_verified':True,'sample_alignment_established':False,
        'musical_acceptance':False,'limitations':['Sample-rate conversion can change individual PCM values and peaks.',
            'Equal frame counts are not proof of semantic or waveform alignment.',
            'No stem quality, vocal cue, donor, intro/outro or listening judgment is established.']}
    save(root/'NORMALIZATION-RESULT.json',report)
    return report


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--work-root',type=Path,required=True)
    args=parser.parse_args()
    try:
        normalize(args.manifest,args.work_root)
        print(json.dumps({'status':'seven_common_rate_files_equal_length'}));return 0
    except NormalizationRefused as error:
        print(json.dumps({'status':'normalization_refused','reason':str(error)}));return 2
    except Exception as error:
        print(json.dumps({'status':'normalization_failed','exception_type':type(error).__name__}));return 2


if __name__=='__main__':
    raise SystemExit(main())
