"""Octave-folded pitch observations without imposing twelve equal-tempered notes."""
import hashlib
import json
import math
import numpy as np


def pitch_distribution(frames, duration_seconds, *, hop_seconds, bin_cents=10):
    """Accumulate time support around pitch-frame centers on a 1200-cent circle.

    Each frame has at most one hop of support, clipped at adjacent midpoints
    and source boundaries. Missing frames leave unknown time. Frequencies
    are linearly distributed between neighboring bins; no pitch is snapped
    to a western note, scale degree, key or maqam.
    """
    for value in (duration_seconds,hop_seconds):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError('Pitch distribution requires finite duration and hop.')
    if not 0<duration_seconds<=1200 or not 0<hop_seconds<=.1:
        raise ValueError('Pitch distribution duration/hop exceeds bounds.')
    if type(bin_cents) is not int or bin_cents not in (5,10,20,25,50):
        raise ValueError('Unsupported pitch bin width.')
    if not isinstance(frames,list) or len(frames)>240000:
        raise ValueError('Pitch distribution requires a bounded frame list.')
    points=[];previous=-1.
    for row in frames:
        time=row['time_seconds'];frequency=row['frequency_hz']
        if isinstance(time,bool) or not isinstance(time,(int,float)) or not math.isfinite(time) or not previous<time<=duration_seconds or time<0:
            raise ValueError('Invalid pitch-frame timeline.')
        if frequency is not None and (isinstance(frequency,bool) or not isinstance(frequency,(int,float)) or not math.isfinite(frequency) or not 1<=frequency<=40000):
            raise ValueError('Invalid pitch-frame frequency.')
        points.append((float(time),float(frequency) if frequency is not None else None));previous=time
    bins=np.zeros(1200//bin_cents);pitched=unpitched=0.
    for i,(time,frequency) in enumerate(points):
        left=max(0.,time-hop_seconds/2,(points[i-1][0]+time)/2 if i else 0.)
        right=min(duration_seconds,time+hop_seconds/2,(time+points[i+1][0])/2 if i+1<len(points) else duration_seconds)
        support=max(0.,right-left)
        if frequency is None:
            unpitched+=support;continue
        pitched+=support
        position=(1200*math.log2(frequency/440.)%1200)/bin_cents
        lower=math.floor(position);fraction=position-lower
        bins[lower%len(bins)]+=support*(1-fraction)
        bins[(lower+1)%len(bins)]+=support*fraction
    configuration={'policy_version':'pitch-distribution-1','reference_hz':440.,'period_cents':1200,'bin_cents':bin_cents,'hop_seconds':hop_seconds,
        'support_policy':'Frame-centered one-hop support clipped at neighboring midpoints and source boundaries; gaps unknown.',
        'bin_policy':'Circular linear interpolation; no equal-tempered note snapping.',
        'weight_policy':'Supported duration only; uncalibrated periodicity scores are not confidence weights.'}
    payload={'frames':points,'duration_seconds':duration_seconds,'configuration':configuration}
    return {'status':'measured_relative_to_estimates' if pitched else 'unavailable',
        'method':'Duration-weighted octave-folded frequency distribution relative to 440 Hz.',
        'score_kind':'not_applicable','configuration':configuration,
        'input_sha256':hashlib.sha256(json.dumps(payload,sort_keys=True,allow_nan=False).encode()).hexdigest(),
        'duration_seconds':duration_seconds,'pitched_support_seconds':pitched,
        'unpitched_support_seconds':unpitched,'unknown_seconds':max(0.,duration_seconds-pitched-unpitched),
        'bins':[{'cents_relative_to_a':i*bin_cents,'support_seconds':float(v),
                 'pitched_fraction':float(v/pitched) if pitched else None} for i,v in enumerate(bins)],
        'limits':['Underlying monophonic pitch errors, octave mistakes and missing detections remain possible.',
                  'No tuning system, musical scale, key, maqam or instrument identity is inferred.',
                  'Octave folding removes register; original frequency trajectories remain the source of detail.',
                  'Glides, vibrato and multiple sources can broaden or distort this distribution.',
                  'A pitched frame denotes a periodic candidate, not verified voice or a correct note.']}


def validate_pitch_distribution(evidence,frames,duration_seconds,hop_seconds):
    expected=pitch_distribution(frames,duration_seconds,hop_seconds=hop_seconds,
        bin_cents=evidence['configuration']['bin_cents'])
    if json.dumps(evidence,sort_keys=True,allow_nan=False)!=json.dumps(expected,sort_keys=True,allow_nan=False):
        raise ValueError('Pitch distribution differs from its frequency/time evidence.')
