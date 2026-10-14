"""Finite all-track TEST composition controls; no musical/provider qualification."""
from copy import deepcopy
from fractions import Fraction
import hashlib
from importlib import import_module
import json
from pathlib import Path
import sys
from types import ModuleType
import pytest

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
RATE=44100


def raw(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(value):return hashlib.sha256(raw(value)).hexdigest()
def ref(path):
    path=Path(path).resolve();b=path.read_bytes()
    return {'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(path,value):
    with path.open('xb') as f:f.write(raw(value))
    return ref(path)


@pytest.fixture(scope='module',autouse=True)
def source_epoch():
    import stat
    def original_stamp(path):
        s=path.lstat()
        assert path.resolve()==path and not path.is_symlink()
        assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
        parents=[]
        for parent in path.parents:
            p=parent.lstat()
            assert parent.resolve()==parent and not parent.is_symlink() and stat.S_ISDIR(p.st_mode)
            parents.append((str(parent),p.st_dev,p.st_ino,p.st_mode))
        return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents))
    origin_path=HERE/'CURRENT-SOURCE-ORIGIN.json'
    origin_physical=original_stamp(origin_path);origin_body=origin_path.read_bytes()
    assert original_stamp(origin_path)==origin_physical
    origin=json.loads(origin_body)
    assert origin['schema']=='adjacent-current-source-origin-v1'
    assert origin['status']=='admitted_current_source_only' and origin['production_activation'] is False
    files=origin['files'];assert type(files) is list
    rows={};retained={}
    for row in files:
        assert type(row) is dict and set(row)=={'path','bytes','sha256'}
        spelling=row['path'];assert type(spelling) is str and spelling
        relative=Path(spelling)
        assert not relative.is_absolute() and not relative.drive and '..' not in relative.parts
        assert relative.as_posix()==spelling and spelling not in rows
        path=ROOT/relative;physical=original_stamp(path);body=path.read_bytes()
        assert type(row['bytes']) is int and len(body)==row['bytes']
        assert hashlib.sha256(body).hexdigest()==row['sha256'] and original_stamp(path)==physical
        rows[spelling]=row;retained[path]=(body,physical)
    members=sorted((ROOT/'src/djai').rglob('*.py'))
    tests=sorted((ROOT/'tests').rglob('*.py'))
    source_names=[p.relative_to(ROOT).as_posix() for p in members]
    test_names=[p.relative_to(ROOT).as_posix() for p in tests]
    assert len(members)==128 and source_names==origin['production_source_members']
    assert len(tests)==127 and test_names==origin['permanent_test_members']
    assert set(source_names+test_names+[Path(__file__).relative_to(ROOT).as_posix()])<=set(rows)
    historical=origin['historical_origin_reference']
    assert historical==rows[(HERE/'SOURCE-ORIGIN.json').relative_to(ROOT).as_posix()]
    before={p:p.read_bytes() for p in members}
    own={p:p.read_bytes() for p in HERE.rglob('*') if p.is_file()}
    for path,(body,physical) in retained.items():
        assert path.read_bytes()==body and original_stamp(path)==physical
    assert origin_path.read_bytes()==origin_body and original_stamp(origin_path)==origin_physical
    try:yield
    finally:
        assert sorted((ROOT/'src/djai').rglob('*.py'))==members and len(members)==128
        assert sorted((ROOT/'tests').rglob('*.py'))==tests and len(tests)==127
        for path,(body,physical) in retained.items():
            assert path.read_bytes()==body and original_stamp(path)==physical
        assert origin_path.read_bytes()==origin_body and original_stamp(origin_path)==origin_physical
        assert all(p.read_bytes()==b for p,b in before.items())
        assert all(p.read_bytes()==b for p,b in own.items())


