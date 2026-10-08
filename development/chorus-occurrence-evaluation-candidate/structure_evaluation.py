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


def _chorus_timeline(rows, duration, *, reference):
    """Keep uncovered/unknown regions distinct from known nonchorus music."""
    if not isinstance(rows, list) or not rows:
        raise ValueError('Evaluation requires nonempty interval rows.')
    intervals=[];previous_end=0.0
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('Evaluation intervals must be mappings.')
        start,end=row.get('start_seconds'),row.get('end_seconds')
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in (start,end)):
            raise ValueError('Evaluation interval timestamps must be finite numbers.')
        if start<0 or end<=start or start<previous_end:
            raise ValueError('Evaluation intervals are invalid or overlapping.')
        previous_end=end
        if reference:
            labels=row.get('labels')
            if not isinstance(labels,(list,tuple,set)) or not labels or any(not isinstance(v,str) or not v for v in labels):
                raise ValueError('Reference label sets are invalid.')
            labels=set(labels)
            unknown='unknown' in labels
            known=not bool(labels & {'unknown','silence','start','end'})
            chorus=known and 'chorus' in labels
        else:
            label=row.get('candidate_label')
            if label is not None and (not isinstance(label,str) or not label):
                raise ValueError('Candidate label is invalid.')
            if end>duration+.002:
                raise ValueError('Prediction extends beyond the validated source timeline.')
            unknown=label is None
            known=not unknown
            chorus=label=='chorus'
        if start>=duration:
            continue
        intervals.append({'start_seconds':start,'end_seconds':min(end,duration),
                          'known':known,'unknown':unknown,'chorus':chorus})
    return intervals


def _chorus_runs(intervals, duration):
    runs=[];unknown_before=False;previous_end=0.0;previous_chorus=False
    for row in intervals:
        start,end=row['start_seconds'],row['end_seconds']
        if start>previous_end:
            unknown_before=True
        if row['unknown']:
            unknown_before=True
        if row['chorus']:
            if previous_chorus and start==previous_end:
                runs[-1]['end_seconds']=end
            else:
                runs.append({'occurrence_number':len(runs)+1,'start_seconds':start,
                             'end_seconds':end,'ordinal_is_qualified':not unknown_before})
        previous_chorus=row['chorus'];previous_end=end
    unknown_any=unknown_before or previous_end<duration
    return runs,unknown_any


def _ordered_chorus_matches(reference, prediction):
    """Maximum-overlap monotone correspondence; overlap is not a timing pass."""
    n,m=len(reference),len(prediction)
    scores=[[0.0]*(m+1) for _ in range(n+1)]
    choices=[bytearray(m+1) for _ in range(n+1)]
    for i,ref in enumerate(reference,1):
        for j,pred in enumerate(prediction,1):
            if scores[i-1][j]>=scores[i][j-1]:
                best,choice=scores[i-1][j],1
            else:
                best,choice=scores[i][j-1],2
            overlap=max(0.0,min(ref['end_seconds'],pred['end_seconds'])-max(ref['start_seconds'],pred['start_seconds']))
            if overlap>0 and scores[i-1][j-1]+overlap>=best:
                best,choice=scores[i-1][j-1]+overlap,3
            scores[i][j]=best;choices[i][j]=choice
    pairs=[];i,j=n,m
    while i and j:
        if choices[i][j]==3:
            ref,pred=reference[i-1],prediction[j-1]
            pairs.append({'reference_occurrence_number':i,'prediction_occurrence_number':j,
                          'overlap_seconds':min(ref['end_seconds'],pred['end_seconds'])-max(ref['start_seconds'],pred['start_seconds'])})
            i-=1;j-=1
        elif choices[i][j]==1:
            i-=1
        else:
            j-=1
    return list(reversed(pairs))


