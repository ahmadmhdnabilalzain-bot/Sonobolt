"""Separate real controller-worker controls; no substituted reports or providers.

Owned pulse/tone originals exercise genuine automatic discovery and audio paths.
Each selected job has its own unchanged600s allowance; root dispatches partitions.
No natural-musical accuracy or trained-model eligibility is established here.
"""
from pathlib import Path
from types import ModuleType
import hashlib
from fractions import Fraction
import importlib
import json
import sys
import time
import pytest

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())


@pytest.fixture
def subject():
    name='_original_source_local_tempo_public_controls'
    assert not any(k==name or k.startswith(name+'.') for k in sys.modules)
    package=ModuleType(name);package.__path__=[str(HERE)];sys.modules[name]=package
    try:
        module=importlib.import_module(name+'.controller')
        yield module
        module.a.verify(module.SOURCE_PROOFS)
    finally:
        for key in list(sys.modules):
            if key==name or key.startswith(name+'.'):sys.modules.pop(key,None)


def owned_sources(folder,bpms):
    import numpy as np
    import soundfile as sf
    folder.mkdir();paths=[]
    for i,bpm in enumerate(bpms):
        frames=48*44100;t=np.arange(frames)/44100
        mono=.08*np.sin(2*np.pi*(440 if i==0 else 660)*t)
        # Original independently composed pulses, never inserted into reports.
        for beat in range(int(48*bpm/60)):
            center=round((.2+beat*60/bpm)*44100)
            if center+220>=frames:break
            local=np.arange(220)/44100
            mono[center:center+220]+=.6*np.sin(2*np.pi*5000*local)*np.hanning(220)
        path=folder/f'original-{i}.wav';sf.write(path,np.column_stack((mono,mono*.97)),44100,subtype='FLOAT')
        paths.append(path)
    return paths


def completed(controller):
    controller.start();controller.join(610)
    if controller._thread.is_alive():
        controller.cancel();controller.join(10)
        pytest.fail('Original controller did not terminate within its unchanged600s policy.')
    return controller.public_result()


def check_processes(controller,result):
    assert result['controller_state']['cleanup_complete'] is True
    assert controller._process.pid!=__import__('os').getpid()
    assert not controller._live_owned()
    if 'worker_envelope' in result:
        execution=result['worker_envelope']['execution']
        assert execution['worker_pid']==controller._process.pid
        assert execution['worker_birth']==controller._root_birth
        assert execution['supervisor_pid']==__import__('os').getpid()
        assert execution['deadline_monotonic']-execution['started_monotonic']==600
        assert execution['production_source_count']==114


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


