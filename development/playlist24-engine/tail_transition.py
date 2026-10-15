"""Opt-in terminal-event role selector; measured hypotheses, no audio processing."""
import math
import re
import statistics

POLICY='terminal_transition_event_roles_v1'
POLICY_VERSION=1
ROLES=('source','drums','other','vocals')


def _number(value):
    return type(value) in (int,float) and 0<=value<=1e6 and math.isfinite(value)


def _anchors(values,frames):
    if (not isinstance(values,(list,tuple)) or len(values)<2
            or any(type(value) is not int or not 0<=value<=frames for value in values)
            or any(b<=a for a,b in zip(values,values[1:]))):
        raise ValueError('tail_transition_observed_grid_binding_invalid')
    return list(values)


def _interval(row,start,end,reason):
    if (not isinstance(row,dict) or type(row.get('start_frame')) is not int
            or type(row.get('end_frame')) is not int
            or (row['start_frame'],row['end_frame'])!=(start,end)
            or not isinstance(row.get('roles'),dict) or set(row['roles'])!=set(ROLES)):
        raise ValueError(reason)
    empty=start==end
    for role in ROLES:
        measured=row['roles'][role]
        if (not isinstance(measured,dict)
                or not {'rms','sample_peak','strongest_50ms_RMS_rise_frame',
                        'rise_is_not_phonation_or_phrase_truth'}<=set(measured)
                or measured['rise_is_not_phonation_or_phrase_truth'] is not True):
            raise ValueError(reason)
        rise=measured['strongest_50ms_RMS_rise_frame']
        if empty:
            if measured['rms'] is not None or measured['sample_peak'] is not None or rise is not None:
                raise ValueError(reason)
        elif (not _number(measured['rms']) or not _number(measured['sample_peak'])
                or rise is not None and (type(rise) is not int or not start<=rise<end)):
            raise ValueError(reason)
    if ('source_rms' not in row or row['source_rms']!=row['roles']['source']['rms']
            or (not empty and not _number(row['source_rms']))):
        raise ValueError(reason)


def _evidence(tail,*,expected_source_frames,expected_rate,expected_vocal_pcm_sha256,
              expected_observed_downbeats_frames):
    if (type(expected_source_frames) is not int or expected_source_frames<2
            or type(expected_rate) is not int or not 8000<=expected_rate<=192000
            or type(expected_vocal_pcm_sha256) is not str
            or re.fullmatch('[0-9a-f]{64}',expected_vocal_pcm_sha256) is None
            or not isinstance(tail,dict) or tail.get('schema')!='observed-tail-bar-energy-v1'
            or tail.get('status')!='tail_analysis_complete'
            or type(tail.get('source_frames')) is not int or tail['source_frames']!=expected_source_frames
            or type(tail.get('rate')) is not int or tail['rate']!=expected_rate
            or tail.get('original_vocal_stem_PCM_sha256')!=expected_vocal_pcm_sha256
            or tail.get('selection_is_not_phrase_classification') is not True):
        raise ValueError('tail_transition_source_binding_invalid')
    expected=_anchors(expected_observed_downbeats_frames,expected_source_frames)
    anchors=_anchors(tail.get('observed_downbeats_frames'),expected_source_frames)
    if anchors!=expected:
        raise ValueError('tail_transition_observed_grid_binding_invalid')
    bars=tail.get('bars')
    if not isinstance(bars,list) or len(bars)!=len(anchors)-1:
        raise ValueError('tail_transition_bar_evidence_missing_or_invalid')
    for row,start,end in zip(bars,anchors,anchors[1:]):
        _interval(row,start,end,'tail_transition_bar_evidence_missing_or_invalid')
    partial=tail.get('terminal_partial')
    remaining=expected_source_frames-anchors[-1]
    reason='tail_transition_terminal_partial_evidence_missing_or_invalid'
    _interval(partial,anchors[-1],expected_source_frames,reason)
    if (type(partial.get('frames')) is not int or partial['frames']!=remaining
            or type(partial.get('duration_seconds')) not in (int,float)
            or partial['duration_seconds']!=remaining/expected_rate
            or not math.isfinite(partial['duration_seconds'])
            or partial.get('is_complete_observed_bar') is not False
            or partial.get('status')!=('measured' if remaining else 'empty_at_observed_EOF')):
        raise ValueError(reason)
    return anchors,[row['source_rms'] for row in bars],partial


