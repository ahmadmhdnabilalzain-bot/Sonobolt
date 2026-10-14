"""Accepted-word observations on original piecewise clocks, with unknown coverage."""
from fractions import Fraction
from .local_clock import RATE, digest, encoded, ratio, validate_clock


def project_frame(value, knots):
    value=Fraction(value)
    for a,b in zip(knots,knots[1:]):
        if a['source_frame']<=value<=b['source_frame']:
            return Fraction(a['output_frame'])+(value-a['source_frame'])*Fraction(
                b['output_frame']-a['output_frame'],b['source_frame']-a['source_frame'])
    raise ValueError('Original source point is outside the consumed piecewise clock.')


def _union(rows):
    merged=[]
    for start,end in sorted(rows):
        if start>=end:continue
        if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
        else:merged.append((start,end))
    return merged


def _intersection(left,right):
    result=[];i=j=0
    while i<len(left) and j<len(right):
        a,b=left[i];c,d=right[j]
        if max(a,c)<min(b,d):result.append((max(a,c),min(b,d)))
        if b<=d:i+=1
        else:j+=1
    return _union(result)


def _project_intervals(rows,knots):
    first,last=knots[0]['source_frame'],knots[-1]['source_frame']
    result=[]
    for begin,end in rows:
        a,b=Fraction(float(begin))*RATE,Fraction(float(end))*RATE
        lo,hi=max(Fraction(first),a),min(Fraction(last),b)
        if lo<hi:result.append((project_frame(lo,knots),project_frame(hi,knots)))
    return _union(result)


def _clip(rows,first,last):
    return _union((max(Fraction(first),a),min(Fraction(last),b)) for a,b in rows)


def _encoded_intervals(rows):
    return [{'output_start':ratio(a),'output_end':ratio(b)} for a,b in rows]


def observe_local_words(request,reports,plan,*,master_fade_in_frames=0,master_fade_out_frames=0):
    from djai.word_execution import _inputs
    validate_clock(request,reports,plan)
    contexts,identities=_inputs(request,reports)
    if identities!=plan['report_sha256_by_track_id']:
        raise ValueError('Original full word reports differ from the clock reports.')
    for value in (master_fade_in_frames,master_fade_out_frames):
        if type(value) is not int or not 0<=value<=RATE//2 or value==1:
            raise ValueError('Master fades must match the canonical render contract.')
    if master_fade_in_frames+master_fade_out_frames>plan['target_frames']:
        raise ValueError('Master fades exceed the original target.')
    edge=plan['transition'];first=edge['start_frame'];last=first+edge['frames']
    tracks=[];conflicts=[];paired=[];paired_regions=[]
    for event in plan['prepared_events']:
        tid=event['logical_track_id'];knots=event['source_to_output_keyframes'];context=contexts[tid]
        words=context.words;intervals=[] if words is None else words['intervals'].tolist()
        coverage=[] if words is None else words['coverage'].tolist()
        consumed_first,consumed_last=knots[0]['source_frame'],knots[-1]['source_frame']
        for begin,end in intervals:
            a,b=Fraction(float(begin))*RATE,Fraction(float(end))*RATE
            for label,point in [('ingress',consumed_first),('dry_exit',consumed_last)]:
                if a<point<b:conflicts.append({'track_id':tid,'kind':'accepted_word_crosses_'+label})
        projected=_project_intervals(intervals,knots);covered=_project_intervals(coverage,knots)
        event_first,event_last=event['output_start_frame'],event['output_end_frame']
        fades=[]
        ranges=[('master_fade_in',0,master_fade_in_frames),
                ('master_fade_out',plan['target_frames']-master_fade_out_frames,plan['target_frames'])]
        if tid==edge['outgoing_track_id']:ranges.append(('complete_outgoing_transition_fade',first,last))
        for kind,a,b in ranges:
            lo,hi=max(a,event_first),min(b,event_last)
            if lo>=hi:continue
            positive=_clip(projected,lo,hi);seen=sum((y-x for x,y in _clip(covered,lo,hi)),Fraction())
            fades.append({'kind':kind,'output_start_frame':lo,'output_end_frame':hi,
                'accepted_union_piece_count':len(positive),'positive_duration_frames':ratio(sum((y-x for x,y in positive),Fraction())),
                'unknown_duration_frames':ratio(Fraction(hi-lo)-seen),
                'coverage_status':'estimated' if seen==hi-lo else 'unknown'})
            if positive:conflicts.append({'track_id':tid,'kind':'accepted_word_intersects_'+kind})
        seen=sum((b-a for a,b in covered),Fraction());span=event_last-event_first
        tracks.append({'track_id':tid,'source_sha256':event['asset_reference']['sha256'],
            'report_semantic_sha256':identities[tid],'original_source_start_frame':consumed_first,
            'original_source_end_frame':consumed_last,'accepted_intervals':_encoded_intervals(projected),
            'coverage_status':'estimated' if seen==span else 'unknown',
            'unknown_duration_frames':ratio(Fraction(span)-seen),'fade_regions':fades})
        paired.append(_clip(projected,first,last));pair_coverage=_clip(covered,first,last)
        pair_seen=sum((b-a for a,b in pair_coverage),Fraction())
        paired_regions.append({'track_id':tid,'source_sha256':event['asset_reference']['sha256'],
            'covered_duration_frames':ratio(pair_seen),'unknown_duration_frames':ratio(Fraction(last-first)-pair_seen)})
    both=_intersection(*paired);duration=sum((b-a for a,b in both),Fraction())
    result={'schema':'original-piecewise-word-observation-v1','request_sha256':request['request_sha256'],
        'clock_sha256':plan['clock_sha256'],'report_sha256_by_track_id':identities,'tracks':tracks,
        'conflicts':conflicts,'paired_overlaps':{'technique':'bass_exchange',
            'output_start_frame':first,'output_end_frame':last,'source_regions':paired_regions,
            'positive_pair_union_piece_count':len(both),'paired_duration_frames':ratio(duration),
            'intervals':_encoded_intervals(both),'coverage_status':'estimated' if all(
                v['unknown_duration_frames']['numerator']==0 for v in paired_regions) else 'unknown'},
        'master_fade_in_frames':master_fade_in_frames,'master_fade_out_frames':master_fade_out_frames,
        'unknown_is_absence':False,'alignment':'planned_piecewise_rational_not_measured_phoneme_alignment'}
    result['observation_sha256']=digest(result)
    return result


