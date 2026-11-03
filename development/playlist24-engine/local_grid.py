"""Local observed-event qualification; no estimated anchors or musical truth."""
from collections import Counter
import math
import statistics

POLICY='unique_local_observed_runs_v1'
SUPPORTED_METERS=(3,4,6)


def build_local_grid(beats,downbeats,indices,*,rate,source_sha256,method):
    """Qualify one supported meter from complete, locally regular model runs.

    All model events remain in the returned grid. A qualifying run is an
    estimate over actual events, not an independent meter/downbeat measurement.
    """
    if (type(rate) is not int or not 8000<=rate<=192000 or len(beats)<2
            or len(downbeats)!=len(indices) or len(indices)<5
            or any(type(x) is not int or x<0 for x in [*beats,*downbeats,*indices])
            or any(b<=a for values in (beats,downbeats,indices) for a,b in zip(values,values[1:]))
            or any(i>=len(beats) or abs(beats[i]-event)>1 for i,event in zip(indices,downbeats))):
        raise ValueError('local_observed_event_geometry_invalid')
    runs={meter:[] for meter in SUPPORTED_METERS}
    for meter in SUPPORTED_METERS:
        for count in (4,8):
            for index in range(len(indices)-count):
                selected=indices[index:index+count+1]
                if selected!=list(range(selected[0],selected[0]+meter*count+1,meter)):
                    continue
                boundaries=downbeats[index:index+count+1]
                widths=[b-a for a,b in zip(boundaries,boundaries[1:])]
                median=float(statistics.median(widths))
                deviation=max(abs(width/median-1) for width in widths)
                if deviation>.03:
                    continue
                runs[meter].append({'start_downbeat_index':index,'bars':count,
                    'start_frame':boundaries[0],'end_frame':boundaries[-1],
                    'bar_offsets_frames':[x-boundaries[0] for x in boundaries],
                    'maximum_relative_bar_width_deviation':deviation,
                    'all_boundaries_are_original_model_events':True})
    supported=[meter for meter in SUPPORTED_METERS if runs[meter]]
    if not supported:
        raise ValueError('local_observed_no_supported_four_bar_run')
    if len(supported)!=1:
        raise ValueError('local_observed_supported_meter_ambiguous')
    meter=supported[0]
    spacings=[b-a for a,b in zip(indices,indices[1:])]
    evidence={'policy':POLICY,'policy_version':1,'beats_per_bar':meter,
        'source_sha256':source_sha256,'sample_rate_hz':rate,'qualified_local_runs':runs[meter],
        'all_raw_events_retained':True,'invented_or_projected_anchors':0,
        'musical_phase_independently_verified':False}
    return {'status':'estimated','sample_rate_hz':rate,'time_origin_seconds':0,
        'beats_per_bar':meter,'beat_frames':list(beats),'downbeat_indices':list(indices),
        'downbeat_frames':list(downbeats),'source_sha256':source_sha256,'method':method,
        'meter_authority':'unique_supported_local_observed_runs_not_time_signature',
        'grid_policy':'local_observed','local_policy':POLICY,'local_policy_version':1,
        'local_observed_evidence':evidence,
        'qualified_local_runs':runs[meter],
        'qualifying_local_four_bar_start_indices':[row['start_downbeat_index'] for row in runs[meter] if row['bars']==4],
        'raw_global_beat_spacing_histogram':{str(k):v for k,v in sorted(Counter(spacings).items())},
        'all_raw_events_retained':True,'invented_or_projected_anchors':0,
        'global_meter_consistency_established':False,'professional_qualified':False,
        'limitations':['Local repeated event geometry is not independently verified musical phase.',
            'Other regions may have missed/spurious beats or another meter; raw events remain visible.',
            'Unique local3,4or6 selection does not establish a time-signature label.']}


def earlier_sustained_voice(active,grid,*,hop,rate,selected_onset_frame):
    """Audit earlier activity on actual beat windows, never synthesize cue bars.

    Four groups of meter-sized beat intervals are only audit windows. They need
    not be downbeats or valid bars. Existing occupancy limits are preserved;
    conservative refusal is preferable to silently skipping an earlier phrase.
    """
    if (grid.get('grid_policy')!='local_observed' or type(hop) is not int or hop<1
            or type(rate) is not int or rate<1 or type(selected_onset_frame) is not int
            or selected_onset_frame<0 or grid.get('beats_per_bar') not in SUPPORTED_METERS):
        raise ValueError('local_voice_guard_geometry_invalid')
    meter=grid['beats_per_bar'];beats=grid['beat_frames']
    for index in range(len(beats)-4*meter):
        if beats[index]>=selected_onset_frame-hop:
            break
        boundaries=[beats[index+k*meter] for k in range(5)]
        fractions=[]
        for a,b in zip(boundaries,boundaries[1:]):
            cells=active[a//hop:max(a//hop+1,math.ceil(b/hop))]
            fractions.append(sum(bool(x) for x in cells)/len(cells) if len(cells) else 0.)
        cells=active[boundaries[0]//hop:math.ceil(boundaries[-1]/hop)]
        active_count=sum(bool(x) for x in cells)
        if (sum(value>=.25 for value in fractions)<3 or not len(cells)
                or active_count/len(cells)<.35 or active_count*hop/rate<3.):
            continue
        first=active[boundaries[0]//hop:math.ceil(boundaries[1]/hop)]
        hits=[i for i,value in enumerate(first) if bool(value)]
        if not hits:
            continue
        onset=max(boundaries[0],(boundaries[0]//hop+hits[0])*hop)
        if onset+hop<selected_onset_frame:
            return {'status':'earlier_sustained_activity_estimated','onset_frame':onset,
                'audit_start_frame':boundaries[0],'audit_end_frame':boundaries[-1],
                'four_group_activity_fractions':fractions,'active_seconds':active_count*hop/rate,
                'audit_windows_are_not_asserted_bars':True,'word_onset_verified':False}
    return {'status':'no_earlier_sustained_activity_found','word_onset_verified':False,
        'audit_windows_are_not_asserted_bars':True,'method':'same50ms stem activity and four-group occupancy; actual beat endpoints only',
        'limitations':'A short effect plus later singing can conservatively mimic sustained activity; absence is not proven.'}
