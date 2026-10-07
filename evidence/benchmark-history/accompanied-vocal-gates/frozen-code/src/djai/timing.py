"""Observed attack timing relative to an explicit, uncertain beat reference."""
import math
import numpy as np
from scipy.signal import find_peaks


def attack_candidates(flux,rms_db,sample_rate,hop_length,duration):
    flux=np.asarray(flux,dtype=float);levels=np.asarray(rms_db,dtype=float)
    if flux.ndim!=1 or levels.shape!=flux.shape or not np.isfinite(flux).all() or not np.isfinite(levels).all():
        raise ValueError('Invalid attack descriptors.')
    if any(isinstance(v,bool) or not isinstance(v,(int,np.integer)) or v<=0 for v in (sample_rate,hop_length)) or not math.isfinite(duration) or duration<0:
        raise ValueError('Invalid attack timeline.')
    result={'status':'unavailable','events':[],
            'method':'Positive spectral flux local peaks, 50ms separation, median/MAD prominence and -60dBFS frame gate.',
            'score_kind':'uncalibrated_heuristic',
            'limits':['Attacks are acoustic events, not identified drums or note onsets.',
                      'Soft legato entrances can be missed; vibrato, noise and effects can trigger false peaks.',
                      'FFT hop resolution and window smearing limit timing precision.']}
    if len(flux)<3:
        return result
    median=float(np.median(flux));mad=float(np.median(abs(flux-median)))
    threshold=max(.05,median+3*mad)
    eligible=np.where(levels>=-60,flux,0.)
    peaks,properties=find_peaks(eligible,height=threshold,prominence=max(.025,2*mad),
                               distance=max(1,math.ceil(.05*sample_rate/hop_length)))
    rows=[]
    for index,prominence in zip(peaks,properties['prominences']):
        time=index*hop_length/sample_rate
        if 0<time<duration and levels[index]>=-60:
            rows.append({'time_seconds':float(time),'spectral_flux':float(flux[index]),'prominence':float(prominence)})
    result.update(status='candidates' if rows else 'unavailable',events=rows,
                  hop_seconds=hop_length/sample_rate,threshold=threshold)
    return result


def observe_timing(onsets,beats):
    onsets=np.asarray(onsets,dtype=float);beats=np.asarray(beats,dtype=float)
    if any(x.ndim!=1 or not np.isfinite(x).all() or np.any(x<0) or np.any(np.diff(x)<=0) for x in (onsets,beats)):
        raise ValueError('Timing events must be finite, nonnegative and strictly increasing.')
    result={'status':'unavailable','events':[],'subdivision_alternatives':[],
            'method':'Beat-relative attack phases; nearest subdivision residuals for 2,3,4 equal subdivisions.',
            'score_kind':'not_applicable',
            'limits':['Depends on correct attack and beat events; tracking errors can resemble groove.',
                      'No meter, percussion identity, intended swing, genre or cultural style is inferred.',
                      'A denser grid can fit more onsets by chance; alternatives are not a quality ranking.',
                      'The final reference beat has no following interval and is outside phase coverage.',
                      'Exactly half-grid ties use NumPy ties-to-even; signed direction at a tie is arbitrary.']}
    if len(beats)<2 or not len(onsets):
        return result
    indices=np.searchsorted(beats,onsets,side='right')-1
    valid=(indices>=0)&(indices<len(beats)-1)
    indices=indices[valid]; selected=onsets[valid]
    periods=beats[indices+1]-beats[indices]
    phases=(selected-beats[indices])/periods
    result['events']=[{'time_seconds':float(t),'beat_index':int(i),'phase':float(p),'beat_duration_seconds':float(d)}
                      for t,i,p,d in zip(selected,indices,phases,periods)]
    for division in [2,3,4]:
        residual=(phases-np.round(phases*division)/division)*periods*1000
        result['subdivision_alternatives'].append({'subdivisions_per_beat':division,
            'median_absolute_residual_ms':float(np.median(abs(residual))) if len(residual) else None,
            'signed_residual_ms':[float(v) for v in residual]})
    offbeats=[]
    for index in np.unique(indices):
        group=phases[indices==index]
        interior=group[(group>.2)&(group<.8)]
        if len(group)==2 and len(interior)==1 and np.any(group<=.08):
            offbeats.append(float(interior[0]))
    result['two_attack_beat_observation']={'eligible_beats':len(offbeats),
        'median_offbeat_phase':float(np.median(offbeats)) if offbeats else None,
        'offbeat_phase_iqr':float(np.percentile(offbeats,75)-np.percentile(offbeats,25)) if offbeats else None}
    result['outside_reference_count']=int(len(onsets)-len(selected))
    result['status']='measured_relative_to_reference' if len(selected) else 'unavailable'
    return result
