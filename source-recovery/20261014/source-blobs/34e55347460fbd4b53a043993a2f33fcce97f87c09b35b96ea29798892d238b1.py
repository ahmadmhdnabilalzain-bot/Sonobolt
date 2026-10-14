"""Conditional planning inputs from genuine opening observations; never release.

Uses existing pulse_plan/compare_candidates, without analysis, rendering, score
calibration or meter selection. Each separately declared grouping is a hypothesis.
Canonical derivative coordinates remain separate from original-native positions.
"""
from copy import deepcopy
import hashlib
import json
import math
from bisect import bisect_left

GROUPS=(2,3,4,6)
MIXING_BARS=(4,5,6,7,8)
REQUIRED_LABELS=(
    'physical_beat_unit_and_meter_per_window',
    'independent_downbeat_and_bar_boundary_times_in_source_coordinates',
    'original_native_to_canonical_and_rendered_boundary_error',
    'heldout_residual_vocal_false_negative_and_accompaniment_damage',
    'full_selected_original_dry_vocal_intervals',
    'effects_and_complete_wet_tail_intervals',
    'independent_final_pcm_one_vocal_owner_and_tempo_pitch_checks',
)


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def _beats(observation):
    values=observation['prediction']['beats_seconds']
    if (not isinstance(values,list) or len(values)>1600
            or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not 0<=x<=30 for x in values)
            or any(a>=b for a,b in zip(values,values[1:]))):
        raise ValueError('Invalid original estimated opening beat sequence.')
    return deepcopy(values)



def _counted_downbeat_windows(observation,grid,source_index):
    # Count intervals between actual observed downbeats. Variable counts remain
    # variable; eight observed cycles never imply a verified time signature.
    downbeats=observation['prediction']['downbeats_seconds']
    if (not isinstance(downbeats,list) or len(downbeats)>1600
            or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not 0<=x<=30 for x in downbeats)
            or any(a>=b for a,b in zip(downbeats,downbeats[1:]))):
        raise ValueError('Invalid original observed downbeat sequence.')
    endpoints=[bisect_left(grid,t) for t in downbeats]
    exact=[j<len(grid) and grid[j]==t for j,t in zip(endpoints,downbeats)]
    windows=[]
    for bars in MIXING_BARS:
        for start in range(max(0,len(downbeats)-bars)):
            times=downbeats[start:start+bars+1];indices=endpoints[start:start+bars+1]
            aligned=all(exact[start:start+bars+1])
            windows.append({'source_index':source_index,'observed_cycle_count':bars,
                'downbeat_observation_indices':list(range(start,start+bars+1)),
                'estimated_canonical_boundary_seconds':deepcopy(times),
                'original_detected_pulse_indices':indices if aligned else None,
                'observed_pulse_intervals_per_cycle':[b-a for a,b in zip(indices,indices[1:])] if aligned else None,
                'status':'conditional_counted_downbeat_geometry' if aligned else 'unresolved_downbeat_to_pulse_alignment',
                'meter_verified':False,'physical_beat_unit':'unknown','downbeat_truth_verified':False,
                'independent_reference_required':True,'render_authorized':False})
    return windows


