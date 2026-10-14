"""Prospective genuine private create_mix controls; never natural eligibility."""
from copy import deepcopy
from fractions import Fraction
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
RATE=44100


def stamp(path):
    s=path.lstat()
    assert path.resolve()==path and not path.is_symlink() and stat.S_ISREG(s.st_mode) and s.st_nlink==1
    parents=[]
    for q in path.parents:
        t=q.lstat();assert q.resolve()==q and not q.is_symlink() and stat.S_ISDIR(t.st_mode)
        parents.append((str(q),t.st_dev,t.st_ino,t.st_mode))
    return s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents)


@pytest.fixture(scope='module',autouse=True)
def source_epoch():
    path=HERE/'SOURCE-PROPORTIONAL-PRESENCE-SUCCESSOR-FREEZE.json';original=stamp(path);raw=path.read_bytes();assert stamp(path)==original
    freeze=json.loads(raw);rows=freeze['owned_files']+freeze['external_files'];held={}
    members=lambda folder:sorted(p.relative_to(ROOT).as_posix() for p in folder.rglob('*.py'))
    source=members(ROOT/'src/djai');tests=members(ROOT/'tests');own=members(HERE)
    assert len(source)==116 and source==freeze['production_source_members']
    assert len(tests)==126 and tests==freeze['permanent_test_members']
    assert set(source+tests+own)<=set(r['path'] for r in rows)
    for row in rows:
        leaf=ROOT/row['path'];physical=stamp(leaf);body=leaf.read_bytes()
        assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256']) and stamp(leaf)==physical
        held[leaf]=(body,physical)
    try:yield
    finally:
        assert members(ROOT/'src/djai')==source and members(ROOT/'tests')==tests and members(HERE)==own
        for leaf,(body,physical) in held.items():assert leaf.read_bytes()==body and stamp(leaf)==physical
        assert path.read_bytes()==raw and stamp(path)==original


@pytest.fixture(scope='module')
def f(source_epoch):
    name='_prepared_entry_owned_fixtures';assert name not in sys.modules
    spec=importlib.util.spec_from_file_location(name,HERE/'fixtures.py');value=importlib.util.module_from_spec(spec)
    sys.modules[name]=value;spec.loader.exec_module(value)
    try:yield value
    finally:sys.modules.pop(name,None)


@pytest.fixture(scope='module')
def sources(f,tmp_path_factory):
    rows=f.make_sources(tmp_path_factory.mktemp('prepared-entry-sources'));original=f.raw(rows)
    try:yield rows
    finally:
        assert f.raw(rows)==original
        for row in rows:assert f.ref(row['source']['path'])=={k:row['source'][k] for k in ('path','bytes','sha256')}


def launch(f,rows,folder,*,mix_bars,tail_status):
    descriptor={'schema':'adjacent-set-subprocess-owned-TEST-control-v1',
        'purpose':'independently_composed_TEST_only','optional_discovery':'explicitly_unavailable_TEST_only',
        'render_control':True,'pause_parent_admission':False,'pause_final_publication':False,'mix_bars':mix_bars,
        'items':deepcopy(rows),'vocal_tail_authority':{'schema':'instrumental-entry-vocal-tail-observation-v1',
            'status':tail_status,'purpose':'TEST_policy_observation_only',
            'source_references':[{k:r['source'][k] for k in ('path','bytes','sha256')} for r in rows],
            'wet_effects_invoked':False,'unknown_must_refuse':True},
        'qualification_policy_reference':f.ref(ROOT/'development/generated-intro-audio-tests/qualification-policy.json'),
        'clock_policy_reference':f.ref(ROOT/'development/generated-intro-audio-tests/clock-policy.json'),
        'dj_policy_reference':f.ref(ROOT/'development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json'),
        'backend_reference':{**f.ref('/usr/bin/rubberband'),'version':'3.1.2','capability':'rubberband_offline_timemap',
            'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
            'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'}}
    control=f.save(folder/'TEST-control.json',descriptor);output=folder/'jobs';output.mkdir()
    request={'schema':'adjacent-set-subprocess-controller-request-v1','paths':[r['source']['path'] for r in rows],
        'duration_seconds':75.,'instructions':None,'output_root':str(output),'test_reference':control,
        'cancel_path':str(folder/'cancel-request')}
    ref=f.save(folder/'request.json',request)
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src'),OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1')
    out=(folder/'controller-stdout.json').open('wb');err=(folder/'controller-stderr.txt').open('wb')
    process=subprocess.Popen([sys.executable,'-B',str(HERE/'controller.py'),'--request',ref['path'],'--sha256',ref['sha256']],
        cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err)
    return process,out,err,output,request


