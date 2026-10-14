"""Separate diagnostic on exact surviving prepared assets; no original case promotion."""
from pathlib import Path
from fractions import Fraction
import json
import time
import importlib.util
STARTED=time.monotonic()
HERE=Path(__file__).resolve().parent
_spec=importlib.util.spec_from_file_location("_prepared_waveform_authority",HERE/"authority.py")
a=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(a)


def estimated_transient_position(data,expected,offset=0):
    """Fixed estimator shared by native and transformed owned-waveform controls."""
    import numpy as np
    center=round(expected);lo=max(0,center-882);hi=min(len(data),center+883)
    sample=data[lo:hi,0];assert len(sample)>1500
    spectrum=np.fft.rfft(sample);freq=np.fft.rfftfreq(len(sample),1/44100)
    spectrum[(freq<4500)|(freq>5500)]=0
    band=np.fft.irfft(spectrum,n=len(sample))
    energy=np.convolve(band*band,np.ones(45)/45,mode='same')
    return lo+int(np.argmax(energy))+offset,float(np.max(energy))


def measured_shared_pulses(asset, event, bpm, shared):
    """Independent source composition and actual 5kHz waveform, not report cues."""
    import numpy as np
    import soundfile as sf
    data,rate=sf.read(asset['path'],dtype='float64',always_2d=True)
    assert rate==44100 and data.shape==(asset['frames'],2) and np.isfinite(data).all()
    knots=event['source_to_output_keyframes'];measured=[]
    def project(source):
        for left,right in zip(knots,knots[1:]):
            if left['source_frame']<=source<=right['source_frame']:
                return Fraction(left['output_frame'])+Fraction(source-left['source_frame'])*Fraction(
                    right['output_frame']-left['output_frame'],right['source_frame']-left['source_frame'])
        raise AssertionError('Composed source pulse is outside the actual event.')
    physical=[round((.2+beat*60/bpm)*44100) for beat in range(int(48*bpm/60))]
    for anchor in shared[1:-1]:
        left=min(knots,key=lambda k:abs(k['output_frame']-anchor))
        assert left['output_frame']==anchor
        source=min(physical,key=lambda frame:abs(frame-left['source_frame']))
        expected=float(project(source+110))-event['output_start_frame']
        position,energy=estimated_transient_position(data,expected,event['output_start_frame'])
        assert energy>1e-5
        assert abs(position-event['output_start_frame']-expected)<=882
        measured.append(position)
    assert len(measured)==3
    return measured