def evaluate_chorus_occurrences(reference, prediction, duration, *, occurrence_number=2, selected_end_seconds=None):
    """Measure observed ordered choruses and end error; preserve unknown ordinals."""
    if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not math.isfinite(duration) or duration<=0:
        raise ValueError('Invalid evaluation duration.')
    if type(occurrence_number) is not int or occurrence_number<1:
        raise ValueError('Selected occurrence must be a positive integer.')
    if selected_end_seconds is not None and (isinstance(selected_end_seconds,bool)
            or not isinstance(selected_end_seconds,(int,float)) or not math.isfinite(selected_end_seconds)
            or not 0<=selected_end_seconds<=duration):
        raise ValueError('Selected end must lie within the finite source timeline.')
    refs=_chorus_timeline(reference,duration,reference=True)
    preds=_chorus_timeline(prediction,duration,reference=False)
    ref_runs,ref_unknown=_chorus_runs(refs,duration)
    pred_runs,_=_chorus_runs(preds,duration)
    matches=_ordered_chorus_matches(ref_runs,pred_runs)
    matched_refs={item['reference_occurrence_number'] for item in matches}
    matched_preds={item['prediction_occurrence_number'] for item in matches}
    false_claims=unscorable=0
    for pred in pred_runs:
        known=chorus=0.0
        for ref in refs:
            overlap=max(0.0,min(pred['end_seconds'],ref['end_seconds'])-max(pred['start_seconds'],ref['start_seconds']))
            if ref['known']:
                known+=overlap
                if ref['chorus']:
                    chorus+=overlap
        if known==0:
            unscorable+=1
        elif chorus==0:
            false_claims+=1
    ref=ref_runs[occurrence_number-1] if len(ref_runs)>=occurrence_number else None
    pred=pred_runs[occurrence_number-1] if len(pred_runs)>=occurrence_number else None
    mapped=next((item['reference_occurrence_number'] for item in matches if item['prediction_occurrence_number']==occurrence_number),None)
    if ref is None:
        status='reference_unknown' if ref_unknown else 'reference_absent'
    elif pred is None:
        status='missing_prediction'
    elif mapped is None:
        status='unmatched_prediction'
    elif mapped!=occurrence_number:
        status='wrong_occurrence'
    else:
        status='matched'
    def interval(row):
        return None if row is None else {key:row[key] for key in ('start_seconds','end_seconds')}
    start_error=pred['start_seconds']-ref['start_seconds'] if pred is not None and ref is not None else None
    end=selected_end_seconds if selected_end_seconds is not None else pred['end_seconds'] if pred is not None else None
    end_error=end-ref['end_seconds'] if pred is not None and ref is not None else None
    selected={'occurrence_number':occurrence_number,'status':status,'reference_interval':interval(ref),
              'prediction_interval':interval(pred),'matched_reference_occurrence_number':mapped,
              'ordinal_is_qualified':bool(ref is not None and pred is not None and ref['ordinal_is_qualified'] and pred['ordinal_is_qualified']),
              'selected_end_seconds':end,'start_error_seconds':start_error,'end_error_seconds':end_error,
              'absolute_end_error_seconds':abs(end_error) if end_error is not None else None}
    return {'reference_count':len(ref_runs),'prediction_count':len(pred_runs),
            'reference_occurrences':ref_runs,'prediction_occurrences':pred_runs,'matches':matches,
            'missing_reference_occurrences':[r['occurrence_number'] for r in ref_runs if r['occurrence_number'] not in matched_refs],
            'unmatched_prediction_occurrences':[r['occurrence_number'] for r in pred_runs if r['occurrence_number'] not in matched_preds],
            'false_known_region_prediction_count':false_claims,'unscorable_prediction_count':unscorable,
            'selected':selected,'limits':['Observed annotation/model ordinals are not absolute ordinals across unknown regions.',
                'Positive-overlap correspondence is not timing compliance; no pass threshold is invented.',
                'Reference edition alignment and training overlap must be qualified independently.',
                'Unknown/silent reference coverage is not negative chorus gold; postchorus remains a separate label.']}


def evaluate_function_reference(reference_text, report, *, occurrence_number=2, selected_end_seconds=None, step=.1):
    """Connect original functional scoring to validated source-bound chorus metrics."""
    from .contracts import validate_report
    validate_report(report)
    semantic=report['analysis'].get('semantic_structure')
    if not isinstance(semantic,dict) or not isinstance(semantic.get('segments'),list) or not semantic['segments']:
        raise ValueError('Report requires semantic intervals for reference evaluation.')
    reference=parse_function_reference(reference_text)
    prediction=semantic['segments'];duration=report['source']['duration_seconds']
    return {'source_sha256':report['source']['sha256'],'duration_seconds':duration,
            'functional_evaluation':evaluate_functions(reference,prediction,duration,step=step),
            'occurrence_evaluation':evaluate_chorus_occurrences(reference,prediction,duration,
                occurrence_number=occurrence_number,selected_end_seconds=selected_end_seconds)}