def close(process,out,err,folder):
    try:
        code=process.wait(timeout=580)
    finally:
        if process.poll() is None:
            (folder/'cancel-request').touch()
            try:process.wait(timeout=20)
            except subprocess.TimeoutExpired:process.kill();process.wait()
        out.close();err.close()
    value=json.loads((folder/'controller-stdout.json').read_bytes())
    return code,value


@pytest.fixture(scope='module',params=(4,8))
def completed(f,sources,tmp_path_factory,request):
    bars=request.param;rows=sources if bars==4 else list(reversed(sources))
    folder=tmp_path_factory.mktemp('prepared-entry-positive-'+str(bars))
    process,out,err,output,req=launch(f,rows,folder,mix_bars=bars,tail_status='known_no_effects_TEST_only')
    code,value=close(process,out,err,folder)
    assert code==0 and value['status']=='complete_TEST_set','Must reach genuine PCM before policy credit'
    envelope=value['worker_envelope'];core=envelope['core_result']
    assert envelope['execution']['supervisor_pid']==process.pid!=os.getpid()
    assert envelope['execution']['worker_pid'] not in (process.pid,os.getpid())
    assert envelope['execution']['deadline_monotonic']==envelope['execution']['started_monotonic']+600.
    assert value['controller_state']['cleanup_complete'] is True and len(core['map_references'])==2
    clock=json.loads(Path(core['planning_reference']['path']).read_bytes())
    import soundfile as sf
    pcm,rate=sf.read(core['rendered']['path'],dtype='float64',always_2d=True)
    assert rate==RATE and pcm.shape==(75*RATE,2)
    gain=core['rendered']['global_constant_attenuation'];assert 0<gain<=1
    return {'f':f,'sources':rows,'folder':folder,'core':core,'clock':clock,'pcm':pcm/gain,'bars':bars,'output':output}


