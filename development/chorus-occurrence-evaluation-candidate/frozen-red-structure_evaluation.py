"""Reference-aware functional scoring; preserve alternate annotator labels."""
import math
import numpy as np
from .evaluation import score_events


def parse_function_reference(text):
    groups=[]
    for line in text.splitlines():
        if not line.strip():
            continue
        value,label=line.split('\t',1)
        seconds=float(value)
        if not math.isfinite(seconds) or seconds<0 or (groups and seconds<groups[-1][0]):
            raise ValueError('Reference timestamps are invalid or unordered.')
        label=label.strip().lower()
        label={'instrumental':'inst','silence':'silence','no_function':'unknown'}.get(label,label)
        if groups and seconds==groups[-1][0]:
            groups[-1][1].add(label)
        else:
            groups.append((seconds,{label}))
    if len(groups)<2:
        raise ValueError('Reference requires start and end timestamps.')
    return [{'start_seconds':a[0],'end_seconds':b[0],'labels':sorted(a[1])}
            for a,b in zip(groups,groups[1:])]


def evaluate_functions(reference, prediction, duration, *, step=.1):
    if not math.isfinite(duration) or duration<=0 or not .01<=step<=1:
        raise ValueError('Invalid evaluation timeline.')
    end=min(duration,reference[-1]['end_seconds'])
    times=np.arange(step/2,end,step)
    correct=covered=scorable=tp=fp=fn=0
    for time in times:
        refs=next((set(r['labels']) for r in reference if r['start_seconds']<=time<r['end_seconds']),set())
        estimate=next((r['candidate_label'] for r in prediction if r['start_seconds']<=time<r['end_seconds']),None)
        if not refs or refs & {'unknown','silence','start','end'}:
            continue
        scorable+=1
        covered+=estimate is not None
        correct+=estimate in refs
        expected_chorus='chorus' in refs
        predicted_chorus=estimate=='chorus'
        tp+=expected_chorus and predicted_chorus
        fp+=not expected_chorus and predicted_chorus
        fn+=expected_chorus and not predicted_chorus
    ref_boundaries=[r['start_seconds'] for r in reference if 0<r['start_seconds']<end]
    predicted_boundaries=[r['start_seconds'] for r in prediction if 0<r['start_seconds']<end]
    return {'sample_step_seconds':step,'scorable_seconds_approx':scorable*step,
            'candidate_label_coverage':covered/scorable if scorable else None,
            'functional_accuracy':correct/scorable if scorable else None,
            'chorus_precision':tp/(tp+fp) if tp+fp else None,
            'chorus_recall':tp/(tp+fn) if tp+fn else None,
            'chorus_f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
            'boundaries_0_5_seconds':score_events(ref_boundaries,predicted_boundaries,.5),
            'reference_end_minus_audio_seconds':reference[-1]['end_seconds']-duration,
            'limits':['Development grid scoring; audio edition alignment not established by duration agreement alone.',
                      'Unknown reference passages excluded; unknown predictions count as uncovered and incorrect.',
                      'Simultaneous reference labels retained; post-chorus is not relabeled as chorus.']}


def evaluate_chorus_occurrences(reference, prediction, duration, *, occurrence_number=2, selected_end_seconds=None):
    """Measure observed ordered chorus intervals without claiming calibrated compliance."""
    raise NotImplementedError('Ordered chorus/end evaluation is not implemented yet.')


def evaluate_function_reference(reference_text, report, *, occurrence_number=2, selected_end_seconds=None, step=.1):
    """Combine existing functional metrics and occurrence metrics on a validated report."""
    raise NotImplementedError('Connected report/reference evaluation is not implemented yet.')