@pytest.fixture(scope='module')
def modules(source_epoch):
    pins=json.loads((HERE/'TEST-REUSE-PINS.json').read_bytes())['files'];helpers={}
    names=['_adjacent_set_control']
    shell=ModuleType(names[0]);shell.__path__=[str(HERE)];sys.modules[names[0]]=shell
    for row in pins:
        p=ROOT/row['path'];body=p.read_bytes()
        assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
        name='_adjacent_set_fixture_'+row['role'];assert name not in sys.modules
        module=ModuleType(name);module.__file__=str(p);sys.modules[name]=module;names.append(name)
        exec(compile(body,str(p),'exec'),module.__dict__);helpers[row['role']]=module
    pipeline=import_module(names[0]+'.pipeline');clock=import_module(names[0]+'.next_engine.set_clock')
    words=import_module(names[0]+'.word_clock');components=import_module(names[0]+'.next_engine.component_deck')
    try:yield helpers,pipeline,clock,words,components
    finally:
        for key in list(sys.modules):
            if any(key==prefix or key.startswith(prefix+'.') for prefix in names+['_adjacent_set_literal_v3']):sys.modules.pop(key,None)


@pytest.fixture(scope='module')
def sources(modules,tmp_path_factory):
    helper=modules[0]['source'];folder=tmp_path_factory.mktemp('adjacent-all-track-owned')
    three=folder/'three';three.mkdir();large=folder/'twenty';large.mkdir()
    # The middle entry is exactly6s (34513+round(8*60*44100/92))
    # so the strict binary-float word-end control has a truly exact endpoint.
    small=[helper.make_source(three,'track-'+str(i),bpm,offset) for i,(bpm,offset) in enumerate(zip([90,92,94],[8300,34513,12300]))]
    tempos=[70,73,76,79,82,85,88,91,94,97,100,103,106,109,112,115,118,121,125,130]
    twenty=[helper.make_source(large,'track-'+str(i),bpm,8300+i*200) for i,bpm in enumerate(tempos)]
    original=raw([small,twenty])
    try:yield small,twenty
    finally:
        assert raw([small,twenty])==original
        for row in small+twenty:assert ref(row['source']['path'])=={k:row['source'][k] for k in ('path','bytes','sha256')}


class Control:
    purpose='independently_composed_TEST_only'
    def __init__(self,items):self.items=items
    def resolve(self,request,reports,folder):
        profiles=[]
        for i,(item,report) in enumerate(zip(self.items,reports)):
            value={'schema':'owned-bar-phrase-control-v1','purpose':'control_fixture_only',
                'policy_id':'owned-generated-intro-control-v1','source_sha256':item['source']['sha256'],
                'report_semantic_sha256':digest(report),'sample_rate_hz':RATE,'source_frames':item['source']['frames'],
                'beat_unit':'quarter_note','native_bpm':item['bpm'],'meter':{'numerator':4,'denominator':4},
                'source_beat_frames':item['beats'],'bar_beat_indices':list(range(0,len(item['beats']),4)),
                'phrase_bar_spans':[{'start_bar_index':0,'bar_count':8},{'start_bar_index':2,'bar_count':8}],
                'intro_status':'starts_with_known_vocal','coverage':[{'start_frame':0,'end_frame':item['source']['frames'],'status':'independently_composed'}]}
            profile=save(folder/f'TEST-profile-{i}.json',value)
            profiles.append({'source_reference':deepcopy(item['source']),'bar_profile_reference':profile,
                'report_semantic_sha256':digest(report),'native_bpm':item['bpm'],'beat_unit':'quarter_note','source_beat_frames':deepcopy(item['beats'])})
        return {'profiles':profiles,'separation_references':[deepcopy(i['separation_reference']) for i in self.items],
            'entry_bar_indices':[2]*len(profiles),
            'qualification_policy_reference':ref(ROOT/'development/generated-intro-audio-tests/qualification-policy.json'),
            'clock_policy_reference':ref(ROOT/'development/generated-intro-audio-tests/clock-policy.json'),
            'dj_policy_reference':ref(ROOT/'development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json')}


def planning(modules,items,folder,target,*,ordering='input_order',reports=None):
    from djai.mix_request import prepare_mix_request
    helper,pipeline,clock,words,components=modules
    request=prepare_mix_request([i['source']['path'] for i in items],duration_seconds=target)
    reports=deepcopy([i['report'] for i in items]) if reports is None else reports
    supplied=Control(items).resolve(request,reports,folder);request_ref=save(folder/'request.json',request)
    rows=[];base=pipeline.load()
    for i,(track,profile,report) in enumerate(zip(request['tracks'],supplied['profiles'],reports)):
        window=base['intro_contract'].resolve_intro_window(request,report,source_reference=profile['source_reference'],
            bar_profile_reference=profile['bar_profile_reference'],qualification_policy_reference=supplied['qualification_policy_reference'])
        entry=base['base_clock'].resolve_original_entry_window(profile,start_bar_index=2)
        rows.append({'track_id':track['track_id'],'profile':profile,'report_reference':save(folder/f'report-{i}.json',report),
            'intro_window':window,'entry_window':entry})
    inputs={'schema':'adjacent-set-clock-inputs-v1','purpose':'independently_composed_TEST_only','request_reference':request_ref,
        'tracks':rows,'target_frames':request['target_frames'],'ordering_policy':ordering,
        'clock_policy_reference':supplied['clock_policy_reference'],'dj_policy_reference':supplied['dj_policy_reference']}
    input_ref=save(folder/'inputs.json',inputs);value=clock.build_set_clock(input_ref)
    return request,reports,inputs,input_ref,value


