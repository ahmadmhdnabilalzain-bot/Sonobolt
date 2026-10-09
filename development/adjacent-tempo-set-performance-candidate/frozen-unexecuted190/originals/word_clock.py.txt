"""All original cuts/fades on exact piecewise clocks; unknown is not absence."""
from fractions import Fraction
from copy import deepcopy
from .reuse import load


def _ratio(v):return {'numerator':v.numerator,'denominator':v.denominator}


def _project(x,knots):
    for a,b in zip(knots,knots[1:]):
        if a['source_frame']<=x<=b['source_frame']:
            return Fraction(a['output_frame'])+(x-a['source_frame'])*Fraction(b['output_frame']-a['output_frame'],b['source_frame']-a['source_frame'])
    raise ValueError('Protected source point lies outside its original consumed occurrence.')


def observe(request,reports,clock,protected=None):
    from djai.word_execution import _inputs
    contexts,identities=_inputs(request,reports);C=load()['intro_contract']
    if clock.get('status')!='planned_TEST_set' or clock['target_frames']!=request['target_frames']:
        raise ValueError('All-set protected observation requires the original exact clock.')
    inputs,_=C._read(clock['clock_input_reference'])
    expected={r['track_id']:r['profile']['report_semantic_sha256'] for r in inputs['tracks']}
    if identities!=expected:raise ValueError('All-set protection differs from original full report identities.')
    originals={e['logical_track_id']:e for e in clock['prepared_events'] if e['asset_kind']=='original'}
    if set(originals)!={t['track_id'] for t in request['tracks']}:raise ValueError('All uploaded original occurrences must be protected.')
    edges={e['outgoing_track_id']:e for e in clock['transitions']};result=[];conflicts=[]
    for track in request['tracks']:
        tid=track['track_id'];event=originals[tid];source=event['asset_reference']
        if source['path']!=track['source_path'] or source['sha256']!=track['source_sha256']:raise ValueError('All-set word source differs.')
        knots=event['source_to_output_keyframes'];first=knots[0]['source_frame'];last=knots[-1]['source_frame']
        context=contexts[tid];words=context.words;rows=[] if words is None else words['intervals'].tolist();observed=[]
        for begin,end in rows:
            a,b=Fraction(begin)*44100,Fraction(end)*44100
            if a<first<b or a<last<b:conflicts.append({'track_id':tid,'kind':'accepted_word_crosses_original_cut'})
            lo,hi=max(Fraction(first),a),min(Fraction(last),b)
            if lo<hi:
                x,y=_project(lo,knots),_project(hi,knots);observed.append({'output_start':_ratio(x),'output_end':_ratio(y)})
                edge=edges.get(tid)
                if edge and x<edge['output_end_frame'] and y>edge['output_start_frame']:
                    conflicts.append({'track_id':tid,'kind':'accepted_word_intersects_full_outgoing_fade'})
        for region in (protected or {}).get(tid,[]):
            a,b=region['source_start_frame'],region['source_end_frame']
            if type(a)is not int or type(b)is not int or not 0<=a<b<=source['frames']:raise ValueError('Invalid TEST protected source interval.')
            if a<first or b>last:conflicts.append({'track_id':tid,'kind':'protected_interval_not_consumed_in_original'})
            else:
                x,y=_project(Fraction(a),knots),_project(Fraction(b),knots);edge=edges.get(tid)
                if edge and x<edge['output_end_frame'] and y>edge['output_start_frame']:
                    conflicts.append({'track_id':tid,'kind':'protected_interval_intersects_full_fade'})
        covered=Fraction();cursor=Fraction(first)
        for begin,end in sorted([] if words is None else words['coverage'].tolist()):
            lo,hi=max(cursor,Fraction(begin)*44100),min(Fraction(last),Fraction(end)*44100)
            if lo<hi:covered+=hi-lo;cursor=hi
        result.append({'track_id':tid,'report_semantic_sha256':identities[tid],'source_sha256':source['sha256'],
            'original_source_start_frame':first,'original_source_end_frame':last,'accepted_intervals':observed,
            'coverage_status':'estimated' if covered==last-first else 'unknown',
            'unknown_source_frames':_ratio(Fraction(last-first)-covered)})
    return {'schema':'adjacent-set-protected-observation-v1','request_sha256':request['request_sha256'],
        'clock_sha256':C._digest(clock),'tracks':result,'conflicts':conflicts,
        'test_protected_intervals':deepcopy(protected or {}),'unknown_is_absence':False,
        'alignment':'planned_exact_rational_clock_not_measured_phoneme_alignment'}


def require_safe(value):
    if value['conflicts']:raise ValueError('All-set consumed cuts/fades violate positive source protection.')
