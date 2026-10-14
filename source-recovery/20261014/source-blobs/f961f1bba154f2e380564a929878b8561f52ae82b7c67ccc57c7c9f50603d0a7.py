"""Accepted-estimate source guards on the versioned piecewise planned clock.

Mappings are exact rational observations of admitted JSON binary numbers.
They are not measured phoneme alignments or inferred word absence.
"""
from fractions import Fraction
from .decision import digest


def _rational(value):
    return {'numerator':value.numerator,'denominator':value.denominator}


def _project(value, knots):
    for a,b in zip(knots,knots[1:]):
        if a['source_frame'] <= value <= b['source_frame']:
            return Fraction(a['output_frame'])+(value-a['source_frame'])*Fraction(
                b['output_frame']-a['output_frame'],b['source_frame']-a['source_frame'])
    raise ValueError('Accepted interval endpoint lies outside its original occurrence.')


def observe(request, reports, clock):
    from djai.word_execution import _inputs
    contexts,identities = _inputs(request,reports)
    if (clock.get('schema')!='generated-intro-pair-clock-v3'
            or clock.get('status')!='planned_test_clock' or len(request['tracks'])!=2
            or clock['target_frames']!=request['target_frames']):
        raise ValueError('Variable word observation requires the original two-source clock.')
    rows=[]; conflicts=[]
    for index,(track,event) in enumerate(zip(request['tracks'],(clock['prepared_events'][0],clock['prepared_events'][2]))):
        if event['asset_reference']['sha256']!=track['source_sha256'] or event['asset_reference']['path']!=track['source_path']:
            raise ValueError('Original occurrence/word report source differs.')
        profile=event['clock_inputs']['outgoing_profile' if index==0 else 'incoming_profile']
        if profile['report_semantic_sha256']!=identities[track['track_id']]:
            raise ValueError('Variable clock differs from the full original word report.')
        knots=event['source_to_output_keyframes']; first=knots[0]['source_frame'];last=knots[-1]['source_frame']
        context=contexts[track['track_id']]; words=context.words
        source_words=[] if words is None else words['intervals'].tolist()
        projected=[]
        for begin,end in source_words:
            a,b=Fraction(begin)*44100,Fraction(end)*44100
            if a<first<b or a<last<b:
                conflicts.append({'track_id':track['track_id'],'kind':'accepted_word_crosses_original_cut'})
            lo,hi=max(Fraction(first),a),min(Fraction(last),b)
            if lo<hi:
                x,y=_project(lo,knots),_project(hi,knots)
                projected.append({'output_start':_rational(x),'output_end':_rational(y)})
                if event['role']=='outgoing_original' and x<clock['transition_end_frame'] and y>clock['transition_start_frame']:
                    conflicts.append({'track_id':track['track_id'],'kind':'accepted_word_intersects_full_outgoing_fade'})
        covered=Fraction();cursor=Fraction(first)
        for begin,end in sorted([] if words is None else words['coverage'].tolist()):
            lo,hi=max(cursor,Fraction(begin)*44100),min(Fraction(last),Fraction(end)*44100)
            if lo<hi:covered+=hi-lo;cursor=hi
        rows.append({'track_id':track['track_id'],'source_sha256':track['source_sha256'],
            'report_semantic_sha256':identities[track['track_id']],
            'word_coverage_status':'estimated' if covered==last-first else 'unknown',
            'covered_source_frames':_rational(covered),'unknown_source_frames':_rational(Fraction(last-first)-covered),
            'alignment_status':'unmeasured_variable_phoneme_alignment',
            'accepted_intervals':projected,'source_start_frame':first,'source_end_frame':last})
    return {'schema':'variable-clock-accepted-word-observation-v1','request_sha256':request['request_sha256'],
        'clock_sha256':digest(clock),'tracks':rows,'conflicts':conflicts,
        'generated_occurrence':'TEST composed vocals component excluded; real leakage remains unknown',
        'unknown_is_absence':False,'projection_status':'planned_piecewise_clock_not_measured_phoneme_alignment'}


def require_safe(observation):
    if observation['conflicts']:
        raise ValueError('Variable clock cuts/fade intersect positive original accepted-word evidence.')