def _anchors(length,pulses):
    # Same declared bounded twelve-anchor domain as existing pulse candidate
    # search. Unsampled positions remain outside this experiment's coverage.
    last=length-2*pulses-1
    if last<0:return []
    count=min(12,last+1)
    return [0] if count==1 else sorted({i*last//(count-1) for i in range(count)})


def candidate_planning_inputs(observations,reports):
    from djai.candidates import pulse_plan
    from djai.candidate_comparison import compare_candidates
    if (len(reports)!=2 or observations.get('schema')!='natural-entry-four-observations-prototype-v1'
            or observations.get('obligation_order')!=[[0,'beat'],[0,'voice'],[1,'beat'],[1,'voice']]
            or observations.get('entry_eligible') is not False or observations.get('production_activation') is not False):
        raise ValueError('Exact unqualified four-observation pair required.')
    rows=observations['observations']
    if len(rows)!=4:raise ValueError('Every pending provider outcome must be retained.')
    beats=[rows[0],rows[2]];voice=[rows[1],rows[3]]
    originals=[r['source']['sha256'] for r in reports]
    failures=[]
    for i,(b,v,r) in enumerate(zip(beats,voice,reports)):
        for kind,row in (('beat',b),('voice',v)):
            if row['lineage']['source']['sha256']!=originals[i]:
                raise ValueError('Provider outcome belongs to another uploaded original.')
            if row['lineage']['baseline_report_semantic_sha256']!=digest(r):
                raise ValueError('Provider outcome belongs to another original report.')
            if row.get('status')=='deferred_budget':failures.append({'source_index':i,'provider':kind,'reason':row['reason']})
        if b.get('status') not in ('model_observations_only','deferred_budget') or v.get('status') not in ('residual_detector_observations_only','deferred_budget'):
            raise ValueError('Provider status has no admitted diagnostic semantics.')
    base={'schema':'natural-entry-conditional-selection-inputs-v1','source_sha256':originals,
        'observation_semantic_sha256':digest(observations),'report_semantic_sha256':[digest(r) for r in reports],
        'selected_candidate':None,'render_authorized':False,'entry_eligible':False,'production_activation':False,
        'qualification_blockers':list(REQUIRED_LABELS),'provider_incomplete':failures,
        'original_native_mapping':'unknown; all controls below are opening canonical derivative seconds',
        'vocal_owner_status':'unknown','residual_voice_status':'uncalibrated_observations_not_absence',
        'score_policy':'Existing pure pulse-residual/tempo-change Pareto comparison only; no vocal score minimization.',
        'full_customer_duration_or_tail_proven':False}
    if failures:return {**base,'status':'incomplete_observations','families':[],'entry_hypotheses':[],'counted_downbeat_alternatives':[]}
    grids=[_beats(b) for b in beats]
    counted=[row for i,(b,g) in enumerate(zip(beats,grids)) for row in _counted_downbeat_windows(b,g,i)]
    proxy=[deepcopy(r) for r in reports]
    for p,g in zip(proxy,grids):p['analysis']['rhythm']['beats_seconds']=g
    # Outgoing diagnostic mixture and incoming accompaniment are distinct actual
    # assets. Both grids have the same admitted canonical coordinates per source;
    # neither grid is falsely assigned original-native sample truth.
    asset_pair=[deepcopy(beats[0]['lineage']['derivative']),deepcopy(voice[1]['lineage']['derivative'])]
    asset_ids=[x['sha256'] for x in asset_pair]
    entries=[]
    for i,grid in enumerate(grids):
        for group in GROUPS:
            for phase in range(group):
                indices=[phase+j*group for j in range(9)]
                available=[j for j in indices if j<len(grid)]
                entries.append({'source_index':i,'assumed_pulses_per_bar':group,'phase_pulse_index':phase,
                    'status':'conditional_eight_cycle_geometry' if len(available)==9 else 'insufficient_eight_cycle_coverage',
                    'original_detected_pulse_indices':available,'estimated_canonical_boundary_seconds':[grid[j] for j in available],
                    'required_endpoint_count':9,'complete_cycles':max(0,len(available)-1),
                    'meter_verified':False,'downbeats_verified':False,
                    'pre_boundary_prefix_seconds':[0,grid[phase]] if phase<len(grid) else None,
                    'prefix_consumption_decision':'unresolved_never_silently_discarded',
                    'accompaniment_reference':deepcopy(voice[i]['lineage']['derivative']),
                    'residual_voice_artifact_reference':deepcopy(voice[i]['voice_artifact']),
                    'raw_downbeat_projection':deepcopy(beats[i]['peak_projection'])})
    families=[]
    for group in GROUPS:
        for bars in MIXING_BARS:
            pulses=group*bars
            first_anchors=_anchors(len(grids[0]),pulses);second_anchors=_anchors(len(grids[1]),pulses)
            records=[];rejected=[]
            for first_index in first_anchors:
                for second_index in second_anchors:
                    try:
                        plan=pulse_plan(proxy[0],proxy[1],pulse_count=pulses,first_index=first_index,second_index=second_index)
                    except ValueError as error:
                        rejected.append({'first_index':first_index,'second_index':second_index,'reason':str(error)});continue
                    plan['evidence']['source_sha256']=asset_ids
                    plan['evidence']['original_upload_sha256']=originals
                    plan['evidence']['coordinate_domain']='opening_canonical_derivative_seconds'
                    record={'candidate_plan':plan,'conditional_assumed_bars':bars,'conditional_assumed_pulses_per_bar':group,
                        'asset_references':deepcopy(asset_pair),'render_authorized':False,'vocal_occupancy':'unknown',
                        'incoming_residual_observation_reference':deepcopy(voice[1]['voice_artifact']),
                        'incoming_residual_query':deepcopy(voice[1]['residual_query']),
                        'meter_and_downbeat_status':'unqualified_hypothesis'}
                    records.append(record)
            comparison=compare_candidates(records) if records else None
            families.append({'assumed_pulses_per_bar':group,'assumed_mixing_bars':bars,'overlap_pulse_count':pulses,
                'status':'conditional_mechanical_candidates' if records else 'infeasible_in_declared_opening_search_domain',
                'first_anchor_indices':first_anchors,'second_anchor_indices':second_anchors,'candidates':records,
                'rejected_anchor_pairs':rejected,'comparison':comparison,'selected_candidate':None,
                'family_is_metrical_truth':False})
    return {**base,'status':'conditional_planning_inputs_only','families':families,'entry_hypotheses':entries,
        'counted_downbeat_alternatives':counted,'counted_geometry_scope':'All observed4..8-cycle windows; interval counts preserved, never fixed4/4 or bar truth.',
        'selection_input_connection':'Each family uses unchanged djai.candidates.pulse_plan and candidate_comparison.compare_candidates. Downstream prepared selection receives all families, references and blockers; no TEST-only contract coercion or accepted plan is produced.',
        'search_coverage':'Twelve anchors per source per hypothesis family; retained infeasibility is domain-specific, not proof no arrangement exists.',
        'qualification_needed_before_render':'Independent labels must establish a supported hypothesis and source/voice/tail safety; Pareto membership alone never authorizes playback.'}
