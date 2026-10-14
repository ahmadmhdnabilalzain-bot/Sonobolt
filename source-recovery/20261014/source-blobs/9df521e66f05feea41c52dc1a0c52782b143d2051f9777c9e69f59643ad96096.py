"""Prospective fixed arithmetic controls; carriers are not human-vocal labels.

Run inside the same root-owned experiment before its four model observations.
These control known-component measurement, never Veracity classification.
"""
import hashlib
import math


def run_carrier_controls(session):
    import numpy as np
    from reference_metrics import measure_window, self_check
    session.guard()
    # Independent integer-cycle carriers. Opposite channel signs make A/V
    # orthogonal even before relying on their distinct frequencies.
    rate=44100
    frames=8*rate
    t=np.arange(frames,dtype=np.float64)/rate
    left_a=.25*np.sin(2*np.pi*137*t)
    left_v=.125*np.cos(2*np.pi*997*t)
    a=np.column_stack((left_a,left_a))
    v=np.column_stack((left_v,-left_v))
    x=a+v
    definitions=(('ideal',a,0.,1.,0.),
                 ('unchanged_mixture',x,.25,1.,1.),
                 ('muted',np.zeros_like(a),1.,0.,0.),
                 ('inverted_accompaniment',-a,4.,-1.,0.),
                 ('damage_and_leakage',.5*a+.25*v,.265625,.5,.25),
                 ('known_residual',a+.125*v,.00390625,1.,.125))
    rows=[]
    for name,output,error,gain_a,gain_v in definitions:
        session.budget.guard_analysis()
        measured=measure_window(a,v,x,output)
        actual=(measured['accompaniment_error']['ratio'],measured['projection']['alpha_A'],
                measured['projection']['alpha_V'])
        expected=(error,gain_a,gain_v)
        if not all(math.isclose(p,q,rel_tol=0,abs_tol=1e-10) for p,q in zip(actual,expected)):
            raise ValueError('Fixed carrier metric control failed: '+name)
        if name in ('unchanged_mixture','muted','inverted_accompaniment') and measured['beats_noop_and_zero'] is not False:
            raise ValueError('No-op or destructive output received false improvement.')
        rows.append({'name':name,'expected_error_and_gains':list(expected),
                     'output_float64_sha256':hashlib.sha256(output.astype('<f8').tobytes()).hexdigest(),
                     'measurement':measured})
    additional=self_check()
    result={'schema':'residual-known-carrier-controls-v1','status':'finite_metric_controls_passed',
            'sample_rate_hz':rate,'frames':frames,'channels':2,
            'accompaniment_hz':137,'assigned_vocal_carrier_hz':997,
            'carrier_role':'Independently composed mathematical reference, not a human voice or detector truth label.',
            'metric_tolerance':{'absolute':1e-10,'relative':0},
            'references':{name:hashlib.sha256(values.astype('<f8').tobytes()).hexdigest()
                          for name,values in (('accompaniment',a),('assigned_vocal_carrier',v),('mixture',x))},
            'cases':rows,'existing_silent_correlated_rounding_controls':additional,
            'detector_calls':0,'natural_accuracy_measured':False,'vocal_absence_certified':False}
    session.final()
    return result