def one_second(pcm,center):
    assert center-RATE//2>=0 and center+RATE//2<=len(pcm)
    return pcm[center-RATE//2:center-RATE//2+RATE,0]


def test_P1_every_upload_prepared_generated_or_reused_once(completed):
    import numpy as np
    import soundfile as sf
    c=completed;f=c['f'];core=c['core'];entries=core['prepared_entry_references']
    assert len(entries)==2 and len({e['track_id'] for e in entries})==2
    assert {e['original_source_reference']['sha256'] for e in entries}=={r['source']['sha256'] for r in c['sources']}
    assert sorted(e['entry_kind'] for e in entries)==['generate_from_same_track_TEST','reuse_existing_clean_TEST']
    for entry in entries:
        assert entry['prepared_bar_count']==8 and entry['audible_occurrence_added'] is False
        packed=json.loads(Path(entry['component_manifest_reference']['path']).read_bytes());window=packed['window']
        first,last=window['source_start_frame'],window['source_end_frame']
        row=next(r for r in c['sources'] if r['source']['sha256']==entry['original_source_reference']['sha256'])
        assert row['beats'].index(last)-row['beats'].index(first)==32
        pcm,rate=sf.read(packed['path'],dtype='float64',always_2d=True)
        assert rate==RATE and pcm.shape==(last-first,6) and packed['normalization_applied'] is False
        if entry['entry_kind']=='reuse_existing_clean_TEST':
            assert entry['generated_intro_manifest_reference'] is None and packed['added_stereo_prefix'] is False
            with sf.SoundFile(row['source']['path']) as reader:
                reader.seek(first);original=reader.read(last-first,dtype='float64',always_2d=True)
            sep=json.loads(Path(row['separation_reference']['path']).read_bytes());expected=[]
            for name in ('drums','bass','other','vocals'):
                stem=next(r for r in sep['stems'] if r['name']==name)
                with sf.SoundFile(stem['path']) as reader:
                    reader.seek(first);expected.append(reader.read(last-first,dtype='float64',always_2d=True))
            assert np.array_equal(pcm,np.concatenate(expected[:3],axis=1))
            assert not np.any(expected[3]) and np.max(np.abs(original-sum(expected[:3])))<=2e-7
            assert [r['name'] for r in packed['component_references']]==['drums','bass','other']
            assert packed['selected_vocal_samples_identically_zero'] is True
            assert packed['separation_reference']==row['separation_reference']
        else:
            intro=json.loads(Path(entry['generated_intro_manifest_reference']['path']).read_bytes())
            assert intro['included_stems']==['drums','bass','other'] and intro['excluded_stems']==['vocals']
            expected=[];sep=json.loads(Path(row['separation_reference']['path']).read_bytes())
            for name in ('drums','bass','other'):
                stem=next(r for r in sep['stems'] if r['name']==name)
                with sf.SoundFile(stem['path']) as reader:
                    reader.seek(first);expected.append(reader.read(last-first,dtype='float64',always_2d=True))
            assert np.array_equal(pcm,np.concatenate(expected,axis=1))
            prepared,rate=sf.read(intro['path'],dtype='float64',always_2d=True)
            assert np.max(np.abs(prepared-sum(expected)))<=2e-7
    assert len(list(Path(core['output_directory']).glob('intro-*.wav')))==1


def test_P2_complete_bar_mix_and_reuse_without_doubled_prefix(completed):
    import soundfile as sf
    c=completed;clock=c['clock'];rows=c['sources'];edge=clock['transitions'][0];bars=c['bars']
    assert edge['incoming_intro_bars']==bars and edge['incoming_intro_beat_count']==4*bars
    assert len(edge['shared_beat_frames'])==4*bars+1
    assert edge['output_end_frame']-edge['output_start_frame']==round(Fraction(4*bars*60*RATE,91))
    events=clock['prepared_events'];originals=[e for e in events if e['asset_kind']=='original']
    assert len(events)==3 and [e['logical_track_id'] for e in originals]==clock['ordered_track_ids']
    incoming=originals[1];assert incoming['output_start_frame']==edge['output_end_frame']
    if rows[1]['entry_kind']=='reuse_existing_clean_TEST':
        assert incoming['original_source_start_frame']==rows[1]['beats'][4*bars]
    else:assert incoming['original_source_start_frame']==rows[1]['beats'][8]
    generated=next(e for e in events if e['asset_kind']=='generated_intro')
    assert generated['clock_inputs']['prepared_entry_bar_window']['bar_count']==8
    assert generated['source_to_output_keyframes'][-1]['source_frame']==rows[1]['beats'][4*bars]-rows[1]['beats'][0]
    for key in ('sample_rate_hz','target_frames'):assert clock[key]=={'sample_rate_hz':RATE,'target_frames':75*RATE}[key]
    # Independent original-source carrier identities, measured from final PCM inside the overlap.
    index=0 if rows[1]['bpm']==90 else 1
    for pulse in (bars,2*bars,3*bars):
        center=edge['shared_beat_frames'][pulse]
        assert c['f'].carrier(one_second(c['pcm'],center),c['f'].OTHERS[index])>.002
        assert c['f'].carrier(one_second(c['pcm'],center),c['f'].BASSES[index])>.001
        assert c['f'].drum_energy(c['pcm'][center-882:center+883,0],c['f'].DRUMS[index])>1e-7
    # Independent acoustic carrier ratio in FINAL mixed PCM. The denominator is
    # the actually stretched incoming bass channel, not a declared gain flag.
    asset_rows=[json.loads(Path(r['path']).read_bytes()) for r in c['core']['rendered']['asset_references']]
    bass_asset=next(a for a in asset_rows if a['event']['event_id']==generated['event_id'])
    observations=[];length=RATE//4;start=edge['output_start_frame'];end=edge['output_end_frame']
    with sf.SoundFile(bass_asset['path']) as reader:
        assert reader.channels==6
        for fraction in (Fraction(3,20),Fraction(1,4),Fraction(3,4),Fraction(17,20)):
            center=start+round(fraction*(end-start-1));lo=center-length//2;hi=lo+length
            assert start<=lo<hi<=end
            reader.seek(lo-start);prepared=reader.read(length,dtype='float64',always_2d=True)
            reference=c['f'].carrier(prepared[:,2],c['f'].BASSES[index])
            measured=c['f'].carrier(c['pcm'][lo:hi,0],c['f'].BASSES[index])
            low=Fraction(lo-start,end-start-1);high=Fraction(hi-1-start,end-start-1)
            smooth=lambda p:p*p*(3-2*p)
            tolerance=.015
            required=(float(smooth(low))-tolerance,float(smooth(high))+tolerance)
            linear=(float(low)-tolerance,float(high)+tolerance)
            observations.append({'source_frequency_hz':c['f'].BASSES[index],
                'output_start_frame':lo,'output_end_frame':hi,'entry_kind':rows[1]['entry_kind'],
                'prepared_bass_amplitude':reference,'final_bass_amplitude':measured,
                'observed_ratio':measured/reference if reference>.001 else None,
                'required_smoothstep_bounds':required,'linear_other_counterfactual_bounds':linear,
                'bands_disjoint':required[1]<linear[0] or linear[1]<required[0],
                'ratio_absolute_allowance':tolerance,'asset_reference':c['f'].ref(bass_asset['path'])})
    c['f'].save(c['folder']/'final-pcm-bass-handoff-observations.json',{
        'schema':'owned-TEST-final-pcm-bass-handoff-observation-v1','status':'observed_before_assertions',
        'final_mix_reference':{k:c['core']['rendered'][k] for k in ('path','bytes','sha256')},
        'global_attenuation_removed':c['core']['rendered']['global_constant_attenuation'],
        'records':observations,'natural_bass_isolation_claim':False})
    for observed in observations:
        assert observed['prepared_bass_amplitude']>.001,'Actual incoming bass channel must be nonzero'
        assert observed['bands_disjoint'],'Oracle must distinguish linear accompaniment gain from bass handoff'
        lo,hi=observed['required_smoothstep_bounds']
        assert lo<=observed['observed_ratio']<=hi,'Final PCM incoming bass must follow the independently bounded handoff'


def test_P3_one_dry_vocal_owner_and_live_source_reports(completed):
    c=completed;core=c['core'];clock=c['clock'];originals=[e for e in clock['prepared_events'] if e['asset_kind']=='original']
    for left,right in zip(originals,originals[1:]):assert left['output_end_frame']==right['output_start_frame']
    for center in range(RATE,len(c['pcm'])-RATE,RATE):
        measured=[c['f'].carrier(one_second(c['pcm'],center),frequency) for frequency in c['f'].VOICES]
        assert sum(v>.002 for v in measured)<=1,'No two distinct fixture voices may be audible together'
    for event,source in zip(originals,c['sources']):
        index=0 if source['bpm']==90 else 1
        measured=[c['f'].carrier(one_second(c['pcm'],center),c['f'].VOICES[index])
            for center in range(max(RATE,event['output_start_frame']+RATE),event['output_end_frame']-RATE,RATE)]
        assert max(measured,default=0)>.002,'Every original later dry voice must genuinely participate'
    for row,source,closure in zip(core['map_references'],c['sources'],core['automatic_closures']):
        report=json.loads(Path(row['path']).read_bytes())
        assert report['source']['path']==source['source']['path'] and report['source']['sha256']==source['source']['sha256']
        assert closure['source_sha256']==source['source']['sha256']
    tail=json.loads(Path(core['vocal_tail_decision_reference']['path']).read_bytes())
    assert tail['status']=='known_dry_TEST_only' and tail['natural_vocal_quality']=='unknown'


def test_P4_unknown_wet_tail_refuses_without_playable_output(f,sources,tmp_path):
    process,out,err,output,_=launch(f,sources,tmp_path,mix_bars=4,tail_status='unknown')
    code,value=close(process,out,err,tmp_path)
    assert code==2 and value['status']=='unsupported' and value['controller_state']['cleanup_complete'] is True
    core=value['worker_envelope']['core_result'];assert core['status']=='unsupported' and 'tail' in core['reason'].lower()
    assert not list(output.rglob('mix.wav'))


def test_P5_natural_profiles_cannot_be_minted_by_caller_flags(completed):
    c=completed;core=c['core'];request=json.loads(Path(core['request_reference']['path']).read_bytes())
    reports=[json.loads(Path(r['path']).read_bytes()) for r in core['map_references']]
    name='_prepared_entry_natural_interface';assert name not in sys.modules
    spec=importlib.util.spec_from_file_location(name,HERE/'natural_profile.py');module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    value=module.observe_natural_profile_requirements(request,reports,receipts={'status':'qualified','purpose':'natural','meter':4})
    assert value['status']=='unsupported' and value['receipt_validator_admitted'] is False
    assert value['TEST_profile_promotion_allowed'] is False and value['production_activation'] is False
    assert all(r['status']=='unknown' and len(r['required_receipts'])==5 for r in value['tracks'])
    saved=json.loads(Path(core['automatic_decision_reference']['path']).read_bytes())
    assert saved['status']=='unsupported' and saved['natural_profile_requirements']==module.observe_natural_profile_requirements(request,reports)