def invariant(clock,n):
    assert clock['status']=='planned_TEST_set' and clock['all_uploaded_tracks_required'] is True
    ids=clock['ordered_track_ids'];assert len(ids)==len(set(ids))==n
    originals=[e for e in clock['prepared_events'] if e['asset_kind']=='original']
    intros=[e for e in clock['prepared_events'] if e['asset_kind']=='generated_intro']
    assert len(originals)==n and len(intros)==n-1 and [e['logical_track_id'] for e in originals]==ids
    for i,e in enumerate(originals):
        assert e['original_first_observed_beat_frame']>0
        if 0<i<n-1:
            assert [r['phase'] for r in e['phase_regions']]==['return','native_body','approach','locked_exit']
            assert all(r['output_start_frame']<r['output_end_frame'] for r in e['phase_regions'])
        assert all(a['source_frame']<b['source_frame'] and a['output_frame']<b['output_frame'] for a,b in zip(e['source_to_output_keyframes'],e['source_to_output_keyframes'][1:]))
    assert originals[0]['output_start_frame']==0 and originals[-1]['output_end_frame']==clock['target_frames']
    boundaries=sorted({0,clock['target_frames'],*[e[k] for e in clock['prepared_events'] for k in ('output_start_frame','output_end_frame')]})
    for a,b in zip(boundaries,boundaries[1:]):
        active=[e for e in clock['prepared_events'] if e['output_start_frame']<=a and e['output_end_frame']>=b]
        assert 1<=len(active)<=2 and len({e['logical_track_id'] for e in active})==len(active)
    for edge,intro in zip(clock['transitions'],intros):
        assert edge['incoming_intro_bars']==8 and edge['incoming_intro_beat_count']==32
        assert len(edge['shared_beat_frames'])==33
        assert intro['source_to_output_keyframes'][0]['source_frame']==0
        assert [k['output_frame'] for k in intro['source_to_output_keyframes']]==edge['shared_beat_frames']
        outgoing=next(e for e in originals if e['logical_track_id']==edge['outgoing_track_id'])
        assert [k['output_frame'] for k in outgoing['source_to_output_keyframes']][-33:]==edge['shared_beat_frames']


def test_three_continuous_tracks_have_two_local_tempos_and_one_middle_body(modules,sources,tmp_path):
    _,_,_,_,clock=planning(modules,sources[0],tmp_path,75)
    invariant(clock,3);assert [e['common_bpm'] for e in clock['transitions']]==[91,93]


def test_twenty_tracks_use_all_intermediates_and_refuse_120_seconds(modules,sources,tmp_path):
    folder=tmp_path/'feasible';folder.mkdir();_,_,_,_,clock=planning(modules,sources[1],folder,600)
    invariant(clock,20)
    assert len({e['common_bpm'] for e in clock['transitions']})==19
    short=tmp_path/'too-short';short.mkdir();_,_,_,_,failed=planning(modules,sources[1],short,120)
    assert failed['status']=='unsupported' and failed['all_uploaded_tracks_required'] is True
    assert len(failed['input_track_ids'])==20 and 'prepared_events' not in failed


def test_input_order_is_distinct_from_explicit_full_compatible_path(modules,sources,tmp_path):
    ordered=sources[1];items=[ordered[-1],*ordered[:-1]]
    bad=tmp_path/'input';bad.mkdir();_,_,_,_,value=planning(modules,items,bad,600)
    assert value['status']=='unsupported' and len(value['input_track_ids'])==20
    good=tmp_path/'sorted';good.mkdir();request,_,_,_,value=planning(modules,items,good,600,ordering='ascending_native_bpm')
    invariant(value,20)
    assert value['input_track_ids']==[t['track_id'] for t in request['tracks']]
    assert set(value['ordered_track_ids'])==set(value['input_track_ids']) and value['ordered_track_ids']!=value['input_track_ids']


