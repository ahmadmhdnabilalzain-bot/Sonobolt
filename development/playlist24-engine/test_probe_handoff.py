"""Four software controls with explicit synthetic I/O seams, cloud-only.

The connected seam does not claim a real WAV/MP3 encoding or musical result.
Real saved-media reconstruction is a separate guarded cloud diagnostic.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from types import ModuleType,SimpleNamespace

import numpy as np
import pytest

HERE=Path(__file__).resolve().parent


def load():
    spec=importlib.util.spec_from_file_location('independent_probe_handoff',HERE/'probe_handoff.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,sort_keys=True),encoding='utf8')


def fake_canonical(monkeypatch,*,gain=None,sweep=None,match=None,quality=None):
    audio=ModuleType('djai.intro_audio');audio.apply_uniform_output_gain=gain or (lambda v,g,**k:(np.asarray(v,dtype=np.float64)*g).astype(np.float32))
    audio.source_drum_sweep=sweep or (lambda *a,**k:None)
    preparation=ModuleType('djai.intro_preparation');preparation.match_intro_levels=match or (lambda *a,**k:None)
    package=ModuleType('djai');package.__path__=[]
    monkeypatch.setitem(sys.modules,'djai',package)
    monkeypatch.setitem(sys.modules,'djai.intro_audio',audio)
    monkeypatch.setitem(sys.modules,'djai.intro_preparation',preparation)
    if quality is not None:monkeypatch.setitem(sys.modules,'djai.quality',quality)


def test_meter_context_uses_exact_legacy_windows_without_promoting_advisory_or_missing_values():
    P=load();cue=10.;rows=[]
    for t,m,s in ((9.87,-99.,-99.),(9.9,-25.,-21.),(10.,-33.6,-23.7),
                  (10.39,80.,80.),(10.4,-19.4,-24.),(10.51,70.,70.),(13.,-20.,-23.8),(13.13,80.,80.)):
        rows.append({'time_seconds':t,'momentary_lufs':m,'short_term_lufs':s})
    meter={'method':'synthetic continuous meter','source_sha256':'a'*64,'frames':rows};before=copy.deepcopy(meter)
    report=P.meter_context(meter,441000)
    assert report['momentary_delta_lu']==pytest.approx(14.2) and report['short_term_delta_lu']==pytest.approx(-.1)
    assert report['momentary_observations']['before']['time_seconds']==10.
    assert report['momentary_observations']['after']['time_seconds']==10.4
    assert report['short_term_observations']['after']['time_seconds']==13.
    assert report['acceptance_decision'] is False and report['continuous_meter_source_sha256']=='a'*64 and meter==before
    for row in meter['frames']:row['momentary_lufs']=row['short_term_lufs']=None
    missing=P.meter_context(meter,441000)
    assert missing['momentary_delta_lu'] is None and missing['short_term_delta_lu'] is None
    assert 'momentary_observations' not in missing and missing['acceptance_decision'] is False
    assert all(P.finite(x) is None for x in (True,False,'-20',float('nan'),float('inf')))


def test_reconstruction_requires_exact_recorded_bed_helpers_gain_and_complete_output_clock(monkeypatch,tmp_path):
    P=load();source=np.full((24,2),.125,np.float32);arrays={name:source.copy() for name in ('source','drums','other','vocals')}
    base=np.full((8,2),.0625,np.float32);raw_source=np.full((32,2),.125,np.float32)
    pcm=lambda a:hashlib.sha256(np.asarray(a,dtype='<f4').tobytes()).hexdigest()
    recorded={'cue':{'cue_source_frame':6,'pickup_frames':0},'donor':{'source_start_frame':0,'source_end_frame':8,'bar_offsets_frames':[0,2,4,6,8],'repeat':2},
        'construction':{'final_bar_start_frame':4},'effect':{'kind':'source-effect'},'levels':{'gain':1},'junction':{'same':True},
        'outro_effect':{'kind':'tail-effect'},'outro_selection':{'entry_frame':16,'previous_bar_frame':12,'end_fade_frames':0},
        'outro_join':{'bed_PCM_sha256':pcm(base)},'output_frames':34,'mastering':{'applied_gain_linear':.5}}
    calls=[]
    I=SimpleNamespace(pair_intro=lambda *a:(base.copy(),copy.deepcopy(recorded['construction'])),
        join_pair=lambda *a:(np.concatenate((base,source)),copy.deepcopy(recorded['junction'])))
    def assemble(*a,**kwargs):calls.append(kwargs);return raw_source.copy(),copy.deepcopy(recorded['outro_join'])
    O=SimpleNamespace(pcm_hash=pcm,assemble_outro=assemble)
    G=SimpleNamespace(verify_reused_source=lambda repo:None,
        select_vocal_cue=lambda *a:copy.deepcopy(recorded['cue']),select_donor=lambda *a:copy.deepcopy(recorded['donor']),
        load_adapter=lambda repo,name:I if name=='mvsep-intro-loop' else O)
    monkeypatch.setattr(P,'local',lambda name:G)
    def sweep(d,r,n,final):return np.zeros((n,2),np.float32),copy.deepcopy(recorded['effect'] if final else recorded['outro_effect'])
    fake_canonical(monkeypatch,sweep=sweep,match=lambda b,e,*a,**k:(b,e,copy.deepcopy(recorded['levels'])))
    grid={'downbeat_frames':[0,4,8,12,16,20]}
    result=P.reconstruct(arrays,recorded,grid,tmp_path)
    expected=np.concatenate((base,raw_source[6:]))*.5
    assert np.array_equal(result['mastered'],expected) and result['bed_PCM_sha256']==pcm(base)
    assert result['offsets']==[0,2,4,6,8,10,12,14,16] and result['output_entry']==18
    assert calls[0]['observed_downbeats_frames']==grid['downbeat_frames'] and calls[0]['end_fade_frames']==0
    for field,value,reason in (('output_frames',35,'handoff_original_output_clock_changed'),
                              ('outro_join',{'bed_PCM_sha256':'0'*64},'handoff_exact_recorded_matched_bed_not_reproduced')):
        bad=copy.deepcopy(recorded);bad[field]=value
        with pytest.raises(ValueError,match='^'+reason+'$'):P.reconstruct(arrays,bad,grid,tmp_path)


def probe_seam(monkeypatch,tmp_path,*,fault=None):
    P=load();rate=P.RATE;frames=rate*10;entry=rate*8;width=rate//2;previous=entry-width
    cue=rate//20;bedframes=width*8;outentry=bedframes+entry-cue;outframes=bedframes+entry+bedframes-cue
    roots=[tmp_path/name for name in ('artifact','media','baseline')]
    for root in roots:root.mkdir(parents=True)
    artifact,media,baseline=roots;work=tmp_path/'work';code=tmp_path/'repo/development/playlist24-engine';code.mkdir(parents=True)
    for name in ('probe_handoff.py','runner.py','launch.py','normalize.py','batch_render.py','SOURCE.json'):(code/name).write_bytes(b'synthetic-code-'+name.encode())
    monkeypatch.setattr(P,'__file__',str(code/'probe_handoff.py'))
    clock={'value':0.};monkeypatch.setattr(P.time,'monotonic',lambda:clock['value'])
    for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    rows=[{'order':n,'bytes':123,'sha256':str(n).zfill(64)} for n in range(1,31)]
    pins=tmp_path/'pins.json';write(pins,{'schema':'playlist24-original-source-pins-v1','files':rows})
    roles=('source','drums','other','vocals','bass');bodies={role:b'synthetic-normalized-'+role.encode() for role in roles}
    ids={role:{'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()} for role,body in bodies.items()}
    mediafolder=media/'15';mediafolder.mkdir()
    for name in ('full.wav','full.mp3'):(mediafolder/name).write_bytes(b'synthetic-saved-'+name.encode())
    recorded={'status':'rendered_engineering_candidate','sample_rate_hz':rate,'single_uniform_gain_no_compression':True,
        'mastering':{'applied_gain_linear':.5,'limiting_or_compression':False,'lufs_normalization':False},
        'source_frames':frames,'output_frames':outframes,'inputs':ids,'cue':{'cue_source_frame':cue},'donor':{'repeat':1},
        'construction':{'final_bar_start_frame':bedframes-width},'exports':{n:P.identity(mediafolder/n) for n in ('full.wav','full.mp3')},
        'handoffs':{'intro':{'status':'failed','momentary_delta_lu':3.4},'outro':{'status':'failed','momentary_delta_lu':14.2}},
        'outro_join':{'bed_PCM_sha256':'b'*64}}
    case=baseline/'_temp/playlist24-rendered/15/render'
    for name,value in (('export/RESULT.json',recorded),('GRID.json',{'source_sha256':ids['source']['sha256'],
        'downbeat_frames':[cue,cue+33075,previous,entry]}),('DONOR.json',recorded['donor']),('CUE.json',recorded['cue'])):write(case/name,value)
    (mediafolder/'RESULT.json').write_bytes((case/'export/RESULT.json').read_bytes())
    arrays={role:np.full((frames,2),.125 if role=='source' else .03125,np.float32) for role in roles}
    saved=np.full((outframes,2),.0625,np.float32);base=np.full((bedframes,2),.125,np.float32)
    state={'cleanup_calls':0,'restore_calls':0,'writes':{},'meters':[],'clock':clock,'recorded':recorded,'case':case,'ids':ids}
    def restore(*a,**k):state['restore_calls']+=1;return {},{}
    def normalize(manifest,folder):
        folder.mkdir(parents=True)
        for role,body in bodies.items():(folder/(role+'.wav')).write_bytes(body)
        write(folder/'PRIVATE-RENDER-JOB.json',{'inputs':{role:{'path':str(folder/(role+'.wav'))} for role in roles}})
        if fault=='deadline':clock['value']=601.
        return {'common_frames':frames}
    def cleanup(root):
        state['cleanup_calls']+=1
        if fault=='cleanup':raise ValueError('private cleanup details')
        return []
    G=SimpleNamespace(__file__=str(code/'runner.py'),validate_pcm=lambda a:a,verify_reused_source=lambda repo:None,
        decode=lambda *a:saved[:-1] if fault=='mp3_clock' else saved.copy())
    modules={'runner':G,'launch':SimpleNamespace(__file__=str(code/'launch.py'),restore_saved_stems=restore),
        'normalize':SimpleNamespace(__file__=str(code/'normalize.py'),normalize=normalize),
        'batch_render':SimpleNamespace(__file__=str(code/'batch_render.py'),cleanup_owned_intermediates=cleanup)}
    monkeypatch.setattr(P,'local',lambda name:modules[name])
    components={'base':base,'tail_effect':np.zeros((width,2),np.float32),'raw_source':np.zeros((entry+bedframes,2),np.float32),
        'mastered':saved if fault!='reconstruction' else saved+.03125,'offsets':[n*width for n in range(9)],'entry':entry,'previous':previous,
        'output_entry':outentry,'global_gain':.5,'bed_PCM_sha256':'b'*64,'arrays':arrays}
    monkeypatch.setattr(P,'reconstruct',lambda *a:components)
    def read_audio(path,**kwargs):return (saved.copy() if Path(path)==mediafolder/'full.wav' else arrays[Path(path).stem].copy()),rate
    def write_audio(path,value,samplerate,**kwargs):
        state['writes'][Path(path).name]=np.array(value,copy=True);Path(path).write_bytes(b'synthetic-measurement-WAV')
    sf=ModuleType('soundfile');sf.read=read_audio;sf.write=write_audio
    sf.info=lambda path:SimpleNamespace(samplerate=48000 if fault=='native' else rate)
    monkeypatch.setitem(sys.modules,'soundfile',sf)
    Q=ModuleType('djai.quality')
    def temporal(path,duration):
        state['meters'].append(Path(path).name)
        if fault=='metadata':(case/'CUE.json').write_text('{"mutated":true}',encoding='utf8')
        return {'method':'synthetic continuous meter','source_sha256':P.identity(Path(path))['sha256'],
            'frames':[{'time_seconds':i/10,'momentary_lufs':-20.,'short_term_lufs':-20.} for i in range(int(duration*10)+1)]}
    Q.temporal_loudness=temporal;Q.loudness=lambda *a:{'status':'measured','integrated_lufs':-20.,'true_peak_dbfs':-10.,'loudness_range_lu':1.}
    fake_canonical(monkeypatch,quality=Q)
    monkeypatch.setattr(shutil,'disk_usage',lambda *a:SimpleNamespace(free=8*1024**3))
    return P,(artifact,pins,media,baseline,work),state,components


def test_connected_probe_phase_matches_dry_cycles_and_measures_actual_source_body_bar_without_editing(tmp_path,monkeypatch):
    P,args,state,components=probe_seam(monkeypatch,tmp_path)
    result=P.probe_case(*args,order=15)
    assert result['status']=='handoff_measurements_complete' and state['restore_calls']==state['cleanup_calls']==1
    assert result['dry_reference']['meter_100ms_phase_matches_saved_entry'] is True
    assert result['dry_reference']['leading_clock_alignment_zero_frames']==2205
    dry=state['writes']['phase-matched-two-bed-cycles.wav'];padding=2205;bed=components['base']*.5
    assert np.array_equal(dry[:padding],np.zeros((padding,2),np.float32))
    assert np.array_equal(dry[padding:padding+len(bed)],bed) and np.array_equal(dry[padding+len(bed):],bed)
    assert result['measurement_native_frame_widths']['first_body_observed_source_bar']==33075
    assert result['whole_bar_contexts']['saved_WAV_body_first_bar']['frames']==33075
    assert result['whole_bar_contexts']['same_phase_dry_bed_first_bar']['stereo_RMS']==.0625
    assert len(state['meters'])==4 and result['retained_original_advisory']['outro']['momentary_delta_lu']==14.2
    assert result['retained_original_advisory']['outro']['status']=='failed'
    assert result['model_calls']==result['provider_requests']==result['audio_exports']==0 and result['edited_audio'] is False
    assert result['musical_acceptance'] is result['professional_qualified'] is False
    assert not list(args[-1].glob('handoff-measurements-*'))
    for name in ('RECONSTRUCTION.json','CONTINUOUS-CONTEXTS.json','WHOLE-BAR-CONTEXTS.json','HANDOFF-PROBE-RESULT.json'):assert (args[-1]/name).is_file()


def test_probe_clock_identity_deadline_and_owned_scratch_fail_closed_without_raw_errors(tmp_path,monkeypatch):
    phases={'native':'source_identity','reconstruction':'exact_reconstruction','mp3_clock':'exact_reconstruction',
            'metadata':'final_identities','deadline':'shared_deadline','cleanup':'cleanup'}
    for fault,phase in phases.items():
        with monkeypatch.context() as scoped:
            P,args,state,_=probe_seam(scoped,tmp_path/fault,fault=fault);result=P.probe_case(*args,order=15)
            assert result['status']=='handoff_measurements_failed' and result['failed_phase']==phase
            assert result['private_exception_content_copied'] is False and state['cleanup_calls']==1
            assert 'private cleanup details' not in json.dumps(result)
    P=load();root=tmp_path/'cleanup-root';folder=root/'handoff-measurements-safe';folder.mkdir(parents=True)
    retained=root/'RESULT.json';retained.write_bytes(b'{}');known=folder/'mp3-decoded.wav';known.write_bytes(b'known')
    foreign=folder/'foreign.wav';foreign.write_bytes(b'foreign')
    with pytest.raises(ValueError,match='^handoff_cleanup_unexpected_scratch_file$'):P.cleanup_probe_scratch(root)
    assert known.exists() and foreign.exists() and retained.read_bytes()==b'{}'
    foreign.unlink();removed=P.cleanup_probe_scratch(root)
    assert len(removed)==1 and removed[0]['bytes']==5 and not folder.exists() and retained.exists()
    artifact,pins,media,baseline,work=args
    with pytest.raises(ValueError,match='^handoff_probe_order_invalid$'):P.probe_case(artifact,pins,media,baseline,work,order=True)
