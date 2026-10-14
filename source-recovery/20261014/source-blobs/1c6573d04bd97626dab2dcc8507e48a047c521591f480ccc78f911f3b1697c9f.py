"""One retained-upload controller-worker rehearsal; no fixture regeneration.

The two complete historical nearby-pair WAV files are replayed byte for byte.
Original positive oracle/helper bodies and every waveform assertion are held
unchanged. This does not establish regenerated-fixture, natural-music, other
negative/cancellation-case or production acceptance. Root alone dispatches it.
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
    """Replay pinned complete historical uploads, never regenerate or recode.

    Only the retained nearby-pair rehearsal is admitted. Source and destination
    full bytes, original file identities and direct ancestry are independently
    retained; changed containers are not accepted through a PCM-only digest.
    Failure leaves owned partial copies for root inspection, without replay.
    """
    import os
    import stat
    if tuple(bpms)!=(90,92):
        raise ValueError('This retained-upload rehearsal admits only the original nearby pair.')
    if ROOT!=Path('/workspaces/djai-engine'):
        raise ValueError('Retained historical upload paths require the original cloud workspace.')
    source_root=ROOT/'.runtime/temp/pytest-of-vscode/pytest-291/test_actual_two_originals_shar0/sources'
    pins=(('original-0.wav','e9affeccf49d7819c10400118ab051154ce1794a40e519aeeee981ba6bc0dcac'),
          ('original-1.wav','fddd7963bdf297d1e93865f2babd2ea605287c3e4ddceba36694656ff36aaccb'))
    expected_bytes=16934488
    fields=('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
    descriptor_fields=fields[:-1]
    def directories(path):
        rows=[]
        for parent in (path,*path.parents):
            item=parent.lstat()
            if (not stat.S_ISDIR(item.st_mode) or stat.S_ISLNK(item.st_mode)
                    or parent.resolve(strict=True)!=parent):
                raise ValueError('Retained upload ancestry must be direct directories.')
            rows.append((str(parent),item.st_dev,item.st_ino,item.st_mode))
        return tuple(rows)
    def stamp(path):
        item=path.lstat()
        if (not stat.S_ISREG(item.st_mode) or item.st_nlink!=1 or stat.S_ISLNK(item.st_mode)
                or path.resolve(strict=True)!=path):
            raise ValueError('Retained upload must be an original single-link regular file.')
        return tuple(getattr(item,k) for k in fields),directories(path.parent)
    def read_original(path,identity,digest):
        if stamp(path)!=identity or identity[0][4]!=expected_bytes:
            raise ValueError('Retained upload changed before original read.')
        with path.open('rb') as stream:
            before=os.fstat(stream.fileno())
            if tuple(getattr(before,k) for k in descriptor_fields)!=identity[0][:-1]:
                raise ValueError('Retained upload descriptor differs from original path.')
            body=stream.read(expected_bytes+1)
            after=os.fstat(stream.fileno())
            if tuple(getattr(after,k) for k in descriptor_fields)!=identity[0][:-1]:
                raise ValueError('Retained upload changed during original descriptor read.')
        if (stamp(path)!=identity or len(body)!=expected_bytes
                or hashlib.sha256(body).hexdigest()!=digest):
            raise ValueError('Retained upload original full bytes or identity differ.')
        return body
    held=[]
    for name,digest in pins:
        source=source_root/name;identity=stamp(source)
        held.append((source,identity,digest,read_original(source,identity,digest)))
    parent_identity=directories(folder.parent)
    if os.path.lexists(folder):
        raise ValueError('Retained upload output folder already exists; no replay permitted.')
    folder.mkdir(exist_ok=False)
    if directories(folder.parent)!=parent_identity:
        raise ValueError('Retained upload output ancestry changed during creation.')
    folder_identity=directories(folder);copies=[]
    for source,identity,digest,body in held:
        if directories(folder)!=folder_identity or read_original(source,identity,digest)!=body:
            raise ValueError('Original source or owned output ancestry changed before copy.')
        path=folder/source.name
        with path.open('xb') as target:
            created=os.fstat(target.fileno())
            owner=(created.st_dev,created.st_ino,created.st_mode,created.st_nlink)
            if not stat.S_ISREG(created.st_mode) or created.st_nlink!=1 or created.st_size!=0:
                raise ValueError('Exclusive retained upload output descriptor is invalid.')
            if target.write(body)!=expected_bytes:
                raise ValueError('Exclusive retained upload was not written completely.')
            target.flush();os.fsync(target.fileno())
            finished=os.fstat(target.fileno())
            if (finished.st_dev,finished.st_ino,finished.st_mode,finished.st_nlink)!=owner:
                raise ValueError('Exclusive retained upload output owner changed.')
        copied_identity=stamp(path)
        if copied_identity[0][:4]!=owner or copied_identity[1]!=folder_identity:
            raise ValueError('Retained upload output path differs from its created descriptor.')
        if read_original(path,copied_identity,digest)!=body:
            raise ValueError('Retained upload copy differs from complete original bytes.')
        copies.append((path,copied_identity,digest,body))
    for source,identity,digest,body in held+copies:
        if read_original(source,identity,digest)!=body:
            raise ValueError('Retained upload final original-byte proof failed.')
    if directories(folder)!=folder_identity:
        raise ValueError('Retained upload output ancestry changed before handoff.')
    return [row[0] for row in copies]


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


def test_retained_two_originals_shared_tempo_return_and_exact_audio(subject,tmp_path):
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