def require_safe(observed):
    if (observed.get('schema')!='original-piecewise-word-observation-v1'
            or digest({k:v for k,v in observed.items() if k!='observation_sha256'})!=observed.get('observation_sha256')):
        raise ValueError('Original protected observation identity changed.')
    if observed['conflicts']:
        raise ValueError('Original accepted word intersects a consumed cut or full fade.')


def verify_execution_maps(request,reports,plan,executions,original_observation):
    """Bind word projection to actual R3 request knots; not measured phonemes."""
    validate_clock(request,reports,plan)
    if len(executions)!=2:raise ValueError('Both original variable executions are required.')
    for event,execution in zip(plan['prepared_events'],executions):
        if (execution.get('schema')!='variable-deck-execution-v1' or execution.get('status')!='complete'
                or encoded(execution.get('event'))!=encoded(event)
                or execution.get('source_reference')!=event['asset_reference']
                or execution.get('frames')!=event['output_end_frame']-event['output_start_frame']
                or execution.get('raw_output_frames')!=execution['frames']
                or execution.get('sample_rate_hz')!=RATE or execution.get('channels')!=2
                or execution.get('tail_correction_frames')!=0):
            raise ValueError('Executed variable clock differs from original word projection.')
        knots=event['source_to_output_keyframes'];relative=[{'source_frame':k['source_frame']-knots[0]['source_frame'],
            'output_frame':k['output_frame']-knots[0]['output_frame']} for k in knots]
        adapter=execution['timemap_adapter']
        if (adapter.get('policy')!='rubberband-r3-implicit-zero-origin-v1'
                or adapter.get('original_event_sha256')!=event['event_sha256']
                or adapter.get('implicit_origin')!={'source_frame':0,'output_frame':0}
                or adapter.get('original_relative_keyframes_sha256')!=digest(relative)
                or adapter.get('backend_positive_keyframe_count')!=len(relative)-1):
            raise ValueError('Original R3 relative map differs from the protected clock.')
    observed=observe_local_words(request,reports,plan,
        master_fade_in_frames=original_observation['master_fade_in_frames'],
        master_fade_out_frames=original_observation['master_fade_out_frames'])
    if encoded(observed)!=encoded(original_observation):
        raise ValueError('Original piecewise word/paired observation changed after execution.')
    require_safe(observed)
    return observed
