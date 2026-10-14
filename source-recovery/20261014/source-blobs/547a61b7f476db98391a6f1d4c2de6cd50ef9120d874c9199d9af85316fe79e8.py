"""RED-only connected policy regression: genuine process/PCM, no fixes yet."""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import pytest

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
BRIDGE=HERE
OLD_BRIDGE=ROOT/'development/adjacent-tempo-set-performance-subprocess-candidate'
RATE=44100


def stamp(path):
    s=path.lstat()
    assert path.resolve()==path and not path.is_symlink()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not getattr(s,'st_file_attributes',0)&0x400
    parents=[]
    for p in path.parents:
        t=p.lstat();assert p.resolve()==p and not p.is_symlink() and stat.S_ISDIR(t.st_mode)
        parents.append((str(p),t.st_dev,t.st_ino,t.st_mode))
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents))


@pytest.fixture(scope='module',autouse=True)
def source_epoch():
    freeze_path=HERE/'SOURCE-FREEZE.json';original=stamp(freeze_path);body=freeze_path.read_bytes()
    assert stamp(freeze_path)==original
    freeze=json.loads(body);rows=freeze['owned_files']+freeze['external_files'];held={}
    for row in rows:
        path=ROOT/row['path'];physical=stamp(path);b=path.read_bytes()
        assert (len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256'])
        assert stamp(path)==physical;held[path]=(b,physical)
    members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
    tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    assert len(members)==116 and members==freeze['production_members']
    assert len(tests)==125 and tests==freeze['permanent_test_members']
    assert set(members+tests)<=set(r['path'] for r in rows)
    own=sorted(p.relative_to(ROOT).as_posix() for p in HERE.glob('*.py'))
    assert set(own)<=set(r['path'] for r in rows)
    try:yield
    finally:
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))==members
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==tests
        assert sorted(p.relative_to(ROOT).as_posix() for p in HERE.glob('*.py'))==own
        for path,(b,physical) in held.items():assert path.read_bytes()==b and stamp(path)==physical
        assert freeze_path.read_bytes()==body and stamp(freeze_path)==original


@pytest.fixture(scope='module')
def utilities(source_epoch):
    names=['_instrumental_entry_required_fixtures','_instrumental_entry_required_old_controls']
    loaded=[]
    for name,path in zip(names,[HERE/'fixtures.py',OLD_BRIDGE/'test_set_subprocess.py']):
        assert name not in sys.modules
        spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
        sys.modules[name]=module;spec.loader.exec_module(module);loaded.append(module)
    try:yield tuple(loaded)
    finally:
        for name in names:sys.modules.pop(name,None)


@pytest.fixture(scope='module')
def controlled_sources(utilities,tmp_path_factory):
    f,_=utilities;folder=tmp_path_factory.mktemp('entry-policy-sources')
    rows=f.make_sources(folder);before=f.raw(rows)
    try:yield rows
    finally:
        assert f.raw(rows)==before
        for row in rows:assert f.ref(row['source']['path'])=={k:row['source'][k] for k in ('path','bytes','sha256')}


def launch(f,items,folder,*,tail_status):
    descriptor={'schema':'adjacent-set-subprocess-owned-TEST-control-v1',
        'purpose':'independently_composed_TEST_only','optional_discovery':'explicitly_unavailable_TEST_only',
        'render_control':True,'pause_parent_admission':False,'pause_final_publication':False,
        'items':[{k:deepcopy(item[k]) for k in ('source','bpm','beats','separation_reference')} for item in items],
        'vocal_tail_authority':{'schema':'instrumental-entry-vocal-tail-observation-v1','status':tail_status,
            'purpose':'TEST_policy_observation_only','source_references':[{k:item['source'][k] for k in ('path','bytes','sha256')} for item in items],
            'wet_effects_invoked':False,'unknown_must_refuse':True},
        'qualification_policy_reference':f.ref(ROOT/'development/generated-intro-audio-tests/qualification-policy.json'),
        'clock_policy_reference':f.ref(ROOT/'development/generated-intro-audio-tests/clock-policy.json'),
        'dj_policy_reference':f.ref(ROOT/'development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json'),
        'backend_reference':{**f.ref('/usr/bin/rubberband'),'version':'3.1.2','capability':'rubberband_offline_timemap',
            'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
            'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'}}
    control=f.save(folder/'TEST-control.json',descriptor);output=folder/'jobs';output.mkdir()
    request={'schema':'adjacent-set-subprocess-controller-request-v1','paths':[i['source']['path'] for i in items],
        'duration_seconds':75.,'instructions':None,'output_root':str(output),'test_reference':control,
        'cancel_path':str(folder/'cancel-request')}
    r=f.save(folder/'request.json',request)
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src'),OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
    out=(folder/'controller-stdout.json').open('wb');err=(folder/'controller-stderr.txt').open('wb')
    process=subprocess.Popen([sys.executable,'-B',str(BRIDGE/'controller.py'),'--request',r['path'],'--sha256',r['sha256']],
        cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err)
    return process,out,err,output,request


