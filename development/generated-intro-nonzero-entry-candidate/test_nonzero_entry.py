"""Finite planned-clock controls with genuine source/basic-report authorities.

Only a future guarded cloud pytest creates/reads the owned WAVs. Composition
facts stay TEST-only. These cases do not claim executed DSP or public P22.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

import pytest

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
RATE = 44100
POLICIES = ROOT/'development/generated-intro-audio-tests'
DJ = ROOT/'development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json'


def buffer(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(buffer(value)).hexdigest()


def ref(path, **extra):
    path = Path(path).resolve(); raw = path.read_bytes()
    return {'path':str(path), 'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest(), **extra}


def save(path, value):
    with path.open('xb') as handle:
        handle.write(buffer(value))
    return ref(path)


@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    origin = json.loads((HERE/'SOURCE-ORIGIN.json').read_bytes())
    extension = json.loads((HERE/'CONSUMER-ORIGIN.json').read_bytes())
    for row in origin['files']+extension['files']:
        assert ref(ROOT/row['path']) == {'path':str((ROOT/row['path']).resolve()),
            'bytes':row['bytes'],'sha256':row['sha256']}
    sources = sorted((ROOT/'src/djai').rglob('*.py'))
    before = {p:p.read_bytes() for p in sources}
    own = {p:p.read_bytes() for p in HERE.rglob('*') if p.is_file() and p.suffix in ('.py','.json','.txt')}
    try:
        yield
    finally:
        assert sorted((ROOT/'src/djai').rglob('*.py')) == sources
        assert all(p.read_bytes() == raw for p,raw in before.items())
        assert all(p.read_bytes() == raw for p,raw in own.items())


@pytest.fixture(scope='module')
def modules(source_epoch):
    packages=[]; result={}
    for role in ('candidate','baseline'):
        name='_nonzero_entry_'+role
        assert name not in sys.modules
        shell=ModuleType(name); shell.__path__=[str(HERE)]; sys.modules[name]=shell; packages.append(name)
        child=ModuleType(name+'.next_engine'); child.__path__=[str(HERE/'next_engine')]
        sys.modules[child.__name__]=child; packages.append(child.__name__)
        loaded={}
        leaves = ('intro_contract','tempo_clock','next_engine.clock_plan')
        if role=='candidate':
            leaves += ('generated_intro','next_engine.component_deck','next_engine.render_pair')
        for leaf in leaves:
            plain=leaf.rsplit('.',1)[-1]
            path=(HERE/'originals'/(plain+'.py.txt') if role=='baseline'
                  else HERE/(leaf.replace('.','/')+'.py'))
            module=ModuleType(name+'.'+leaf); module.__file__=str(path)
            module.__package__=module.__name__.rpartition('.')[0]
            sys.modules[module.__name__]=module; packages.append(module.__name__)
            exec(compile(path.read_bytes(),str(path),'exec'), module.__dict__)
            loaded[plain]=module
        result[role]=loaded
    try:
        yield result
    finally:
        for name in reversed(packages):
            del sys.modules[name]


def make_source(folder, role, bpm, offset, *, silent_bar=False):
    import numpy as np
    import soundfile as sf
    from djai.engine import analyze
    from djai.contracts import validate_report
    beats=[offset+round(Fraction(i*60*RATE,bpm)) for i in range(65)]
    frames=beats[-1]; times=np.arange(frames,dtype=np.float64)/RATE
    signals={}
    for stem,frequency,amplitude in [('bass',110,.02),('other',330 if role=='out' else 440,.04),('vocals',660,.03)]:
        wave=amplitude*np.sin(2*np.pi*frequency*times)
        signals[stem]=np.stack((wave,.8*wave),axis=1).astype(np.float32)
    signals['drums']=np.zeros((frames,2),dtype=np.float32)
    for frame in beats[:-1]:
        positions=np.arange(-441,442)
        pulse=.01*np.hanning(len(positions))*np.cos(2*np.pi*5000*positions/RATE)
        lo,hi=max(0,frame-441),min(frames,frame+442)
        signals['drums'][lo:hi]+=pulse[lo-(frame-441):hi-(frame-441),None]
    if silent_bar:
        for signal in signals.values():
            signal[beats[8]:beats[12]]=0  # exact known4/4 entry bar, no threshold
    pcm=sum((s.astype(np.float64) for s in signals.values()),np.zeros((frames,2))).astype(np.float32)
    path=folder/(role+'.wav'); sf.write(path,pcm,RATE,subtype='FLOAT')
    source=ref(path,frames=frames,sample_rate_hz=RATE,channels=2)
    report=analyze(path,rhythm_method='baseline',use_cache=False,sound_tags=False,
        pitch=False,voice_activity=False,cache_root=folder/('cache-'+role))
    validate_report(report)
    assert report['source']['sha256']==source['sha256']
    stems=[]
    for stem,signal in signals.items():
        asset=folder/(role+'-'+stem+'.wav'); sf.write(asset,signal,RATE,subtype='FLOAT')
        stems.append({'name':stem,**ref(asset),'frames':frames,'sample_rate_hz':RATE,'channels':2,
            'time_origin_seconds':0,'normalization_applied':False})
    separation={'status':'complete','source':source['path'],'source_sha256':source['sha256'],
        'canonical_path':source['path'],'canonical_sha256':source['sha256'],
        'canonical_frames':frames,'duration_seconds':frames/RATE,'stems':stems,
        'producer':{'kind':'owned_aligned_test_stems','policy_id':'owned-generated-intro-control-v1'}}
    return {'source':source,'report':report,'bpm':bpm,'beats':beats,
        'separation_reference':save(folder/(role+'-separation.json'),separation)}


@pytest.fixture(scope='module')
def sources(tmp_path_factory, source_epoch):
    folder=tmp_path_factory.mktemp('nonzero-owned-sources'); rows={}
    for case,offsets in [('zero',(0,0)),('offset',(8300,13500)),('silent',(8300,13500))]:
        target=folder/case;target.mkdir()
        rows[case]=[make_source(target,'out',90,offsets[0]),
                    make_source(target,'in',92,offsets[1],silent_bar=case=='silent')]
    original=buffer(rows)
    try:
        yield rows
    finally:
        assert buffer(rows)==original
        for items in rows.values():
            for item in items:
                assert ref(item['source']['path'])=={k:item['source'][k] for k in ('path','bytes','sha256')}


def setup(modules, items, folder, meter=4, *, entry_bar=2, unknown=False):
    from djai.mix_request import prepare_mix_request
    profiles=[]
    for index,item in enumerate(items):
        value={'schema':'owned-bar-phrase-control-v1','purpose':'control_fixture_only',
            'policy_id':'owned-generated-intro-control-v1','source_sha256':item['source']['sha256'],
            'report_semantic_sha256':digest(item['report']),'sample_rate_hz':RATE,
            'source_frames':item['source']['frames'],'beat_unit':'quarter_note','native_bpm':item['bpm'],
            'meter':{'numerator':meter,'denominator':4},'source_beat_frames':item['beats'],
            'bar_beat_indices':list(range(0,len(item['beats']),meter)),
            'phrase_bar_spans':[{'start_bar_index':0,'bar_count':8},{'start_bar_index':2,'bar_count':8}],
            'intro_status':'starts_with_known_vocal',
            'coverage':[{'start_frame':0,'end_frame':item['source']['frames'],'status':'independently_composed'}]}
        if unknown and index==1:
            # Copy0..8bars known but selected later entry phrase extends outside it.
            value['coverage']=[{'start_frame':0,'end_frame':item['beats'][8*meter],
                               'status':'independently_composed'}]
        pref=save(folder/f'profile-{index}.json',value)
        profiles.append({'source_reference':item['source'],'bar_profile_reference':pref,
            'report_semantic_sha256':digest(item['report']),'native_bpm':item['bpm'],
            'beat_unit':'quarter_note','source_beat_frames':item['beats']})
    request=prepare_mix_request([i['source']['path'] for i in items],duration_seconds=40)
    contract=modules['candidate']['intro_contract']; clock=modules['candidate']['clock_plan']
    window=contract.resolve_intro_window(request,items[1]['report'],source_reference=profiles[1]['source_reference'],
        bar_profile_reference=profiles[1]['bar_profile_reference'],
        qualification_policy_reference=ref(POLICIES/'qualification-policy.json'))
    assert window['status']=='test_only_eligible'
    entry=clock.resolve_original_entry_window(profiles[1],start_bar_index=entry_bar)
    args=dict(target_frames=request['target_frames'],intro_bar_window=window,original_entry_window=entry,
        clock_policy_reference=ref(POLICIES/'clock-policy.json'),dj_policy_reference=ref(DJ))
    return profiles,args


@pytest.mark.parametrize('meter',[3,4])
def test_nonzero_pickup_and_separate_phrase_entry(modules,sources,tmp_path,meter):
    profiles,args=setup(modules,sources['offset'],tmp_path,meter)
    original=buffer([profiles,args]); clock=modules['candidate']['clock_plan'].build_connected_pair_clock(*profiles,**args)
    assert clock['status']=='planned_test_clock' and clock['schema']=='generated-intro-pair-clock-v3'
    out,copy,incoming=clock['prepared_events']; beats=clock['shared_beat_frames']
    assert clock['common_bpm']==91 and len(beats)==8*meter+1
    assert clock['original_first_observed_beat_frames']=={'outgoing':8300,'incoming':13500}
    assert profiles[0]['source_beat_frames'][0]==8300 and profiles[1]['source_beat_frames'][0]==13500
    assert out['source_to_output_keyframes'][0]=={'source_frame':0,'output_frame':0}
    assert out['pickup_preserved']['source_end_frame']==out['pickup_preserved']['output_end_frame']==8300
    assert out['pickup_preserved']['zero_clock_anchor_is_musical_beat'] is False
    assert incoming['original_source_start_frame']==profiles[1]['source_beat_frames'][2*meter]
    assert incoming['original_source_start_frame']!=args['intro_bar_window']['source_start_frame']
    assert copy['original_source_start_frame']==args['intro_bar_window']['source_start_frame']==13500
    assert copy['source_to_output_keyframes'][0]['source_frame']==0  # derived asset, not original beat0
    assert out['output_end_frame']==copy['output_end_frame']==incoming['output_start_frame']==beats[-1]
    assert incoming['output_end_frame']==40*RATE and clock['all_uploaded_tracks_required'] is True
    assert beats==[beats[0]+round(Fraction(i*60*RATE,91)) for i in range(8*meter+1)]
    lock=out['source_to_output_keyframes'][-(8*meter+1):]
    assert [row['output_frame'] for row in lock]==beats
    assert [row['output_frame'] for row in copy['source_to_output_keyframes']]==beats
    returning=incoming['source_to_output_keyframes']; ramp=clock['return_ramp_beat_count']
    slopes=[Fraction(b['source_frame']-a['source_frame'],b['output_frame']-a['output_frame'])
            for a,b in zip(returning[:ramp],returning[1:ramp+1])]
    assert all(abs(float(s)-(91/92+(1-91/92)*(2*i+1)/(2*ramp)))<.0001 for i,s in enumerate(slopes))
    assert returning[-1]['source_frame']-returning[-2]['source_frame']==returning[-1]['output_frame']-returning[-2]['output_frame']
    assert returning[-1]['source_frame']<=profiles[1]['source_reference']['frames']
    assert modules['candidate']['clock_plan'].event_authority(incoming)
    assert buffer([profiles,args])==original


def test_zero_entry_preserves_existing_geometry(modules,sources,tmp_path):
    profiles,args=setup(modules,sources['zero'],tmp_path,entry_bar=0)
    successor=modules['candidate']['clock_plan'].build_connected_pair_clock(*profiles,**args)
    oldargs={k:v for k,v in args.items() if k!='original_entry_window'}
    entry=args['original_entry_window']
    oldargs['return_bar_window']={k:entry[k] for k in ('source_start_frame','source_end_frame','source_beat_frames','bar_beat_indices')}
    original=modules['baseline']['clock_plan'].build_connected_pair_clock(*profiles,**oldargs)
    assert original['status']==successor['status']=='planned_test_clock'
    for key in ('target_frames','common_bpm','transition_start_frame','transition_end_frame','shared_beat_frames','return_ramp_beat_count'):
        assert successor[key]==original[key]
    for new,old in zip(successor['prepared_events'],original['prepared_events']):
        for key in ('event_id','source_to_output_keyframes','original_source_start_frame','original_source_end_frame','output_start_frame','output_end_frame'):
            assert new[key]==old[key]


@pytest.mark.parametrize('kind',['unknown','silent','unsupported_phrase'])
def test_unusable_entry_is_explicitly_unsupported(modules,sources,tmp_path,kind):
    profiles,args=setup(modules,sources['silent' if kind=='silent' else 'offset'],tmp_path,
                        entry_bar=1 if kind=='unsupported_phrase' else 2,unknown=kind=='unknown')
    assert args['original_entry_window']['status']=='unsupported'
    result=modules['candidate']['clock_plan'].build_connected_pair_clock(*profiles,**args)
    assert result['status']=='unsupported' and result['all_uploaded_tracks_required'] is True
    assert not result.get('prepared_events') and result['reason']


@pytest.mark.parametrize('damage',['frame','source','profile','seal'])
def test_forged_entry_cannot_mint_a_clock(modules,sources,tmp_path,damage):
    profiles,args=setup(modules,sources['offset'],tmp_path)
    entry=args['original_entry_window']
    if damage=='frame':entry['source_start_frame']+=1
    elif damage=='source':entry['source_reference']=deepcopy(profiles[0]['source_reference'])
    elif damage=='profile':entry['bar_profile_reference']=deepcopy(profiles[0]['bar_profile_reference'])
    else:entry['entry_window_sha256']='0'*64
    with pytest.raises(ValueError,match='Incoming entry differs'):
        modules['candidate']['clock_plan'].build_connected_pair_clock(*profiles,**args)


def test_native_capacity_cannot_be_extended_or_intro_shortened(modules,sources,tmp_path):
    profiles,args=setup(modules,sources['offset'],tmp_path)
    for target in (10*RATE,120*RATE):
        changed={**args,'target_frames':target}
        result=modules['candidate']['clock_plan'].build_connected_pair_clock(*profiles,**changed)
        assert result['status']=='unsupported' and not result.get('prepared_events')
        assert args['intro_bar_window']['bar_count']==8


def test_real_clock_consumer_rejects_resealed_nonzero_event(modules,sources,tmp_path):
    profiles,args=setup(modules,sources['offset'],tmp_path)
    clock=modules['candidate']['clock_plan'].build_connected_pair_clock(*profiles,**args)
    subject=modules['candidate']['component_deck']
    assert subject.event_authority is modules['candidate']['clock_plan'].event_authority
    event=deepcopy(clock['prepared_events'][2])
    event['source_to_output_keyframes'][0]['source_frame']+=1
    event['event_sha256']=digest({k:v for k,v in event.items() if k!='event_sha256'})
    destination=(tmp_path/'must-not-exist.wav').resolve()
    # Authority reconstruction runs before backend admission or output creation.
    with pytest.raises(ValueError,match='Prepared occurrence is not'):
        subject.prepare_clock_asset(profiles[1]['source_reference'],destination,event=event,
                                    backend_reference={'execution_budget_seconds':60.0})
    assert not destination.exists()


def test_actual_pcm_consumes_nonzero_entry_and_shared_lock(modules,sources,tmp_path):
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter,sosfilt
    selected=modules['candidate']; profiles,args=setup(modules,sources['offset'],tmp_path)
    clock=selected['clock_plan'].build_connected_pair_clock(*profiles,**args)
    observation=ROOT/'.runtime/cloud-reports/rubberband-cli-observation.json'
    assert ref(observation)['sha256']=='2e85bfc7522c47131bfd3a9eb98b1aac1f2fc8138770ff6b01ffd3d202a85751'
    observed=json.loads(observation.read_bytes())
    assert observed['path']=='/usr/bin/rubberband'
    backend={**ref(observed['path']),'version':'3.1.2',
        'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
        'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c',
        'capability':'rubberband_offline_timemap','execution_budget_seconds':60.}
    assert backend['sha256']=='b3e2bc683416a46bee11133816ee656c1e8aa18397bfc3611bc64776c4f973bf'
    generated=selected['generated_intro'].prepare_generated_intro(args['intro_bar_window'],
        separation_reference=sources['offset'][1]['separation_reference'],destination=(tmp_path/'copied.wav').resolve())
    manifest=save(tmp_path/'copied.json',generated)
    generated_ref={**{k:generated[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels')},
        'generated_intro_manifest_reference':manifest,'window_sha256':args['intro_bar_window']['window_sha256']}
    components=selected['component_deck'].pack_intro_components(generated_ref,(tmp_path/'six.wav').resolve())
    component_pcm,_=sf.read(components['path'],dtype='float32',always_2d=True)
    separation=json.loads(Path(sources['offset'][1]['separation_reference']['path']).read_bytes())
    lo,hi=args['intro_bar_window']['source_start_frame'],args['intro_bar_window']['source_end_frame']
    for index,stem in enumerate(('drums','bass','other')):
        row=next(r for r in separation['stems'] if r['name']==stem)
        original,_=sf.read(row['path'],dtype='float32',always_2d=True,start=lo,stop=hi)
        assert np.array_equal(component_pcm[:,2*index:2*index+2],original)
    refs=[profiles[0]['source_reference'],components,profiles[1]['source_reference']]
    assets=[selected['component_deck'].prepare_clock_asset(reference,(tmp_path/f'prepared-{i}.wav').resolve(),
        event=event,backend_reference=backend) for i,(event,reference) in enumerate(zip(clock['prepared_events'],refs))]
    assert all(asset['frames']==event['output_end_frame']-event['output_start_frame'] and asset['tail_correction_frames']==0
               for asset,event in zip(assets,clock['prepared_events']))
    incoming=clock['prepared_events'][2]; first=incoming['original_source_start_frame']
    prepared_input,_=sf.read(assets[2]['backend_input_reference']['path'],dtype='float64',always_2d=True)
    source_pcm,_=sf.read(refs[2]['path'],dtype='float64',always_2d=True,start=first,stop=incoming['original_source_end_frame'])
    assert np.allclose(prepared_input*assets[2]['common_reversible_scale']['input_divisor'],source_pcm,rtol=0,atol=2e-8)
    assert first==profiles[1]['source_beat_frames'][8] and first!=0
    literal=Path(assets[2]['timemap_reference']['path']).read_text().splitlines()
    relative=[(k['source_frame']-first,k['output_frame']-incoming['output_start_frame']) for k in incoming['source_to_output_keyframes']]
    assert literal==[f'{s} {o}' for s,o in relative[1:]]
    rendered=selected['render_pair'].render_pair(clock,assets,(tmp_path/'final.wav').resolve())
    assert rendered['schema']=='generated-intro-pair-render-v3' and rendered['frames']==40*RATE
    assert rendered['controls']['incoming_original_after_lock']=={
        'source_start_frame':first,'entry_window_sha256':args['original_entry_window']['entry_window_sha256']}
    final,rate=sf.read(rendered['path'],dtype='float64',always_2d=True)
    pcm=[sf.read(a['path'],dtype='float64',always_2d=True)[0] for a in assets]
    assert rate==RATE and len(final)==40*RATE and np.isfinite(final).all()
    end=clock['transition_end_frame']; gain=rendered['global_constant_attenuation']
    assert np.allclose(final[end:],pcm[2]*gain,rtol=0,atol=2e-8)
    # Independent composed transient centres: same91BPM phase on BOTH real decks.
    outgoing_energy=np.mean(sosfilt(butter(4,2000,fs=RATE,btype='highpass',output='sos'),pcm[0],axis=0)**2,axis=1)
    intro_energy=np.mean(pcm[1][:,:2]**2,axis=1)
    start=clock['transition_start_frame']
    for beat in range(1,32):
        expected=round(Fraction(beat*60*RATE,91))
        centres=[]
        for energy,origin in ((outgoing_energy,start),(intro_energy,0)):
            low=max(0,origin+expected-RATE//6);high=min(len(energy),origin+expected+RATE//6+1)
            measured=low+int(np.argmax(energy[low:high]))-origin
            assert abs(measured-expected)<=2205  # existing fixed50ms engineering tolerance
            centres.append(measured)
        assert abs(centres[0]-centres[1])<=2205
    for samples,channel,frequency in ((pcm[0][start:end],0,330),(pcm[1],4,440),(pcm[2],0,440)):
        count=min(2*RATE,len(samples)-RATE//2); first_sample=(len(samples)-count)//2
        wave=samples[first_sample:first_sample+count,channel]
        axis=np.fft.rfftfreq(count,1/RATE);power=np.abs(np.fft.rfft(wave*np.hanning(count)))**2
        candidates=np.flatnonzero((axis>frequency-20)&(axis<frequency+20))
        measured=axis[candidates[int(np.argmax(power[candidates]))]]
        assert abs(measured-frequency)<2  # original strict pitch observation
