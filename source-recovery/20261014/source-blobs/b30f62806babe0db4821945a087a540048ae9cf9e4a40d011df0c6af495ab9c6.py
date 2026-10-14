"""Five fixed independent arithmetic controls; no audio, model or corpus labels."""
from copy import deepcopy
from assess_saved import score_reference


def run_controls():
    # Independently authored 8-cycle truth; end boundary is explicitly present.
    counts=(3,4,3,4,3,4,3,4)
    rows=[];tick=0
    for measure,count in enumerate(counts,1):
        for position in range(1,count+1):
            rows.append({'time':tick*.5,'value':{'measure':measure,'position':position,'num_beats':count,'beat_units':4}});tick+=1
    rows.append({'time':tick*.5,'value':{'measure':9,'position':1,'num_beats':3,'beat_units':4}})
    duration=15.;reference={'file_metadata':{'duration':duration},'annotations':[{'namespace':'beat_position','data':rows}]}
    truth=[x['time'] for x in rows];down=[x['time'] for x in rows if x['value']['position']==1]
    artifact={'status':'complete','frontend':'native-soxr','duration_seconds':duration,
      'prediction':{'beats_seconds':truth,'downbeats_seconds':down}}
    header={'channels':1,'sample_rate_hz':44100,'frames':661500}
    method={'bars':8,'beat_tolerance_seconds':.07,'downbeat_tolerance_seconds':.07,'duration_tolerance_seconds':.05}
    outcomes=[]
    value=score_reference(reference,artifact,header,method)
    assert value['window_denominator']==1 and value['development_windows_passing']==1
    assert [x['num_beats'] for x in value['windows'][0]['cycles']]==list(counts)
    assert value['windows'][0]['meter_changes_preserved'] is True
    outcomes.append('C1_exact_eight_mixed_meter_cycles_and_ninth_boundary')
    wrong=deepcopy(artifact);wrong['prediction']['beats_seconds']=truth[:8];wrong['prediction']['downbeats_seconds']=down[:2]
    value=score_reference(reference,wrong,header,method)
    assert value['window_denominator']==1 and value['development_windows_passing']==0
    outcomes.append('C2_eight_pulses_do_not_satisfy_eight_cycles')
    wrong=deepcopy(artifact);wrong['prediction']['downbeats_seconds']=down[:-1]
    value=score_reference(reference,wrong,header,method)
    assert value['development_windows_passing']==0
    outcomes.append('C3_missing_explicit_ninth_predicted_boundary_refuses')
    gap=deepcopy(reference);del gap['annotations'][0]['data'][1]
    value=score_reference(gap,artifact,header,method)
    assert value['window_denominator']==0 and value['unavailable_reference_windows']==1 and value['development_windows_passing']==0
    outcomes.append('C4_missing_reference_position_is_unavailable_not_pass')
    wrong=deepcopy(artifact);wrong['prediction']['beats_seconds']=sorted(truth+[.25])
    value=score_reference(reference,wrong,header,method)
    assert value['development_windows_passing']==0
    outcomes.append('C5_extra_interior_predicted_event_breaks_complete_correspondence')
    return {'schema':'guitarset-assessment-arithmetic-controls-v1','passed':5,'case_names':outcomes,
      'audio_or_model_calls':0,'labels':'independently_declared_controlled_arithmetic_only_not_natural_meter_or_voice_truth'}