@pytest.fixture(scope='module')
def completed(utilities,controlled_sources,tmp_path_factory):
    f,original=utilities;folder=tmp_path_factory.mktemp('entry-policy-positive')
    process,out,err,output,request=launch(f,controlled_sources,folder,tail_status='known_no_effects_TEST_only')
    code,value=original.close(process,out,err,folder)
    assert code==0 and value['status']=='complete_TEST_set','Real positive route must reach PCM before policy assertions'
    envelope=value['worker_envelope'];core=envelope['core_result'];state=value['controller_state']
    assert envelope['execution']['supervisor_pid']==process.pid!=os.getpid()
    assert envelope['execution']['worker_pid'] not in (process.pid,os.getpid())
    assert envelope['execution']['deadline_monotonic']==envelope['execution']['started_monotonic']+600.
    assert state['cleanup_complete'] is True and len(core['map_references'])==3
    clock=json.loads(Path(core['planning_reference']['path']).read_bytes())
    assets=[json.loads(Path(r['path']).read_bytes()) for r in core['rendered']['asset_references']]
    import soundfile as sf
    pcm,rate=sf.read(core['rendered']['path'],dtype='float64',always_2d=True)
    assert rate==RATE and pcm.shape==(75*RATE,2)
    gain=core['rendered']['global_constant_attenuation'];assert 0<gain<=1
    pcm=pcm/gain
    yield {'f':f,'original':original,'folder':folder,'core':core,'clock':clock,'assets':assets,'pcm':pcm,
           'sources':controlled_sources,'output':output,'request':request,'envelope':envelope}


def one_second(pcm,center):
    first=center-RATE//2;last=first+RATE
    assert first>=0 and last<=len(pcm)
    return pcm[first:last,0]


def test_E1_every_upload_has_prepared_instrumental_entry(completed):
    c=completed;f=c['f'];folder=Path(c['core']['output_directory'])
    publications=[]
    for path in folder.glob('intro-*.json'):
        value=json.loads(path.read_bytes())
        if value.get('schema')=='generated-instrumental-intro-v1':publications.append(value)
    owners=[]
    for intro in publications:
        assert intro['status']=='complete_test_control' and intro['included_stems']==['drums','bass','other']
        assert intro['excluded_stems']==['vocals'] and intro['normalization_applied'] is False
        sep=json.loads(Path(intro['separation_reference']['path']).read_bytes());owners.append(sep['source_sha256'])
        assert intro['frames']==intro['window']['source_end_frame']-intro['window']['source_start_frame']
        assert f.ref(intro['path'])=={k:intro[k] for k in ('path','bytes','sha256')}
        index=next(i for i,row in enumerate(c['sources']) if row['source']['sha256']==sep['source_sha256'])
        source=c['sources'][index];beats=source['beats']
        first=intro['window']['source_start_frame'];last=intro['window']['source_end_frame']
        assert first in beats and last in beats and beats.index(last)-beats.index(first)==32
        import numpy as np
        import soundfile as sf
        entry,rate=sf.read(intro['path'],dtype='float64',always_2d=True)
        assert rate==RATE and entry.shape==(last-first,2) and np.max(np.abs(entry))>.002
        expected_pcm=np.zeros_like(entry)
        for name in ('drums','bass','other'):
            row=next(row for row in sep['stems'] if row['name']==name)
            with sf.SoundFile(row['path']) as reader:
                assert reader.samplerate==RATE and reader.channels==2
                reader.seek(first);stem=reader.read(last-first,dtype='float64',always_2d=True)
            assert stem.shape==entry.shape;expected_pcm+=stem
        assert np.max(np.abs(entry-expected_pcm))<=2e-7,'Prepared entry must contain the full independent accompaniment sum'
        center=(last-first)//2
        assert f.carrier(one_second(entry,center),f.BASSES[index])>.001
        assert f.carrier(one_second(entry,center),f.OTHERS[index])>.002
        assert all(f.carrier(one_second(entry,center),voice)<1e-5 for voice in f.VOICES)
        start_index=beats.index(first)
        for pulse in (8,16,24):
            position=beats[start_index+pulse]-first
            assert f.drum_energy(entry[position-882:position+883,0],f.DRUMS[index])>1e-7
    expected=[s['source']['sha256'] for s in c['sources']]
    assert sorted(owners)==sorted(expected),'Every upload needs a prepared entry; first entry may be unused, not absent'
    packs=[json.loads(p.read_bytes()) for p in folder.glob('components-*.wav.components.json')]
    assert len(packs)==3 and all(p['channels']==6 and p['status']=='complete_test_control' for p in packs)