def measured_rate_transition(asset,event,bpm,phase,*,tolerance_frames):
    """Measure original composed transient positions throughout a dense ramp.

    Finite position and interval-speed evidence does not prove a continuously
    differentiable instantaneous output tempo or natural detector accuracy.
    """
    import numpy as np
    import soundfile as sf
    data,rate=sf.read(asset['path'],dtype='float64',always_2d=True)
    assert rate==44100 and data.shape==(asset['frames'],2) and np.isfinite(data).all()
    knots=event['source_to_output_keyframes']
    def project(source):
        for left,right in zip(knots,knots[1:]):
            if left['source_frame']<=source<=right['source_frame']:
                return Fraction(left['output_frame'])+Fraction(source-left['source_frame'])*Fraction(
                    right['output_frame']-left['output_frame'],right['source_frame']-left['source_frame'])
        raise AssertionError('Composed ramp transient is outside admitted source clock.')
    rows=[]
    for beat in range(int(48*bpm/60)):
        source=round((.2+beat*60/bpm)*44100)+110
        if not phase['source_start_frame']+882<source<phase['source_end_frame']-882:continue
        expected=project(source);relative=round(expected)-event['output_start_frame']
        measured,energy=estimated_transient_position(data,relative,event['output_start_frame'])
        assert energy>1e-5
        constant=Fraction(phase['output_start_frame'])+Fraction(source-phase['source_start_frame'])*Fraction(
            phase['output_end_frame']-phase['output_start_frame'],phase['source_end_frame']-phase['source_start_frame'])
        gap=abs(expected-constant)
        rows.append({'source_frame':source,'planned_output_numerator':expected.numerator,
            'planned_output_denominator':expected.denominator,'measured_output_frame':measured,
            'constant_average_output_numerator':constant.numerator,'constant_average_output_denominator':constant.denominator,
            'counterfactual_separation_numerator':gap.numerator,'counterfactual_separation_denominator':gap.denominator})
        assert abs(Fraction(measured)-expected)<=tolerance_frames
    assert len(rows)>=3,'Multiple interior original transients are required for ramp evidence.'
    intervals=[]
    for left,right in zip(rows,rows[1:]):
        source=right['source_frame']-left['source_frame']
        planned=Fraction(right['planned_output_numerator'],right['planned_output_denominator'])-Fraction(
            left['planned_output_numerator'],left['planned_output_denominator'])
        measured=right['measured_output_frame']-left['measured_output_frame']
        assert source>0 and planned>0 and measured>0
        assert abs(Fraction(measured)-planned)<=2*tolerance_frames
        intervals.append({'source_frames':source,'measured_output_frames':measured,
            'planned_speed_numerator':(Fraction(source)/planned).numerator,
            'planned_speed_denominator':(Fraction(source)/planned).denominator,
            'measured_speed_numerator':Fraction(source,measured).numerator,
            'measured_speed_denominator':Fraction(source,measured).denominator})
    assert len({Fraction(r['planned_speed_numerator'],r['planned_speed_denominator']) for r in intervals})>1
    discriminating=any(Fraction(row['counterfactual_separation_numerator'],row['counterfactual_separation_denominator'])
        >2*tolerance_frames for row in rows)
    return {'phase':phase['phase'],'position_tolerance_frames':tolerance_frames,
        'positions':rows,'interval_speeds':intervals,'instantaneous_continuity':'unknown',
        'constant_average_counterfactual':'same source/output endpoints; no fitted shift or rate',
        'oracle_admission':'discriminating' if discriminating else 'inconclusive',
        'required_strict_separation_frames':2*tolerance_frames}


