"""Prospective connected composed controls; no natural qualification or activation."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
from types import ModuleType

import pytest

HERE=Path(__file__).resolve().parent
CANDIDATE=HERE.parent
ROOT=Path('/workspaces/djai-engine') if sys.platform=='linux' else Path('C:/Users/Opera/Projects/DJAI')
RATE=44100


def hold(path):
    def stamp():
        s=path.lstat()
        assert path.resolve(strict=True)==path and stat.S_ISREG(s.st_mode) and s.st_nlink==1
        parents=[]
        for p in path.parents:
            q=p.lstat();assert p.resolve(strict=True)==p and stat.S_ISDIR(q.st_mode)
            parents.append((str(p),q.st_dev,q.st_ino,q.st_mode))
        return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents))
    first=stamp()
    with path.open('rb') as f:
        q=os.fstat(f.fileno())
        assert (q.st_dev,q.st_ino,q.st_mode,q.st_nlink,q.st_size,q.st_mtime_ns)==first[:6]
        raw=f.read()
        q=os.fstat(f.fileno());assert (q.st_dev,q.st_ino,q.st_mode,q.st_nlink,q.st_size,q.st_mtime_ns)==first[:6]
    assert stamp()==first
    return raw,first


@pytest.fixture(scope='module',autouse=True)
def epoch():
    freeze=CANDIDATE/'SOURCE-FREEZE.json';original=hold(freeze)
    plan=json.loads(original[0]);held={freeze:original}
    members=lambda folder:sorted(p.relative_to(ROOT).as_posix() for p in folder.rglob('*.py'))
    sources=members(ROOT/'src/djai');tests=members(ROOT/'tests')
    own=sorted(p.relative_to(CANDIDATE).as_posix() for p in CANDIDATE.rglob('*.py'))
    assert len(sources)==116 and len(tests)==126
    assert sources==plan['production_members'] and tests==plan['permanent_test_members']
    rows=plan['owned_files']+plan['external_files']
    assert len(rows)==plan['row_count']==len({r['path'] for r in rows})
    assert set(sources+tests)<={r['path'] for r in plan['external_files']}
    assert set(own)<={r['candidate_path'] for r in plan['owned_files']}
    for row in rows:
        p=CANDIDATE/row['candidate_path'] if 'candidate_path' in row else ROOT/row['path']
        proof=hold(p)
        assert (len(proof[0]),hashlib.sha256(proof[0]).hexdigest())==(row['bytes'],row['sha256'])
        held[p]=proof
    try:yield
    finally:
        assert members(ROOT/'src/djai')==sources and members(ROOT/'tests')==tests
        assert sorted(p.relative_to(CANDIDATE).as_posix() for p in CANDIDATE.rglob('*.py'))==own
        for p,proof in held.items():assert hold(p)==proof


@pytest.fixture(scope='module')
def subjects(epoch):
    # Only the mix job and prepared_set are proposed. Every existing dependency
    # is the genuine installed module, avoiding a second SharedJobBudget class.
    name='_prepared_public_candidate';assert name not in sys.modules
    package=ModuleType(name);package.__path__=[str(CANDIDATE/'proposed/src/djai')]
    sys.modules[name]=package
    dependencies=('cache','contracts','engine','mix_instructions','mix_request','scheduled_render',
                  'set_planner','automatic_analysis','performance_contract','technique_selection','mix_execution')
    for dep in dependencies:sys.modules[name+'.'+dep]=importlib.import_module('djai.'+dep)
    job=importlib.import_module(name+'.mix_job');prepared=importlib.import_module(name+'.prepared_set')
    assert Path(job.__file__).resolve()==CANDIDATE/'proposed/src/djai/mix_job.py'
    assert Path(prepared.__file__).resolve()==CANDIDATE/'proposed/src/djai/prepared_set/__init__.py'
    spec=importlib.util.spec_from_file_location('_prepared_public_composition',HERE/'controlled_sources.py')
    fixture=importlib.util.module_from_spec(spec);sys.modules[spec.name]=fixture;spec.loader.exec_module(fixture)
    try:yield job,prepared,fixture
    finally:
        sys.modules.pop(spec.name,None)
        for key in list(sys.modules):
            if key==name or key.startswith(name+'.'):sys.modules.pop(key,None)


def controlled_observation(prepared,f,items,request,reports,folder,*,bars,ordering,tail):
    profiles=[]
    for i,(item,track,report) in enumerate(zip(items,request['tracks'],reports)):
        source=item['source'];assert source['sha256']==track['source_sha256']
        semantic=prepared.C._digest(report)
        value={'schema':'owned-bar-phrase-control-v1','purpose':'control_fixture_only',
            'policy_id':'owned-generated-intro-control-v1','source_sha256':source['sha256'],
            'report_semantic_sha256':semantic,'sample_rate_hz':RATE,'source_frames':source['frames'],
            'beat_unit':'quarter_note','native_bpm':item['bpm'],'meter':{'numerator':4,'denominator':4},
            'source_beat_frames':item['beats'],'bar_beat_indices':list(range(0,len(item['beats']),4)),
            'phrase_bar_spans':[{'start_bar_index':0,'bar_count':8},{'start_bar_index':2,'bar_count':8}],
            'intro_status':'starts_with_known_vocal','coverage':[{'start_frame':0,'end_frame':source['frames'],'status':'independently_composed'}]}
        proof=prepared.a.publish(folder/f'control-{i}.json',value)
        profiles.append({'source_reference':deepcopy(source),'bar_profile_reference':json.loads(prepared.C._buffer(proof)),
            'report_semantic_sha256':semantic,'native_bpm':item['bpm'],'beat_unit':'quarter_note','source_beat_frames':deepcopy(item['beats'])})
    return {'purpose':'independently_composed_TEST_only','profiles':profiles,'entry_bar_indices':[2]*3,
        'entry_kinds':['generate_from_same_track_TEST']*3,'separation_references':[deepcopy(x['separation_reference']) for x in items],
        'mix_bars':bars,'ordering_policy':ordering,
        'vocal_tail_authority':{'schema':'instrumental-entry-vocal-tail-observation-v1','purpose':'TEST_policy_observation_only',
            'status':tail,'source_references':[{k:r['source'][k] for k in ('path','bytes','sha256')} for r in items],
            'wet_effects_invoked':False,'unknown_must_refuse':True},
        'qualification_policy_reference':f.ref(ROOT/'development/generated-intro-audio-tests/qualification-policy.json'),
        'clock_policy_reference':f.ref(ROOT/'development/generated-intro-audio-tests/clock-policy.json'),
        'dj_policy_reference':f.ref(ROOT/'development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json'),
        'backend_reference':{**f.ref('/usr/bin/rubberband'),'version':'3.1.2','capability':'rubberband_offline_timemap',
            'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
            'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'}}


@pytest.fixture(scope='module')
def collection(subjects,tmp_path_factory):
    job,prepared,f=subjects
    from djai.automatic_analysis import LocalAdapters
    from djai.mix_execution import ExecutionContext
    import psutil
    started=time.monotonic();pid=os.getpid();birth=psutil.Process(pid).create_time()
    def supervisor():
        process=psutil.Process(pid);assert process.create_time()==birth and process.is_running()
        assert sum(p.memory_info().rss for p in [process,*process.children(recursive=True)] if p.is_running())<=3072*1024**2
        assert psutil.virtual_memory().available>=256*1024**2
    context=ExecutionContext(started_monotonic=started,deadline_monotonic=started+600,supervisor_guard=supervisor)
    rows=f.make_sources(tmp_path_factory.mktemp('public-composed-originals'));original=f.raw(rows)
    class Unavailable(LocalAdapters):
        def discover(self,branch):return None
    genuine=job.analyze_automatic;calls=[];active={}
    def observed_analysis(path,**kwargs):
        calls.append(str(Path(path).resolve()))
        return genuine(path,**kwargs,adapters=Unavailable())
    def observe(request,reports,folder):
        return controlled_observation(prepared,f,active['items'],request,reports,folder,
            bars=active['bars'],ordering=active['ordering'],tail=active['tail'])
    old_observer=prepared.observe_entry_evidence;job.analyze_automatic=observed_analysis;prepared.observe_entry_evidence=observe
    outcomes={}
    def execute(key,items,bars,ordering,tail):
        assert key not in outcomes and len(outcomes)<3
        active.update(items=items,bars=bars,ordering=ordering,tail=tail)
        before=len(calls)
        result=job.create_mix([r['source']['path'] for r in items],duration_seconds=75,output_root=tmp_path_factory.mktemp(key),execution_context=context)
        assert calls[before:]==[r['source']['path'] for r in items],'Exactly one genuine automatic report per uploaded source'
        assert result['completed_analyses']==3 and len(result['automatic_analysis'])==3 and len(result['map_paths'])==3
        outcomes[key]={'result':result,'items':items,'bars':bars,'context':context}
        return outcomes[key]
    try:
        positive=execute('input-order',rows,8,'input_order','known_no_effects_TEST_only')
        assert positive['result']['status']=='complete_TEST_set'
        yield {'f':f,'rows':rows,'positive':positive,'execute':execute,'outcomes':outcomes}
    finally:
        job.analyze_automatic=genuine;prepared.observe_entry_evidence=old_observer
        assert f.raw(rows)==original
        for row in rows:assert f.ref(row['source']['path'])=={k:row['source'][k] for k in ('path','bytes','sha256')}
        context.guard();context.verify_dependencies()


def audio(outcome):
    import soundfile as sf
    core=outcome['result']['prepared_entry_policy']
    clock=json.loads(Path(core['planning_reference']['path']).read_bytes())
    pcm,rate=sf.read(core['rendered']['path'],dtype='float64',always_2d=True)
    assert rate==RATE and pcm.shape==(75*RATE,2)
    gain=core['rendered']['global_constant_attenuation'];assert 0<gain<=1
    return core,clock,pcm/gain


def one_second(pcm,center):
    first=center-RATE//2;assert first>=0 and first+RATE<=len(pcm)
    return pcm[first:first+RATE,0]


def require_incoming_bass_handoff(outcome,f,core,clock,pcm,edge,index):
    """Inherited TEST9 final-PCM ratio oracle; excludes linear accompaniment gain."""
    import soundfile as sf
    generated=next(e for e in clock['prepared_events'] if e['asset_kind']=='generated_intro' and e['logical_track_id']==edge['incoming_track_id'])
    assets=[json.loads(Path(r['path']).read_bytes()) for r in core['rendered']['asset_references']]
    asset=next(a for a in assets if a['event']['event_id']==generated['event_id'])
    first,last=edge['output_start_frame'],edge['output_end_frame'];length=RATE//4;rows=[]
    with sf.SoundFile(asset['path']) as reader:
        assert reader.channels==6
        for fraction in (Fraction(3,20),Fraction(1,4),Fraction(3,4),Fraction(17,20)):
            center=first+round(fraction*(last-first-1));lo=center-length//2;hi=lo+length
            assert first<=lo<hi<=last
            reader.seek(lo-first);prepared=reader.read(length,dtype='float64',always_2d=True)
            reference=f.carrier(prepared[:,2],f.BASSES[index]);measured=f.carrier(pcm[lo:hi,0],f.BASSES[index])
            low=Fraction(lo-first,last-first-1);high=Fraction(hi-1-first,last-first-1)
            smooth=lambda p:p*p*(3-2*p)
            required=(float(smooth(low))-.015,float(smooth(high))+.015)
            linear=(float(low)-.015,float(high)+.015)
            rows.append({'prepared_bass_amplitude':reference,'observed_ratio':measured/reference if reference>.001 else None,
                'required_smoothstep_bounds':required,'linear_counterfactual_bounds':linear,
                'bands_disjoint':required[1]<linear[0] or linear[1]<required[0]})
    f.save(Path(outcome['result']['output_directory'])/('bass-handoff-'+str(edge['index'])+'.json'),
        {'status':'observed_before_assertions','records':rows,'natural_isolation_claim':False})
    for observed in rows:
        assert observed['prepared_bass_amplitude']>.001 and observed['bands_disjoint']
        lo,hi=observed['required_smoothstep_bounds'];assert lo<=observed['observed_ratio']<=hi


def test_E1_every_source_including_unused_first_has_full_instrumental_entry(collection):
    import numpy as np
    import soundfile as sf
    c=collection;f=c['f'];core,clock,_=audio(c['positive'])
    entries=core['prepared_entry_references'];assert len(entries)==3 and len({x['track_id'] for x in entries})==3
    assert entries[0]['track_id']==clock['ordered_track_ids'][0]
    for entry in entries:
        assert entry['prepared_bar_count']==8 and entry['audible_occurrence_added'] is False
        intro=json.loads(Path(entry['generated_intro_manifest_reference']['path']).read_bytes())
        sep=json.loads(Path(intro['separation_reference']['path']).read_bytes())
        index=next(i for i,row in enumerate(c['rows']) if row['source']['sha256']==sep['source_sha256'])
        row=c['rows'][index];first,last=intro['window']['source_start_frame'],intro['window']['source_end_frame']
        assert row['beats'].index(last)-row['beats'].index(first)==32
        assert intro['included_stems']==['drums','bass','other'] and intro['excluded_stems']==['vocals']
        entry_pcm,rate=sf.read(intro['path'],dtype='float64',always_2d=True)
        assert rate==RATE and entry_pcm.shape==(last-first,2)
        expected=np.zeros_like(entry_pcm)
        for name in ('drums','bass','other'):
            stem=next(x for x in sep['stems'] if x['name']==name)
            with sf.SoundFile(stem['path']) as reader:
                reader.seek(first);expected+=reader.read(last-first,dtype='float64',always_2d=True)
        assert np.max(np.abs(entry_pcm-expected))<=2e-7
        sample=one_second(entry_pcm,(last-first)//2)
        assert f.carrier(sample,f.BASSES[index])>.001 and f.carrier(sample,f.OTHERS[index])>.002
        assert all(f.carrier(sample,v)<1e-5 for v in f.VOICES)
        for beat in (8,16,24):
            at=row['beats'][row['beats'].index(first)+beat]-first
            assert f.drum_energy(entry_pcm[at-882:at+883,0],f.DRUMS[index])>1e-7


def test_E2_complete_eight_bar_incoming_components_and_later_originals(collection):
    c=collection;f=c['f'];core,clock,pcm=audio(c['positive'])
    assert core['completed_analyses']==3 and len(clock['prepared_events'])==5
    originals=[x for x in clock['prepared_events'] if x['asset_kind']=='original']
    for edge in clock['transitions']:
        bars=edge['incoming_intro_bars'];assert bars==8 and edge['incoming_intro_beat_count']==4*bars
        beats=edge['shared_beat_frames'];assert len(beats)==4*bars+1
        assert edge['output_end_frame']-edge['output_start_frame']==round(Fraction(4*bars*60*RATE)/Fraction(str(edge['common_bpm'])))
        incoming=next(x for x in originals if x['logical_track_id']==edge['incoming_track_id'])
        index=clock['input_track_ids'].index(edge['incoming_track_id'])
        assert incoming['output_start_frame']==edge['output_end_frame']
        for beat in (bars,2*bars,3*bars):
            sample=one_second(pcm,beats[beat])
            assert f.carrier(sample,f.BASSES[index])>.001 and f.carrier(sample,f.OTHERS[index])>.002
            at=beats[beat];assert f.drum_energy(pcm[at-882:at+883,0],f.DRUMS[index])>1e-7
        assert f.carrier(one_second(pcm,(incoming['output_start_frame']+incoming['output_end_frame'])//2),f.VOICES[index])>.002
        require_incoming_bass_handoff(c['positive'],f,core,clock,pcm,edge,index)


def test_E3_distinct_dry_voice_owners_and_unknown_wet_tails_refuse(collection):
    c=collection;f=c['f'];_,clock,pcm=audio(c['positive'])
    core=c['positive']['result']['prepared_entry_policy']
    tail=json.loads(Path(core['vocal_tail_decision_reference']['path']).read_bytes())
    assert tail['status']=='known_dry_TEST_only' and tail['natural_vocal_quality']=='unknown'
    events=[e for e in clock['prepared_events'] if e['asset_kind']=='original']
    boundaries=sorted({e[k] for e in events for k in ('output_start_frame','output_end_frame')})
    for first,last in zip(boundaries,boundaries[1:]):
        assert sum(e['output_start_frame']<=first and e['output_end_frame']>=last for e in events)<=1
        for center in range(first+RATE,last-RATE+1,RATE):
            assert sum(f.carrier(one_second(pcm,center),v)>.002 for v in f.VOICES)<=1
    unknown=c['execute']('unknown-tail',c['rows'],8,'input_order','unknown')['result']
    assert unknown['status']=='unsupported' and 'tail' in unknown['planning']['reason'].lower()
    assert not list(Path(unknown['output_directory']).rglob('mix.wav'))
    assert unknown['prepared_entry_policy']['refuse_playable_output'] is True


def test_E4_reordered_first_preparation_and_four_complete_bar_transition(collection):
    c=collection;f=c['f'];out=c['execute']('reordered',list(reversed(c['rows'])),4,'ascending_native_bpm','known_no_effects_TEST_only')
    assert out['result']['status']=='complete_TEST_set'
    core,clock,pcm=audio(out)
    request=json.loads(Path(out['result']['request_path']).read_bytes())
    first=next(t for t in request['tracks'] if t['source_sha256']==c['rows'][0]['source']['sha256'])
    assert clock['ordered_track_ids'][0]==first['track_id'] and clock['ordered_track_ids']!=clock['input_track_ids']
    assert core['prepared_entry_references'][0]['track_id']==first['track_id']
    assert len(core['prepared_entry_references'])==3
    for edge in clock['transitions']:
        assert edge['incoming_intro_bars']==4 and len(edge['shared_beat_frames'])==17
        incoming=next(e for e in clock['prepared_events'] if e['asset_kind']=='original' and e['logical_track_id']==edge['incoming_track_id'])
        track=next(t for t in request['tracks'] if t['track_id']==edge['incoming_track_id'])
        index=next(i for i,r in enumerate(c['rows']) if r['source']['sha256']==track['source_sha256'])
        for beat in (4,8,12):
            sample=one_second(pcm,edge['shared_beat_frames'][beat])
            assert f.carrier(sample,f.BASSES[index])>.001 and f.carrier(sample,f.OTHERS[index])>.002
        assert f.carrier(one_second(pcm,(incoming['output_start_frame']+incoming['output_end_frame'])//2),f.VOICES[index])>.002
        require_incoming_bass_handoff(out,f,core,clock,pcm,edge,index)


@pytest.fixture
def inventory_subjects(epoch, tmp_path, monkeypatch):
    # Software admission controls use the proposed guard bodies themselves.
    # No child inference, mix render or controller completion is claimed here.
    root=tmp_path/'inventory-root';src=root/'src/djai';src.mkdir(parents=True)
    for base in (ROOT/'src/djai',CANDIDATE/'proposed/src/djai'):
        for original in sorted(base.rglob('*.py')):
            target=src/original.relative_to(base);target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(original.read_bytes())
    assert len(list(src.rglob('*.py')))==128
    assert len(list((ROOT/'src/djai').rglob('*.py')))==116
    name='_prepared_guard_candidate';assert name not in sys.modules
    package=ModuleType(name);package.__path__=[str(CANDIDATE/'proposed/src/djai')]
    package.__version__=importlib.import_module('djai').__version__;sys.modules[name]=package
    for dep in ('audio','cache','performance_contract','pyin_frontend','automatic_analysis'):
        sys.modules[name+'.'+dep]=importlib.import_module('djai.'+dep)
    jobs=importlib.import_module(name+'.jobs')
    execution=importlib.import_module(name+'.mix_execution')
    controller=importlib.import_module(name+'.mix_controller')
    for subject in (jobs,controller):monkeypatch.setattr(subject,'ROOT',root)
    monkeypatch.setattr(importlib.import_module('djai.audio'),'ROOT',root)
    frontend=importlib.import_module('djai.pyin_frontend')
    monkeypatch.setattr(frontend,'capture_implementation_sources',lambda:[])
    monkeypatch.setattr(frontend,'verify_implementation_sources',lambda rows: None if rows==[] else (_ for _ in ()).throw(ValueError('Unexpected pitch rows')))
    monkeypatch.setattr(controller,'executable',lambda name:sys.executable)
    for subject in (jobs,execution,controller):
        assert Path(subject.__file__).resolve()==CANDIDATE/'proposed/src/djai'/Path(subject.__file__).name
    try:yield root,controller,jobs,execution
    finally:
        for key in list(sys.modules):
            if key==name or key.startswith(name+'.'):sys.modules.pop(key,None)


def inventory_fault(root, kind):
    leaf=root/'src/djai/prepared_set/render_set.py'
    raw=leaf.read_bytes();before=leaf.stat().st_ino
    if kind=='same_bytes_foreign':
        replacement=leaf.with_name('replacement.txt');replacement.write_bytes(raw)
        os.replace(replacement,leaf);assert leaf.stat().st_ino!=before and leaf.read_bytes()==raw
    elif kind=='mutated_bytes':leaf.write_bytes(raw+b'\n# changed after original capture\n')
    elif kind=='late_member':
        leaf=leaf.with_name('late_dependency.py');leaf.write_text('ADDED_AFTER_CAPTURE=True\n')
    else:raise AssertionError(kind)
    return leaf,hold(leaf)


def make_inventory_controller(root, module, index):
    paths=[root/f'upload-{index}-{i}.bin' for i in range(2)]
    for i,path in enumerate(paths):path.write_bytes(bytes([i+1])*32)
    return module.MixController(paths,duration_seconds=75,output_root=root/f'outputs-{index}')


def test_G1_recursive_controller_original_archive_and_late_launch_refusal(inventory_subjects, monkeypatch):
    root,controller,jobs,execution=inventory_subjects
    for i,kind in enumerate(('same_bytes_foreign','mutated_bytes','late_member')):
        # Each loop restores the declared tree; only the original guard owns its proof.
        nested=root/'src/djai/prepared_set/render_set.py'
        original=nested.read_bytes();late=nested.with_name('late_dependency.py')
        ctl=make_inventory_controller(root,controller,i);fired=[];launches=[]
        genuine_guard=ctl._guard
        def guard():
            genuine_guard()
            if 'worker_launch_path' in ctl._state and not fired:
                fired.append(inventory_fault(root,kind))
        monkeypatch.setattr(ctl,'_guard',guard)
        monkeypatch.setattr(controller.subprocess,'Popen',lambda *args,**kwargs: launches.append(args) or (_ for _ in ()).throw(AssertionError('Invalid source reached Popen')))
        ctl._run()
        assert fired and not launches and ctl._state['status']=='failed'
        rows=json.loads(ctl._source_inventory_authority)
        assert len(rows)==128 and {r['name'] for r in rows}=={p.relative_to(root/'src/djai').as_posix() for p in (root/'src/djai').rglob('*.py') if p!=late}
        assert len({r['archive_path'] for r in rows})==128
        assert {'__init__.py','prepared_set/__init__.py'}<={r['name'] for r in rows}
        for row in rows:
            assert Path(row['archive_path']).read_bytes()==(CANDIDATE/'proposed/src/djai'/row['name']).read_bytes() if (CANDIDATE/'proposed/src/djai'/row['name']).is_file() else Path(row['archive_path']).read_bytes()==(ROOT/'src/djai'/row['name']).read_bytes()
        leaf,foreign=fired[0];assert hold(leaf)==foreign
        if late.exists():late.unlink()
        nested.write_bytes(original)


def test_G2_supervised_worker_refuses_nested_original_changes_after_observer(inventory_subjects, monkeypatch):
    root,controller,jobs,execution=inventory_subjects
    for i,kind in enumerate(('same_bytes_foreign','mutated_bytes','late_member')):
        nested=root/'src/djai/prepared_set/render_set.py';original=nested.read_bytes();late=nested.with_name('late_dependency.py')
        path=root/f'worker-source-{i}.bin';path.write_bytes(b'original-source')
        monkeypatch.setattr(jobs,'probe',lambda path:{'duration_seconds':1})
        fired=[]
        class Process:
            pid=os.getpid();returncode=0
            def poll(self):return 0
        def launch(command,**kwargs):
            request=json.loads(Path(command[-1]).read_text());destination=Path(request['destination'])
            jobs.atomic_json(destination/'pitch.json',{'status':'complete','source_sha256':request['source_sha256']})
            return Process()
        class Observer:
            def __init__(self,process):self.owned={os.getpid():0}
            def discover(self,**kwargs):pass
            def rss(self):
                if not fired:fired.append(inventory_fault(root,kind))
                return 0
            def stop(self):pass
        monkeypatch.setattr(jobs.subprocess,'Popen',launch);monkeypatch.setattr(jobs,'_ObservedTree',Observer)
        with pytest.raises(jobs.WorkerIntegrityError):
            jobs.run_worker(path,root/f'worker-output-{i}',module='djai.pitch_worker',result_name='pitch.json',parameters={},timeout_seconds=45,memory_mib=3072)
        leaf,foreign=fired[0];assert hold(leaf)==foreign
        status=json.loads(next((root/f'worker-output-{i}').rglob('job-status.json')).read_text())
        assert status['status']=='failed' and status['cleanup_complete'] is True
        assert not list((root/f'worker-output-{i}').rglob('pitch.json'))
        if late.exists():late.unlink()
        nested.write_bytes(original)


def test_G3_launch_context_final_clock_preserves_nested_original_authority(inventory_subjects, monkeypatch):
    root,controller,jobs,execution=inventory_subjects
    for i,kind in enumerate(('same_bytes_foreign','mutated_bytes','late_member')):
        nested=root/'src/djai/prepared_set/render_set.py';original=nested.read_bytes();late=nested.with_name('late_dependency.py')
        ctl=make_inventory_controller(root,controller,100+i);ctl._started=time.monotonic();ctl._capture_provenance()
        started=time.monotonic()
        launch={'launch_schema_version':'1.0','paths':[str(p) for p in ctl.paths], 'output_root':str(ctl.worker_root),
            'execution':{'policy_version':execution.EXECUTION_POLICY,'started_monotonic':started,'deadline_monotonic':started+600,
            'memory_mib':3072,'available_floor_mib':256,'worker_root':str(ctl.worker_root),
            'supervisor_pid':os.getpid(),'supervisor_birth':controller.psutil.Process().create_time(),
            'source_identities':deepcopy(ctl._sources),'implementation':deepcopy(ctl._state['implementation'])}}
        launchpath=ctl.folder/'worker-launch.json';controller.atomic_json(launchpath,launch)
        context,retained=execution.ExecutionContext.from_launch(launchpath,controller.file_hash(launchpath))
        assert retained==launch and len(retained['execution']['implementation']['source_inventory'])==128
        calls=[];fired=[]
        def clock():
            calls.append(1)
            if len(calls)==2:fired.append(inventory_fault(root,kind))
            return started+1
        context.clock=clock
        with pytest.raises(jobs.WorkerIntegrityError):context.verify_dependencies()
        assert len(calls)==2 and fired
        leaf,foreign=fired[0];assert hold(leaf)==foreign
        if late.exists():late.unlink()
        nested.write_bytes(original)
