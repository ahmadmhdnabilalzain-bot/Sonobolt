"""Cloud-only synthetic attack and retained-source admission controls."""
import importlib.util
import json
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf

p=Path(__file__).with_name('grid_attack_probe.py')
s=importlib.util.spec_from_file_location('tested_grid_attack_probe',p)
C=importlib.util.module_from_spec(s);s.loader.exec_module(C)


def fixture(tmp_path,flat=False,syncopated=False):
    rate=44100;frames=12*rate;signal=np.zeros((frames,2),dtype=np.float32)
    seconds=np.arange(17)/2+1
    if not flat:
        t=np.arange(round(.025*rate))/rate
        burst=np.exp(-t/.004)*(np.sin(2*np.pi*90*t)+np.sin(2*np.pi*900*t)+np.sin(2*np.pi*3500*t))
        pulses=[1+bar*2+cell*.125 for bar in range(4) for cell in (0,3,6,10,13)] if syncopated else seconds
        for second in pulses:
            i=round(second*rate);signal[i:i+len(burst),:]=burst[:,None]*.1
    source=tmp_path/'source.wav';drums=tmp_path/'drums.wav'
    sf.write(source,signal,rate,subtype='FLOAT');sf.write(drums,signal*.8,rate,subtype='FLOAT')
    original={'bytes':99,'sha256':'a'*64};native={'frames':frames,'sample_rate_hz':rate,'channels':2}
    n={'schema':'playlist24-common-rate-admission-v1','status':'seven_common_rate_files_equal_length',
       'common_frames':frames,'sample_rate_hz':rate,'channels':2,'files':{
           'source':{'input_identity':original,'output_identity':C.identity(source),'native_geometry':native,'common_geometry':native},
           'drums':{'output_identity':C.identity(drums),'common_geometry':native}}}
    norm=tmp_path/'normalization.json';norm.write_text(json.dumps(n))
    def decoder(times):
        beat=[round(float(t)*rate) for t in times];indices=list(range(0,len(beat),4))
        return {'beat_frames':beat,'beats_seconds':[v/rate for v in beat],
                'downbeat_frames':[beat[i] for i in indices],
                'downbeats_seconds':[beat[i]/rate for i in indices],'downbeat_beat_indices':indices}
    m={'schema':'official_beatthis_metric_comparison_v1','status':'comparison_complete',
       'source_identity':C.identity(source),'source_sha256':C.identity(source)['sha256'],
       'original_source_identity':original,'original_native_geometry':native,
       'source_frames':frames,'sample_rate_hz':rate,'channels':2,'time_origin_seconds':0,
       'source_hash_relabelled':False,'all_observed_inputs_unchanged':True,
       'renderer_activation':False,'musical_acceptance':False,
       'normalization_identity':C.identity(norm),'decoders':{'minimal':decoder(seconds),'dbn':decoder(seconds+.075)}}
    metric=tmp_path/'metric.json';metric.write_text(json.dumps(m))
    q={'schema':'saved_metric_attack_hypotheses_v1','metric_identity':C.identity(metric),
       'normalization_identity':C.identity(norm),'original_source_identity':original,
       'source_identity':C.identity(source),'drums_identity':C.identity(drums),
       'sample_rate_hz':rate,'source_frames':frames,'window_frames':[0,frames],
       'hypotheses':[{'id':'observed_on_attacks','decoder':'minimal','beat_indices':list(range(17)),
                      'downbeat_indices':list(range(5))},
                     {'id':'observed_off_attacks','decoder':'dbn','beat_indices':list(range(17)),
                      'downbeat_indices':list(range(5))}]}
    packet=tmp_path/'hypotheses.json';packet.write_text(json.dumps(q))
    return source,drums,metric,norm,packet,q


