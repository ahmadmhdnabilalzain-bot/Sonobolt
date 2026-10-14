"""Offline resource-controlled detailed pitch experiment."""
import json
from pathlib import Path
import sys
from .markers import mark
mark('child_bootstrap_reached', executable=sys.executable, python_version=sys.version)
mark('child_soundfile_import_begin')
import soundfile as sf
mark('child_soundfile_import_end', version=sf.__version__)
mark('child_audio_import_begin')
from .audio import decode_file
mark('child_audio_import_end')
from .cache import atomic_json,file_hash,fingerprint
mark('child_tracker_import_begin')
from .pitch_tracking import track_pitch
mark('child_tracker_import_end')
from .viterbi_observer import observe_original_viterbi


def work(job):
    mark('child_work_begin')
    destination=Path(job['destination'])
    source=Path(job['source'])
    if file_hash(source)!=job['source_sha256']:
        raise ValueError('Pitch source identity changed.')
    canonical=destination/'canonical.wav'
    mark('child_decode_begin')
    decode_file(source,canonical,sample_rate=32000,channels=1)
    mark('child_decode_end')
    with sf.SoundFile(canonical) as audio:
        mark('child_canonical_opened', frames=audio.frames, sample_rate=audio.samplerate, channels=audio.channels)
        def read(start,count):
            audio.seek(start)
            return audio.read(count,dtype='float32')
        method=job.get('method','pyin')
        if method=='pyin':
            with observe_original_viterbi():
                result=track_pitch(read,audio.frames,core_seconds=job.get('core_seconds',8),profile=job.get('profile','general'))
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
    mark('child_modulation_begin')
    from .pitch_expression import describe_pitch_modulation
    result['modulation']=describe_pitch_modulation(result['frames'])
    result['configuration']['modulation_policy']=result['modulation']['configuration']
    mark('child_modulation_end')
    mark('child_distribution_begin')
    from .pitch_distribution import pitch_distribution
    hop=result['configuration'].get('hop_seconds',result['configuration'].get('emitted_hop_seconds'))
    result['pitch_distribution']=pitch_distribution(result['frames'],result['duration_seconds'],hop_seconds=hop)
    result['configuration']['pitch_distribution_policy']=result['pitch_distribution']['configuration']
    mark('child_distribution_end')
    result['implementation_fingerprint']=fingerprint(result['configuration'])
    mark('child_pitch_publication_begin')
    atomic_json(destination/'pitch.json',result)
    mark('child_pitch_publication_end')


if __name__=='__main__':
    job=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination'])/'worker-error.json',{'error':f'{type(error).__name__}: {error}'})
        raise
