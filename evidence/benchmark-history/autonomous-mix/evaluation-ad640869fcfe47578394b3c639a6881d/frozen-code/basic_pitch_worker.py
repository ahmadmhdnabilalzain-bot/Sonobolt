"""Bounded offline polyphonic note candidates, with upstream crop/time conventions."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import numpy as np
import soundfile as sf
import soxr
from .audio import probe, executable, _hidden
from .cache import atomic_json, file_hash, fingerprint
from .basic_pitch_model import load_basic_pitch, INPUT, OUTPUTS
from .basic_pitch_notes import output_to_notes_polyphonic, get_pitch_bends, model_frames_to_time

RATE=22050
WINDOW=43844
OVERLAP=7680
HOP=36164
MAX_SECONDS=1200
POSTPROCESS_LIMITS={'seconds':300,'onset_candidates':1000000,'onset_iterations':1000000,
                   'frame_steps':20000000,'scanned_cells':10000000000,'events':25000,
                   'bend_frames':2000000}


class PostprocessBudget:
    """Fail rather than alter decoder thresholds, omit events or truncate output."""
    def __init__(self,limits=None):
        self.limits=dict(POSTPROCESS_LIMITS if limits is None else limits)
        self.started=time.monotonic()
        self.counts={}
    def __call__(self,kind,amount=1):
        self.counts[kind]=self.counts.get(kind,0)+int(amount)
        if self.counts[kind]>self.limits[kind]:
            raise ValueError(f'Basic Pitch postprocessing {kind} budget exceeded')
        if time.monotonic()-self.started>self.limits['seconds']:
            raise ValueError('Basic Pitch postprocessing deadline exceeded')


def infer_windows(read, frames, predict):
    """read(start,count) returns mono float32; windows have 15-frame edge crops."""
    if isinstance(frames,bool) or not isinstance(frames,int) or not 0 < frames <= MAX_SECONDS*RATE:
        raise ValueError('Basic Pitch accepts positive recordings up to 1200 seconds')
    expected=int(frames/HOP*142)
    output={key:np.empty((expected,bins),np.float32) for key,bins in [('note',88),('onset',88),('contour',264)]}
    written=0
    windows=0
    for position in range(0,frames+OVERLAP//2,HOP):
        start=position-OVERLAP//2
        left=max(0,start)
        right=min(frames,start+WINDOW)
        audio=np.asarray(read(left,right-left),dtype=np.float32)
        if audio.shape != (right-left,) or not np.all(np.isfinite(audio)):
            raise ValueError('Invalid/nonfinite mono input')
        block=np.zeros((1,WINDOW,1),np.float32)
        block[0,left-start:right-start,0]=audio
        predicted=predict(block)
        if set(predicted)!=set(output):
            raise ValueError('Unexpected activation keys')
        count=min(142,expected-written)
        for key,bins in [('note',88),('onset',88),('contour',264)]:
            array=np.asarray(predicted[key])
            if array.shape!=(1,172,bins) or not np.all(np.isfinite(array)) or np.any((array<0)|(array>1)):
                raise ValueError('Invalid model activations')
            output[key][written:written+count]=array[0,15:15+count]
        written+=count
        windows+=1
    if written!=expected:
        raise ValueError('Incomplete activation timeline')
    return output,windows


def note_candidates(output,duration):
    budget=PostprocessBudget()
    times=model_frames_to_time(len(output['note']))
    if len(times)<2:
        return [],{'clipped_intervals':0,'discarded_intervals':0}
    # Numeric upstream decoding mutates constrained arrays, so preserve raw outputs.
    notes=output_to_notes_polyphonic(output['note'].copy(),output['onset'].copy(),
        onset_thresh=.5,frame_thresh=.3,min_note_len=11,infer_onsets=True,
        min_freq=None,max_freq=None,melodia_trick=True,budget=budget)
    budget('bend_frames',sum(end-start for start,end,*_ in notes))
    bends=get_pitch_bends(output['contour'],notes)
    budget('bend_frames',0)
    events=[];clipped=0;discarded=0
    for start,end,pitch,amplitude,bend in bends:
        raw_start=float(times[start]);raw_end=float(times[end])
        begin=max(0.,raw_start);finish=min(duration,raw_end)
        if finish<=begin:
            discarded+=1
            continue
        clipped+=int(begin!=raw_start or finish!=raw_end)
        events.append({'start_seconds':begin,'end_seconds':finish,'midi_pitch':int(pitch),
            'frequency_hz':float(440*2**((pitch-69)/12)), 'amplitude_score':float(amplitude),
            'start_frame':int(start),'end_frame':int(end),
            'raw_start_seconds':raw_start,'raw_end_seconds':raw_end,
            'pitch_bend_cents':[float(value)*100/3 for value in bend],
            'pitch_bend_frame_hop_seconds':256/RATE,
            'pitch_bend_time_seconds':times[start:end].tolist()})
    return sorted(events,key=lambda row:(row['start_seconds'],row['midi_pitch'])),{
        'clipped_intervals':clipped,'discarded_intervals':discarded,
        'postprocessing_counts':budget.counts,'postprocessing_seconds':time.monotonic()-budget.started}


def work(job):
    source=Path(job['source']);destination=Path(job['destination'])
    if file_hash(source)!=job['source_sha256']:
        raise ValueError('Basic Pitch source identity changed')
    if any((destination/name).exists() for name in ['polyphonic-notes.json','activations.npz']):
        raise ValueError('Basic Pitch output already exists')
    info=probe(source)
    if info['duration_seconds']>MAX_SECONDS:
        raise ValueError('Basic Pitch limit is 1200 seconds; never silently truncated')
    destination.mkdir(parents=True,exist_ok=True)
    session,manifest=load_basic_pitch()
    with tempfile.TemporaryDirectory(dir=destination,prefix='.basic-pitch-') as temporary:
        canonical=Path(temporary)/'mono.wav'
        decoded=Path(temporary)/'native-mono.wav'
        channels=info['channels']
        average='+'.join(f'{1/channels:.17g}*c{i}' for i in range(channels))
        command=[executable('ffmpeg'),'-nostdin','-v','error','-xerror','-n',
            '-protocol_whitelist','file,pipe','-i',str(source.resolve()),'-map','0:a:0','-vn',
            '-af',f'pan=mono|c0={average}',
            '-t',str(MAX_SECONDS+1),'-c:a','pcm_f32le',str(decoded)]
        completed=subprocess.run(command,capture_output=True,timeout=180,**_hidden())
        if completed.returncode:
            raise ValueError('Basic Pitch canonical decode failed: '+completed.stderr[-500:].decode(errors='replace'))
        with sf.SoundFile(decoded) as native, sf.SoundFile(canonical,'x',samplerate=RATE,
                channels=1,format='WAV',subtype='FLOAT') as target:
            if native.channels!=1 or not 0<native.frames<=MAX_SECONDS*native.samplerate:
                raise ValueError('Invalid native mono audio')
            resampler=soxr.ResampleStream(native.samplerate,RATE,1,dtype='float32',quality='HQ')
            while native.tell()<native.frames:
                chunk=native.read(65536,dtype='float32')
                if not np.all(np.isfinite(chunk)):
                    raise ValueError('Nonfinite decoded audio')
                converted=resampler.resample_chunk(chunk,last=native.tell()==native.frames)
                target.write(converted)
        with sf.SoundFile(canonical) as audio:
            if audio.channels!=1 or audio.samplerate!=RATE:
                raise ValueError('Invalid Basic Pitch canonical format')
            def read(start,count):
                audio.seek(start)
                return audio.read(count,dtype='float32')
            def predict(block):
                return dict(zip(['note','onset','contour'],session.run(OUTPUTS,{INPUT:block})))
            output,windows=infer_windows(read,int(audio.frames),predict)
            duration=audio.frames/RATE
            canonical_frames=int(audio.frames)
        canonical_sha=file_hash(canonical)
    events,adjustments=note_candidates(output,duration)
    if file_hash(source)!=job['source_sha256']:
        raise ValueError('Basic Pitch source identity changed')
    config={'model_sha256':manifest['sha256'],'sample_rate_hz':RATE,'window_samples':WINDOW,
        'hop_samples':HOP,'prepend_zero_samples':OVERLAP//2,'crop_frames_each_side':15,
        'onset_threshold':.5,'frame_threshold':.3,'minimum_note_frames':11,
        'melodia_trick':True,'infer_onsets':True,'max_duration_seconds':MAX_SECONDS,
        'postprocessing_limits':POSTPROCESS_LIMITS,
        'melodia_maximum':'exact 256-row block maxima heap; C-order ties; versioned invalidation',
        'resampler':'python-soxr HQ streaming; FFmpeg native-rate decode and arithmetic channel mean; same resampler quality as librosa.load but decoder may differ',
        'time_mapping':'upstream model_frames_to_time: 256/22050 frame hop minus floor(frame/172) * window_offset, with 0.0018 magic alignment offset',
        'execution_provider':'CPUExecutionProvider','threads':2}
    times=model_frames_to_time(len(output['note']))
    with (destination/'activations.npz').open('xb') as stream:
        np.savez_compressed(stream,**output,frame_index=np.arange(len(times)),time_seconds=times)
    result={'status':'complete','capability_status':'estimated','source':str(source),
        'source_sha256':job['source_sha256'],'duration_seconds':duration,
        'canonical_frames':canonical_frames,'canonical_sha256':canonical_sha,
        'model':manifest,'configuration':config,'implementation_fingerprint':fingerprint(config),
        'windows':windows,'activation_frames':len(times),'note_events':events,
        'interval_adjustments':adjustments,'activation_artifact':'activations.npz',
        'activation_sha256':file_hash(destination/'activations.npz'),
        'limits':['Uncalibrated model activations and amplitude scores, not correctness probabilities.',
            'GuitarSet was used for training; pilot results are development measurements, not held-out accuracy.',
            'Best suited to one instrument; no instrument identity or source assignment.',
            '88 semitone note candidates (MIDI 21..108), contour bins at one third semitone; not universal microtonal understanding.',
            'Pitch bend candidates are quantized contour peaks; overlapping notes can interfere.',
            'Raw upstream timing correction retained and explicit per-frame timestamps supplied.',
            'Input windows are bounded; activation memory scales to 1200 seconds; work/event/bend budgets fail explicitly rather than truncate.']}
    atomic_json(destination/'polyphonic-notes.json',result)
    return result


if __name__=='__main__':
    job=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination'])/'worker-error.json',{'error':f'{type(error).__name__}: {error}'})
        raise
