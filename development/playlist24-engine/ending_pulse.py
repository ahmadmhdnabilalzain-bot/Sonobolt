"""Opt-in ending-boundary hypothesis with complete original EOF preservation."""
import importlib.util
import math
from pathlib import Path
import re
import statistics

POLICY='ending_pulse_observed_endpoint_v1'
POLICY_VERSION=1
ELIGIBLE_V2_REFUSAL='tail_transition_no_supported_terminal_decline_or_energetic_tail'
TERMINAL_ENDPOINT_POLICY='ending_pulse_terminal_endpoint_v2'
TERMINAL_ENDPOINT_VERSION=2
TERMINAL_EVENT_REFUSAL='tail_candidates_earliest_event_both_roles_refused'
ROLES=('source','drums','other','vocals')


def tail_policy():
    """Load the separately pinned, unchanged sibling V1/V2 implementation."""
    path=Path(__file__).with_name('tail_transition.py')
    spec=importlib.util.spec_from_file_location('ending_pulse_unchanged_tail_policy',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def _digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None


def _level(value):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=1e6


def _integers(values,frames):
    return (type(values) is list and len(values)>=2
        and all(type(x) is int and 0<=x<=frames for x in values)
        and all(b>a for a,b in zip(values,values[1:])))


def _measurements(endpoint,grid,*,frames,rate,anchors,vocal_pcm,source_pcm,drums_pcm):
    reason='ending_pulse_endpoint_source_or_clock_binding_invalid'
    if (not all(_digest(x) for x in (vocal_pcm,source_pcm,drums_pcm))
            or type(grid) is not dict or grid.get('status')!='estimated'
            or type(grid.get('sample_rate_hz')) is not int or grid['sample_rate_hz']!=rate
            or type(grid.get('beats_per_bar')) is not int or grid['beats_per_bar']!=4
            or type(grid.get('time_origin_seconds')) not in (int,float)
            or grid['time_origin_seconds']!=0 or not _digest(grid.get('source_sha256'))
            or not _integers(grid.get('beat_frames'),frames)
            or not _integers(grid.get('downbeat_frames'),frames)):
        raise ValueError(reason)
    beats=grid['beat_frames'];downbeats=grid['downbeat_frames'];indices=grid.get('downbeat_indices')
    if (type(indices) is not list or len(indices)!=len(downbeats)
            or any(type(i) is not int or not 0<=i<len(beats) for i in indices)
            or any(b<=a for a,b in zip(indices,indices[1:]))
            or [beats[i] for i in indices]!=downbeats
            or downbeats[-len(anchors):]!=anchors):
        raise ValueError(reason)
    start=max(0,frames-60*rate);hop=rate//10
    if (rate%10 or type(endpoint) is not dict
            or endpoint.get('schema')!='playlist24-native-tail-endpoint-measurements-v1'
            or endpoint.get('status')!='endpoint_measurements_complete'
            or any(type(endpoint.get(key)) is not int or endpoint[key]!=value for key,value in
                (('rate',rate),('channels',2),('full_original_frames',frames),
                 ('window_start_frame',start),('window_end_frame',frames),
                 ('nominal_hop_frames',hop),('maximum_bins_per_role',600)))
            or endpoint.get('full_vocal_PCM_binding_verified') is not True
            or type(endpoint.get('input_identities')) is not dict
            or type(endpoint['input_identities'].get('source')) is not dict
            or endpoint['input_identities'].get('source',{}).get('sha256')!=grid['source_sha256']
            or type(endpoint.get('roles')) is not dict or set(endpoint['roles'])!=set(ROLES)):
        raise ValueError(reason)
    expected_hashes={'source':source_pcm,'drums':drums_pcm,'vocals':vocal_pcm}
    geometry=None
    for role in ROLES:
        row=endpoint['roles'][role]
        if (type(row) is not dict or type(row.get('decoded_frames')) is not int
                or row['decoded_frames']!=frames or type(row.get('window_start_frame')) is not int
                or row['window_start_frame']!=start or type(row.get('window_end_frame')) is not int
                or row['window_end_frame']!=frames or not _digest(row.get('full_original_PCM_sha256'))
                or role in expected_hashes and row['full_original_PCM_sha256']!=expected_hashes[role]
                or type(row.get('bins')) is not list or not 1<=len(row['bins'])<=600):
            raise ValueError(reason)
        clock=[];next_frame=start
        for item in row['bins']:
            end=min(frames,next_frame+hop)
            if (next_frame>=frames or type(item) is not dict or any(type(item.get(key)) is not int or item[key]!=value
                    for key,value in (('start_frame',next_frame),('end_frame',end),('frames',end-next_frame)))
                    or not _level(item.get('rms')) or not _level(item.get('sample_peak'))
                    or item['rms']>item['sample_peak']+1e-12):
                raise ValueError(reason)
            clock.append((next_frame,end));next_frame=end
        if next_frame!=frames or geometry is not None and clock!=geometry:
            raise ValueError(reason)
        geometry=clock
    return downbeats,indices


def select_with_ending_pulse(tail_report,bed_frames,*,endpoint_report,grid,
        bed_bar_offsets_frames,expected_source_frames,expected_rate,
        expected_vocal_pcm_sha256,expected_source_pcm_sha256,expected_drums_pcm_sha256,
        expected_observed_downbeats_frames,maximum_end_fade_frames=4410,
        terminal_event_fallback=False):
    """Try unchanged V2, then one observed complete ending endpoint, never a later fit.

    Expected hashes/clocks must be computed from current actual PCM and its
    admitted source-bound grid, not copied from supplied measurement reports.
    """
    if type(terminal_event_fallback) is not bool:
        raise ValueError('ending_pulse_explicit_policy_invalid')
    policy=TERMINAL_ENDPOINT_POLICY if terminal_event_fallback else POLICY
    version=TERMINAL_ENDPOINT_VERSION if terminal_event_fallback else POLICY_VERSION
    eligible=(ELIGIBLE_V2_REFUSAL,TERMINAL_EVENT_REFUSAL) if terminal_event_fallback else (ELIGIBLE_V2_REFUSAL,)
    prior_refusal=None
    T=tail_policy()
    kwargs=dict(bed_bar_offsets_frames=bed_bar_offsets_frames,
        expected_source_frames=expected_source_frames,expected_rate=expected_rate,
        expected_vocal_pcm_sha256=expected_vocal_pcm_sha256,
        expected_observed_downbeats_frames=expected_observed_downbeats_frames,
        maximum_end_fade_frames=maximum_end_fade_frames)
    try:
        selected=T.select_tail_candidates(tail_report,bed_frames,**kwargs)
        return dict(selected,policy=policy,policy_version=version,
            delegated_V2=True,delegated_V2_selection=selected,
            endpoint_measurements_interpreted=False)
    except ValueError as error:
        if type(error) is not ValueError or len(error.args)!=1 or error.args[0] not in eligible:
            raise
        prior_refusal=error.args[0]
    # V2 has already validated every native tail row, the EOF partial, the
    # caller's clock/vocal identity, all nine bed offsets and taper-cap types.
    anchors=list(expected_observed_downbeats_frames)
    downbeats,indices=_measurements(endpoint_report,grid,frames=expected_source_frames,
        rate=expected_rate,anchors=anchors,vocal_pcm=expected_vocal_pcm_sha256,
        source_pcm=expected_source_pcm_sha256,drums_pcm=expected_drums_pcm_sha256)
    complete=[i for i in range(1,len(downbeats)) if indices[i]-indices[i-1]==4]
    if not complete:
        raise ValueError('ending_pulse_no_complete_observed_ending_interval')
    chosen=complete[-1]  # Choose the final complete event BEFORE geometry/fit.
    entry,previous=downbeats[chosen],downbeats[chosen-1]
    offsets=bed_bar_offsets_frames
    median=float(statistics.median(b-a for a,b in zip(offsets,offsets[1:])))
    if (chosen<4 or any(indices[i]-indices[i-1]!=4 for i in range(chosen-3,chosen+1))
            or any(abs((downbeats[i]-downbeats[i-1])/median-1)>.03 for i in range(chosen-3,chosen+1))):
        raise ValueError('ending_pulse_four_regular_observed_bars_required')
    width=entry-previous
    if (previous not in anchors or entry not in anchors or not 0<=previous<entry<expected_source_frames
            or expected_source_frames-entry>bed_frames or not 2<=width<=bed_frames):
        raise ValueError('ending_pulse_complete_original_tail_does_not_fit_bed')
    matches=[row for row in tail_report['bars'] if row['start_frame']==previous and row['end_frame']==entry]
    if len(matches)!=1:
        raise ValueError('ending_pulse_preceding_bar_evidence_missing')
    levels={role:matches[0]['roles'][role]['rms'] for role in ('source','drums')}
    if any(not _level(level) or level<=0 for level in levels.values()):
        raise ValueError('ending_pulse_positive_prebar_reference_required')
    source_bins=endpoint_report['roles']['source']['bins']
    drum_bins=endpoint_report['roles']['drums']['bins'];suffix=[]
    for source,drums in zip(reversed(source_bins),reversed(drum_bins)):
        if source['start_frame']<entry or any(row['rms']>levels[role]*10**(-3/20)
                for role,row in (('source',source),('drums',drums))):
            break
        suffix.append(source)
    duration=sum(row['frames'] for row in suffix)
    if (duration<math.ceil(.4*expected_rate) or not suffix
            or suffix[-1]['start_frame']>=entry+width):
        raise ValueError('ending_pulse_forward_terminal_decay_not_supported')
    remaining=entry+bed_frames-expected_source_frames
    fade=min(maximum_end_fade_frames,remaining)
    return {'policy':policy,'policy_version':version,'entry_frame':entry,
        'delegated_V2':False,'delegated_V2_selection':None,'endpoint_measurements_interpreted':True,
        'previous_bar_frame':previous,'selection_reason':'last_complete_observed_ending_pulse_with_forward_terminal_decay',
        'ending_pulse_event_frame':entry,'terminal_decline_event_frame':None,
        'terminal_decline_event_role':None,'fade_onset_frame':None,'fade_confirmation':None,
        'physical_fade_onset_established':False,'selection_is_not_phrase_classification':True,
        'explicit_diagnostic_override':False,'global_constant_BPM_used':False,
        'complete_original_tail_fits_bed':True,'end_fade_frames':fade,
        'end_fade_start_frame':entry+bed_frames-fade,
        'prior_policy_refusal':prior_refusal,
        'later_observed_anchors_retained_as_uncertainty':downbeats[chosen+1:],
        'ending_decay_evidence':{'reference_prebar_RMS':levels,'threshold_dB':-3,
            'continuous_terminal_low_start_frame':suffix[-1]['start_frame'],
            'continuous_terminal_low_frames':duration,'minimum_confirmation_seconds':.4,
            'low_run_starts_within_first_candidate_bar':True},
        'source_evidence_binding':{'source_frames':expected_source_frames,'rate':expected_rate,
            'source_sha256':grid['source_sha256'],'source_PCM_sha256':expected_source_pcm_sha256,
            'drums_PCM_sha256':expected_drums_pcm_sha256,
            'original_vocal_stem_PCM_sha256':expected_vocal_pcm_sha256,
            'observed_downbeats_frames':anchors},
        'musical_acceptance':False,'professional_qualified':False}