def select_tail_transition(tail_report,bed_frames,*,bed_bar_offsets_frames,
        expected_source_frames,expected_rate,expected_vocal_pcm_sha256,
        expected_observed_downbeats_frames,maximum_end_fade_frames=4410):
    """The earliest qualified decline starts one transition; the next event starts eight bars.

    Caller bindings must come from actual source/vocal arrays and its observed grid,
    not be copied from an untrusted report. No diagnostic-override path exists.
    """
    anchors,levels,partial=_evidence(tail_report,expected_source_frames=expected_source_frames,
        expected_rate=expected_rate,expected_vocal_pcm_sha256=expected_vocal_pcm_sha256,
        expected_observed_downbeats_frames=expected_observed_downbeats_frames)
    if type(bed_frames) is not int or bed_frames<2:
        raise ValueError('tail_transition_bed_frames_invalid')
    offsets=bed_bar_offsets_frames
    if (not isinstance(offsets,(list,tuple)) or len(offsets)!=9
            or any(type(value) is not int for value in offsets) or offsets[0]!=0
            or offsets[-1]!=bed_frames or any(b<=a for a,b in zip(offsets,offsets[1:]))):
        raise ValueError('tail_transition_exact_eight_bar_bed_offsets_required')
    widths=[b-a for a,b in zip(offsets,offsets[1:])]
    median=float(statistics.median(widths))
    if max(abs(width/median-1) for width in widths)>.03:
        raise ValueError('tail_transition_bed_or_transition_bar_geometry_mismatch')
    if type(maximum_end_fade_frames) is not int or maximum_end_fade_frames<0:
        raise ValueError('tail_transition_end_fade_cap_invalid')
    if len(levels)<3:
        raise ValueError('tail_transition_forward_confirmation_required')
    terminal=[partial['source_rms']] if partial['frames'] else []
    threshold=10.**(-3./20.)
    first=None
    for i in range(2,len(levels)):
        complete=len(levels)-i
        confirmation=('two_complete_intervals' if complete>=2 else
            'one_complete_interval_plus_EOF_partial_at_least_400ms'
            if complete==1 and partial['duration_seconds']>=.4 else None)
        reference=math.sqrt((levels[i-2]**2+levels[i-1]**2)/2.)
        if confirmation and reference>0 and max(levels[i:]+terminal)<=reference*threshold:
            first=(i,confirmation)
            break
    event=None;confirmation=None
    if first is not None:
        onset,confirmation=first
        event=anchors[onset]
        if onset+1>=len(anchors):
            raise ValueError('tail_transition_earliest_event_has_no_next_observed_downbeat')
        chosen=onset+1
        reason='earliest_terminal_decline_starts_transition_next_observed_bed_entry'
        refusal='tail_transition_earliest_pair_does_not_fit_complete_original_tail'
    else:
        reference=max(math.sqrt((levels[i]**2+levels[i+1]**2)/2.) for i in range(len(levels)-1))
        if reference<=0 or min(levels+terminal)<=reference*threshold:
            raise ValueError('tail_transition_no_supported_terminal_decline_or_energetic_tail')
        eligible=[i for i in range(1,len(anchors)) if anchors[i]<expected_source_frames
            and expected_source_frames-anchors[i]<=bed_frames
            and 2<=anchors[i]-anchors[i-1]<=bed_frames]
        if not eligible:
            raise ValueError('tail_transition_no_observed_tail_entry_fits_complete_original_tail')
        chosen=eligible[-1]
        reason='latest_supported_observed_anchor_energetic_ending_fallback'
        refusal='tail_transition_no_observed_tail_entry_fits_complete_original_tail'
    entry,previous=anchors[chosen],anchors[chosen-1]
    width=entry-previous
    if (not 0<=previous<entry<expected_source_frames or expected_source_frames-entry>bed_frames
            or not 2<=width<=bed_frames):
        raise ValueError(refusal)
    if abs(width/median-1)>.03:
        raise ValueError('tail_transition_bed_or_transition_bar_geometry_mismatch')
    remaining=entry+bed_frames-expected_source_frames
    return {'policy':POLICY,'policy_version':POLICY_VERSION,'entry_frame':entry,
        'previous_bar_frame':previous,'terminal_decline_event_frame':event,
        'terminal_decline_event_role':'transition_start' if event is not None else None,
        'physical_fade_onset_established':False,'fade_onset_frame':event,
        'fade_onset_frame_is_deprecated_qualified_event_alias':True,
        'fade_confirmation':confirmation,'selection_reason':reason,
        'explicit_diagnostic_override':False,'selection_is_not_phrase_classification':True,
        'global_constant_BPM_used':False,'complete_original_tail_fits_bed':True,
        'end_fade_frames':min(maximum_end_fade_frames,remaining),
        'end_fade_start_frame':entry+bed_frames-min(maximum_end_fade_frames,remaining),
        'source_evidence_binding':{'source_frames':expected_source_frames,'rate':expected_rate,
            'original_vocal_stem_PCM_sha256':expected_vocal_pcm_sha256,
            'observed_downbeats_frames':anchors},
        'musical_acceptance':False,'professional_qualified':False}

