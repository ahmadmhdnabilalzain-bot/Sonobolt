"""Finite genuine automatic-map/lifecycle controls; TEST music stays explicit.

Only guarded cloud pytest executes audio. Optional discovery is unavailable in
these controls; the real automatic scheduler/basic analyzer/closure stay intact.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
from types import ModuleType

import pytest

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
ORIGINAL=ROOT/'development/generated-intro-nonzero-entry-candidate/test_nonzero_entry.py'
ORIGINAL_PIN=(21071,'42c85658b6e06a6dfcf0077e636623e7f18a0d575c8ba6a613621836d7e62814')
RATE=44100


def raw(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def digest(value):return hashlib.sha256(raw(value)).hexdigest()


def ref(path):
    path=Path(path).resolve();data=path.read_bytes()
    return {'path':str(path),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def save(path,value):
    with path.open('xb') as handle:handle.write(raw(value))
    return ref(path)


@pytest.fixture(scope='module',autouse=True)
def epoch():
    pins=json.loads((HERE/'SOURCE-ORIGIN.json').read_bytes())['files']
    for row in pins:
        assert ref(ROOT/row['path'])=={**row,'path':str((ROOT/row['path']).resolve())}
    members=sorted((ROOT/'src/djai').rglob('*.py'));before={p:p.read_bytes() for p in members}
    own={p:p.read_bytes() for p in HERE.glob('*') if p.is_file()}
    try:yield
    finally:
        assert sorted((ROOT/'src/djai').rglob('*.py'))==members
        assert all(p.read_bytes()==data for p,data in before.items())
        assert all(p.read_bytes()==data for p,data in own.items())


@pytest.fixture(scope='module')
def modules(epoch):
    source=ORIGINAL.read_bytes();assert (len(source),hashlib.sha256(source).hexdigest())==ORIGINAL_PIN
    names=['_intro_public_source_fixture','_intro_public_connection']
    assert not any(name in sys.modules for name in names)
    fixture=ModuleType(names[0]);fixture.__file__=str(ORIGINAL);sys.modules[names[0]]=fixture
    exec(compile(source,str(ORIGINAL),'exec'),fixture.__dict__)
    package=ModuleType(names[1]);package.__path__=[str(HERE)];sys.modules[names[1]]=package
    from importlib import import_module
    connection=import_module(names[1]+'.connection')
    try:yield fixture,connection
    finally:
        assert ORIGINAL.read_bytes()==source
        for name in list(sys.modules):
            if any(name==prefix or name.startswith(prefix+'.') for prefix in names+['_generated_intro_public_reuse']):
                del sys.modules[name]


@pytest.fixture(scope='module')
def sources(modules,tmp_path_factory):
    folder=tmp_path_factory.mktemp('public-connection-owned-sources')
    fixture,_=modules
    return [fixture.make_source(folder,'out',90,8300),fixture.make_source(folder,'in',92,13500)]


@pytest.fixture
def no_optional_models(monkeypatch):
    from djai import automatic_analysis
    original=automatic_analysis.LocalAdapters
    class Unavailable(original):
        def discover(self,branch):return None
    monkeypatch.setattr(automatic_analysis,'LocalAdapters',Unavailable)
    return Unavailable


def inherited_context(folder,items):
    import psutil
    from djai import audio
    from djai.mix_execution import ExecutionContext
    archive=folder/'archive';archive.mkdir();worker=folder/'worker';worker.mkdir()
    inventory=[]
    from djai.pyin_frontend import _read_source
    source_root=ROOT/'src/djai'
    for path in sorted(source_root.rglob('*.py')):
        original=_read_source(path)
        saved=archive/path.relative_to(source_root);saved.parent.mkdir(parents=True,exist_ok=True)
        with saved.open('xb') as stream:stream.write(path.read_bytes())
        _read_source(path,original);archived=_read_source(saved)
        assert archived['sha256']==original['sha256']
        inventory.append({'path':str(path),'sha256':original['sha256'],'archive_path':str(saved),
            'source_original':original,'archive_original':archived})
    controller=ROOT/'src/djai/mix_controller.py'
    implementation={'source_inventory':inventory,'controller_path':str(controller),
        'controller_sha256':ref(controller)['sha256'],'controller_archive':str(archive/controller.name)}
    for role,path in {'python':Path(sys.executable).resolve(),'supervisor_python':Path(sys.executable).resolve(),
                      'ffmpeg':Path(audio.executable('ffmpeg')).resolve(),'ffprobe':Path(audio.executable('ffprobe')).resolve()}.items():
        implementation[role+'_path']=str(path);implementation[role+'_sha256']=ref(path)['sha256']
    started=time.monotonic()
    launch={'launch_schema_version':'1.0','paths':[i['source']['path'] for i in items],'output_root':str(worker),
        'execution':{'policy_version':'supervised-automatic-mix-v1','started_monotonic':started,
            'deadline_monotonic':started+600.,'memory_mib':3072,'available_floor_mib':256,
            'worker_root':str(worker),'supervisor_pid':os.getpid(),'supervisor_birth':psutil.Process().create_time(),
            'implementation':implementation,'source_identities':[{'path':i['source']['path'],'size':i['source']['bytes'],
                'sha256':i['source']['sha256']} for i in items]}}
    identity=save(folder/'launch.json',launch)
    context,parsed=ExecutionContext.from_launch(identity['path'],identity['sha256']);assert parsed==launch
    return context,worker


class Control:
    purpose='independently_composed_TEST_only'
    def __init__(self,items,*,forge=False,real_status=False):
        self.items=items;self.forge=forge;self.real_status=real_status;self.calls=0
    def resolve(self,request,reports,folder):
        self.calls+=1;profiles=[]
        for index,(item,report) in enumerate(zip(self.items,reports)):
            value={'schema':'owned-bar-phrase-control-v1','purpose':'control_fixture_only',
                'policy_id':'owned-generated-intro-control-v1','source_sha256':item['source']['sha256'],
                'report_semantic_sha256':digest(report),'sample_rate_hz':RATE,'source_frames':item['source']['frames'],
                'beat_unit':'quarter_note','native_bpm':item['bpm'],'meter':{'numerator':4,'denominator':4},
                'source_beat_frames':item['beats'],'bar_beat_indices':list(range(0,len(item['beats']),4)),
                'phrase_bar_spans':[{'start_bar_index':0,'bar_count':8},{'start_bar_index':2,'bar_count':8}],
                'intro_status':'starts_with_known_vocal','coverage':[{'start_frame':0,'end_frame':item['source']['frames'],
                    'status':'independently_composed'}]}
            profile=save(folder/f'control-{index}.json',value)
            profiles.append({'source_reference':deepcopy(item['source']),'bar_profile_reference':profile,
                'report_semantic_sha256':digest(report),'native_bpm':item['bpm'],'beat_unit':'quarter_note',
                'source_beat_frames':deepcopy(item['beats'])})
        if self.forge:profiles[1]['report_semantic_sha256']='0'*64
        separation=self.items[1]['separation_reference']
        if self.real_status:
            value=json.loads(Path(separation['path']).read_bytes());value['status']='complete_structural_observation'
            value['producer']={'kind':'TEST_invalid_real_structural_discriminator'}
            separation=save(folder/'unqualified-structural-status.json',value)
        return {'outgoing_profile':profiles[0],'incoming_profile':profiles[1],
            'entry_bar_index':2,'separation_reference':separation,
            'qualification_policy_reference':ref(ROOT/'development/generated-intro-audio-tests/qualification-policy.json'),
            'clock_policy_reference':ref(ROOT/'development/generated-intro-audio-tests/clock-policy.json'),
            'dj_policy_reference':ref(ROOT/'development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json')}


def backend():
    return {**ref('/usr/bin/rubberband'),'version':'3.1.2','capability':'rubberband_offline_timemap',
        'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
        'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'}


def run(modules,items,folder,*,provider=None,duration=40,progress=None):
    _,connection=modules;context,worker=inherited_context(folder,items)
    result=connection.create_generated_intro_mix([i['source']['path'] for i in items],duration_seconds=duration,
        output_root=worker,execution_context=context,test_control_provider=provider,
        backend_reference=backend() if provider else None,progress=progress)
    return result,context,worker


def test_real_automatic_maps_produce_durable_unknown_without_playable_output(modules,sources,tmp_path,no_optional_models):
    result,context,worker=run(modules,sources,tmp_path)
    assert result['status']=='unsupported' and result['qualification']=='unknown'
    assert json.loads(Path(result['manifest_path']).read_bytes())==result
    decision=json.loads(Path(result['automatic_decision_reference']['path']).read_bytes())
    assert len(result['map_references'])==len(result['automatic_closures'])==len(decision['tracks'])==2
    assert decision['eligible_window'] is None and all(r['qualified_bar_profile_reference'] is None for r in decision['tracks'])
    assert all(c['full_music_understanding'] is False for c in result['automatic_closures'])
    assert len(context._closures)==2 and context.deadline==context.started+600.
    assert not list(worker.rglob('mix.wav'))


def test_genuine_automatic_context_consumes_nonzero_control_clock_and_real_pcm(modules,sources,tmp_path,no_optional_models):
    import numpy as np
    import soundfile as sf
    provider=Control(sources);result,context,worker=run(modules,sources,tmp_path,provider=provider)
    assert result['status']=='complete_test_control' and result['automatic_eligibility']=='unsupported'
    assert json.loads(Path(result['manifest_path']).read_bytes())==result and provider.calls==1
    clock=json.loads(Path(result['planning_reference']['path']).read_bytes());render=result['rendered']
    assert clock['common_bpm']==91 and len(clock['shared_beat_frames'])==33 and clock['target_frames']==40*RATE
    assert clock['original_first_observed_beat_frames']=={'outgoing':8300,'incoming':13500}
    assert clock['original_entry_window']['source_start_frame']==sources[1]['beats'][8]
    assert render['controls']['outgoing_last_locked_frame_gain']==0 and render['controls']['incoming_last_locked_frame_bass_gain']==1
    assert render['controls']['outgoing_low_eq']['isolated_bass_stem'] is False
    assert len(render['assets'])==3 and [a['channels'] for a in render['assets']]==[2,6,2]
    pcm,rate=sf.read(render['path'],dtype='float64',always_2d=True)
    returning,_=sf.read(render['assets'][2]['path'],dtype='float64',always_2d=True)
    assert rate==RATE and pcm.shape==(40*RATE,2) and np.isfinite(pcm).all()
    assert np.allclose(pcm[clock['transition_end_frame']:],returning*render['global_constant_attenuation'],rtol=0,atol=2e-8)
    assert len(context._closures)==2 and len(list(worker.rglob('mix.wav')))==1


def test_late_canonical_map_mutation_retracts_reached_real_output(modules,sources,tmp_path,no_optional_models):
    seen=[]
    def late(record):
        if record['status']=='complete_test_control' and Path(record['manifest_path']).exists():
            assert Path(record['rendered']['path']).is_file()
            assert json.loads(Path(record['manifest_path']).read_bytes())==record
            seen.append(record);Path(record['map_references'][0]['path']).write_bytes(b'{}')
    with pytest.raises(ValueError,match='dependency changed|authority changed|Automatic whole-job dependency'):
        run(modules,sources,tmp_path,provider=Control(sources),progress=late)
    assert len(seen)==1
    assert not Path(seen[0]['rendered']['path']).exists() and not Path(seen[0]['manifest_path']).exists()
    assert json.loads((Path(seen[0]['output_directory'])/'failed.json').read_bytes())['status']=='failed'


@pytest.mark.parametrize('replace_output',[False,True])
def test_postrender_authority_failure_retracts_only_original_output(modules,sources,tmp_path,no_optional_models,monkeypatch,replace_output):
    _,connection=modules;selected=connection.load();renderer=selected['render_pair']
    original_verify=renderer._verify;seen=[]
    def after_real_proof(proofs):
        original_verify(proofs)
        rows=[r for r in proofs if Path(r['path']).name=='mix.wav' and Path(r['path']).parent.name.startswith('intro-connection-')]
        if rows and not seen:
            row=rows[0];path=Path(row['path'])
            assert ref(path)['sha256']==row['sha256']
            seen.append(deepcopy(row))
            if replace_output:
                kept=path.with_name('independently-retained-original.wav');path.rename(kept)
                with path.open('xb') as stream:stream.write(kept.read_bytes())
                assert path.stat().st_ino!=row['physical'][1]
                seen.append(ref(path))
            else:
                raw_mix=next(Path(r['path']) for r in proofs if Path(r['path']).name=='mix.wav.unscaled.wav')
                raw_mix.write_bytes(b'changed after genuine renderer proof')
    monkeypatch.setattr(renderer,'_verify',after_real_proof)
    with pytest.raises(ValueError,match='Original'):
        run(modules,sources,tmp_path,provider=Control(sources))
    assert seen
    path=Path(seen[0]['path']);folder=path.parent
    assert not (folder/'result.json').exists()
    failed=json.loads((folder/'failed.json').read_bytes())
    assert failed['status']=='failed' and failed['accepted_render'] is None
    if replace_output:
        assert len(seen)==2 and ref(path)==seen[1]  # independently replaced output is preserved
    else:
        assert len(seen)==1 and not path.exists()


def test_final_result_readback_failure_removes_owned_complete_journal_and_wave(modules,sources,tmp_path,no_optional_models,monkeypatch):
    original_fsync=os.fsync;seen=[]
    def after_original_write(fd):
        original_fsync(fd)
        path=Path(os.readlink('/proc/self/fd/'+str(fd)))
        if path.name=='result.json' and path.parent.name.startswith('intro-connection-'):
            record=json.loads(path.read_bytes())
            assert record['status']=='complete_test_control' and Path(record['rendered']['path']).is_file()
            seen.append(record)
            path.write_bytes(b'{}')
    monkeypatch.setattr(os,'fsync',after_original_write)
    with pytest.raises(ValueError,match='Original file bytes or physical authority differ'):
        run(modules,sources,tmp_path,provider=Control(sources))
    assert len(seen)==1
    record=seen[0];assert not Path(record['manifest_path']).exists() and not Path(record['rendered']['path']).exists()
    assert json.loads((Path(record['output_directory'])/'failed.json').read_bytes())['status']=='failed'


@pytest.mark.parametrize('kind',['forged_report','real_structural_status'])
def test_control_cannot_promote_wrong_report_or_real_unqualified_stem_status(modules,sources,tmp_path,no_optional_models,kind):
    control=Control(sources,forge=kind=='forged_report',real_status=kind=='real_structural_status')
    with pytest.raises(ValueError,match='profile differs|source and separation'):
        run(modules,sources,tmp_path,provider=control)
    assert not list((tmp_path/'worker').rglob('mix.wav'))


def test_short_requested_duration_is_unsupported_without_shortening_eight_bars(modules,sources,tmp_path,no_optional_models):
    result,_,worker=run(modules,sources,tmp_path,provider=Control(sources),duration=10)
    assert result['status']=='unsupported' and 'eight complete intro bars' in result['reason']
    assert not list(worker.rglob('mix.wav'))


def test_every_uploaded_source_is_analyzed_and_retained_before_two_track_refusal(modules,sources,tmp_path,no_optional_models):
    fixture,_=modules
    third=fixture.make_source(tmp_path,'third',93,11000)
    items=sources+[third];control=Control(items)
    target=tmp_path/'job';target.mkdir()
    result,context,worker=run(modules,items,target,provider=control)
    assert result['status']=='unsupported' and control.calls==0
    assert len(result['map_references'])==len(result['automatic_closures'])==len(context._closures)==3
    request=json.loads(Path(result['request_reference']['path']).read_bytes())
    assert [t['source_sha256'] for t in request['tracks']]==[i['source']['sha256'] for i in items]
    assert not list(worker.rglob('mix.wav'))


def test_far_adjacent_pair_is_refused_without_omitting_or_retiming_tracks(modules,sources,tmp_path,no_optional_models):
    fixture,_=modules;incoming=fixture.make_source(tmp_path,'far',130,13500)
    target=tmp_path/'job';target.mkdir()
    result,_,worker=run(modules,[sources[0],incoming],target,provider=Control([sources[0],incoming]))
    assert result['status']=='unsupported' and 'Adjacent native tempos' in result['reason']
    assert len(result['automatic_closures'])==2 and not list(worker.rglob('mix.wav'))


@pytest.mark.parametrize('crossing',[True,False])
def test_positive_word_at_nonzero_original_entry_ignores_unknown_coverage(modules,sources,tmp_path,crossing):
    fixture,connection=modules;reuse=connection.load();reports=[deepcopy(i['report']) for i in sources]
    cue=sources[1]['beats'][8]/RATE;duration=reports[1]['source']['duration_seconds']
    # JSON floats represent admitted binary timestamps. The safe control starts
    # at the next representable timestamp beyond the exact native-frame cue.
    begin=cue-.01 if crossing else math.nextafter(cue,math.inf)
    reports[1]['analysis']['lyrics']={'status':'complete','source_sha256':reports[1]['source']['sha256'],'duration_seconds':duration,
        'windows':[{'status':'transcribed_candidate','start_seconds':0.,'end_seconds':duration,
            'segments':[{'status':'estimated','start_seconds':0.,'end_seconds':cue-.02,
                'words':[{'text':'explicit TEST accepted estimate','start_seconds':begin,'end_seconds':cue+.1}]}]}]}
    provider=Control(sources);from djai.mix_request import prepare_mix_request
    request=prepare_mix_request([i['source']['path'] for i in sources],duration_seconds=40)
    supplied=provider.resolve(request,reports,tmp_path)
    window=reuse['intro_contract'].resolve_intro_window(request,reports[1],source_reference=supplied['incoming_profile']['source_reference'],
        bar_profile_reference=supplied['incoming_profile']['bar_profile_reference'],qualification_policy_reference=supplied['qualification_policy_reference'])
    entry=reuse['clock_plan'].resolve_original_entry_window(supplied['incoming_profile'],start_bar_index=2)
    clock=reuse['clock_plan'].build_connected_pair_clock(supplied['outgoing_profile'],supplied['incoming_profile'],
        target_frames=request['target_frames'],intro_bar_window=window,original_entry_window=entry,
        clock_policy_reference=supplied['clock_policy_reference'],dj_policy_reference=supplied['dj_policy_reference'])
    observed=connection.observe(request,reports,clock)
    assert observed['unknown_is_absence'] is False and observed['tracks'][1]['accepted_intervals']
    assert observed['tracks'][1]['word_coverage_status']=='unknown'
    if crossing:
        with pytest.raises(ValueError,match='positive original accepted-word'):connection.require_safe(observed)
    else:
        connection.require_safe(observed)
        first=observed['tracks'][1]['accepted_intervals'][0]['output_start']
        projected=Fraction(first['numerator'],first['denominator'])
        assert projected>=clock['transition_end_frame']