def test_far_pair_cannot_skip_required_middle_track_or_choose_alias(modules,sources,tmp_path):
    _,_,_,_,value=planning(modules,[sources[1][0],sources[1][-1]],tmp_path,75)
    assert value['status']=='unsupported' and len(value['input_track_ids'])==2 and 'too distant' in value['reason']


def test_resealed_missing_track_and_forged_event_are_rejected(modules,sources,tmp_path):
    request,reports,inputs,_,clock=planning(modules,sources[0],tmp_path,75)
    missing=deepcopy(inputs);missing['tracks'].pop(1)
    with pytest.raises(ValueError,match='membership'):modules[2].build_set_clock(save(tmp_path/'missing.json',missing))
    forged=deepcopy(clock['prepared_events'][0]);forged['source_to_output_keyframes'][1]['output_frame']+=1
    forged['event_sha256']=digest({k:v for k,v in forged.items() if k!='event_sha256'})
    with pytest.raises(ValueError,match='original all-required'):modules[2].event_authority(forged)


def test_middle_protection_requires_original_body_and_full_fade_avoidance(modules,sources,tmp_path):
    request,reports,_,_,clock=planning(modules,sources[0],tmp_path,75)
    middle=request['tracks'][1]['track_id'];event=next(e for e in clock['prepared_events'] if e['asset_kind']=='original' and e['logical_track_id']==middle)
    body=next(r for r in event['phase_regions'] if r['phase']=='native_body')
    safe={middle:[{'source_start_frame':body['source_start_frame'],'source_end_frame':body['source_end_frame']}]}
    observed=modules[3].observe(request,reports,clock,safe);modules[3].require_safe(observed)
    assert observed['unknown_is_absence'] is False and all(t['coverage_status']=='unknown' for t in observed['tracks'])
    bad={middle:[{'source_start_frame':0,'source_end_frame':100}]}
    with pytest.raises(ValueError,match='protection'):modules[3].require_safe(modules[3].observe(request,reports,clock,bad))
    fade=event['phase_regions'][-1]
    bad={middle:[{'source_start_frame':fade['source_start_frame']+1,'source_end_frame':fade['source_start_frame']+100}]}
    with pytest.raises(ValueError,match='protection'):modules[3].require_safe(modules[3].observe(request,reports,clock,bad))


@pytest.mark.parametrize('endpoint',['crossing','exact_touch'])
def test_positive_words_outside_declared_coverage_retain_strict_cut_endpoints(modules,sources,tmp_path,endpoint):
    from djai.contracts import validate_report
    reports=deepcopy([i['report'] for i in sources[0]]);begin=sources[0][1]['beats'][8]/RATE
    assert Fraction(begin)*RATE==sources[0][1]['beats'][8]
    finish=begin if endpoint=='exact_touch' else begin+.01
    words=[{'start_seconds':begin-.01,'end_seconds':finish,'text':'TEST-only','score_kind':'uncalibrated_model'}]
    report=reports[1];duration=report['source']['duration_seconds']
    report['analysis']['lyrics']={'status':'complete','source_sha256':report['source']['sha256'],'duration_seconds':duration,
        'method':'TEST_source-bound_word_boundary','score_kind':'uncalibrated_model','windows':[
            {'status':'transcribed_candidate','start_seconds':0.,'end_seconds':1.,'segments':[
                {'status':'estimated','start_seconds':0.,'end_seconds':1.,'words':words}]}]}
    validate_report(report)
    save(tmp_path/'word-control-lineage.json',{'purpose':'software_control_only','original_report_sha256':digest(sources[0][1]['report']),
        'controlled_report_sha256':digest(report),'changed_branch':'analysis.lyrics','accuracy_claimed':False})
    request,reports,_,_,clock=planning(modules,sources[0],tmp_path,75,reports=reports)
    value=modules[3].observe(request,reports,clock)
    assert value['tracks'][1]['coverage_status']=='unknown'
    if endpoint=='crossing':
        assert any(r['kind']=='accepted_word_crosses_original_cut' for r in value['conflicts'])
        with pytest.raises(ValueError,match='protection'):modules[3].require_safe(value)
    else:modules[3].require_safe(value)