def native_original_oracle(paths):
    """Finite original-marker calibration; transformed estimator bias unknown."""
    import numpy as np
    import soundfile as sf
    observations=[]
    for path,bpm in zip(paths,(90,92)):
        data,rate=sf.read(path,dtype='float64',always_2d=True)
        assert rate==44100 and data.shape==(48*44100,2) and np.isfinite(data).all()
        rows=[]
        for beat in (6,12,18):
            expected=round((.2+beat*60/bpm)*44100)+110
            position,energy=estimated_transient_position(data,expected)
            rows.append({'composed_center_frame':expected,'estimated_center_frame':position,
                'residual_frames':position-expected,'peak_band_energy':energy})
        observations.append({'source_path':str(path),'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'positions':rows,'tolerance_frames':88,'transformed_bias_proof':False})
    return observations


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


def test_actual_two_originals_shared_tempo_return_and_exact_audio(subject,tmp_path):
    import numpy as np
    import soundfile as sf
    paths=owned_sources(tmp_path/'sources',(90,92))
    original=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    native=native_original_oracle(paths)
    subject.a.publish(tmp_path/'native-original-transient-oracle.json',{
        'schema':'controlled-native-original-transient-oracle-v1','observations':native,
        'scope':'Same fixed estimator on six original composed markers only; no transformed-bias or universal accuracy proof.'})
    assert all(abs(row['residual_frames'])<=88 and row['peak_band_energy']>1e-5
        for observation in native for row in observation['positions'])
    controller=subject.LocalTempoController(paths,duration_seconds=30.,output_root=tmp_path/'outputs')
    result=completed(controller);check_processes(controller,result)
    assert result['status']=='complete_estimated_pulse_clock'
    core=result['worker_envelope']['core_result'];clock,_=subject.a.read(core['planning_reference'])
    assert clock['track_ids']==[t['track_id'] for t in subject.a.read(core['request_reference'])[0]['tracks']]
    assert len(clock['prepared_events'])==2 and all(e['asset_kind']=='original' for e in clock['prepared_events'])
    assert clock['observations']['meter_status']==clock['observations']['phrase_status']=='unknown'
    assert core['generated_intro'] is False and core['music_quality']=='unknown'
    assets=[subject.a.read(r)[0] for r in core['asset_references']]
    assert all(a['tail_correction_frames']==0 and a['raw_output_frames']==a['frames'] for a in assets)
    assert all(t['preparation']['tail_padding_samples']==t['preparation']['tail_trim_samples']==0
        and t['preparation']['decode_recovery']['native_zero_padding_samples']==0 for t in core['rendered']['tracks'])
    physical=[measured_shared_pulses(asset,event,bpm,clock['shared_pulse_frames'])
        for asset,event,bpm in zip(assets,clock['prepared_events'],(90,92))]
    assert all(abs(a-b)<=882 for a,b in zip(*physical))
    ramps=[measured_rate_transition(assets[0],clock['prepared_events'][0],90,
        next(r for r in clock['prepared_events'][0]['phase_regions'] if r['phase']=='approach'),tolerance_frames=88),
        measured_rate_transition(assets[1],clock['prepared_events'][1],92,
        next(r for r in clock['prepared_events'][1]['phase_regions'] if r['phase']=='return'),tolerance_frames=88)]
    subject.a.publish(controller.folder/'controlled-waveform-observations.json',{
        'schema':'controlled-original-local-tempo-waveform-observations-v1','shared_positions':physical,
        'ramps':ramps,'scope':'Owned composed-transient control only; no natural tempo or smooth instantaneous rate claim.'})
    assert all(ramp['oracle_admission']=='discriminating' for ramp in ramps), (
        'Inconclusive ramp oracle: sampled endpoint-anchored constant-average positions must separate by >176frames; '+str(ramps))
    for asset,event,carrier in zip(assets,clock['prepared_events'],(440,660)):
        original_data,original_rate=sf.read(asset['path'],dtype='float64',always_2d=True)
        center=clock['shared_pulse_frames'][2]-event['output_start_frame']
        sample=original_data[center-22050:center+22050,0]
        assert original_rate==44100 and len(sample)==44100
        spectrum=np.abs(np.fft.rfft(sample*np.hanning(len(sample))))
        freq=np.fft.rfftfreq(len(sample),1/44100);selected=(freq>carrier-30)&(freq<carrier+30)
        assert abs(freq[selected][np.argmax(spectrum[selected])]-carrier)<2
    incoming=clock['prepared_events'][1];tail=incoming['phase_regions'][-1]
    assert tail['phase']=='native_tail'
    assert tail['source_end_frame']-tail['source_start_frame']==tail['output_end_frame']-tail['output_start_frame']
    data,rate=sf.read(core['rendered']['path'],dtype='float64',always_2d=True)
    assert rate==44100 and data.shape==(1323000,2) and np.isfinite(data).all() and np.max(np.abs(data))>0
    assert core['rendered']['gain_application_count']==1
    start=max(tail['output_start_frame']+4410,tail['output_end_frame']-2*44100)
    sample=data[start:start+44100,0];assert len(sample)==44100
    spectrum=np.abs(np.fft.rfft(sample*np.hanning(len(sample))))
    frequencies=np.fft.rfftfreq(len(sample),1/44100)
    selected=(frequencies>630)&(frequencies<690)
    assert abs(frequencies[selected][np.argmax(spectrum[selected])]-660)<2
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]==original


def test_actual_distant_pair_refuses_before_preparation(subject,tmp_path):
    import numpy as np
    paths=owned_sources(tmp_path/'sources',(70,130))
    controller=subject.LocalTempoController(paths,duration_seconds=30.,output_root=tmp_path/'outputs')
    result=completed(controller);check_processes(controller,result)
    core=result['worker_envelope']['core_result']
    reports=[subject.a.read(row)[0] for row in core['map_references']]
    bpms=[report['analysis']['rhythm']['bpm'] for report in reports]
    assert all(type(value) in (int,float) and np.isfinite(value) and value>0 for value in bpms)
    common=sum(bpms)/2
    assert any(abs(common/bpm-1)>.05 for bpm in bpms), (
        'Automatic estimated-BPM octave/unit ambiguity prevents this genuine distant-source control: '+str(bpms))
    assert result['status']=='unsupported'
    assert 'rendered' not in core and not list(controller.worker_root.rglob('prepared-*.wav'))
    clock,_=subject.a.read(core['planning_reference'])
    assert clock['status']=='unsupported' and 'five percent' in clock['reason']


def test_actual_cancelled_worker_is_cleaned(subject,tmp_path):
    paths=owned_sources(tmp_path/'sources',(90,92))
    controller=subject.LocalTempoController(paths,duration_seconds=30.,output_root=tmp_path/'outputs')
    controller.start();end=time.monotonic()+15
    while controller._process is None and controller._thread.is_alive() and time.monotonic()<end:time.sleep(.02)
    assert controller._process is not None
    controller.cancel();controller.join(10)
    assert not controller._thread.is_alive()
    result=controller.public_result();check_processes(controller,result)
    assert result['status']=='cancelled' and result['accepted_render'] is None


def test_actual_late_report_change_retracts_owned_output(subject,tmp_path,monkeypatch):
    paths=owned_sources(tmp_path/'sources',(90,92));reached=[]
    original=subject.LocalTempoController._publish_verified_complete
    def change(self):
        original(self)
        core=self._transport['core_result'];assert Path(core['rendered']['path']).is_file()
        reached.append(core['rendered']['path'])
        path=Path(core['map_references'][0]['path']);path.write_bytes(path.read_bytes()+b' ')
    monkeypatch.setattr(subject.LocalTempoController,'_publish_verified_complete',change)
    controller=subject.LocalTempoController(paths,duration_seconds=30.,output_root=tmp_path/'outputs')
    result=completed(controller);check_processes(controller,result)
    assert len(reached)==1 and result['status']=='failed' and result['accepted_render'] is None
    assert not Path(reached[0]).exists()


def test_actual_foreign_output_replacement_survives_retraction(subject,tmp_path,monkeypatch):
    import os
    paths=owned_sources(tmp_path/'sources',(90,92));reached=[]
    original=subject.LocalTempoController._publish_verified_complete
    def replace(self):
        original(self)
        path=Path(self._transport['core_result']['rendered']['path'])
        foreign=path.with_name('foreign.bin');foreign.write_bytes(b'owned-by-independent-test')
        os.replace(foreign,path);reached.append(path)
    monkeypatch.setattr(subject.LocalTempoController,'_publish_verified_complete',replace)
    controller=subject.LocalTempoController(paths,duration_seconds=30.,output_root=tmp_path/'outputs')
    result=completed(controller);check_processes(controller,result)
    assert len(reached)==1 and result['status']=='failed' and result['accepted_render'] is None
    assert reached[0].read_bytes()==b'owned-by-independent-test'