def test_original_prepared_assets_shared_phase_ramps_and_pitch(tmp_path):
    import numpy as np
    import soundfile as sf
    import traceback
    expected, expected_copy = a.read(a.reference(HERE/'EXPECTED.json'))
    envelope, envelope_copy = a.read(a.reference(HERE/'WORKER-TRANSPORT.json'))
    copies = [expected_copy, envelope_copy]
    assert len(expected) == 7
    core = envelope['core_result']
    assert envelope['status'] == core['status'] == 'complete_estimated_pulse_clock'
    assert core['production_activation'] is False
    assert core['qualification'] == 'estimated_pulse_technical_execution_only'
    assert core['generated_intro'] is False and core['music_quality'] == 'unknown'
    rows = expected[2:]
    assert len(rows) == 5
    assert a.encoded(core['asset_references']) == a.encoded(rows[:2])
    assert a.encoded(core['planning_reference']) == a.encoded(rows[2])
    def hold_originals():
        if time.monotonic() >= STARTED+510:
            raise TimeoutError('Original continuation allowance expired.')
        a.verify(rows+copies)
    hold_originals()
    assets = [a.read(row)[0] for row in rows[:2]]
    clock = a.read(rows[2])[0]
    assert len(clock['prepared_events']) == 2
    assert all(event['asset_kind'] == 'original' for event in clock['prepared_events'])
    assert clock['observations']['meter_status'] == clock['observations']['phrase_status'] == 'unknown'
    for index, asset in enumerate(assets):
        assert a.encoded(asset['original_publication_owner']) == a.encoded(rows[index+3])
        assert asset['path'] == rows[index+3]['path'] and asset['sha256'] == rows[index+3]['sha256']
        assert asset['tail_correction_frames'] == 0 and asset['raw_output_frames'] == asset['frames']
        assert a.encoded(asset['event']) == a.encoded(clock['prepared_events'][index])
    records = []
    def measure(label, call):
        hold_originals()
        try:
            observed = call()
            records.append({'check':label,'status':'passed','observation':observed})
            return observed
        except AssertionError as error:
            records.append({'check':label,'status':'failed_assertion','error':str(error),
                            'traceback':traceback.format_exc()})
            return None
        finally:
            hold_originals()
    shared = []
    for index, (asset,event,bpm) in enumerate(zip(assets,clock['prepared_events'],(90,92))):
        shared.append(measure('shared_pulses_'+str(index),
            lambda asset=asset,event=event,bpm=bpm: measured_shared_pulses(asset,event,bpm,clock['shared_pulse_frames'])))
    if all(value is not None for value in shared):
        def shared_alignment():
            assert all(abs(left-right)<=882 for left,right in zip(*shared))
            return {'positions':shared,'tolerance_frames':882}
        measure('shared_alignment',shared_alignment)
    else:
        records.append({'check':'shared_alignment','status':'unreached_dependency'})
    for index,bpm,name in ((0,90,'approach'),(1,92,'return')):
        phase = next(row for row in clock['prepared_events'][index]['phase_regions'] if row['phase']==name)
        observed = measure(name+'_ramp',lambda index=index,bpm=bpm,phase=phase:
            measured_rate_transition(assets[index],clock['prepared_events'][index],bpm,phase,tolerance_frames=88))
        if observed is not None:
            def discriminating(observed=observed):
                assert observed['oracle_admission']=='discriminating', ('Inconclusive ramp oracle: sampled endpoint-anchored constant-average positions must separate by >176frames; '+str(observed))
                return {'oracle_admission':observed['oracle_admission'],'strict_separation_frames':176}
            measure(name+'_counterfactual',discriminating)
        else:
            records.append({'check':name+'_counterfactual','status':'unreached_dependency'})
    for index,(asset,event,carrier) in enumerate(zip(assets,clock['prepared_events'],(440,660))):
        def pitch(asset=asset,event=event,carrier=carrier):
            original_data,original_rate=sf.read(asset['path'],dtype='float64',always_2d=True)
            center=clock['shared_pulse_frames'][2]-event['output_start_frame']
            sample=original_data[center-22050:center+22050,0]
            assert original_rate==44100 and len(sample)==44100
            spectrum=np.abs(np.fft.rfft(sample*np.hanning(len(sample))))
            freq=np.fft.rfftfreq(len(sample),1/44100);selected=(freq>carrier-30)&(freq<carrier+30)
            observed=float(freq[selected][np.argmax(spectrum[selected])])
            assert abs(observed-carrier)<2
            return {'carrier_hz':carrier,'observed_peak_hz':observed,'strict_tolerance_hz':2}
        measure('prepared_pitch_'+str(index),pitch)
    def tail_geometry():
        incoming=clock['prepared_events'][1];tail=incoming['phase_regions'][-1]
        assert tail['phase']=='native_tail'
        assert tail['source_end_frame']-tail['source_start_frame']==tail['output_end_frame']-tail['output_start_frame']
        return {'phase':'native_tail','source_frames':tail['source_end_frame']-tail['source_start_frame'],
                'output_frames':tail['output_end_frame']-tail['output_start_frame']}
    measure('native_tail_geometry_only',tail_geometry)
    hold_originals()
    result={'schema':'retained-prepared-waveform-continuation-v1',
            'status':'all_selected_waveform_assertions_passed' if all(row['status']=='passed' for row in records) else 'failed_or_unreached_waveform_assertions',
            'records':records,'original_surviving_references':rows,
            'historical_worker_envelope_copy':envelope_copy,
            'original_controller_result':'failed','original_positive_test':'failed_at_status_before_waveform_assertions',
            'original_final_mix':'missing_after_owned_controller_failure_cleanup',
            'final_master_waveform_checks':'unreached_not_recreated',
            'model_calls':0,'renders':0,'production_activation':False,
            'scope':'Unchanged fixed waveform helpers on original surviving prepared assets only; no controller completion, natural accuracy or master output acceptance.'}
    receipt=None
    try:
        receipt=a.publish(tmp_path/'WAVEFORM-CONTINUATION.json',result)
        hold_originals();a.prove(receipt)
        print(json.dumps({'status':result['status'],'checks':len(records),'publication':receipt}),flush=True)
        hold_originals();a.prove(receipt)
        if time.monotonic() >= STARTED+510:
            raise TimeoutError('Original continuation allowance expired through publication.')
        for row in rows+copies+[receipt]:
            assert a.encoded(a.physical(Path(row['path']))) == a.encoded(row['physical'])
    except BaseException:
        if receipt is not None:a.remove_owned(receipt)
        raise
    assert result['status']=='all_selected_waveform_assertions_passed', records
