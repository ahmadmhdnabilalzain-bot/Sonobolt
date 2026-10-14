"""Eight-bar development assessment only, after both original predictions seal.

Pure scoring functions; no file reads, model imports or prediction updates. The
root-owned runner must enforce PROTOCOL prediction publication/reference barrier.
No tests or scoring were executed during this source preparation.
"""
import math


def events(values):
    if not isinstance(values,list) or len(values)>1600:
        raise ValueError('Bounded actual event array required.')
    if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in values):
        raise ValueError('Invalid original event timestamp.')
    if any(a>=b for a,b in zip(values,values[1:])):
        raise ValueError('Original events must be unique and chronological.')
    return list(values)


def match(reference,predicted,tolerance):
    # Original chronological maximum-cardinality one-to-one B03 rule.
    i=j=0;pairs=[]
    while i<len(reference) and j<len(predicted):
        if predicted[j]<reference[i]-tolerance:j+=1
        elif predicted[j]>reference[i]+tolerance:i+=1
        else:pairs.append((i,j));i+=1;j+=1
    return pairs


def event_score(reference,predicted,tolerance):
    pairs=match(reference,predicted,tolerance)
    return {'reference_count':len(reference),'prediction_count':len(predicted),
      'matches':len(pairs),'matched_original_indices':[list(p) for p in pairs],
      'signed_errors_seconds':[predicted[j]-reference[i] for i,j in pairs],
      'tolerance_seconds':tolerance,
      'precision':len(pairs)/len(predicted) if predicted else 0.,
      'recall':len(pairs)/len(reference) if reference else 0.,
      'f1':2*len(pairs)/(len(reference)+len(predicted)) if reference or predicted else 0.}


def score_reference(reference,worker_artifact,native_header,measurement):
    """Preserve varied meters and all windows; no inference from the gold record."""
    if worker_artifact.get('status')!='complete' or worker_artifact.get('frontend')!='native-soxr':
        raise ValueError('Original complete native-soxr worker artifact required.')
    native_duration=native_header['frames']/native_header['sample_rate_hz']
    if (native_header['channels']!=1 or native_header['sample_rate_hz']!=44100
            or not 0<native_duration<=30
            or abs(worker_artifact['duration_seconds']-native_duration)>.001):
        raise ValueError('Full original source/header/prediction geometry differs.')
    duration=reference['file_metadata']['duration']
    if type(duration) not in (int,float) or not math.isfinite(duration) or abs(duration-native_duration)>measurement['duration_tolerance_seconds']:
        raise ValueError('Exact source/reference edition duration disagrees.')
    annotations=[a for a in reference['annotations'] if a['namespace']=='beat_position']
    if len(annotations)!=1:raise ValueError('One explicit original beat_position sequence required.')
    rows=annotations[0]['data']
    times=events([r['time'] for r in rows])
    for row,t in zip(rows,times):
        value=row['value']
        if any(type(value.get(k)) is not int or value[k]<=0 for k in ('position','measure','num_beats','beat_units')):
            raise ValueError('Explicit positive integer reference fields required; unknown is not invented.')
        if value['position']>value['num_beats'] or t>native_duration:
            raise ValueError('Original reference position outside full source scope.')
    prediction=worker_artifact['prediction']
    beats=events(prediction['beats_seconds']);down=events(prediction['downbeats_seconds'])
    if any(t>native_duration for t in beats+down):raise ValueError('Prediction outside complete source scope.')
    indices=[i for i,r in enumerate(rows) if r['value']['position']==1]
    ref_down=[times[i] for i in indices]
    bs=event_score(times,beats,measurement['beat_tolerance_seconds'])
    ds=event_score(ref_down,down,measurement['downbeat_tolerance_seconds'])
    bm=dict(bs['matched_original_indices']);dm=dict(ds['matched_original_indices'])
    windows=[];bars=measurement['bars']
    if bars!=8:raise ValueError('Exactly eight original measure cycles declared.')
    for first in range(max(0,len(indices)-bars)):
        start,end=indices[first],indices[first+bars];cycles=[];gaps=[]
        for k in range(first,first+bars):
            begin,stop=indices[k],indices[k+1];values=[r['value'] for r in rows[begin:stop]]
            head=values[0];next_head=rows[stop]['value']
            complete=(len(values)==head['num_beats']
              and [x['position'] for x in values]==list(range(1,head['num_beats']+1))
              and all((x['measure'],x['num_beats'],x['beat_units'])==(head['measure'],head['num_beats'],head['beat_units']) for x in values)
              and next_head['measure']==head['measure']+1)
            cycles.append({'reference_measure':head['measure'],'num_beats':head['num_beats'],
              'beat_units':head['beat_units'],'explicit_pulse_intervals':stop-begin,'complete':complete})
            if not complete:gaps.append(k-first)
        paired=[bm.get(i) for i in range(start,end+1)]
        down_paired=[dm.get(i) for i in range(first,first+bars+1)]
        bc=(None not in paired and paired==list(range(paired[0],paired[0]+len(paired))))
        dc=(None not in down_paired and down_paired==list(range(down_paired[0],down_paired[0]+len(down_paired))))
        supported=not gaps and bc and dc
        windows.append({'reference_start_beat_index':start,'reference_end_beat_index':end,
          'reference_downbeat_indices':list(range(first,first+bars+1)),
          'reference_endpoint_seconds':[times[start],times[end]],'bars':8,'cycles':cycles,
          'reference_gap_cycle_indices':gaps,'reference_geometry_complete':not gaps,
          'beat_correspondence_complete_no_extra_between_endpoints':bc,
          'downbeat_correspondence_complete_no_extra_between_endpoints':dc,
          'matching_predicted_beat_indices':paired,'matching_predicted_downbeat_indices':down_paired,
          'meter_changes_preserved':len({(x['num_beats'],x['beat_units']) for x in cycles})>1,
          'observed_reference_unit_correspondence':'passed_development_window' if supported else 'not_established',
          'intro_eligibility':False,'phrase_reference_available':False})
    return {'schema':'whole-guitarset-eight-bar-development-assessment-v1',
      'beat_score':bs,'downbeat_score':ds,'windows':windows,
      'window_denominator':sum(w['reference_geometry_complete'] for w in windows),
      'unavailable_reference_windows':sum(not w['reference_geometry_complete'] for w in windows),
      'development_windows_passing':sum(w['observed_reference_unit_correspondence']=='passed_development_window' for w in windows),
      'reference_coverage_seconds':[times[0],times[-1]] if times else None,
      'unannotated_tail_seconds':max(0.,native_duration-times[-1]) if times else native_duration,
      'no_interpolated_gold_or_fitted_offset':True,'confidence_calibrated':False,
      'heldout_generalization':False,'natural_phrase_vocal_absence_and_final_render':'not_measured'}