def adapters():
    from djai.automatic_analysis import LocalAdapters
    class Unavailable(LocalAdapters):
        purpose='adjacent_set_TEST_optional_unavailable'
        def discover(self,branch):return None
    return Unavailable()


def backend():
    return {**ref('/usr/bin/rubberband'),'version':'3.1.2','capability':'rubberband_offline_timemap',
        'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
        'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'}


def run(modules,items,folder,target,*,control=True,progress=None):
    context,worker=modules[0]['context'].inherited_context(folder,items)
    result=modules[1].create_set_mix([i['source']['path'] for i in items],duration_seconds=target,output_root=worker,
        execution_context=context,test_control_provider=Control(items) if control else None,
        backend_reference=backend() if control else None,test_adapters=adapters(),progress=progress)
    return result,context,worker


def pcm_oracle(result,clock):
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter,sosfilt
    from djai.render import CROSSOVER_HZ
    detail=json.loads(Path(result['rendered']['manifest_reference']['path']).read_bytes())
    assets=[json.loads(Path(r['path']).read_bytes()) for r in detail['asset_references']]
    frames=clock['target_frames'];mixed=np.zeros((frames,2),dtype=np.float64)
    outgoing={e['outgoing_track_id']:e for e in clock['transitions']};incoming={e['incoming_track_id']:e for e in clock['transitions']}
    sos=butter(2,CROSSOVER_HZ,fs=RATE,output='sos')
    for event,asset in zip(clock['prepared_events'],assets):
        assert asset['event']==event and ref(asset['path'])['sha256']==asset['sha256']
        samples,rate=sf.read(asset['path'],dtype='float64',always_2d=True);assert rate==RATE
        a,b=event['output_start_frame'],event['output_end_frame'];assert len(samples)==b-a
        if event['asset_kind']=='generated_intro':
            edge=incoming[event['logical_track_id']];p=np.clip((np.arange(a,b)-edge['output_start_frame'])/(edge['output_end_frame']-edge['output_start_frame']-1),0,1)
            stereo=(samples[:,:2]+samples[:,4:6])*p[:,None]+samples[:,2:4]*(p*p*(3-2*p))[:,None]
        elif event['logical_track_id'] in outgoing:
            edge=outgoing[event['logical_track_id']];p=np.clip((np.arange(a,b)-edge['output_start_frame'])/(edge['output_end_frame']-edge['output_start_frame']-1),0,1)
            low=sosfilt(sos,samples,axis=0)
            stereo=((samples-low)+low*(1-p*p*(3-2*p))[:,None])*(1-p)[:,None]
        else:stereo=samples
        mixed[a:b]+=stereo
    actual,rate=sf.read(result['rendered']['path'],dtype='float64',always_2d=True)
    expected=(mixed.astype(np.float32).astype(np.float64)*result['rendered']['global_constant_attenuation']).astype(np.float32)
    assert actual.shape==expected.shape==(frames,2) and rate==RATE
    assert np.max(np.abs(actual-expected))<1e-7
    # Fixed20ms engineering oracle, no measured result chosen before execution.
    filtered=sosfilt(butter(4,[4500,5500],btype='bandpass',fs=RATE,output='sos'),actual[:,0])
    for edge in clock['transitions']:
        for frame in edge['shared_beat_frames'][1:-1]:
            lo,hi=frame-2205,frame+2206
            measured=lo+int(np.argmax(np.abs(filtered[lo:hi])))
            assert abs(measured-frame)<=882
    assert detail['controls']['one_final_gain'] is True and detail['controls']['one_original_occurrence_per_track'] is True


@pytest.mark.parametrize('count,target',[(3,75),(20,600)])
def test_genuine_all_set_lifecycle_and_whole_pcm_matches_one_continuous_render(modules,sources,tmp_path,count,target):
    items=sources[0] if count==3 else sources[1]
    result,context,worker=run(modules,items,tmp_path,target)
    assert result['status']=='complete_TEST_set' and result['production_activation'] is False and result['automatic_eligibility']=='unsupported'
    assert json.loads(Path(result['manifest_path']).read_bytes())==result
    assert len(result['map_references'])==len(result['automatic_closures'])==count
    clock=json.loads(Path(result['planning_reference']['path']).read_bytes());invariant(clock,count)
    pcm_oracle(result,clock);context.verify_dependencies()
    assert len(result['rendered']['asset_references'])==2*count-1 and len(list(worker.rglob('mix.wav')))==1


