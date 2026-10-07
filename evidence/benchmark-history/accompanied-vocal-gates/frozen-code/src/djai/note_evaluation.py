"""Standard note matching with explicit pitch/onset/offset tolerances."""
import math
import numpy as np
from mir_eval.transcription import match_notes


def _arrays(rows,reference):
    intervals=[];frequencies=[]
    for row in rows:
        start=float(row['start_seconds']);end=float(row['end_seconds'])
        if reference:
            midi=float(row['continuous_midi'])
            if not math.isfinite(midi) or not 0<=midi<=127:
                raise ValueError('Invalid reference MIDI value.')
            pitch=440*2**((midi-69)/12)
        else:
            pitch=float(row['frequency_hz'])
        if not all(math.isfinite(x) for x in [start,end,pitch]) or start<0 or end<=start or pitch<=0:
            raise ValueError('Invalid note interval or pitch.')
        intervals.append([start,end]);frequencies.append(pitch)
    return np.asarray(intervals).reshape(-1,2),np.asarray(frequencies)


def evaluate_notes(reference,prediction):
    ref_intervals,ref_pitch=_arrays(reference,True)
    est_intervals,est_pitch=_arrays(prediction,False)
    result={'reference_notes':len(reference),'estimated_notes':len(prediction),
            'metric':'mir_eval0.8.2 maximum bipartite note matching',
            'policy':{'onset_tolerance_seconds':.05,'pitch_tolerance_cents':50.,
                      'offset_ratio':.2,'offset_minimum_tolerance_seconds':.05,'strict':False},
            'limits':['Instrument-agnostic matching; individual strings/instruments are not identified.',
                      'Constant note pitch matching does not validate per-frame bends or ornaments.',
                      'String-derived references can include imperfections; preserve source issues and training-overlap status.']}
    for name,offset in [('onset_and_pitch',None),('onset_pitch_and_offset',.2)]:
        matches=match_notes(ref_intervals,ref_pitch,est_intervals,est_pitch,
                            onset_tolerance=.05,pitch_tolerance=50.,offset_ratio=offset,
                            offset_min_tolerance=.05,strict=False) if len(reference) and len(prediction) else []
        tp=len(matches);fp=len(prediction)-tp;fn=len(reference)-tp
        result[name]={'tp':tp,'fp':fp,'fn':fn,'precision':tp/(tp+fp) if tp+fp else None,
                      'recall':tp/(tp+fn) if tp+fn else None,'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
                      'negative_case_pass':not bool(prediction) if not reference else None,
                      'matched_onset_mae_seconds':float(np.mean([abs(ref_intervals[i,0]-est_intervals[j,0]) for i,j in matches])) if matches else None}
    return result