def test_real_multiband_probe_distinguishes_observed_attacks_from_neighbor_controls(tmp_path):
    args=fixture(tmp_path);paths=args[:5];before={str(p):p.read_bytes() for p in paths}
    q=C.probe(*paths,tmp_path/'out')
    assert q['status']=='measured_saved_event_hypotheses'
    assert q['winner_selected'] is q['renderer_activation'] is q['metrical_truth_verified'] is False
    assert q['all_inputs_unchanged'] is True
    assert q['decoder_arrays']==json.loads(paths[2].read_bytes())['decoders']
    hits=q['event_measurements'];on=q['hypotheses'][0];off=q['hypotheses'][1]
    def median_high(h):
        return np.median([hits[str(f)]['drums']['high']['peak_attack'] for f in h['beat_frames']])
    assert median_high(on)>median_high(off)*2
    sample=hits[str(on['beat_frames'][4])]['drums']['high']
    assert len(sample['neighbor_offset_controls'])==4
    assert sample['peak_attack']>max(v['peak_attack'] for v in sample['neighbor_offset_controls'])*2
    assert on['bar_beat_counts']==[4,4,4,4] and on['new_or_projected_event_count']==0
    assert all(p.read_bytes()==before[str(p)] for p in paths)


def test_bad_source_pin_geometry_or_unobserved_candidate_refuses_before_DSP(tmp_path,monkeypatch):
    for fault in ('drums','metric','unobserved','boolean_index','wrong_clock'):
        root=tmp_path/fault;root.mkdir();source,drums,metric,norm,packet,q=fixture(root)
        if fault=='drums':q['drums_identity']['sha256']='f'*64
        elif fault=='metric':q['metric_identity']['sha256']='f'*64
        elif fault=='unobserved':q['hypotheses'][0]['beat_indices'][-1]=999
        elif fault=='boolean_index':q['hypotheses'][0]['beat_indices'][0]=True
        else:q['source_frames']+=1
        packet.write_text(json.dumps(q))
        with monkeypatch.context() as patch:
            patch.setattr(C,'read_window',lambda *a,**k:pytest.fail('invalid source reached DSP'))
            with pytest.raises(ValueError):C.probe(source,drums,metric,norm,packet,root/'out')
        assert not (root/'out/GRID-ATTACK-PROBE.json').exists()


def test_flat_signal_reports_zero_attacks_without_selecting_a_phase_winner(tmp_path):
    source,drums,metric,norm,packet,q=fixture(tmp_path,flat=True)
    result=C.probe(source,drums,metric,norm,packet,tmp_path/'out')
    assert result['winner_selected'] is False
    for event in result['event_measurements'].values():
        for signal in ('source','drums'):
            for band in C.BANDS:
                row=event[signal][band]
                assert row['peak_attack']==0 and row['contrast_to_neighbor_max'] is None
    assert json.loads((tmp_path/'out/GRID-ATTACK-PROBE.json').read_bytes())['all_inputs_unchanged'] is True


def test_input_mutation_after_measurement_refuses_accepted_probe_result(tmp_path,monkeypatch):
    source,drums,metric,norm,packet,q=fixture(tmp_path);actual=C.measure_event;called=[]
    def changed(*a,**k):
        result=actual(*a,**k)
        if not called:called.append(True);metric.write_text('{}')
        return result
    monkeypatch.setattr(C,'measure_event',changed)
    with pytest.raises(ValueError):C.probe(source,drums,metric,norm,packet,tmp_path/'out')
    assert called and not (tmp_path/'out/GRID-ATTACK-PROBE.json').exists()


def test_syncopated_bar_profiles_remain_repeatable_without_every_quarter_attack(tmp_path):
    source,drums,metric,norm,packet,q=fixture(tmp_path,syncopated=True)
    result=C.probe(source,drums,metric,norm,packet,tmp_path/'out')
    h=result['hypotheses'][0];profile=h['bar_attack_profiles']['drums']['high']['observed_clock']
    assert len(profile['mean_attack_16bins'])==4 and all(len(row)==16 for row in profile['mean_attack_16bins'])
    assert all(value>.95 for value in profile['first_bar_vs_later_cosine'])
    peaks=[result['event_measurements'][str(frame)]['drums']['high']['peak_attack'] for frame in h['beat_frames']]
    assert sum(value<max(peaks)*.01 for value in peaks)>=4
    assert result['measurement']['attack_on_every_quarter_required'] is False
    assert result['winner_selected'] is result['renderer_activation'] is False