def test_E2_incoming_instrumentals_are_audible_for_whole_bars(completed):
    c=completed;f=c['f'];clock=c['clock'];ids=clock['ordered_track_ids'];pcm=c['pcm']
    assert len(ids)==3 and clock['input_track_ids']==ids and clock['target_frames']==75*RATE
    originals=[e for e in clock['prepared_events'] if e['asset_kind']=='original']
    assert [e['logical_track_id'] for e in originals]==ids
    boundaries=sorted({0,len(pcm),*[e[k] for e in clock['prepared_events'] for k in ('output_start_frame','output_end_frame')]})
    for a,b in zip(boundaries,boundaries[1:]):
        assert sum(e['output_start_frame']<=a and e['output_end_frame']>=b for e in clock['prepared_events'])<=2
    assert f.carrier(one_second(pcm,(originals[0]['output_start_frame']+originals[0]['output_end_frame'])//2),f.VOICES[0])>.002
    for i,edge in enumerate(clock['transitions'],start=1):
        bars=edge['incoming_intro_bars'];assert 4<=bars<=8 and edge['incoming_intro_beat_count']==4*bars
        beats=edge['shared_beat_frames'];assert len(beats)==4*bars+1
        from fractions import Fraction
        assert edge['common_bpm']==(91 if i==1 else 93)
        assert edge['output_end_frame']-edge['output_start_frame']==round(Fraction(4*bars*60*RATE)/Fraction(str(edge['common_bpm'])))
        incoming=next(e for e in originals if e['logical_track_id']==edge['incoming_track_id'])
        assert incoming['output_start_frame']==edge['output_end_frame'] and incoming['output_end_frame']>incoming['output_start_frame']
        for beat in (8,16,24):
            assert f.carrier(one_second(pcm,beats[beat]),f.OTHERS[i])>.002,'Incoming instrumental must be audible before its original voice'
            assert f.carrier(one_second(pcm,beats[beat]),f.BASSES[i])>.001,'Bass must survive the instrumental transition'
            center=beats[beat];assert f.drum_energy(pcm[center-882:center+883,0],f.DRUMS[i])>1e-7,'Rhythm marker must survive'
        center=(incoming['output_start_frame']+incoming['output_end_frame'])//2
        assert f.carrier(one_second(pcm,center),f.VOICES[i])>.002,'Each incoming original must later participate'


def test_E3_distinct_vocal_owners_and_unknown_tails_refuse(completed,tmp_path):
    c=completed;f=c['f'];clock=c['clock'];pcm=c['pcm']
    originals=[e for e in clock['prepared_events'] if e['asset_kind']=='original']
    boundaries=sorted({e[k] for e in originals for k in ('output_start_frame','output_end_frame')})
    for a,b in zip(boundaries,boundaries[1:]):
        active=[e for e in originals if e['output_start_frame']<=a and e['output_end_frame']>=b]
        assert len(active)<=1,'Dry source-vocal owners must not overlap'
        # Fixed window observations stay wholly within one original-owner interval.
        for center in range(a+RATE,b-RATE+1,RATE):
            measured=[f.carrier(one_second(pcm,center),frequency) for frequency in f.VOICES]
            assert sum(v>.002 for v in measured)<=1,'Two distinct source-vocal markers are audible'
    process,out,err,output,_=launch(f,c['sources'],tmp_path,tail_status='unknown')
    code,value=c['original'].close(process,out,err,tmp_path)
    assert code==2 and value['status']=='unsupported','Unknown wet-tail policy observation must refuse before acceptance'
    assert value['controller_state']['cleanup_complete'] is True
    assert not list(output.rglob('mix.wav')),'Unknown wet tails must never yield playable success'
    core=value['worker_envelope']['core_result']
    assert core['status']=='unsupported' and 'tail' in core.get('reason','').lower()
