"""Finite real private customer/DSP controls; composition labels are TEST facts.

Root alone executes these tests. No fake renderer/native return/learned output
is supplied. This versioned private route does not qualify canonical word,
chorus, public automatic analysis or artistic quality on variable clocks.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from types import ModuleType, SimpleNamespace
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
ORIGINAL = ROOT/'development/generated-intro-audio-tests/test_variable_deck_audio.py'
ORIGINAL_PIN = (17892, '41de9c7f42c2e91107df6343ccd251bf8ab8590254598fe5e044f94d479ac81b')
SUBJECTS = ROOT/'development/generated-intro-tempo-candidate/next_engine'
INTERFACE_PIN = (8727, '5b79d5efb3054d181a3b62e734e2a7e4a2f65d9aced4e02716af62ae32d8d271')
RATE = 44100
original_raw = ORIGINAL.read_bytes()
assert (len(original_raw),hashlib.sha256(original_raw).hexdigest()) == ORIGINAL_PIN
original_name = '_connected_intro_original_waveform_fixture'
assert original_name not in sys.modules
spec = importlib.util.spec_from_file_location(original_name,ORIGINAL)
waveform = importlib.util.module_from_spec(spec)
sys.modules[original_name] = waveform
exec(compile(original_raw,str(ORIGINAL),'exec'),waveform.__dict__)
base = waveform.base
source_authority = waveform.source_authority
primitive_modules = waveform.modules
composed = waveform.composed
backend = waveform.backend
original_fixture_lifetime = waveform.original_fixture_lifetime


@pytest.fixture(scope='module', autouse=True)
def original_and_current_source_epoch(source_authority, original_fixture_lifetime):
    paths = sorted((ROOT/'src/djai').rglob('*.py'))
    before = {p:p.read_bytes() for p in paths}
    own = {p:p.read_bytes() for p in SUBJECTS.glob('*.py')}
    interface = (SUBJECTS/'INTERFACE.json').read_bytes()
    assert (len(interface),hashlib.sha256(interface).hexdigest()) == INTERFACE_PIN
    try:
        yield
    finally:
        assert sorted((ROOT/'src/djai').rglob('*.py')) == paths
        assert all(p.read_bytes()==raw for p,raw in before.items())
        assert all(p.read_bytes()==raw for p,raw in own.items())
        assert ORIGINAL.read_bytes()==original_raw and sys.modules[original_name] is waveform
        del sys.modules[original_name]


@pytest.fixture(scope='module')
def modules(primitive_modules, original_and_current_source_epoch):
    # Genuine primitive fixture owns the one parent package and its lifetime.
    parent = primitive_modules['intro_contract'].__package__
    name = parent+'.next_engine'
    assert name not in sys.modules
    package = ModuleType(name); package.__path__=[str(SUBJECTS)]
    sys.modules[name] = package
    loaded = {}
    for leaf in ('clock_plan','component_deck','render_pair','customer_mix'):
        path = SUBJECTS/(leaf+'.py')
        spec = importlib.util.spec_from_file_location(name+'.'+leaf,path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module; setattr(package,leaf,module)
        exec(compile(path.read_bytes(),str(path),'exec'),module.__dict__)
        loaded[leaf] = module
    assert loaded['customer_mix'].prepare_clock_asset is loaded['component_deck'].prepare_clock_asset
    assert loaded['customer_mix'].render_pair is loaded['render_pair'].render_pair
    try:
        yield loaded
    finally:
        for leaf,module in reversed(list(loaded.items())):
            assert sys.modules[name+'.'+leaf] is module
            del sys.modules[name+'.'+leaf]
        assert sys.modules[name] is package
        del sys.modules[name]


def inherited_context(folder, items):
    """Real from_launch; current test PID is explicit observed fixture supervisor."""
    import psutil
    from djai import audio
    from djai.mix_execution import ExecutionContext
    root = folder/'launch'; root.mkdir()
    worker = root/'worker'; worker.mkdir()
    archive = root/'source-archive'; archive.mkdir()
    inventory = []
    for source in sorted((ROOT/'src/djai').glob('*.py')):
        frozen=archive/source.name; frozen.write_bytes(source.read_bytes())
        inventory.append({'path':str(source.resolve()),'sha256':base.reference(source)['sha256'],
                          'archive_path':str(frozen.resolve())})
    controller=ROOT/'src/djai/mix_controller.py'
    implementation={'source_inventory':inventory,'controller_path':str(controller),
        'controller_sha256':base.reference(controller)['sha256'],'controller_archive':str(archive/controller.name)}
    natives={'python':Path(sys.executable).resolve(),'supervisor_python':Path(sys.executable).resolve(),
             'ffmpeg':Path(audio.executable('ffmpeg')).resolve(),'ffprobe':Path(audio.executable('ffprobe')).resolve()}
    for role,path in natives.items():
        implementation[role+'_path']=str(path);implementation[role+'_sha256']=base.reference(path)['sha256']
    started=time.monotonic()
    launch={'launch_schema_version':'1.0','paths':[item['source']['path'] for item in items],
        'output_root':str(worker),'execution':{'policy_version':'supervised-automatic-mix-v1',
        'started_monotonic':started,'deadline_monotonic':started+600.,'memory_mib':3072,
        'available_floor_mib':256,'worker_root':str(worker),'supervisor_pid':os.getpid(),
        'supervisor_birth':psutil.Process().create_time(),'implementation':implementation,
        'source_identities':[{'path':i['source']['path'],'size':i['source']['bytes'],
                             'sha256':i['source']['sha256']} for i in items]}}
    launch_ref=base.save(root/'launch.json',launch)
    context,parsed=ExecutionContext.from_launch(launch_ref['path'],launch_ref['sha256'])
    assert parsed==launch and context.deadline==started+600.
    return context,worker


class Provider:
    """Only explicit TEST eligibility files; reports remain genuine originals."""
    def __init__(self,items,numerator):
        self.items=items;self.numerator=numerator;self.calls=[]
    def resolve(self,request,reports,folder):
        from djai.contracts import validate_report
        assert len(request['tracks'])==len(reports)==len(self.items)==2
        self.calls.append(base.digest({'request':request,'reports':reports}))
        profiles=[]
        for index,(item,report,track) in enumerate(zip(self.items,reports,request['tracks'])):
            validate_report(report)
            assert report['source']['sha256']==item['source']['sha256']==track['source_sha256']
            copy=deepcopy(item);copy['report']=report
            profile_ref=base.save(folder/f'test-profile-{index}.json',base.profile(copy,self.numerator))
            profiles.append({'source_reference':item['source'],'bar_profile_reference':profile_ref,
                'report_semantic_sha256':base.digest(report),'native_bpm':item['bpm'],
                'beat_unit':'quarter_note','source_beat_frames':item['beat_frames']})
        beats=((8+self.numerator-1)//self.numerator)*self.numerator
        incoming=self.items[1]
        return {'outgoing_profile':profiles[0],'incoming_profile':profiles[1],
            'qualification_policy_reference':base.reference(base.HERE/'qualification-policy.json'),
            'separation_reference':incoming['separation_reference'],
            'clock_policy_reference':base.reference(base.HERE/'clock-policy.json'),
            'dj_policy_reference':base.reference(SUBJECTS.parent/'next-policy/DJ-ADJACENCY-POLICY.json'),
            'return_bar_window':{'source_start_frame':0,'source_end_frame':incoming['beat_frames'][beats],
                'source_beat_frames':incoming['beat_frames'][:beats+1],
                'bar_beat_indices':list(range(0,beats+1,self.numerator))}}


def run_customer(modules,backend,items,folder,*,numerator=4,duration=40,provider=True,progress=None):
    context,worker=inherited_context(folder,items)
    selected=Provider(items,numerator) if provider else None
    native=modules['component_deck'].subprocess.Popen
    calls=[]
    # Observation delegates directly; numerical/native return values stay real.
    def observe(command,*args,**kwargs):
        calls.append(deepcopy(command));return native(command,*args,**kwargs)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(modules['component_deck'].subprocess,'Popen',observe)
        result=modules['customer_mix'].create_generated_intro_mix(
            [i['source']['path'] for i in items],duration_seconds=duration,
            output_root=worker,control_provider=selected,backend_reference=backend,
            execution_context=context,progress=progress)
    return SimpleNamespace(result=result,context=context,worker=worker,provider=selected,
                           audio_calls=[c for c in calls if '-M' in c],items=items)


def complete_result(value,numerator):
    import soundfile as sf
    result=value.result
    assert result['status']=='complete_test_control',result
    assert value.provider and len(value.provider.calls)==1
    assert result['qualification']=='independently_composed_TEST_only'
    assert len(value.audio_calls)==3
    saved=json.loads(Path(result['manifest_path']).read_bytes())
    assert saved==result
    request=json.loads(Path(result['request_reference']['path']).read_bytes())
    assert [t['source_sha256'] for t in request['tracks']]==[i['source']['sha256'] for i in value.items]
    clock=json.loads(Path(result['planning_reference']['path']).read_bytes())
    assert clock['status']=='planned_test_clock' and clock['common_bpm']==91
    assert [e['event_id'] for e in clock['prepared_events']]==['outgoing_original','incoming_generated_intro','incoming_original']
    outgoing,intro,incoming=clock['prepared_events']
    assert outgoing['output_start_frame']==0 and outgoing['source_to_output_keyframes'][0]=={'source_frame':0,'output_frame':0}
    assert outgoing['output_end_frame']==intro['output_end_frame']==incoming['output_start_frame']==clock['transition_end_frame']
    assert intro['output_start_frame']==clock['transition_start_frame']
    assert incoming['original_source_start_frame']==0 and incoming['output_end_frame']==clock['target_frames']
    assert [r['phase'] for r in outgoing['phase_regions']]==['native_prefix','approach','locked']
    assert outgoing['phase_regions'][1]['output_end_frame']==clock['transition_start_frame']
    window=outgoing['clock_inputs']['intro_bar_window']
    assert window['bar_count']==8 and window['beat_count']==8*numerator
    assert len(clock['shared_beat_frames'])==8*numerator+1
    assert clock['return_ramp_beat_count']==(8 if numerator==4 else 9)
    render=result['rendered'];header=sf.info(render['path'])
    assert (header.frames,header.samplerate,header.channels,header.subtype)==(40*RATE,RATE,2,'FLOAT')
    assert base.reference(render['path'])=={k:render[k] for k in ('path','bytes','sha256')}
    assert render['frames']==clock['target_frames']==request['target_frames']==40*RATE
    assert render['controls']['outgoing_low_eq']['isolated_bass_stem'] is False
    assert render['controls']['outgoing_last_locked_frame_gain']==0
    assert render['controls']['incoming_last_locked_frame_bass_gain']==1
    assert value.context.deadline==value.context.started+600.
    return clock,render


def independently_observe_prepared_pcm(clock,render):
    """Known composed frequencies/pulses, measured from genuine prepared PCM."""
    import numpy as np
    import soundfile as sf
    from fractions import Fraction
    outgoing,intro,incoming=clock['prepared_events']
    samples=[]
    for asset in render['assets']:
        pcm,rate=sf.read(asset['path'],dtype='float64',always_2d=True)
        assert rate==RATE and np.isfinite(pcm).all()
        samples.append(pcm)
    regions=[(samples[0],r['output_start_frame'],r['output_end_frame'],0,330.)
             for r in outgoing['phase_regions'] if r['output_end_frame']>r['output_start_frame']]
    regions.append((samples[1],0,len(samples[1]),4,440.))
    returned=clock['return_ramp_beat_count']
    return_end=incoming['source_to_output_keyframes'][returned]['output_frame']-incoming['output_start_frame']
    regions.extend([(samples[2],0,return_end,0,440.),
                    (samples[2],return_end,len(samples[2]),0,440.)])
    for pcm,lo,hi,channel,frequency in regions:
        # Avoid boundary transients; retain the original strict2Hz observation.
        count=min(2*RATE,hi-lo-RATE//2)
        assert count>=RATE//2,(lo,hi)
        first=lo+(hi-lo-count)//2
        segment=pcm[first:first+count,channel]
        frequencies=np.fft.rfftfreq(count,1/RATE)
        power=np.abs(np.fft.rfft(segment*np.hanning(count)))**2
        selected=np.flatnonzero((frequencies>frequency-20)&(frequencies<frequency+20))
        measured=frequencies[selected[int(np.argmax(power[selected]))]]
        assert abs(measured-frequency)<2,(frequency,measured,lo,hi)
    # The incoming component's drum channels contain independently composed
    # pulses only. Predict physical91BPM positions, never read backend knots.
    energy=np.mean(samples[1][:,:2]**2,axis=1)
    for beat in range(1,clock['prepared_events'][0]['clock_inputs']['intro_bar_window']['beat_count']):
        intended=round(Fraction(beat*60*RATE,91))
        lo=max(0,intended-RATE//6);hi=min(len(energy),intended+RATE//6+1)
        observed=lo+int(np.argmax(energy[lo:hi]))
        assert energy[observed]>1e-7
        assert abs(observed-intended)<=2205,(beat,intended,observed)


@pytest.mark.parametrize('numerator',[4,3])
def test_genuine_customer_full_intro_approach_lock_return_and_exact_target(
        modules,backend,composed,tmp_path,numerator):
    value=run_customer(modules,backend,composed['items'][:2],tmp_path,numerator=numerator)
    clock,render=complete_result(value,numerator)
    for command,asset in zip(value.audio_calls,render['assets']):
        assert command==asset['command'] and '-3' in command
        assert command[command.index('-p')+1]=='0'
        assert asset['tail_correction_frames']==0
    assert all(base.reference(i['source']['path'])=={k:i['source'][k] for k in ('path','bytes','sha256')}
               for i in composed['items'][:2])
    independently_observe_prepared_pcm(clock,render)


def test_six_actual_channels_equal_original_incoming_components_without_vocals(
        modules,primitive_modules,composed,tmp_path):
    import numpy as np
    import soundfile as sf
    window,_,_=base.admit(primitive_modules,composed,tmp_path)
    item=composed['items'][1]
    generated=primitive_modules['generated_intro'].prepare_generated_intro(
        window,separation_reference=item['separation_reference'],destination=(tmp_path/'intro.wav').resolve())
    reference={k:generated[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels')}
    reference.update(generated_intro_manifest_reference=base.save(tmp_path/'generated.json',generated),
                     window_sha256=window['window_sha256'])
    packed=modules['component_deck'].pack_intro_components(reference,(tmp_path/'six.wav').resolve())
    header=sf.info(packed['path'])
    first,last=window['source_start_frame'],window['source_end_frame']
    assert (header.frames,header.samplerate,header.channels,header.subtype)==(last-first,RATE,6,'FLOAT')
    assert packed['channel_layout']==['drums_left','drums_right','bass_left','bass_right','other_left','other_right']
    actual,rate=sf.read(packed['path'],dtype='float64',always_2d=True)
    expected=[];vocal=None
    for stem in item['separation']['stems']:
        pcm,stem_rate=sf.read(stem['path'],start=first,stop=last,dtype='float64',always_2d=True)
        assert stem_rate==rate==RATE and pcm.shape==(last-first,2)
        if stem['name']=='vocals':vocal=pcm
        else:expected.append(pcm)
    np.testing.assert_array_equal(actual,np.concatenate(expected,axis=1))
    manifest=json.loads(Path(packed['component_manifest_reference']['path']).read_bytes())
    assert manifest['normalization_applied'] is False and manifest['window']==window
    assert [row['name'] for row in manifest['component_references']]==['drums','bass','other']
    assert vocal is not None and np.max(np.abs(vocal))>.005
    retained=base.canonical(manifest['retained_dependencies'])
    assert all(stem['sha256'].encode() in retained for stem in item['separation']['stems'])
    assert item['source']['sha256'].encode() in retained
    assert base.reference(packed['path'])=={k:packed[k] for k in ('path','bytes','sha256')}


def test_entire_actual_component_mix_matches_independent_bass_and_fullfade_pcm(
        modules,backend,composed,tmp_path):
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter,sosfilt
    value=run_customer(modules,backend,composed['items'][:2],tmp_path)
    clock,render=complete_result(value,4)
    target=clock['target_frames'];start=clock['transition_start_frame'];end=clock['transition_end_frame']
    expected=np.zeros((target,2),dtype=np.float64)
    sos=butter(2,180.,fs=RATE,output='sos')
    for event,asset in zip(clock['prepared_events'],render['assets']):
        samples,rate=sf.read(asset['path'],dtype='float64',always_2d=True)
        assert rate==RATE and np.isfinite(samples).all()
        lo,hi=event['output_start_frame'],event['output_end_frame']
        progress=np.clip((np.arange(lo,hi,dtype=np.float64)-start)/(end-start-1),0,1)
        smooth=progress**2*(3-2*progress)
        if event['role']=='outgoing_original':
            low=sosfilt(sos,samples,axis=0)
            stereo=(samples-low+low*(1-smooth)[:,None])*(1-progress)[:,None]
            assert progress[-1]==smooth[-1]==1 and np.array_equal(stereo[-1],np.zeros(2))
        elif event['role']=='incoming_generated_intro':
            assert samples.shape[1]==6
            stereo=(samples[:,:2]+samples[:,4:6])*progress[:,None]+samples[:,2:4]*smooth[:,None]
            assert progress[0]==smooth[0]==0 and progress[-1]==smooth[-1]==1
        else:
            assert lo==end and samples.shape[1]==2;stereo=samples
        expected[lo:hi]+=stereo
    expected=expected.astype('float32').astype('float64')*render['global_constant_attenuation']
    actual,rate=sf.read(render['path'],dtype='float64',always_2d=True)
    assert actual.shape==expected.shape==(40*RATE,2) and rate==RATE
    # Two genuine FLOAT publication roundings; fixed IEEE precision oracle.
    tolerance=8*np.finfo(np.float32).eps*max(1.,float(np.max(np.abs(expected))))
    assert np.max(np.abs(actual-expected))<=tolerance
    assert render['true_peak_published']['true_peak_status']=='measured'


@pytest.mark.parametrize('pair',[(0,3),(2,3)])
def test_far_native_pair_preserves_all_sources_and_refuses_before_native_work(
        modules,backend,composed,tmp_path,pair):
    items=[composed['items'][i] for i in pair]
    value=run_customer(modules,backend,items,tmp_path)
    assert value.result['status']=='unsupported' and value.result.get('reason')
    assert value.audio_calls==[]
    request=json.loads(Path(value.result['request_reference']['path']).read_bytes())
    assert [t['source_sha256'] for t in request['tracks']]==[i['source']['sha256'] for i in items]
    assert not list(Path(value.result['output_directory']).glob('*.wav'))


@pytest.mark.parametrize('mode',['missing_provider','short_target'])
def test_no_qualification_or_no_complete_intro_capacity_is_durable_unsupported(
        modules,backend,composed,tmp_path,mode):
    value=run_customer(modules,backend,composed['items'][:2],tmp_path,
        provider=mode!='missing_provider',duration=6 if mode=='short_target' else 40)
    assert value.result['status']=='unsupported' and value.result.get('reason')
    assert value.audio_calls==[]
    assert json.loads(Path(value.result['manifest_path']).read_bytes())==value.result


@pytest.mark.parametrize('damage',['excluded_vocal','published_output'])
def test_terminal_retained_leaf_mutation_after_genuine_render_retracts_completion(
        modules,backend,composed,tmp_path,damage):
    reached=[];original=None;completed_callbacks=[]
    def progress(record):
        nonlocal original
        if record['status']=='complete_test_control' and not reached:
            render=record['rendered'];assert base.reference(render['path'])['sha256']==render['sha256']
            assert len(render['assets'])==3 and render['frames']==40*RATE
            completed_callbacks.append(record['manifest_path'])
            manifest=Path(record['manifest_path'])
            if not manifest.exists():
                assert len(completed_callbacks)==1
                return
            assert len(completed_callbacks)==2 and json.loads(manifest.read_bytes())==record
            if damage=='excluded_vocal':
                path=Path(next(s['path'] for s in composed['items'][1]['separation']['stems'] if s['name']=='vocals'))
                original=(path,path.read_bytes())
            else:path=Path(render['path'])
            with path.open('ab') as stream:stream.write(b'late actual terminal mutation')
            reached.append(render['path'])
    try:
        value=run_customer(modules,backend,composed['items'][:2],tmp_path,progress=progress)
        assert len(completed_callbacks)==2 and len(reached)==1 and value.result['status']=='failed'
        assert value.result['accepted_render'] is None and not Path(reached[0]).exists()
        folder=Path(value.result['output_directory'])
        assert not (folder/'result.json').exists()
        assert json.loads((folder/'failed.json').read_bytes())==value.result
    finally:
        if original is not None:original[0].write_bytes(original[1])
