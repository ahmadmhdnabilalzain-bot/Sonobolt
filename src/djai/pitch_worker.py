"""Offline resource-controlled detailed pitch experiment."""
import json
from pathlib import Path
import sys
import soundfile as sf
from .audio import decode_file
from .cache import atomic_json,file_hash,fingerprint
from .pitch_tracking import track_pitch


def verify_complete_geometry(result, frames, rate, channels, core_seconds):
    """Check the actual complete canonical timeline, without fixture constants."""
    if type(frames) is not int or frames <= 0 or rate != 32000 or channels != 1:
        raise ValueError('Pitch canonical geometry is outside the original contract.')
    core=round(core_seconds*rate/320)*320
    starts=range(0,frames,core)
    if len(result['windows'])!=len(starts) or len(result['frames'])!=len(range(0,frames,320)):
        raise ValueError('Pitch output does not cover every original core and hop.')
    for window,start in zip(result['windows'],starts):
        end=min(frames,start+core)
        if window!={'core_start_seconds':start/rate,'core_end_seconds':end/rate,
                    'context_start_seconds':max(0,start-16000)/rate,
                    'context_end_seconds':min(frames,end+16000)/rate}:
            raise ValueError('Pitch core/context geometry changed.')
    for row,position in zip(result['frames'],range(0,frames,320)):
        if row['time_seconds']!=position/rate:
            raise ValueError('Pitch output global clock changed.')


def work(job):
    destination=Path(job['destination'])
    source=Path(job['source'])
    if file_hash(source)!=job['source_sha256']:
        raise ValueError('Pitch source identity changed.')
    canonical=destination/'canonical.wav'
    decode_file(source,canonical,sample_rate=32000,channels=1)
    frontend=None
    with sf.SoundFile(canonical) as audio:
        def read(start,count):
            audio.seek(start)
            return audio.read(count,dtype='float32')
        method=job.get('method','pyin')
        if method=='pyin':
            profile=job.get('profile','general')
            core_seconds=job.get('core_seconds',8)
            if profile=='general':
                from .pyin_frontend import select_frontend
                frontend=select_frontend()
                result=track_pitch(read,audio.frames,core_seconds=core_seconds,profile=profile,pyin=frontend)
                verify_complete_geometry(result,audio.frames,audio.samplerate,audio.channels,core_seconds)
                result['recurrence_execution']=frontend.final(len(result['windows']))
                result['configuration']['recurrence']=frontend.configuration()
            else:
                result=track_pitch(read,audio.frames,core_seconds=core_seconds,profile=profile)
        elif method=='yin':
            if job.get('profile','general')!='general':
                raise ValueError('Low-bass profile requires pYIN.')
            from .pitch import pitch_candidates
            rows=[]; result=None
            for start in range(0,audio.frames,8*32000):
                result=pitch_candidates(read(start,min(8*32000,audio.frames-start)),32000)
                rows.extend(dict(row,time_seconds=row['time_seconds']+start/32000) for row in result['frames'])
            result['frames']=rows
            result['configuration']={'fmin_hz':65,'fmax_hz':1000,'sample_rate_hz':32000,
                                     'core_seconds':8,'emitted_hop_seconds':2048/32000}
        else:
            raise ValueError('Unknown pitch method.')
        result.update(status='complete',capability_status='estimated',source_sha256=job['source_sha256'],
                      source=str(source),duration_seconds=audio.frames/32000,
                      canonical_sha256=file_hash(canonical),canonical_frames=audio.frames)
    if file_hash(source)!=job['source_sha256']:
        raise ValueError('Pitch source identity changed.')
    from .pitch_expression import describe_pitch_modulation
    result['modulation']=describe_pitch_modulation(result['frames'])
    result['configuration']['modulation_policy']=result['modulation']['configuration']
    from .pitch_distribution import pitch_distribution
    hop=result['configuration'].get('hop_seconds',result['configuration'].get('emitted_hop_seconds'))
    result['pitch_distribution']=pitch_distribution(result['frames'],result['duration_seconds'],hop_seconds=hop)
    result['configuration']['pitch_distribution_policy']=result['pitch_distribution']['configuration']
    result['implementation_fingerprint']=fingerprint(result['configuration'])
    if frontend is not None:
        frontend.prove()
        if file_hash(source)!=job['source_sha256']:
            raise ValueError('Pitch source identity changed before publication.')
    atomic_json(destination/'pitch.json',result)


if __name__=='__main__':
    job=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination'])/'worker-error.json',{'error':f'{type(error).__name__}: {error}'})
        raise
