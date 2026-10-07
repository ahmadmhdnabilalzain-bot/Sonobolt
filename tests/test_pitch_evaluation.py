import numpy as np
import pytest
from djai.music_reference import parse_guitarset,observations,reference_pitch_grid
from djai.pitch_evaluation import evaluate_pitch


def fixture():
    annotations=[]
    for string in range(6):
        times=np.arange(.01,3,.02) if string==0 else np.arange(2.01,3,.02) if string==1 else np.array([])
        annotations.append({'namespace':'pitch_contour','annotation_metadata':{'data_source':str(string)},
            'data':{'time':times.tolist(),'duration':[0]*len(times),
                    'value':[{'voiced':True,'frequency':440. if string==0 else 660.,'index':0} for t in times]}})
        note=([{'time':0.,'duration':3.,'value':69.}] if string==0 else
              [{'time':2.,'duration':1.,'value':76.}] if string==1 else [])
        annotations.append({'namespace':'note_midi','annotation_metadata':{'data_source':str(string)},'data':note})
    return {'file_metadata':{'duration':4.},'annotations':annotations}


def test_octave_error_polyphony_and_false_pitch_are_separate():
    reference=parse_guitarset(fixture())
    prediction=[{'time_seconds':float(t),'frequency_hz':880. if 1<=t<2 else 440.} for t in np.arange(.01,4,.02)]
    score=evaluate_pitch(reference,prediction)
    assert score['monophonic_accuracy_50_cents']==.5
    assert score['monophonic_detected_fraction']==1
    assert score['octave_error_fraction_on_detected']==.5
    assert score['polyphonic_predicted_fraction']==1
    assert score['pitched_fraction_outside_annotated_notes']==1
    assert score['reference_seconds']['polyphonic']==1


def test_empty_predictions_cannot_pass_by_abstaining_everywhere():
    score=evaluate_pitch(parse_guitarset(fixture()),[])
    assert score['monophonic_accuracy_50_cents']==0
    assert score['monophonic_detected_fraction']==0
    assert score['pitched_fraction_outside_annotated_notes']==0


def test_zero_voiced_reference_becomes_unknown_not_zero_hz_truth():
    record=fixture()
    record['annotations'][0]['data']['value'][0]['frequency']=0
    reference=parse_guitarset(record)
    assert len(reference['annotation_issues'])==1
    times,states,freq=reference_pitch_grid(reference)
    assert states[0]=='unknown' and np.isnan(freq[0])


def test_jams_parallel_arrays_must_align():
    with pytest.raises(ValueError,match='Mismatched'):
        observations({'time':[0,1],'duration':[0],'value':[1,2]})


def test_string_id_is_metadata_not_within_contour_index():
    reference=parse_guitarset(fixture())
    assert len(reference['contours']['0'])>len(reference['contours']['1'])>0


def test_unsorted_estimated_timestamps_rejected():
    with pytest.raises(ValueError,match='timeline'):
        evaluate_pitch(parse_guitarset(fixture()),[{'time_seconds':1,'frequency_hz':440},{'time_seconds':.5,'frequency_hz':440}])


def test_invalid_pitch_outside_any_note_cannot_become_negative_reference():
    record=fixture()
    row=record['annotations'][0]['data']
    row['time'].append(3.01);row['duration'].append(0);row['value'].append({'frequency':0,'voiced':True,'index':0})
    _,states,_=reference_pitch_grid(parse_guitarset(record))
    assert states[150]=='unknown'
