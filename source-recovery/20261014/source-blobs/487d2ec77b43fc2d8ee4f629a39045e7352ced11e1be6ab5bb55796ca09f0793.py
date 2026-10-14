"""Bounded monophonic pYIN trajectories with explicit unvoiced frames.

Voiced here means periodic pitched sound, not human vocal presence. Polyphonic
mixtures are outside this method's assumptions. Context windows alter decoding.
"""
import math
from .markers import mark
mark('child_numpy_import_begin')
import numpy as np
mark('child_numpy_import_end', version=np.__version__)
mark('child_librosa_import_begin')
import librosa
mark('child_librosa_import_end', version=librosa.__version__)


def track_pitch(read, frames, sample_rate=32000, *, core_seconds=8, profile='general', pyin=None):
    if not callable(pyin): raise ValueError('A private admitted unchanged frontend is required.')
    if sample_rate!=32000 or frames<=0 or isinstance(core_seconds,bool) or not math.isfinite(core_seconds) or not 1<=core_seconds<=8:
        raise ValueError('Pitch tracking requires positive 32kHz audio and 1-8 second cores.')
    if profile not in {'general','low-bass'}:
        raise ValueError('Unknown pitch profile.')
    fmin,fmax,frame_length=(30,600,4096) if profile=='low-bass' else (65,1800,2048)
    hop=320
    core_hops=round(core_seconds*sample_rate/hop)
    core=core_hops*hop
    context=50*hop
    rows=[]
    windows=[]
    for start in range(0,frames,core):
        mark('core_begin', start_frame=start, total_frames=frames)
        end=min(frames,start+core)
        left=max(0,start-context)
        right=min(frames,end+context)
        y=np.asarray(read(left,right-left),dtype=np.float32)
        if y.ndim!=1 or len(y)!=right-left or not np.isfinite(y).all():
            raise ValueError('Invalid pitch audio window.')
        if np.max(np.abs(y))<1e-5:
            pyin.record_silence()
            length=len(y)//hop+1
            f0=np.full(length,np.nan)
            voiced=np.zeros(length,dtype=bool)
            probability=np.zeros(length)
        else:
            mark('pyin_call_begin', core_start_frame=start, input_frames=len(y))
            f0,voiced,probability=pyin(y,fmin=fmin,fmax=fmax,sr=sample_rate,
                frame_length=frame_length,hop_length=hop,center=True,fill_na=np.nan)
            mark('pyin_call_end', core_start_frame=start, output_frames=len(f0))
        if len(f0)!=len(voiced) or len(f0)!=len(probability) or not np.isfinite(probability).all() or np.any((probability<0)|(probability>1)):
            raise ValueError('Invalid pYIN outputs.')
        for index in range(len(f0)):
            position=left+index*hop
            if not start<=position<end:
                continue
            accepted=bool(voiced[index]) and bool(np.isfinite(f0[index]))
            if accepted and not fmin<=f0[index]<=fmax:
                raise ValueError('Pitch estimate outside declared range.')
            rows.append({'time_seconds':position/sample_rate,
                'frequency_hz':float(f0[index]) if accepted else None,
                'pitched_candidate':accepted,'periodicity_score':float(probability[index])})
        mark('core_end', start_frame=start, end_frame=end)
        windows.append({'core_start_seconds':start/sample_rate,'core_end_seconds':end/sample_rate,
                        'context_start_seconds':left/sample_rate,'context_end_seconds':right/sample_rate})
    return {'status':'estimated','frames':rows,'windows':windows,
            'method':f'librosa0.11 pYIN, 32kHz mono, {frame_length}-sample frames, 320-sample hop, half-second context.',
            'configuration':{'profile':profile,'fmin_hz':fmin,'fmax_hz':fmax,'frame_length':frame_length,'sample_rate_hz':sample_rate,'core_seconds':core_seconds,'hop_seconds':.01,
                             'context_seconds':.5,'silence_amplitude':1e-5},
            'score_kind':'uncalibrated_model',
            'limitations':['Single pitched source assumption; polyphony, noise and percussion can confuse the method.',
                           'Pitched means periodic sound, not singing or speech.',
                           f'{fmin}-{fmax}Hz range excludes pitches outside this profile; choosing a profile does not establish instrument identity.',
                           'Windowed sequence decoding can change decisions near context boundaries.',
                           'Periodicity scores are not validated probabilities of correct pitch.']}