def test_real_automatic_unknown_has_all_maps_and_no_playable_set(modules,sources,tmp_path):
    result,context,worker=run(modules,sources[0],tmp_path,75,control=False)
    assert result['status']=='unsupported' and len(result['map_references'])==len(result['automatic_closures'])==3
    assert json.loads(Path(result['manifest_path']).read_bytes())==result and not list(worker.rglob('mix.wav'))
    decision=json.loads(Path(result['automatic_decision_reference']['path']).read_bytes())
    assert decision['status']=='unsupported' and len(decision['track_ids'])==3 and decision['production_activation'] is False
    context.verify_dependencies()


def test_late_map_mutation_after_actual_all_set_pcm_retracts_owned_completion(modules,sources,tmp_path):
    reached=[]
    def callback(result):
        if result['status']=='complete_TEST_set' and Path(result['manifest_path']).exists():
            assert Path(result['rendered']['path']).is_file()
            assert json.loads(Path(result['manifest_path']).read_bytes())==result
            Path(result['map_references'][1]['path']).write_bytes(b'{}');reached.append(result)
    with pytest.raises(Exception):run(modules,sources[0],tmp_path,75,progress=callback)
    assert len(reached)==1
    result=reached[0];assert not Path(result['manifest_path']).exists() and not Path(result['rendered']['path']).exists()
    failed=json.loads((Path(result['output_directory'])/'failed.json').read_bytes());assert failed['status']=='failed' and failed['accepted_render'] is None


@pytest.fixture(scope='module')
def completed_three_for_reservation_control(modules,sources,tmp_path_factory):
    folder=tmp_path_factory.mktemp('adjacent-reservation-real-assets')
    result,context,_=run(modules,sources[0],folder,75)
    assert result['status']=='complete_TEST_set'
    clock=json.loads(Path(result['planning_reference']['path']).read_bytes())
    assets=[json.loads(Path(r['path']).read_bytes()) for r in result['rendered']['asset_references']]
    context.verify_dependencies()
    return clock,assets


def test_second_reservation_collision_retracts_first_owned_leaf_only(modules,completed_three_for_reservation_control,tmp_path):
    clock,assets=completed_three_for_reservation_control
    renderer=import_module(modules[1].__package__+'.next_engine.render_set')
    output=tmp_path/'mix.wav';foreign=output.with_suffix('.unscaled.wav')
    original=b'EXTERNAL_ALREADY_EXISTING_TEMPORARY_LEAF'
    with foreign.open('xb') as handle:handle.write(original)
    identity=foreign.stat().st_dev,foreign.stat().st_ino
    with pytest.raises(FileExistsError):renderer.render_set(clock,assets,output)
    assert not output.exists()
    assert foreign.read_bytes()==original and (foreign.stat().st_dev,foreign.stat().st_ino)==identity


def test_replaced_output_after_real_all_set_publication_is_preserved_and_not_accepted(modules,sources,tmp_path):
    reached=[];foreign=b'INDEPENDENT_REPLACEMENT_AFTER_REAL_PCM'
    def callback(result):
        if result['status']=='complete_TEST_set' and Path(result['manifest_path']).exists():
            assert json.loads(Path(result['manifest_path']).read_bytes())==result
            output=Path(result['rendered']['path']);assert ref(output)['sha256']==result['rendered']['sha256']
            output.rename(output.with_name('original-diagnostic.wav'))
            with output.open('xb') as handle:handle.write(foreign)
            reached.append((result,(output.stat().st_dev,output.stat().st_ino)))
    with pytest.raises(Exception):run(modules,sources[0],tmp_path,75,progress=callback)
    assert len(reached)==1
    result,identity=reached[0];output=Path(result['rendered']['path'])
    assert output.read_bytes()==foreign and (output.stat().st_dev,output.stat().st_ino)==identity
    assert not Path(result['manifest_path']).exists()
    failed=json.loads((Path(result['output_directory'])/'failed.json').read_bytes())
    assert failed['status']=='failed' and failed['accepted_render'] is None