CANDIDATES_POLICY='terminal_event_two_roles_v2'
CANDIDATES_POLICY_VERSION=2


def _candidate_pair(anchors,chosen,bed_frames,source_frames,median,event_role):
    """Assess one exact observed pair without finding or changing any event."""
    if not 1<=chosen<len(anchors):
        return {'event_role':event_role,'entry_frame':None,'previous_bar_frame':None,
            'status':'refused','refusal_reason':'tail_candidates_event_role_has_no_observed_pair'}
    entry,previous=anchors[chosen],anchors[chosen-1]
    width=entry-previous
    reason=None
    if (not 0<=previous<entry<source_frames or source_frames-entry>bed_frames
            or not 2<=width<=bed_frames):
        reason='tail_transition_earliest_pair_does_not_fit_complete_original_tail'
    elif abs(width/median-1)>.03:
        reason='tail_transition_bed_or_transition_bar_geometry_mismatch'
    return {'event_role':event_role,'entry_frame':entry,'previous_bar_frame':previous,
        'status':'refused' if reason else 'selected','refusal_reason':reason}


def select_tail_candidates(tail_report,bed_frames,*,bed_bar_offsets_frames,
        expected_source_frames,expected_rate,expected_vocal_pcm_sha256,
        expected_observed_downbeats_frames,maximum_end_fade_frames=4410):
    """Prefer an event as bed entry, then test that SAME event as transition start.

    The earliest sustained terminal decline is identified before any fit decision.
    Exactly two roles are permitted; neither arbitrary later events nor an override
    can rescue a refused pair. V1 remains a separate, unchanged public policy.
    """
    anchors,levels,partial=_evidence(tail_report,expected_source_frames=expected_source_frames,
        expected_rate=expected_rate,expected_vocal_pcm_sha256=expected_vocal_pcm_sha256,
        expected_observed_downbeats_frames=expected_observed_downbeats_frames)
    if type(bed_frames) is not int or bed_frames<2:
        raise ValueError('tail_transition_bed_frames_invalid')
    offsets=bed_bar_offsets_frames
    if (not isinstance(offsets,(list,tuple)) or len(offsets)!=9
            or any(type(value) is not int for value in offsets) or offsets[0]!=0
            or offsets[-1]!=bed_frames or any(b<=a for a,b in zip(offsets,offsets[1:]))):
        raise ValueError('tail_transition_exact_eight_bar_bed_offsets_required')
    widths=[b-a for a,b in zip(offsets,offsets[1:])]
    median=float(statistics.median(widths))
    if max(abs(width/median-1) for width in widths)>.03:
        raise ValueError('tail_transition_bed_or_transition_bar_geometry_mismatch')
    if type(maximum_end_fade_frames) is not int or maximum_end_fade_frames<0:
        raise ValueError('tail_transition_end_fade_cap_invalid')
    if len(levels)<3:
        raise ValueError('tail_transition_forward_confirmation_required')
    terminal=[partial['source_rms']] if partial['frames'] else []
    threshold=10.**(-3./20.)
    first=None
    for i in range(2,len(levels)):
        complete=len(levels)-i
        confirmation=('two_complete_intervals' if complete>=2 else
            'one_complete_interval_plus_EOF_partial_at_least_400ms'
            if complete==1 and partial['duration_seconds']>=.4 else None)
        reference=math.sqrt((levels[i-2]**2+levels[i-1]**2)/2.)
        if confirmation and reference>0 and max(levels[i:]+terminal)<=reference*threshold:
            first=(i,confirmation)
            break
    ledger=[];event=None;confirmation=None
    if first is not None:
        onset,confirmation=first
        event=anchors[onset]
        for role,chosen in (('bed_entry',onset),('transition_start',onset+1)):
            candidate=_candidate_pair(anchors,chosen,bed_frames,expected_source_frames,median,role)
            ledger.append(candidate)
            if candidate['status']=='selected':
                break
        else:
            raise ValueError('tail_candidates_earliest_event_both_roles_refused')
        reason=('earliest_terminal_decline_is_bed_entry_after_preceding_observed_transition'
            if candidate['event_role']=='bed_entry' else
            'earliest_terminal_decline_starts_transition_next_observed_bed_entry')
    else:
        reference=max(math.sqrt((levels[i]**2+levels[i+1]**2)/2.) for i in range(len(levels)-1))
        if reference<=0 or min(levels+terminal)<=reference*threshold:
            raise ValueError('tail_transition_no_supported_terminal_decline_or_energetic_tail')
        eligible=[i for i in range(1,len(anchors)) if anchors[i]<expected_source_frames
            and expected_source_frames-anchors[i]<=bed_frames
            and 2<=anchors[i]-anchors[i-1]<=bed_frames]
        if not eligible:
            raise ValueError('tail_transition_no_observed_tail_entry_fits_complete_original_tail')
        candidate=_candidate_pair(anchors,eligible[-1],bed_frames,expected_source_frames,median,None)
        ledger.append(candidate)
        if candidate['status']!='selected':
            raise ValueError(candidate['refusal_reason'])
        reason='latest_supported_observed_anchor_energetic_ending_fallback'
    entry,previous=candidate['entry_frame'],candidate['previous_bar_frame']
    remaining=entry+bed_frames-expected_source_frames
    return {'policy':CANDIDATES_POLICY,'policy_version':CANDIDATES_POLICY_VERSION,
        'entry_frame':entry,'previous_bar_frame':previous,'candidate_ledger':ledger,
        'terminal_decline_event_frame':event,
        'terminal_decline_event_role':candidate['event_role'],
        'physical_fade_onset_established':False,'fade_onset_frame':event,
        'fade_onset_frame_is_deprecated_qualified_event_alias':True,
        'fade_confirmation':confirmation,'selection_reason':reason,
        'explicit_diagnostic_override':False,'selection_is_not_phrase_classification':True,
        'global_constant_BPM_used':False,'complete_original_tail_fits_bed':True,
        'end_fade_frames':min(maximum_end_fade_frames,remaining),
        'end_fade_start_frame':entry+bed_frames-min(maximum_end_fade_frames,remaining),
        'source_evidence_binding':{'source_frames':expected_source_frames,'rate':expected_rate,
            'original_vocal_stem_PCM_sha256':expected_vocal_pcm_sha256,
            'observed_downbeats_frames':anchors},
        'musical_acceptance':False,'professional_qualified':False}
