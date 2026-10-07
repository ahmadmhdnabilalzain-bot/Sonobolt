"""Declared grid scoring for monophonic pitch; polyphony remains separate."""
import math
import numpy as np
from .music_reference import reference_pitch_grid


def evaluate_pitch(reference,prediction,*,prediction_tolerance=.006,step=.02,fmin=65,fmax=1800):
    if not math.isfinite(prediction_tolerance) or not 0<prediction_tolerance<=.1 or not .005<=step<=.1:
        raise ValueError('Invalid pitch evaluation resolution.')
    if not 0<fmin<fmax:
        raise ValueError('Invalid estimator frequency range.')
    times,states,truth=reference_pitch_grid(reference,step)
    estimated=np.full(len(times),np.nan)
    if prediction:
        positions=np.array([r['time_seconds'] for r in prediction],dtype=float)
        pitches=np.array([np.nan if r['frequency_hz'] is None else r['frequency_hz'] for r in prediction],dtype=float)
        if not np.isfinite(positions).all() or np.any(np.diff(positions)<=0) or positions[0]<0 or positions[-1]>reference['duration_seconds']+.1:
            raise ValueError('Invalid prediction timeline.')
        if np.any(np.isinf(pitches)) or np.any(pitches[np.isfinite(pitches)]<=0):
            raise ValueError('Invalid estimated pitch.')
        insertion=np.searchsorted(positions,times)
        left=np.clip(insertion-1,0,len(positions)-1);right=np.clip(insertion,0,len(positions)-1)
        nearest=np.where(abs(positions[left]-times)<=abs(positions[right]-times),left,right)
        valid=abs(positions[nearest]-times)<=prediction_tolerance
        estimated[valid]=pitches[nearest[valid]]
    mono=states=='monophonic'; silence=states=='no_annotated_note'; detected=np.isfinite(estimated)
    in_range=mono & (truth>=fmin) & (truth<=fmax)
    both=in_range & detected
    errors=1200*np.log2(estimated[both]/truth[both])
    accurate=int(np.sum(abs(errors)<=50))
    n=int(in_range.sum()); negatives=int(silence.sum())
    return {'estimator_range_hz':[fmin,fmax],'grid_seconds':step,'prediction_matching_tolerance_seconds':prediction_tolerance,
        'reference_contour_tolerance_seconds':.004,'annotation_issues':reference.get('annotation_issues',[]),
        'reference_seconds':{s:float(np.sum(states==s)*step) for s in ['monophonic','polyphonic','no_annotated_note','unknown']},
        'monophonic_out_of_range_seconds':float(np.sum(mono & ~in_range)*step),
        'monophonic_detected_fraction':float(both.sum()/n) if n else None,
        'monophonic_accuracy_50_cents':accurate/n if n else None,
        'median_absolute_cents_on_detected':float(np.median(abs(errors))) if len(errors) else None,
        'octave_error_fraction_on_detected':float(np.mean((abs(errors)>1150)&(abs(errors-1200*np.round(errors/1200))<=50))) if len(errors) else None,
        'pitched_fraction_outside_annotated_notes':float(np.sum(silence&detected)/negatives) if negatives else None,
        'polyphonic_predicted_fraction':float(np.sum((states=='polyphonic')&detected)/np.sum(states=='polyphonic')) if np.any(states=='polyphonic') else None,
        'limits':['Development scoring over the declared estimator range; monophonic reference requires agreement of string notes and nearby contour.',
                  'Multiple active strings excluded from single-pitch accuracy and reported separately.',
                  'No contour interpolation across gaps; active notes without matching contour or malformed reference points are unknown.',
                  'No-annotated-note regions use note absence as a diagnostic only; pitched output there is not automatically a false positive.',
                  'Pitch scores do not establish note onset/offset, melody identity or Arabic instrument coverage.']}
